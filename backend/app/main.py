"""Oliveira Games API — FastAPI.

Public: products, orders (WhatsApp / Mercado Pago), OS lookup, health.
Agent: POST /api/agent/intake (+ /intake-json) with X-Agent-Key.
Admin: JWT login + CRUD products/customers/OS + stats.
"""
import logging
import os
import re
import shutil
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

import httpx
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .auth import create_token, ensure_admin, get_current_admin, verify_password
from .database import Base, SessionLocal, engine, get_db
from .evolution import configured as evo_configured, os_created_message, os_ready_message, send_text
from .models import (AdminUser, Customer, Notification, Order, OS_LABELS, Product,
                     ProductStatus, ServiceOrder)
from .seed import seed as seed_products, slugify

log = logging.getLogger("oliveira")
logging.basicConfig(level=logging.INFO)

SITE_URL = os.environ.get("SITE_URL", "https://oliveiragames.com.br")
WHATSAPP_NUMBER = os.environ.get("WHATSAPP_NUMBER", "5547991794545")
AGENT_API_KEY = os.environ.get("AGENT_API_KEY", "")
MP_ACCESS_TOKEN = os.environ.get("MP_ACCESS_TOKEN", "")
UPLOADS_DIR = Path(os.environ.get("UPLOADS_DIR", "uploads"))
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Oliveira Games API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")

Base.metadata.create_all(bind=engine)


@app.on_event("startup")
def startup():
    db = SessionLocal()
    try:
        ensure_admin(db)
        if db.query(Product).count() == 0:
            seed_products(db)
    finally:
        db.close()


# ---------- helpers ----------
def digits(phone: str) -> str:
    return re.sub(r"\D", "", phone or "")


def next_protocol(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    prefix = f"OG-{year}-"
    last = (db.query(ServiceOrder).filter(ServiceOrder.protocol.like(prefix + "%"))
            .order_by(ServiceOrder.protocol.desc()).first())
    n = int(last.protocol.rsplit("-", 1)[1]) + 1 if last else 1
    return f"{prefix}{n:04d}"


def notify(db: Session, os_: ServiceOrder, ntype: str, text: str):
    """Send WhatsApp via Evolution if configured; always record a Notification row."""
    notif = Notification(os_id=os_.id, type=ntype, channel="whatsapp",
                         recipient=os_.customer.phone, payload=text, status="pending")
    db.add(notif)
    db.commit()
    if evo_configured():
        res = send_text(os_.customer.phone, text)
        notif.status = "sent" if res.get("ok") else "failed"
        notif.error = "" if res.get("ok") else str(res.get("reason", ""))
    else:
        log.warning("Evolution não configurada — notificação %s/%s ficou pendente", ntype, os_.protocol)
    db.commit()
    db.refresh(notif)
    return notif


def os_public(os_: ServiceOrder) -> dict:
    return {
        "protocol": os_.protocol, "device_type": os_.device_type, "brand": os_.brand,
        "model": os_.model, "problem": os_.problem, "status": os_.status,
        "status_label": OS_LABELS.get(os_.status, os_.status),
        "price_estimate": os_.price_estimate, "price_final": os_.price_final,
        "created_at": os_.created_at.isoformat() if os_.created_at else None,
        "updated_at": os_.updated_at.isoformat() if os_.updated_at else None,
        "customer_name": os_.customer.name.split()[0] if os_.customer else "",
    }


def product_out(p: Product) -> dict:
    return {"id": p.id, "name": p.name, "slug": p.slug, "category": p.category,
            "price": p.price, "old_price": p.old_price, "stock": p.stock, "status": p.status,
            "description": p.description, "specs": p.specs or {}, "warranty_months": p.warranty_months,
            "image_url": p.image_url, "featured": p.featured}


# ---------- schemas ----------
class LoginIn(BaseModel):
    email: str
    password: str


class ProductIn(BaseModel):
    name: str
    category: str
    price: float | None = None
    old_price: float | None = None
    stock: int = 1
    status: str = "in_stock"
    description: str = ""
    specs: dict = {}
    warranty_months: int | None = None
    image_url: str = ""
    featured: bool = False


class CustomerIn(BaseModel):
    name: str
    phone: str
    whatsapp: str = ""
    email: str = ""
    cpf: str = ""
    address: str = ""


class OSIn(BaseModel):
    customer_id: int | None = None
    customer_name: str = ""
    customer_phone: str = ""
    customer_email: str = ""
    device_type: str
    brand: str = ""
    model: str = ""
    serial_imei: str = ""
    problem: str
    diagnosis: str = ""
    status: str = "recebido"
    price_estimate: float | None = None
    price_final: float | None = None
    created_by: str = "loja"
    notes: str = ""


class OSStatusIn(BaseModel):
    status: str
    diagnosis: str | None = None
    price_final: float | None = None
    notes: str | None = None


class ReserveIn(BaseModel):
    product_id: int
    qty: int = 1
    customer_name: str = ""
    customer_phone: str = ""


class IntakeJson(BaseModel):
    customer_name: str
    customer_phone: str
    customer_email: str = ""
    device_type: str
    brand: str = ""
    model: str = ""
    serial_imei: str = ""
    problem: str
    price_estimate: float | None = None
    created_by: str = "agente_muse"


# ---------- public ----------
@app.get("/api/health")
def health():
    return {"ok": True, "service": "oliveira-games", "evolution_configured": evo_configured(),
            "mercadopago_configured": bool(MP_ACCESS_TOKEN)}


@app.get("/api/products")
def list_products(category: str = "", search: str = "", in_stock: bool = False,
                  db: Session = Depends(get_db)):
    q = db.query(Product)
    if category:
        q = q.filter(Product.category == category)
    if search:
        q = q.filter(Product.name.ilike(f"%{search}%"))
    if in_stock:
        q = q.filter(Product.status == ProductStatus.IN_STOCK.value)
    return [product_out(p) for p in q.order_by(Product.featured.desc(), Product.name).all()]


@app.get("/api/products/{slug}")
def get_product(slug: str, db: Session = Depends(get_db)):
    p = db.query(Product).filter(Product.slug == slug).first()
    if not p:
        raise HTTPException(404, "Produto não encontrado")
    return product_out(p)


@app.post("/api/orders/reserve-whatsapp")
def reserve_whatsapp(body: ReserveIn, db: Session = Depends(get_db)):
    p = db.query(Product).filter(Product.id == body.product_id).first()
    if not p:
        raise HTTPException(404, "Produto não encontrado")
    if p.status == ProductStatus.OUT_OF_STOCK.value:
        raise HTTPException(400, "Produto sem estoque no momento")
    total = (p.price or 0) * body.qty
    order = Order(product_id=p.id, customer_name=body.customer_name, customer_phone=body.customer_phone,
                  qty=body.qty, total=total, payment_method="whatsapp_reserva", status="reservado")
    db.add(order)
    db.commit()
    msg = f"Olá! Quero reservar: {p.name} ({body.qty}x)"
    if p.price:
        msg += f" — R$ {total:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if body.customer_name:
        msg += f". Meu nome é {body.customer_name}."
    link = f"https://wa.me/{WHATSAPP_NUMBER}?text={urllib.parse.quote(msg)}"
    return {"order_id": order.id, "whatsapp_url": link, "total": total}


@app.post("/api/orders/mercadopago")
def create_mp_order(body: ReserveIn, db: Session = Depends(get_db)):
    p = db.query(Product).filter(Product.id == body.product_id).first()
    if not p:
        raise HTTPException(404, "Produto não encontrado")
    if not p.price:
        raise HTTPException(400, "Preço sob consulta — use a reserva pelo WhatsApp")
    if not MP_ACCESS_TOKEN:
        raise HTTPException(503, "Pagamento online ainda não configurado. Reserve pelo WhatsApp.")
    total = p.price * body.qty
    try:
        r = httpx.post("https://api.mercadopago.com/checkout/preferences",
                       headers={"Authorization": f"Bearer {MP_ACCESS_TOKEN}"},
                       json={"items": [{"title": p.name, "quantity": body.qty,
                                        "unit_price": p.price, "currency_id": "BRL"}],
                             "external_reference": f"oliveira-{p.id}-{body.qty}",
                             "back_urls": {"success": f"{SITE_URL}/?pagamento=sucesso",
                                           "failure": f"{SITE_URL}/?pagamento=erro",
                                           "pending": f"{SITE_URL}/?pagamento=pendente"}},
                       timeout=20)
        r.raise_for_status()
        data = r.json()
    except Exception as exc:
        raise HTTPException(502, f"Mercado Pago indisponível: {exc}")
    order = Order(product_id=p.id, customer_name=body.customer_name, customer_phone=body.customer_phone,
                  qty=body.qty, total=total, payment_method="mercado_pago",
                  mp_preference_id=data.get("id", ""), status="pendente")
    db.add(order)
    db.commit()
    return {"order_id": order.id, "preference_id": data.get("id"),
            "init_point": data.get("init_point"), "total": total}


@app.get("/api/os/lookup")
def lookup_os(protocolo: str, db: Session = Depends(get_db)):
    os_ = db.query(ServiceOrder).filter(ServiceOrder.protocol == protocolo.strip().upper()).first()
    if not os_:
        raise HTTPException(404, "Protocolo não encontrado. Confira o número (ex.: OG-2026-0001).")
    return os_public(os_)


# ---------- agent intake ----------
def _check_agent_key(request: Request):
    if not AGENT_API_KEY:
        raise HTTPException(503, "AGENT_API_KEY não configurada no servidor")
    if request.headers.get("X-Agent-Key") != AGENT_API_KEY:
        raise HTTPException(401, "X-Agent-Key inválida")


def _create_os_from_intake(db: Session, data: dict, photos: list[str], created_by: str):
    phone = digits(data["customer_phone"])
    if not data.get("customer_name") or not phone or not data.get("problem"):
        raise HTTPException(400, "customer_name, customer_phone e problem são obrigatórios")
    customer = db.query(Customer).filter(Customer.phone == phone).first()
    if not customer:
        customer = Customer(name=data["customer_name"], phone=phone,
                            whatsapp=phone, email=data.get("customer_email", ""))
        db.add(customer)
        db.commit()
        db.refresh(customer)
    protocol = next_protocol(db)
    os_ = ServiceOrder(protocol=protocol, customer_id=customer.id,
                       device_type=data["device_type"], brand=data.get("brand", ""),
                       model=data.get("model", ""), serial_imei=data.get("serial_imei", ""),
                       problem=data["problem"], status="recebido",
                       price_estimate=data.get("price_estimate"),
                       photos=photos, created_by=created_by)
    db.add(os_)
    db.commit()
    db.refresh(os_)
    notify(db, os_, "os_aberta", os_created_message(customer.name.split()[0], protocol, SITE_URL))
    return os_


@app.post("/api/agent/intake-json")
def intake_json(body: IntakeJson, request: Request, db: Session = Depends(get_db)):
    _check_agent_key(request)
    os_ = _create_os_from_intake(db, body.model_dump(), [], body.created_by)
    return {"protocol": os_.protocol, "os_id": os_.id, "status": os_.status,
            "lookup_url": f"{SITE_URL}/acompanhar?protocolo={os_.protocol}"}


@app.post("/api/agent/intake")
async def intake_multipart(
    request: Request,
    customer_name: str = Form(...), customer_phone: str = Form(...),
    customer_email: str = Form(""), device_type: str = Form(...),
    brand: str = Form(""), model: str = Form(""), serial_imei: str = Form(""),
    problem: str = Form(...), price_estimate: float | None = Form(None),
    photos: list[UploadFile] = File(default=[]),
    db: Session = Depends(get_db),
):
    _check_agent_key(request)
    if len(photos) > 5:
        raise HTTPException(400, "Máximo de 5 fotos por OS")
    # protocol is needed for the folder; reserve it first via a temp create is complex,
    # so save photos after OS creation using the generated protocol.
    data = {"customer_name": customer_name, "customer_phone": customer_phone,
            "customer_email": customer_email, "device_type": device_type, "brand": brand,
            "model": model, "serial_imei": serial_imei, "problem": problem,
            "price_estimate": price_estimate}
    os_ = _create_os_from_intake(db, data, [], "agente_muse")
    saved: list[str] = []
    folder = UPLOADS_DIR / "os" / os_.protocol
    folder.mkdir(parents=True, exist_ok=True)
    for i, photo in enumerate(photos):
        if not photo.filename:
            continue
        ext = Path(photo.filename).suffix.lower() or ".jpg"
        if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
            continue
        dest = folder / f"foto-{i+1}{ext}"
        with dest.open("wb") as f:
            shutil.copyfileobj(photo.file, f)
        saved.append(f"/uploads/os/{os_.protocol}/foto-{i+1}{ext}")
    if saved:
        os_.photos = saved
        db.commit()
    return {"protocol": os_.protocol, "os_id": os_.id, "status": os_.status,
            "photos": saved, "lookup_url": f"{SITE_URL}/acompanhar?protocolo={os_.protocol}"}


# ---------- admin ----------
@app.post("/api/admin/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.query(AdminUser).filter(AdminUser.email == body.email).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "E-mail ou senha inválidos")
    return {"token": create_token(user.email), "email": user.email, "name": user.name}


@app.get("/api/admin/stats")
def stats(admin: AdminUser = Depends(get_current_admin), db: Session = Depends(get_db)):
    return {"products": db.query(Product).count(),
            "customers": db.query(Customer).count(),
            "os_total": db.query(ServiceOrder).count(),
            "os_pronto": db.query(ServiceOrder).filter(ServiceOrder.status == "pronto").count(),
            "os_abertas": db.query(ServiceOrder).filter(
                ServiceOrder.status.in_(["recebido", "em_analise", "aguardando_peca", "em_reparo"])).count()}


@app.get("/api/admin/products")
def admin_products(admin: AdminUser = Depends(get_current_admin), db: Session = Depends(get_db)):
    return [product_out(p) for p in db.query(Product).order_by(Product.name).all()]


@app.post("/api/admin/products", status_code=201)
def admin_create_product(body: ProductIn, admin: AdminUser = Depends(get_current_admin),
                         db: Session = Depends(get_db)):
    slug = slugify(body.name)
    if db.query(Product).filter(Product.slug == slug).first():
        raise HTTPException(400, "Já existe um produto com esse nome")
    p = Product(**body.model_dump(), slug=slug)
    db.add(p)
    db.commit()
    db.refresh(p)
    return product_out(p)


@app.put("/api/admin/products/{pid}")
def admin_update_product(pid: int, body: ProductIn, admin: AdminUser = Depends(get_current_admin),
                         db: Session = Depends(get_db)):
    p = db.query(Product).filter(Product.id == pid).first()
    if not p:
        raise HTTPException(404, "Produto não encontrado")
    for k, v in body.model_dump().items():
        setattr(p, k, v)
    db.commit()
    db.refresh(p)
    return product_out(p)


@app.delete("/api/admin/products/{pid}")
def admin_delete_product(pid: int, admin: AdminUser = Depends(get_current_admin),
                         db: Session = Depends(get_db)):
    p = db.query(Product).filter(Product.id == pid).first()
    if not p:
        raise HTTPException(404, "Produto não encontrado")
    db.delete(p)
    db.commit()
    return {"ok": True}


@app.get("/api/admin/customers")
def admin_customers(admin: AdminUser = Depends(get_current_admin), db: Session = Depends(get_db)):
    return [{"id": c.id, "name": c.name, "phone": c.phone, "email": c.email, "address": c.address}
            for c in db.query(Customer).order_by(Customer.name).all()]


@app.post("/api/admin/customers", status_code=201)
def admin_create_customer(body: CustomerIn, admin: AdminUser = Depends(get_current_admin),
                          db: Session = Depends(get_db)):
    c = Customer(name=body.name, phone=digits(body.phone), whatsapp=digits(body.whatsapp or body.phone),
                 email=body.email, cpf=body.cpf, address=body.address)
    db.add(c)
    db.commit()
    db.refresh(c)
    return {"id": c.id, "name": c.name, "phone": c.phone}


@app.get("/api/admin/os")
def admin_os_list(status: str = "", db: Session = Depends(get_db),
                  admin: AdminUser = Depends(get_current_admin)):
    q = db.query(ServiceOrder)
    if status:
        q = q.filter(ServiceOrder.status == status)
    out = []
    for o in q.order_by(ServiceOrder.created_at.desc()).all():
        d = os_public(o)
        d.update({"id": o.id, "customer": {"name": o.customer.name, "phone": o.customer.phone},
                  "diagnosis": o.diagnosis, "photos": o.photos or [], "created_by": o.created_by,
                  "notes": o.notes, "serial_imei": o.serial_imei})
        out.append(d)
    return out


@app.post("/api/admin/os", status_code=201)
def admin_create_os(body: OSIn, admin: AdminUser = Depends(get_current_admin),
                    db: Session = Depends(get_db)):
    if body.customer_id:
        customer = db.query(Customer).filter(Customer.id == body.customer_id).first()
        if not customer:
            raise HTTPException(404, "Cliente não encontrado")
    else:
        if not body.customer_name or not body.customer_phone:
            raise HTTPException(400, "Informe customer_id ou customer_name + customer_phone")
        customer = db.query(Customer).filter(Customer.phone == digits(body.customer_phone)).first()
        if not customer:
            customer = Customer(name=body.customer_name, phone=digits(body.customer_phone),
                                whatsapp=digits(body.customer_phone), email=body.customer_email)
            db.add(customer)
            db.commit()
            db.refresh(customer)
    protocol = next_protocol(db)
    os_ = ServiceOrder(protocol=protocol, customer_id=customer.id, device_type=body.device_type,
                       brand=body.brand, model=body.model, serial_imei=body.serial_imei,
                       problem=body.problem, diagnosis=body.diagnosis, status=body.status,
                       price_estimate=body.price_estimate, price_final=body.price_final,
                       created_by=body.created_by, notes=body.notes)
    db.add(os_)
    db.commit()
    db.refresh(os_)
    notify(db, os_, "os_aberta", os_created_message(customer.name.split()[0], protocol, SITE_URL))
    return {"protocol": protocol, "os_id": os_.id, "status": os_.status}


@app.patch("/api/admin/os/{oid}")
def admin_update_os(oid: int, body: OSStatusIn, admin: AdminUser = Depends(get_current_admin),
                    db: Session = Depends(get_db)):
    os_ = db.query(ServiceOrder).filter(ServiceOrder.id == oid).first()
    if not os_:
        raise HTTPException(404, "OS não encontrada")
    was_pronto = os_.status == "pronto"
    os_.status = body.status
    if body.diagnosis is not None:
        os_.diagnosis = body.diagnosis
    if body.price_final is not None:
        os_.price_final = body.price_final
    if body.notes is not None:
        os_.notes = body.notes
    db.commit()
    if body.status == "pronto" and not was_pronto:
        notify(db, os_, "os_pronta",
               os_ready_message(os_.customer.name.split()[0], os_.protocol, os_.model or os_.device_type, SITE_URL))
    db.refresh(os_)
    return os_public(os_)


@app.post("/api/admin/os/{oid}/ready")
def admin_os_ready(oid: int, admin: AdminUser = Depends(get_current_admin),
                   db: Session = Depends(get_db)):
    os_ = db.query(ServiceOrder).filter(ServiceOrder.id == oid).first()
    if not os_:
        raise HTTPException(404, "OS não encontrada")
    was_pronto = os_.status == "pronto"
    os_.status = "pronto"
    db.commit()
    if not was_pronto:
        notify(db, os_, "os_pronta",
               os_ready_message(os_.customer.name.split()[0], os_.protocol, os_.model or os_.device_type, SITE_URL))
    db.refresh(os_)
    return os_public(os_)


@app.get("/api/admin/notifications")
def admin_notifications(admin: AdminUser = Depends(get_current_admin), db: Session = Depends(get_db)):
    rows = db.query(Notification).order_by(Notification.created_at.desc()).limit(100).all()
    return [{"id": n.id, "os_id": n.os_id, "type": n.type, "status": n.status,
             "recipient": n.recipient, "payload": n.payload, "error": n.error,
             "created_at": n.created_at.isoformat() if n.created_at else None} for n in rows]
