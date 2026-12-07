"""Oliveira Games API — FastAPI (v3).

Public: categories, products, orders (WhatsApp / Mercado Pago), OS lookup,
budget requests (pedido de orçamento — NÃO abre OS).
Agent: POST /api/agent/intake (+ /intake-json) with X-Agent-Key.
Admin: JWT login + CRUD products/categories/customers/OS/sales + stats
+ IMEI/TAC lookup (offline Osmocom/MoazEb, fallback FourZeroTwo opcional).
"""
import logging
import os
import re
import secrets
import shutil
import threading
import urllib.parse
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path

import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from .auth import (admin_label, create_token, ensure_admin, get_current_admin,
                   hash_password, require_admin, verify_password)
from .cpf import clean_cpf, format_cpf, is_valid_cpf
from .database import Base, SessionLocal, engine, get_db
from .evolution import configured as evo_configured, os_created_message, os_ready_message, send_text
from .fourzerotwo import configured as fzt_configured
from .imei import ImeiError, MANUAL_FILL_MESSAGE, TacNotFound, decode_imei, lookup_local
from .models import (AdminUser, BudgetRequest, CashEntry, Category, Customer, Notification,
                     Order, OS_LABELS, OSPartItem, OSServiceItem, OS_TIMELINE, OSHistory,
                     PrinterSettings, Product, ProductStatus, Sale, Service, ServiceOrder,
                     StoreSettings, TacDevice)
from .seed import DEFAULT_STORE, LEGACY_MAP, seed as seed_products, seed_services, slugify

log = logging.getLogger("oliveira")
logging.basicConfig(level=logging.INFO)

SITE_URL = os.environ.get("SITE_URL", "https://oliveiragames.com.br")
WHATSAPP_NUMBER = os.environ.get("WHATSAPP_NUMBER", "5547991794545")
AGENT_API_KEY = os.environ.get("AGENT_API_KEY", "")
MP_ACCESS_TOKEN = os.environ.get("MP_ACCESS_TOKEN", "")
UPLOADS_DIR = Path(os.environ.get("UPLOADS_DIR", "uploads"))
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
PRODUCT_PHOTOS_DIR = UPLOADS_DIR / "products"
PRODUCT_PHOTOS_DIR.mkdir(parents=True, exist_ok=True)
MAX_PHOTO_BYTES = 5 * 1024 * 1024
PHOTO_EXTS = {".jpg", ".jpeg", ".png", ".webp"}

app = FastAPI(title="Oliveira Games API", version="5.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")

Base.metadata.create_all(bind=engine)


@app.on_event("startup")
def startup():
    db = SessionLocal()
    try:
        _migrate_v4(db)
        _migrate_v5(db)
        _migrate_v6(db)
        ensure_admin(db)
        # Instalação limpa (v5): seed() só cria taxonomia, serviços fixos,
        # base TAC e dados da loja. Produtos só com SEED_DEMO=true.
        seed_products(db)
    finally:
        db.close()


def _migrate_v6(db: Session):
    """v6: link de aprovação de orçamento (service_orders.approval_token)."""
    from sqlalchemy import text
    cols = {row[1] for row in db.execute(text("PRAGMA table_info(service_orders)")).fetchall()}
    if "approval_token" not in cols:
        db.execute(text("ALTER TABLE service_orders ADD COLUMN approval_token VARCHAR(64) DEFAULT ''"))
        log.info("migração v6: coluna service_orders.approval_token criada")
    db.commit()


def _migrate_v5(db: Session):
    """Migração leve para bancos SQLite já existentes (v4 -> v5).

    AdminUser ganha username (login por usuário), is_admin e active.
    Usuários antigos (só e-mail) ganham o username do e-mail, sem tocar
    na senha — a migração de fato acontece em ensure_admin; aqui só
    garantimos que as colunas existam.
    """
    from sqlalchemy import text
    cols = {row[1] for row in db.execute(text("PRAGMA table_info(admin_users)")).fetchall()}
    new_cols = {
        "username": "VARCHAR(80)",
        "is_admin": "BOOLEAN DEFAULT 1",
        "active": "BOOLEAN DEFAULT 1",
    }
    for name, ddl in new_cols.items():
        if name not in cols:
            db.execute(text(f"ALTER TABLE admin_users ADD COLUMN {name} {ddl}"))
            log.info("migração v5: coluna admin_users.%s criada", name)
    # e-mail deixa de ser obrigatório (o login é por usuário)
    db.commit()


def _migrate_v4(db: Session):
    """Migração leve para bancos SQLite já existentes (v3 -> v4).

    create_all cria as tabelas novas, mas não adiciona colunas a tabelas que
    já existem. Adiciona as colunas da OS completa quando faltam.
    """
    from sqlalchemy import text
    cols = {row[1] for row in db.execute(text("PRAGMA table_info(service_orders)")).fetchall()}
    new_cols = {
        "technician": "VARCHAR(255) DEFAULT ''",
        "checklist": "JSON DEFAULT '{}'",
        "labor_price": "FLOAT DEFAULT 0",
        "discount": "FLOAT DEFAULT 0",
        "warranty_days": "INTEGER DEFAULT 90",
        "paid": "BOOLEAN DEFAULT 0",
        "payment_method": "VARCHAR(40) DEFAULT ''",
    }
    for name, ddl in new_cols.items():
        if name not in cols:
            db.execute(text(f"ALTER TABLE service_orders ADD COLUMN {name} {ddl}"))
            log.info("migração v4: coluna service_orders.%s criada", name)
    db.commit()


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


def record_history(db: Session, os_: ServiceOrder, from_status: str, to_status: str,
                   note: str = "", created_by: str = ""):
    db.add(OSHistory(os_id=os_.id, from_status=from_status or "", to_status=to_status,
                     note=note or "", created_by=created_by or ""))
    db.commit()


def os_history_out(os_: ServiceOrder) -> list:
    return [{"from_status": h.from_status, "to_status": h.to_status,
             "status_label": OS_LABELS.get(h.to_status, h.to_status),
             "note": h.note, "created_at": h.created_at.isoformat() if h.created_at else None}
            for h in sorted(os_.history or [], key=lambda x: x.created_at or datetime.min)]


def os_public(os_: ServiceOrder) -> dict:
    return {
        "protocol": os_.protocol, "device_type": os_.device_type, "brand": os_.brand,
        "model": os_.model, "problem": os_.problem, "status": os_.status,
        "status_label": OS_LABELS.get(os_.status, os_.status),
        "price_estimate": os_.price_estimate, "price_final": os_.price_final,
        "created_at": os_.created_at.isoformat() if os_.created_at else None,
        "updated_at": os_.updated_at.isoformat() if os_.updated_at else None,
        "customer_name": os_.customer.name.split()[0] if os_.customer else "",
        "timeline": OS_TIMELINE,
        "history": os_history_out(os_),
    }


def compute_os_total(db: Session, os_: ServiceOrder) -> float:
    """Total da OS: serviços + peças + mão de obra − desconto (nunca negativo)."""
    services = sum((it.price or 0) for it in
                   db.query(OSServiceItem).filter(OSServiceItem.os_id == os_.id).all())
    parts = sum((it.unit_price or 0) * (it.qty or 0) for it in
                db.query(OSPartItem).filter(OSPartItem.os_id == os_.id).all())
    return max(0.0, round(services + parts + (os_.labor_price or 0) - (os_.discount or 0), 2))


def refresh_os_total(db: Session, os_: ServiceOrder):
    os_.price_final = compute_os_total(db, os_)
    db.commit()


def os_service_items_out(db: Session, os_: ServiceOrder) -> list:
    return [{"id": it.id, "service_id": it.service_id, "name": it.name, "price": it.price}
            for it in db.query(OSServiceItem).filter(OSServiceItem.os_id == os_.id)
            .order_by(OSServiceItem.id).all()]


def os_part_items_out(db: Session, os_: ServiceOrder) -> list:
    return [{"id": it.id, "product_id": it.product_id, "name": it.name,
             "qty": it.qty, "unit_price": it.unit_price,
             "total": round((it.unit_price or 0) * (it.qty or 0), 2)}
            for it in db.query(OSPartItem).filter(OSPartItem.os_id == os_.id)
            .order_by(OSPartItem.id).all()]


def customer_out(c: Customer) -> dict:
    return {"id": c.id, "name": c.name, "phone": c.phone, "whatsapp": c.whatsapp or "",
            "email": c.email, "cpf": format_cpf(c.cpf), "address": c.address}


def ensure_cash_os(db: Session, os_: ServiceOrder):
    """Gera o lançamento de receita no caixa quando a OS está entregue E paga.
    Idempotente: não duplica se já existir um lançamento para essa OS."""
    if os_.status != "entregue" or not os_.paid:
        return None
    if db.query(CashEntry).filter(CashEntry.origin == "os",
                                  CashEntry.origin_id == os_.id).first():
        return None
    amount = os_.price_final if os_.price_final is not None else compute_os_total(db, os_)
    entry = CashEntry(kind="entrada", origin="os", origin_id=os_.id,
                      amount=round(amount or 0, 2),
                      method=os_.payment_method or "dinheiro",
                      description=f"OS {os_.protocol} — {os_.brand} {os_.model} "
                                  f"({os_.device_type})")
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def ensure_cash_sale(db: Session, sale: Sale):
    """Venda paga/entregue alimenta o caixa. Idempotente por venda."""
    if sale.status not in ("pago", "entregue"):
        return None
    if db.query(CashEntry).filter(CashEntry.origin == "venda",
                                  CashEntry.origin_id == sale.id).first():
        return None
    entry = CashEntry(kind="entrada", origin="venda", origin_id=sale.id,
                      amount=round(sale.total or 0, 2), method=sale.payment_method or "dinheiro",
                      description=f"Venda #{sale.id} — "
                                  f"{'balcão' if sale.channel == 'fisica' else 'online'}")
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def decrement_parts_stock(db: Session, os_: ServiceOrder):
    """Baixa de estoque das peças utilizadas (ao concluir/entregar a OS)."""
    for it in db.query(OSPartItem).filter(OSPartItem.os_id == os_.id).all():
        p = db.query(Product).filter(Product.id == it.product_id).first()
        if p:
            p.stock = max(0, (p.stock or 0) - (it.qty or 0))
    db.commit()


def get_printer_settings(db: Session) -> PrinterSettings:
    ps = db.query(PrinterSettings).filter(PrinterSettings.id == 1).first()
    if not ps:
        ps = PrinterSettings(id=1)
        db.add(ps)
        db.commit()
        db.refresh(ps)
    return ps


def get_store_settings(db: Session) -> StoreSettings:
    """Linha única de configurações da loja (v5, id=1). Cria com os dados
    reais da loja quando ainda não existe; nunca sobrescreve o que o
    admin já editou."""
    s = db.query(StoreSettings).filter(StoreSettings.id == 1).first()
    if not s:
        s = StoreSettings(id=1, **DEFAULT_STORE)
        db.add(s)
        db.commit()
        db.refresh(s)
    return s


def store_public_out(s: StoreSettings) -> dict:
    """Dados públicos da loja — sem nada sensível (a tabela não guarda
    segredos, mas o endpoint público expõe só o necessário)."""
    return {"name": s.name, "whatsapp_number": s.whatsapp_number,
            "whatsapp_display": s.whatsapp_display, "email": s.email,
            "address": s.address, "cep": s.cep, "reference": s.reference,
            "hours": s.hours, "instagram": s.instagram,
            "instagram_url": s.instagram_url, "facebook_url": s.facebook_url,
            "cnpj": s.cnpj or "", "welcome_message": s.welcome_message or "",
            "since": s.since}


def store_whatsapp_digits(db: Session) -> str:
    """WhatsApp da loja (só dígitos) para links wa.me — da configuração
    da loja, com fallback para WHATSAPP_NUMBER do .env."""
    try:
        return digits(get_store_settings(db).whatsapp_number) or WHATSAPP_NUMBER
    except Exception:
        return WHATSAPP_NUMBER


def product_out(p: Product) -> dict:
    return {"id": p.id, "name": p.name, "slug": p.slug, "category": p.category,
            "subcategory": p.subcategory or "", "category_id": p.category_id,
            "price": p.price, "old_price": p.old_price, "stock": p.stock, "status": p.status,
            "description": p.description, "specs": p.specs or {}, "warranty_months": p.warranty_months,
            "image_url": p.image_url, "featured": p.featured}


def category_out(c: Category, children: list | None = None) -> dict:
    return {"id": c.id, "name": c.name, "slug": c.slug, "parent_id": c.parent_id,
            "children": children if children is not None else []}


def nested_categories(db: Session) -> list:
    cats = db.query(Category).order_by(Category.sort_order, Category.name).all()
    by_parent: dict[int | None, list] = {}
    for c in cats:
        by_parent.setdefault(c.parent_id, []).append(c)
    def build(parent_id):
        return [category_out(c, build(c.id)) for c in by_parent.get(parent_id, [])]
    return build(None)


def resolve_category(db: Session, category: str) -> str:
    """Accept a top-level slug, a legacy v1 value, or a subcategory slug."""
    if not category:
        return ""
    if category in LEGACY_MAP:
        return LEGACY_MAP[category][0]
    return category


# ---------- schemas ----------
class LoginIn(BaseModel):
    """Login por usuário (v5). `email` continua aceito para compatibilidade
    com instalações antigas — basta um dos dois."""
    username: str = ""
    email: str = ""
    password: str


class UserIn(BaseModel):
    """Criação de usuário da loja — só um admin logado (v5)."""
    username: str
    name: str = ""
    email: str = ""
    password: str = Field(min_length=8)
    is_admin: bool = False


class UserUpdateIn(BaseModel):
    """Edição de usuário — só um admin logado (v5)."""
    name: str | None = None
    email: str | None = None
    password: str | None = None  # quando informado, redefine a senha (mín. 8)
    is_admin: bool | None = None
    active: bool | None = None


class StoreSettingsIn(BaseModel):
    """Dados da loja — editáveis no admin (aba Loja, v5)."""
    name: str = "Oliveira Games e Telefonia"
    whatsapp_number: str = "5547991794545"
    whatsapp_display: str = "(47) 99179-4545"
    email: str = ""
    address: str = ""
    cep: str = ""
    reference: str = ""
    hours: str = ""
    instagram: str = ""
    instagram_url: str = ""
    facebook_url: str = ""
    cnpj: str = ""
    welcome_message: str = ""
    since: str = ""


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8)


class CategoryIn(BaseModel):
    name: str
    slug: str | None = None
    parent_id: int | None = None
    sort_order: int = 0


class ProductIn(BaseModel):
    name: str
    category: str
    subcategory: str = ""
    category_id: int | None = None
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


class OSServiceIn(BaseModel):
    service_id: int | None = None  # do catálogo; None = serviço avulso
    name: str = ""  # obrigatório quando avulso
    price: float | None = None  # None = usa o preço do catálogo


class OSPartIn(BaseModel):
    product_id: int
    qty: int = 1
    unit_price: float | None = None  # None = usa o preço do produto


class OSIn(BaseModel):
    customer_id: int | None = None
    customer_name: str = ""
    customer_phone: str = ""
    customer_email: str = ""
    customer_cpf: str = ""  # CPF do cliente (opcional, validado)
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
    technician: str = ""
    checklist: dict = {}  # tela, traseira, botões, bateria, acessórios, observações
    labor_price: float = 0
    discount: float = 0
    warranty_days: int = 90
    services: list[OSServiceIn] = []  # serviços do catálogo (ou avulsos)
    parts: list[OSPartIn] = []  # peças do estoque


class OSStatusIn(BaseModel):
    status: str
    diagnosis: str | None = None
    price_final: float | None = None
    notes: str | None = None  # internal comment (never shown publicly)
    history_note: str | None = None
    technician: str | None = None
    checklist: dict | None = None
    labor_price: float | None = None
    discount: float | None = None
    warranty_days: int | None = None
    paid: bool | None = None
    payment_method: str | None = None  # dinheiro | pix | cartao_debito | cartao_credito


class ServiceIn(BaseModel):
    name: str
    device_type: str = "celular"  # celular | console | computador | outros
    price: float = 0
    active: bool = True


class CashIn(BaseModel):
    kind: str  # entrada | saida
    amount: float
    method: str = "dinheiro"  # dinheiro | pix | cartao_debito | cartao_credito | mercado_pago
    description: str = ""


class PrinterIn(BaseModel):
    name: str = "Impressora térmica"
    width_mm: int = 80
    auto_print: bool = False
    copies: int = 2
    qz_host: str = "localhost"
    qz_port: int = 8181


class CustomerUpdateIn(BaseModel):
    name: str | None = None
    phone: str | None = None
    whatsapp: str | None = None
    email: str | None = None
    cpf: str | None = None
    address: str | None = None


class ReserveIn(BaseModel):
    product_id: int
    qty: int = 1
    customer_name: str = ""
    customer_phone: str = ""


class SaleItemIn(BaseModel):
    product_id: int
    qty: int = 1
    unit_price: float | None = None  # overrides catalog price (e.g. negotiated)


class SaleIn(BaseModel):
    channel: str = "fisica"  # fisica | online
    items: list[SaleItemIn]
    payment_method: str = "dinheiro"  # dinheiro | pix | cartao | mercado_pago
    status: str = "pago"  # pendente | pago | cancelado | entregue
    customer_name: str = ""
    customer_phone: str = ""


class SaleStatusIn(BaseModel):
    status: str


class OrderStatusIn(BaseModel):
    status: str  # pendente | pago | reservado | cancelado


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


class BudgetRequestIn(BaseModel):
    """Pedido de orçamento do site público — NÃO abre OS."""
    name: str
    phone: str
    device_type: str = "celular"
    brand: str = ""
    model: str = ""
    problem: str = ""


class BudgetStatusIn(BaseModel):
    status: str  # novo | respondido | convertido | arquivado


# ---------- public ----------
@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    return {"ok": True, "service": "oliveira-games", "version": "5.0.0",
            "evolution_configured": evo_configured(),
            "mercadopago_configured": bool(MP_ACCESS_TOKEN),
            "tac_devices": db.query(TacDevice).count(),
            "fourzerotwo_configured": fzt_configured()}


@app.get("/api/categories")
def list_categories(db: Session = Depends(get_db)):
    return nested_categories(db)


@app.get("/api/products")
def list_products(category: str = "", subcategory: str = "", search: str = "",
                  in_stock: bool = False, db: Session = Depends(get_db)):
    q = db.query(Product)
    if category:
        q = q.filter(Product.category == resolve_category(db, category))
    if subcategory:
        q = q.filter(Product.subcategory == subcategory)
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
    link = f"https://wa.me/{store_whatsapp_digits(db)}?text={urllib.parse.quote(msg)}"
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


# ---------- public: pedido de orçamento (NÃO abre OS) ----------
@app.post("/api/budget-requests", status_code=201)
def create_budget_request(body: BudgetRequestIn, db: Session = Depends(get_db)):
    """Pedido de orçamento do site público. O cliente NÃO abre OS por aqui:
    a loja avalia o pedido e, se o cliente trouxer o aparelho, abre a OS
    (admin/agente) e envia o protocolo por WhatsApp."""
    if not body.name.strip() or not digits(body.phone):
        raise HTTPException(400, "Informe nome e telefone/WhatsApp.")
    br = BudgetRequest(name=body.name.strip(), phone=digits(body.phone),
                       device_type=body.device_type or "celular",
                       brand=body.brand or "", model=body.model or "",
                       problem=body.problem or "")
    db.add(br)
    db.commit()
    db.refresh(br)
    return {"id": br.id, "status": br.status,
            "message": "Pedido de orçamento registrado. A loja retorna no seu WhatsApp.",
            "whatsapp_url": f"https://wa.me/{store_whatsapp_digits(db)}?text=" + urllib.parse.quote(
                f"Olá! Meu nome é {br.name} e quero um orçamento: {br.brand} {br.model} — {br.problem}")}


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
    # IMEI: se informado e marca/modelo vazios, preenche pela base TAC local.
    # Sem custo e sem travar: se o TAC for desconhecido, mantém os valores
    # informados (o agente pode ter passado marca/modelo manualmente).
    imei = (data.get("serial_imei") or "").strip()
    if imei and not data.get("brand") and not data.get("model"):
        try:
            found = lookup_local(db, imei)
            if found:
                data["brand"], data["model"] = found["brand"], found["model"]
        except Exception:  # noqa: BLE001 - IMEI inválido aqui não bloqueia a OS
            log.info("intake: IMEI %s não decodificado localmente", imei[:8])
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
    record_history(db, os_, "", "recebido", "OS aberta", created_by)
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
        if ext not in PHOTO_EXTS:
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


# ---------- admin: auth ----------
@app.post("/api/admin/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    """Login por usuário (v5). Aceita `username` ou `email` (compatibilidade).
    Não existe auto-cadastro: usuários só são criados por um admin logado
    (POST /api/admin/users)."""
    subject = (body.username or "").strip() or (body.email or "").strip()
    if not subject:
        raise HTTPException(401, "Informe o usuário e a senha")
    # v5.4: usuário sem diferenciar maiúsculas (celular costuma digitar "Admin")
    # e senha tolerante a espaço colado no começo/fim ao copiar do terminal.
    key = subject.lower()
    user = db.query(AdminUser).filter(func.lower(AdminUser.username) == key).first()
    if not user and "@" in subject:
        user = db.query(AdminUser).filter(func.lower(AdminUser.email) == key).first()
    password = body.password or ""
    if not user or not (verify_password(password, user.password_hash)
                        or (password.strip() != password
                            and verify_password(password.strip(), user.password_hash))):
        log.info("login recusado para o usuário %r", subject)
        raise HTTPException(401, "Usuário ou senha inválidos")
    if not user.active:
        raise HTTPException(403, "Usuário desativado. Fale com o administrador.")
    return {"token": create_token(user.username or user.email or "admin"),
            "username": user.username or "", "email": user.email or "",
            "name": user.name, "is_admin": bool(user.is_admin)}


@app.post("/api/admin/change-password")
def change_password(body: ChangePasswordIn, admin: AdminUser = Depends(get_current_admin),
                    db: Session = Depends(get_db)):
    if not verify_password(body.current_password, admin.password_hash):
        raise HTTPException(401, "Senha atual incorreta")
    admin.password_hash = hash_password(body.new_password)
    db.commit()
    return {"ok": True, "message": "Senha alterada. Use a nova senha no próximo login."}


# ---------- admin: usuários da loja (v5) ----------
# NÃO existe auto-cadastro: nenhuma rota pública cria usuário. Só um admin
# logado cria/edita/desativa usuários (aba Usuários no admin).
def user_out(u: AdminUser) -> dict:
    return {"id": u.id, "username": u.username or "", "email": u.email or "",
            "name": u.name, "is_admin": bool(u.is_admin), "active": bool(u.active),
            "created_at": u.created_at.isoformat() if u.created_at else None}


@app.get("/api/admin/users")
def admin_users_list(admin: AdminUser = Depends(require_admin),
                     db: Session = Depends(get_db)):
    return [user_out(u) for u in db.query(AdminUser).order_by(AdminUser.username).all()]


@app.post("/api/admin/users", status_code=201)
def admin_users_create(body: UserIn, admin: AdminUser = Depends(require_admin),
                       db: Session = Depends(get_db)):
    username = (body.username or "").strip().lower()
    if not username or len(username) < 3 or not re.match(r"^[a-z0-9._-]+$", username):
        raise HTTPException(400, "Usuário inválido: use 3+ caracteres (letras, números, . _ -)")
    if db.query(AdminUser).filter(AdminUser.username == username).first():
        raise HTTPException(400, "Já existe um usuário com esse nome")
    if body.email and db.query(AdminUser).filter(AdminUser.email == body.email).first():
        raise HTTPException(400, "Já existe um usuário com esse e-mail")
    u = AdminUser(username=username, email=body.email or None,
                  password_hash=hash_password(body.password),
                  name=body.name or username, is_admin=body.is_admin, active=True)
    db.add(u)
    db.commit()
    db.refresh(u)
    return user_out(u)


@app.put("/api/admin/users/{uid}")
def admin_users_update(uid: int, body: UserUpdateIn,
                       admin: AdminUser = Depends(require_admin),
                       db: Session = Depends(get_db)):
    u = db.query(AdminUser).filter(AdminUser.id == uid).first()
    if not u:
        raise HTTPException(404, "Usuário não encontrado")
    is_initial_admin = (u.username == "admin")
    if body.active is False and is_initial_admin:
        raise HTTPException(400, "O usuário admin inicial não pode ser desativado")
    if body.active is False and u.id == admin.id:
        raise HTTPException(400, "Você não pode desativar o seu próprio usuário")
    if body.active is False and u.is_admin:
        # Não deixar a loja sem nenhum admin ativo.
        others = db.query(AdminUser).filter(AdminUser.id != u.id,
                                            AdminUser.is_admin.is_(True),
                                            AdminUser.active.is_(True)).count()
        if others == 0:
            raise HTTPException(400, "Não é possível desativar o último admin ativo")
    if body.name is not None:
        u.name = body.name
    if body.email is not None:
        if body.email and db.query(AdminUser).filter(AdminUser.email == body.email,
                                                     AdminUser.id != uid).first():
            raise HTTPException(400, "Já existe um usuário com esse e-mail")
        u.email = body.email or None
    if body.password:
        if len(body.password) < 8:
            raise HTTPException(400, "A senha precisa ter ao menos 8 caracteres")
        u.password_hash = hash_password(body.password)
    if body.is_admin is not None:
        if body.is_admin is False and is_initial_admin:
            raise HTTPException(400, "O usuário admin inicial precisa continuar admin")
        u.is_admin = body.is_admin
    if body.active is not None:
        u.active = body.active
    db.commit()
    db.refresh(u)
    return user_out(u)


@app.delete("/api/admin/users/{uid}")
def admin_users_delete(uid: int, admin: AdminUser = Depends(require_admin),
                       db: Session = Depends(get_db)):
    u = db.query(AdminUser).filter(AdminUser.id == uid).first()
    if not u:
        raise HTTPException(404, "Usuário não encontrado")
    if u.username == "admin":
        raise HTTPException(400, "O usuário admin inicial não pode ser excluído")
    if u.id == admin.id:
        raise HTTPException(400, "Você não pode excluir o seu próprio usuário")
    db.delete(u)
    db.commit()
    return {"ok": True}


# ---------- configurações da loja (v5) ----------
@app.get("/api/store-settings")
def public_store_settings(db: Session = Depends(get_db)):
    """Dados públicos da loja (rodapé, contatos, WhatsApp, impressão da OS).
    Não expõe nada sensível — a tabela só guarda dados de contato."""
    return store_public_out(get_store_settings(db))


@app.get("/api/admin/store-settings")
def admin_store_settings_get(admin: AdminUser = Depends(get_current_admin),
                             db: Session = Depends(get_db)):
    return store_public_out(get_store_settings(db))


@app.put("/api/admin/store-settings")
def admin_store_settings_put(body: StoreSettingsIn,
                             admin: AdminUser = Depends(require_admin),
                             db: Session = Depends(get_db)):
    s = get_store_settings(db)
    data = body.model_dump()
    if data.get("whatsapp_number") and not digits(data["whatsapp_number"]):
        raise HTTPException(400, "WhatsApp inválido: informe só dígitos com DDI+DDD (ex.: 5547991794545)")
    for k, v in data.items():
        setattr(s, k, v)
    db.commit()
    db.refresh(s)
    return store_public_out(s)


@app.get("/api/admin/stats")
def stats(admin: AdminUser = Depends(get_current_admin), db: Session = Depends(get_db)):
    today = datetime.now(timezone.utc).date()
    month_start = today.replace(day=1)
    sales_today = db.query(func.coalesce(func.sum(Sale.total), 0)).filter(
        Sale.status.in_(["pago", "entregue"]),
        func.date(Sale.created_at) == today.isoformat()).scalar() or 0
    sales_month = db.query(func.coalesce(func.sum(Sale.total), 0)).filter(
        Sale.status.in_(["pago", "entregue"]),
        func.date(Sale.created_at) >= month_start.isoformat()).scalar() or 0
    os_by_status = {row[0]: row[1] for row in
                    db.query(ServiceOrder.status, func.count()).group_by(ServiceOrder.status).all()}
    low_stock = [{"id": p.id, "name": p.name, "stock": p.stock, "status": p.status}
                 for p in db.query(Product).filter(
                     (Product.stock <= 1) | (Product.status == "out_of_stock"))
                 .order_by(Product.name).all()]
    return {"products": db.query(Product).count(),
            "customers": db.query(Customer).count(),
            "os_total": db.query(ServiceOrder).count(),
            "os_pronto": os_by_status.get("pronto", 0),
            "os_abertas": sum(os_by_status.get(s, 0) for s in
                              ["recebido", "em_analise", "aguardando_peca", "em_reparo"]),
            "os_by_status": os_by_status,
            "sales_today": float(sales_today), "sales_month": float(sales_month),
            "low_stock": low_stock}


# ---------- admin: categories ----------
@app.get("/api/admin/categories")
def admin_categories(admin: AdminUser = Depends(get_current_admin), db: Session = Depends(get_db)):
    return nested_categories(db)


@app.post("/api/admin/categories", status_code=201)
def admin_create_category(body: CategoryIn, admin: AdminUser = Depends(get_current_admin),
                          db: Session = Depends(get_db)):
    slug = body.slug or slugify(body.name)
    if db.query(Category).filter(Category.slug == slug).first():
        raise HTTPException(400, "Já existe uma categoria com esse slug")
    if body.parent_id:
        parent = db.query(Category).filter(Category.id == body.parent_id).first()
        if not parent:
            raise HTTPException(404, "Categoria pai não encontrada")
        if parent.parent_id is not None:
            raise HTTPException(400, "Subcategoria não pode ter subcategoria")
    c = Category(name=body.name, slug=slug, parent_id=body.parent_id, sort_order=body.sort_order)
    db.add(c)
    db.commit()
    db.refresh(c)
    return category_out(c)


@app.put("/api/admin/categories/{cid}")
def admin_update_category(cid: int, body: CategoryIn, admin: AdminUser = Depends(get_current_admin),
                          db: Session = Depends(get_db)):
    c = db.query(Category).filter(Category.id == cid).first()
    if not c:
        raise HTTPException(404, "Categoria não encontrada")
    c.name = body.name
    if body.slug:
        c.slug = body.slug
    c.sort_order = body.sort_order
    db.commit()
    db.refresh(c)
    return category_out(c)


@app.delete("/api/admin/categories/{cid}")
def admin_delete_category(cid: int, admin: AdminUser = Depends(get_current_admin),
                          db: Session = Depends(get_db)):
    c = db.query(Category).filter(Category.id == cid).first()
    if not c:
        raise HTTPException(404, "Categoria não encontrada")
    if db.query(Category).filter(Category.parent_id == cid).count():
        raise HTTPException(400, "Categoria tem subcategorias — exclua-as primeiro")
    if db.query(Product).filter((Product.category_id == cid) |
                                (Product.subcategory == c.slug)).count():
        raise HTTPException(400, "Categoria tem produtos — mova-os primeiro")
    db.delete(c)
    db.commit()
    return {"ok": True}


# ---------- admin: products ----------
@app.get("/api/admin/products")
def admin_products(admin: AdminUser = Depends(get_current_admin), db: Session = Depends(get_db)):
    return [product_out(p) for p in db.query(Product).order_by(Product.name).all()]


@app.post("/api/admin/products", status_code=201)
def admin_create_product(body: ProductIn, admin: AdminUser = Depends(get_current_admin),
                         db: Session = Depends(get_db)):
    slug = slugify(body.name)
    if db.query(Product).filter(Product.slug == slug).first():
        raise HTTPException(400, "Já existe um produto com esse nome")
    data = body.model_dump()
    if data.get("subcategory"):
        cat = db.query(Category).filter(Category.slug == data["subcategory"]).first()
        if cat:
            data["category_id"] = cat.id
            parent = db.query(Category).filter(Category.id == cat.parent_id).first()
            if parent:
                data["category"] = parent.slug
    p = Product(**data, slug=slug)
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
    data = body.model_dump()
    if data.get("subcategory"):
        cat = db.query(Category).filter(Category.slug == data["subcategory"]).first()
        if cat:
            data["category_id"] = cat.id
            parent = db.query(Category).filter(Category.id == cat.parent_id).first()
            if parent:
                data["category"] = parent.slug
    for k, v in data.items():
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


def _save_product_photo(pid: int, photo: UploadFile) -> str:
    if not (photo.content_type or "").startswith("image/"):
        raise HTTPException(400, "O arquivo precisa ser uma imagem (JPG, PNG ou WebP)")
    ext = Path(photo.filename or "").suffix.lower()
    if ext not in PHOTO_EXTS:
        ext = ".jpg"
    data = photo.file.read(MAX_PHOTO_BYTES + 1)
    if len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(400, "Foto maior que 5 MB")
    if len(data) == 0:
        raise HTTPException(400, "Arquivo vazio")
    fname = f"{pid}-{uuid.uuid4().hex[:8]}{ext}"
    dest = PRODUCT_PHOTOS_DIR / fname
    dest.write_bytes(data)
    return f"/uploads/products/{fname}"


@app.post("/api/admin/products/{pid}/photo")
def admin_upload_product_photo(pid: int, photo: UploadFile = File(...),
                               admin: AdminUser = Depends(get_current_admin),
                               db: Session = Depends(get_db)):
    p = db.query(Product).filter(Product.id == pid).first()
    if not p:
        raise HTTPException(404, "Produto não encontrado")
    old = p.image_url or ""
    p.image_url = _save_product_photo(pid, photo)
    db.commit()
    # remove previous local file
    if old.startswith("/uploads/products/"):
        try:
            (UPLOADS_DIR / old[len("/uploads/"):]).unlink(missing_ok=True)
        except OSError:
            pass
    db.refresh(p)
    return product_out(p)


@app.delete("/api/admin/products/{pid}/photo")
def admin_delete_product_photo(pid: int, admin: AdminUser = Depends(get_current_admin),
                               db: Session = Depends(get_db)):
    p = db.query(Product).filter(Product.id == pid).first()
    if not p:
        raise HTTPException(404, "Produto não encontrado")
    if p.image_url.startswith("/uploads/products/"):
        try:
            (UPLOADS_DIR / p.image_url[len("/uploads/"):]).unlink(missing_ok=True)
        except OSError:
            pass
    p.image_url = ""
    db.commit()
    db.refresh(p)
    return product_out(p)


# ---------- admin: customers ----------
@app.get("/api/admin/customers")
def admin_customers(admin: AdminUser = Depends(get_current_admin), db: Session = Depends(get_db)):
    return [customer_out(c) for c in db.query(Customer).order_by(Customer.name).all()]


def _validate_cpf_or_400(cpf: str):
    """CPF é opcional, mas quando informado precisa ser válido. Retorna só dígitos."""
    d = clean_cpf(cpf)
    if d and not is_valid_cpf(d):
        raise HTTPException(400, "CPF inválido. Confira os 11 dígitos.")
    return d


@app.post("/api/admin/customers", status_code=201)
def admin_create_customer(body: CustomerIn, admin: AdminUser = Depends(get_current_admin),
                          db: Session = Depends(get_db)):
    c = Customer(name=body.name, phone=digits(body.phone), whatsapp=digits(body.whatsapp or body.phone),
                 email=body.email, cpf=_validate_cpf_or_400(body.cpf), address=body.address)
    db.add(c)
    db.commit()
    db.refresh(c)
    return customer_out(c)


@app.put("/api/admin/customers/{cid}")
def admin_update_customer(cid: int, body: CustomerUpdateIn,
                          admin: AdminUser = Depends(get_current_admin),
                          db: Session = Depends(get_db)):
    c = db.query(Customer).filter(Customer.id == cid).first()
    if not c:
        raise HTTPException(404, "Cliente não encontrado")
    if body.name is not None:
        c.name = body.name
    if body.phone is not None:
        c.phone = digits(body.phone)
    if body.whatsapp is not None:
        c.whatsapp = digits(body.whatsapp)
    if body.email is not None:
        c.email = body.email
    if body.cpf is not None:
        c.cpf = _validate_cpf_or_400(body.cpf)
    if body.address is not None:
        c.address = body.address
    db.commit()
    db.refresh(c)
    return customer_out(c)


# ---------- admin: sales ----------
def sale_out(s: Sale) -> dict:
    return {"kind": "sale", "id": s.id, "channel": s.channel, "items": s.items or [],
            "total": s.total, "payment_method": s.payment_method, "status": s.status,
            "customer_name": s.customer_name, "customer_phone": s.customer_phone,
            "order_id": s.order_id,
            "created_at": s.created_at.isoformat() if s.created_at else None}


def order_out(o: Order) -> dict:
    return {"kind": "order", "id": o.id, "channel": "online",
            "items": [{"product_id": o.product_id,
                       "name": o.product.name if o.product else "",
                       "qty": o.qty, "unit_price": (o.total / o.qty) if o.qty else o.total}],
            "total": o.total, "payment_method": o.payment_method, "status": o.status,
            "customer_name": o.customer_name, "customer_phone": o.customer_phone,
            "order_id": o.id,
            "created_at": o.created_at.isoformat() if o.created_at else None}


@app.get("/api/admin/sales")
def admin_sales(channel: str = "", status: str = "", date_from: str = "", date_to: str = "",
                admin: AdminUser = Depends(get_current_admin), db: Session = Depends(get_db)):
    """Unified sales list: counter sales (Sale) + online orders (Order).

    Online orders appear as channel=online so the store manages physical and
    online sales in one place. Filter by channel/status/date (YYYY-MM-DD).
    """
    q = db.query(Sale)
    if channel and channel != "online":
        q = q.filter(Sale.channel == channel)
    if status:
        q = q.filter(Sale.status == status)
    if date_from:
        q = q.filter(func.date(Sale.created_at) >= date_from)
    if date_to:
        q = q.filter(func.date(Sale.created_at) <= date_to)
    sales = [sale_out(s) for s in q.order_by(Sale.created_at.desc()).all()]

    orders = []
    if channel in ("", "online"):
        oq = db.query(Order)
        if status:
            oq = oq.filter(Order.status == status)
        if date_from:
            oq = oq.filter(func.date(Order.created_at) >= date_from)
        if date_to:
            oq = oq.filter(func.date(Order.created_at) <= date_to)
        orders = [order_out(o) for o in oq.order_by(Order.created_at.desc()).all()]
    merged = sales + orders
    merged.sort(key=lambda x: x["created_at"] or "", reverse=True)
    return merged


@app.post("/api/admin/sales", status_code=201)
def admin_create_sale(body: SaleIn, admin: AdminUser = Depends(get_current_admin),
                      db: Session = Depends(get_db)):
    if body.channel not in ("fisica", "online"):
        raise HTTPException(400, "channel deve ser fisica ou online")
    if not body.items:
        raise HTTPException(400, "Informe ao menos um item")
    items, total = [], 0.0
    for it in body.items:
        p = db.query(Product).filter(Product.id == it.product_id).first()
        if not p:
            raise HTTPException(404, f"Produto {it.product_id} não encontrado")
        if it.qty < 1:
            raise HTTPException(400, "Quantidade mínima é 1")
        unit = it.unit_price if it.unit_price is not None else p.price
        if unit is None:
            raise HTTPException(400, f"Produto '{p.name}' está com preço sob consulta — informe unit_price")
        items.append({"product_id": p.id, "name": p.name, "qty": it.qty, "unit_price": unit})
        total += unit * it.qty
        p.stock = max(0, (p.stock or 0) - it.qty)
    sale = Sale(channel=body.channel, items=items, total=round(total, 2),
                payment_method=body.payment_method, status=body.status,
                customer_name=body.customer_name, customer_phone=digits(body.customer_phone))
    db.add(sale)
    db.commit()
    db.refresh(sale)
    ensure_cash_sale(db, sale)  # v4: venda paga/entregue alimenta o caixa
    return sale_out(sale)


@app.patch("/api/admin/sales/{sid}")
def admin_update_sale(sid: int, body: SaleStatusIn, admin: AdminUser = Depends(get_current_admin),
                      db: Session = Depends(get_db)):
    s = db.query(Sale).filter(Sale.id == sid).first()
    if not s:
        raise HTTPException(404, "Venda não encontrada")
    if body.status not in ("pendente", "pago", "cancelado", "entregue"):
        raise HTTPException(400, "Status inválido")
    s.status = body.status
    db.commit()
    db.refresh(s)
    ensure_cash_sale(db, s)  # v4: ao confirmar o pagamento, entra no caixa
    return sale_out(s)


@app.patch("/api/admin/orders/{oid}")
def admin_update_order(oid: int, body: OrderStatusIn, admin: AdminUser = Depends(get_current_admin),
                       db: Session = Depends(get_db)):
    """Confirm/cancel an online order. Confirming payment mirrors it as a
    Sale (channel online) so it counts in the sales totals."""
    o = db.query(Order).filter(Order.id == oid).first()
    if not o:
        raise HTTPException(404, "Pedido não encontrado")
    if body.status not in ("pendente", "pago", "reservado", "cancelado"):
        raise HTTPException(400, "Status inválido")
    o.status = body.status
    db.commit()
    if body.status == "pago" and not db.query(Sale).filter(Sale.order_id == o.id).first():
        sale = Sale(channel="online",
                    items=[{"product_id": o.product_id, "name": o.product.name if o.product else "",
                            "qty": o.qty, "unit_price": (o.total / o.qty) if o.qty else o.total}],
                    total=o.total, payment_method=o.payment_method, status="pago",
                    customer_name=o.customer_name, customer_phone=o.customer_phone, order_id=o.id)
        db.add(sale)
        db.commit()
        db.refresh(sale)
        ensure_cash_sale(db, sale)  # v4: pedido online pago alimenta o caixa
        return {"order": order_out(o), "sale": sale_out(sale)}
    db.refresh(o)
    return {"order": order_out(o)}


# ---------- admin: service orders ----------
def os_admin_out(db: Session, o: ServiceOrder) -> dict:
    """Detalhe completo da OS para o admin (inclui CPF, checklist, itens,
    valores e pagamento). O lookup público (os_public) NUNCA expõe CPF."""
    d = os_public(o)
    d.update({"id": o.id,
              "customer": customer_out(o.customer) if o.customer else None,
              "diagnosis": o.diagnosis, "photos": o.photos or [], "created_by": o.created_by,
              "notes": o.notes, "serial_imei": o.serial_imei,
              "technician": o.technician or "",
              "checklist": o.checklist or {},
              "labor_price": o.labor_price or 0, "discount": o.discount or 0,
              "warranty_days": o.warranty_days if o.warranty_days is not None else 90,
              "paid": bool(o.paid), "payment_method": o.payment_method or "",
              "total": o.price_final if o.price_final is not None else compute_os_total(db, o),
              "services": os_service_items_out(db, o),
              "parts": os_part_items_out(db, o),
              "budget_url": budget_url(o) if o.approval_token else ""})
    return d


@app.get("/api/admin/os")
def admin_os_list(status: str = "", q: str = "", db: Session = Depends(get_db),
                  admin: AdminUser = Depends(get_current_admin)):
    query = db.query(ServiceOrder)
    if status:
        query = query.filter(ServiceOrder.status == status)
    if q:
        like = f"%{q.strip()}%"
        query = query.join(Customer).filter(
            (ServiceOrder.protocol.ilike(like)) | (Customer.name.ilike(like)) |
            (Customer.phone.ilike(like)) | (ServiceOrder.model.ilike(like)) |
            (ServiceOrder.brand.ilike(like)))
    return [os_admin_out(db, o) for o in query.order_by(ServiceOrder.created_at.desc()).all()]


@app.get("/api/admin/os/{oid}")
def admin_os_detail(oid: int, admin: AdminUser = Depends(get_current_admin),
                    db: Session = Depends(get_db)):
    o = db.query(ServiceOrder).filter(ServiceOrder.id == oid).first()
    if not o:
        raise HTTPException(404, "OS não encontrada")
    return os_admin_out(db, o)


@app.post("/api/admin/os", status_code=201)
def admin_create_os(body: OSIn, admin: AdminUser = Depends(get_current_admin),
                    db: Session = Depends(get_db)):
    if body.device_type not in ("celular", "console", "computador", "outro"):
        raise HTTPException(400, "device_type deve ser celular, console, computador ou outro")
    cpf = _validate_cpf_or_400(body.customer_cpf)
    if body.customer_id:
        customer = db.query(Customer).filter(Customer.id == body.customer_id).first()
        if not customer:
            raise HTTPException(404, "Cliente não encontrado")
        if cpf:
            customer.cpf = cpf
            db.commit()
    else:
        if not body.customer_name or not body.customer_phone:
            raise HTTPException(400, "Informe customer_id ou customer_name + customer_phone")
        customer = db.query(Customer).filter(Customer.phone == digits(body.customer_phone)).first()
        if not customer:
            customer = Customer(name=body.customer_name, phone=digits(body.customer_phone),
                                whatsapp=digits(body.customer_phone), email=body.customer_email,
                                cpf=cpf)
            db.add(customer)
            db.commit()
            db.refresh(customer)
        elif cpf and not customer.cpf:
            customer.cpf = cpf
            db.commit()
    protocol = next_protocol(db)
    # IMEI: se informado e marca/modelo vazios, preenche pela base TAC local
    # (offline) e, só se o TAC for desconhecido e houver chave, FourZeroTwo.
    imei = (body.serial_imei or "").strip()
    brand, model = body.brand, body.model
    if imei and not brand and not model:
        try:
            found = decode_imei(db, imei, allow_remote=True)
            brand, model = found["brand"], found["model"]
        except (ImeiError, TacNotFound) as exc:
            log.info("admin OS: IMEI %s não decodificado (%s); preencher manualmente",
                     imei[:8], exc)
    os_ = ServiceOrder(protocol=protocol, customer_id=customer.id, device_type=body.device_type,
                       brand=brand, model=model, serial_imei=body.serial_imei,
                       problem=body.problem, diagnosis=body.diagnosis, status=body.status,
                       price_estimate=body.price_estimate, price_final=body.price_final,
                       created_by=body.created_by, notes=body.notes,
                       technician=body.technician or "",
                       checklist=body.checklist or {},
                       labor_price=body.labor_price or 0,
                       discount=body.discount or 0,
                       warranty_days=body.warranty_days if body.warranty_days is not None else 90)
    db.add(os_)
    db.commit()
    db.refresh(os_)
    _add_os_services(db, os_, body.services)
    _add_os_parts(db, os_, body.parts)
    # Total calculado a partir de serviços + peças + mão de obra − desconto,
    # salvo em price_final (a não ser que a loja tenha informado um valor
    # final avulso no formulário).
    if body.price_final is None:
        refresh_os_total(db, os_)
    record_history(db, os_, "", body.status, "OS aberta", admin_label(admin))
    notify(db, os_, "os_aberta", os_created_message(customer.name.split()[0], protocol, SITE_URL))
    return {"protocol": protocol, "os_id": os_.id, "status": os_.status,
            "total": os_.price_final,
            "auto_print": get_printer_settings(db).auto_print}


def _add_os_services(db: Session, os_: ServiceOrder, items: list[OSServiceIn]):
    """Adiciona serviços do catálogo (ou avulsos) a uma OS e recalcula o total."""
    for it in items or []:
        if it.service_id:
            svc = db.query(Service).filter(Service.id == it.service_id).first()
            if not svc:
                raise HTTPException(404, f"Serviço {it.service_id} não encontrado")
            name = svc.name
            price = it.price if it.price is not None else svc.price
        else:
            if not it.name.strip():
                raise HTTPException(400, "Serviço avulso precisa de nome")
            name, price = it.name.strip(), it.price if it.price is not None else 0
        db.add(OSServiceItem(os_id=os_.id, service_id=it.service_id,
                             name=name, price=price))
    db.commit()
    refresh_os_total(db, os_)


def _add_os_parts(db: Session, os_: ServiceOrder, items: list[OSPartIn]):
    """Adiciona peças (produtos do estoque) a uma OS e recalcula o total.
    A baixa de estoque só acontece quando a OS é marcada como entregue."""
    for it in items or []:
        p = db.query(Product).filter(Product.id == it.product_id).first()
        if not p:
            raise HTTPException(404, f"Produto {it.product_id} não encontrado")
        if it.qty < 1:
            raise HTTPException(400, "Quantidade mínima é 1")
        unit = it.unit_price if it.unit_price is not None else p.price
        if unit is None:
            raise HTTPException(400, f"Produto '{p.name}' está com preço sob consulta — informe unit_price")
        db.add(OSPartItem(os_id=os_.id, product_id=p.id, name=p.name,
                          qty=it.qty, unit_price=unit))
    db.commit()
    refresh_os_total(db, os_)


@app.post("/api/admin/os/{oid}/services", status_code=201)
def admin_os_add_service(oid: int, body: OSServiceIn,
                         admin: AdminUser = Depends(get_current_admin),
                         db: Session = Depends(get_db)):
    os_ = db.query(ServiceOrder).filter(ServiceOrder.id == oid).first()
    if not os_:
        raise HTTPException(404, "OS não encontrada")
    _add_os_services(db, os_, [body])
    db.refresh(os_)
    return os_admin_out(db, os_)


@app.delete("/api/admin/os/{oid}/services/{item_id}")
def admin_os_remove_service(oid: int, item_id: int,
                            admin: AdminUser = Depends(get_current_admin),
                            db: Session = Depends(get_db)):
    it = db.query(OSServiceItem).filter(OSServiceItem.id == item_id,
                                        OSServiceItem.os_id == oid).first()
    if not it:
        raise HTTPException(404, "Serviço não encontrado nesta OS")
    os_ = db.query(ServiceOrder).filter(ServiceOrder.id == oid).first()
    db.delete(it)
    db.commit()
    refresh_os_total(db, os_)
    return os_admin_out(db, os_)


@app.post("/api/admin/os/{oid}/parts", status_code=201)
def admin_os_add_part(oid: int, body: OSPartIn,
                      admin: AdminUser = Depends(get_current_admin),
                      db: Session = Depends(get_db)):
    os_ = db.query(ServiceOrder).filter(ServiceOrder.id == oid).first()
    if not os_:
        raise HTTPException(404, "OS não encontrada")
    _add_os_parts(db, os_, [body])
    db.refresh(os_)
    return os_admin_out(db, os_)


@app.delete("/api/admin/os/{oid}/parts/{item_id}")
def admin_os_remove_part(oid: int, item_id: int,
                         admin: AdminUser = Depends(get_current_admin),
                         db: Session = Depends(get_db)):
    it = db.query(OSPartItem).filter(OSPartItem.id == item_id,
                                     OSPartItem.os_id == oid).first()
    if not it:
        raise HTTPException(404, "Peça não encontrada nesta OS")
    os_ = db.query(ServiceOrder).filter(ServiceOrder.id == oid).first()
    db.delete(it)
    db.commit()
    refresh_os_total(db, os_)
    return os_admin_out(db, os_)


@app.patch("/api/admin/os/{oid}")
def admin_update_os(oid: int, body: OSStatusIn, admin: AdminUser = Depends(get_current_admin),
                    db: Session = Depends(get_db)):
    os_ = db.query(ServiceOrder).filter(ServiceOrder.id == oid).first()
    if not os_:
        raise HTTPException(404, "OS não encontrada")
    was_pronto = os_.status == "pronto"
    was_entregue = os_.status == "entregue"
    old_status = os_.status
    if body.status not in OS_LABELS:
        raise HTTPException(400, f"Status inválido: {body.status}")
    if body.status != old_status:
        os_.status = body.status
        record_history(db, os_, old_status, body.status,
                       body.history_note or "", admin_label(admin))
    if body.diagnosis is not None:
        os_.diagnosis = body.diagnosis
    if body.notes is not None:
        os_.notes = body.notes
    if body.technician is not None:
        os_.technician = body.technician
    if body.checklist is not None:
        os_.checklist = body.checklist
    if body.labor_price is not None:
        os_.labor_price = body.labor_price
    if body.discount is not None:
        os_.discount = body.discount
    if body.warranty_days is not None:
        os_.warranty_days = body.warranty_days
    if body.paid is not None:
        os_.paid = body.paid
    if body.payment_method is not None:
        os_.payment_method = body.payment_method
    # Valor final: se a loja informou, vale o informado; senão, recalcula a
    # partir de serviços + peças + mão de obra − desconto.
    if body.price_final is not None:
        os_.price_final = body.price_final
    elif any(v is not None for v in (body.labor_price, body.discount)):
        os_.price_final = compute_os_total(db, os_)
    db.commit()
    if body.status == "pronto" and not was_pronto:
        notify(db, os_, "os_pronta",
               os_ready_message(os_.customer.name.split()[0], os_.protocol, os_.model or os_.device_type, SITE_URL))
    if body.status == "entregue" and not was_entregue:
        decrement_parts_stock(db, os_)  # baixa de estoque das peças utilizadas
    ensure_cash_os(db, os_)  # v4: entregue + paga gera receita no caixa
    db.refresh(os_)
    return os_admin_out(db, os_)


@app.get("/api/admin/os/{oid}/print")
def admin_os_print(oid: int, admin: AdminUser = Depends(get_current_admin),
                   db: Session = Depends(get_db)):
    """Dados da OS para impressão térmica (80mm) — admin apenas.

    O frontend imprime via window.print com CSS @media print 80mm
    (2 vias: cliente + assistência). Ver docs/impressora-termica.md.
    """
    os_ = db.query(ServiceOrder).filter(ServiceOrder.id == oid).first()
    if not os_:
        raise HTTPException(404, "OS não encontrada")
    ps = get_printer_settings(db)
    d = os_admin_out(db, os_)
    st = get_store_settings(db)
    d["store"] = {"name": st.name, "address": st.address, "cep": st.cep,
                  "whatsapp": st.whatsapp_display, "email": st.email, "hours": st.hours}
    d["printer"] = {"name": ps.name, "width_mm": ps.width_mm, "copies": ps.copies}
    d["warranty_until"] = None
    if os_.created_at and os_.warranty_days:
        d["warranty_until"] = (os_.created_at + timedelta(days=os_.warranty_days)).date().isoformat()
    return d


@app.post("/api/admin/os/{oid}/ready")
def admin_os_ready(oid: int, admin: AdminUser = Depends(get_current_admin),
                   db: Session = Depends(get_db)):
    os_ = db.query(ServiceOrder).filter(ServiceOrder.id == oid).first()
    if not os_:
        raise HTTPException(404, "OS não encontrada")
    was_pronto = os_.status == "pronto"
    if not was_pronto:
        record_history(db, os_, os_.status, "pronto", "Aparelho pronto para retirada", admin_label(admin))
        os_.status = "pronto"
        db.commit()
        notify(db, os_, "os_pronta",
               os_ready_message(os_.customer.name.split()[0], os_.protocol, os_.model or os_.device_type, SITE_URL))
    db.refresh(os_)
    return os_public(os_)


# ---------- v6: fotos do aparelho (admin) ----------
MAX_OS_PHOTOS = 12


@app.post("/api/admin/os/{oid}/photos")
async def admin_os_add_photos(oid: int, photos: list[UploadFile] = File(...),
                              admin: AdminUser = Depends(get_current_admin),
                              db: Session = Depends(get_db)):
    os_ = db.query(ServiceOrder).filter(ServiceOrder.id == oid).first()
    if not os_:
        raise HTTPException(404, "OS não encontrada")
    current = list(os_.photos or [])
    if len(current) + len(photos) > MAX_OS_PHOTOS:
        raise HTTPException(400, f"Máximo de {MAX_OS_PHOTOS} fotos por OS")
    folder = UPLOADS_DIR / "os" / os_.protocol
    folder.mkdir(parents=True, exist_ok=True)
    for photo in photos:
        ext = Path(photo.filename or "").suffix.lower() or ".jpg"
        if ext not in PHOTO_EXTS:
            raise HTTPException(400, "Use fotos JPG, PNG ou WEBP")
        data = await photo.read()
        if len(data) > MAX_PHOTO_BYTES:
            raise HTTPException(400, "Cada foto pode ter no máximo 5 MB")
        name = f"foto-{uuid.uuid4().hex[:8]}{ext}"
        (folder / name).write_bytes(data)
        current.append(f"/uploads/os/{os_.protocol}/{name}")
    os_.photos = current
    db.commit()
    db.refresh(os_)
    return os_admin_out(db, os_)


@app.delete("/api/admin/os/{oid}/photos")
def admin_os_remove_photo(oid: int, path: str, admin: AdminUser = Depends(get_current_admin),
                          db: Session = Depends(get_db)):
    os_ = db.query(ServiceOrder).filter(ServiceOrder.id == oid).first()
    if not os_:
        raise HTTPException(404, "OS não encontrada")
    current = list(os_.photos or [])
    if path not in current:
        raise HTTPException(404, "Foto não encontrada nesta OS")
    current.remove(path)
    os_.photos = current
    db.commit()
    prefix = f"/uploads/os/{os_.protocol}/"
    if path.startswith(prefix) and "/" not in path[len(prefix):]:
        (UPLOADS_DIR / path[len("/uploads/"):]).unlink(missing_ok=True)
    db.refresh(os_)
    return os_admin_out(db, os_)


# ---------- v6: orçamento aprovado pelo cliente por link ----------
def budget_url(os_: ServiceOrder) -> str:
    return f"{SITE_URL}/orcamento/{os_.approval_token}"


class BudgetLinkIn(BaseModel):
    send_whatsapp: bool = True


@app.post("/api/admin/os/{oid}/budget-link")
def admin_os_budget_link(oid: int, body: BudgetLinkIn | None = None,
                         admin: AdminUser = Depends(get_current_admin),
                         db: Session = Depends(get_db)):
    """Gera (ou reaproveita) o link do orçamento e coloca a OS em
    'aguardando_aprovacao'. Opcionalmente manda o link no WhatsApp."""
    body = body or BudgetLinkIn()
    os_ = db.query(ServiceOrder).filter(ServiceOrder.id == oid).first()
    if not os_:
        raise HTTPException(404, "OS não encontrada")
    if os_.status in ("entregue", "cancelado"):
        raise HTTPException(400, "Esta OS já foi encerrada")
    refresh_os_total(db, os_)
    if not (os_.price_final or 0) > 0:
        raise HTTPException(400, "Adicione serviços, peças ou mão de obra antes de enviar o orçamento")
    if not os_.approval_token:
        os_.approval_token = secrets.token_urlsafe(24)
    if os_.status != "aguardando_aprovacao":
        record_history(db, os_, os_.status, "aguardando_aprovacao",
                       "Orçamento enviado ao cliente", admin_label(admin))
        os_.status = "aguardando_aprovacao"
    db.commit()
    url = budget_url(os_)
    sent = None
    if body.send_whatsapp:
        total = f"{os_.price_final:.2f}".replace(".", ",")
        n = notify(db, os_, "orcamento",
                   f"Olá {os_.customer.name.split()[0]}! O orçamento da OS {os_.protocol} "
                   f"({os_.model or os_.device_type}) ficou em R$ {total}.\n"
                   f"Veja os detalhes e aprove ou recuse aqui: {url}")
        sent = n.status
    db.refresh(os_)
    out = os_admin_out(db, os_)
    out["budget_url"] = url
    out["whatsapp_status"] = sent
    return out


def _os_by_token(db: Session, token: str) -> ServiceOrder:
    token = (token or "").strip()
    os_ = None
    if len(token) >= 16:
        os_ = db.query(ServiceOrder).filter(ServiceOrder.approval_token == token).first()
    if not os_:
        raise HTTPException(404, "Link de orçamento inválido ou expirado")
    return os_


def budget_public(db: Session, os_: ServiceOrder) -> dict:
    """Dados do orçamento para o cliente. Nunca expõe telefone, CPF,
    endereço nem observações internas."""
    st = get_store_settings(db)
    return {
        "protocol": os_.protocol, "device_type": os_.device_type, "brand": os_.brand,
        "model": os_.model, "problem": os_.problem, "diagnosis": os_.diagnosis or "",
        "status": os_.status, "status_label": OS_LABELS.get(os_.status, os_.status),
        "customer_name": os_.customer.name.split()[0] if os_.customer else "",
        "services": [{"name": s["name"], "price": s["price"]} for s in os_service_items_out(db, os_)],
        "parts": [{"name": p["name"], "qty": p["qty"], "total": p["total"]} for p in os_part_items_out(db, os_)],
        "labor_price": os_.labor_price or 0, "discount": os_.discount or 0,
        "total": os_.price_final if os_.price_final is not None else compute_os_total(db, os_),
        "warranty_days": os_.warranty_days if os_.warranty_days is not None else 90,
        "photos": os_.photos or [],
        "can_decide": os_.status == "aguardando_aprovacao",
        "store": {"name": st.name, "whatsapp_number": st.whatsapp_number},
    }


@app.get("/api/budget/{token}")
def public_budget(token: str, db: Session = Depends(get_db)):
    return budget_public(db, _os_by_token(db, token))


class BudgetDecisionIn(BaseModel):
    approve: bool
    note: str = Field(default="", max_length=500)


@app.post("/api/budget/{token}/decision")
def public_budget_decision(token: str, body: BudgetDecisionIn, db: Session = Depends(get_db)):
    os_ = _os_by_token(db, token)
    if os_.status != "aguardando_aprovacao":
        raise HTTPException(409, "Este orçamento já foi respondido")
    to = "aprovado" if body.approve else "cancelado"
    label = "Orçamento aprovado pelo cliente" if body.approve else "Orçamento recusado pelo cliente"
    note = label + (f": {body.note.strip()}" if body.note.strip() else "")
    record_history(db, os_, os_.status, to, note, "cliente (link)")
    os_.status = to
    db.commit()
    db.refresh(os_)
    return budget_public(db, os_)


# ---------- admin: serviços fixos (tabela de preços) ----------
def service_out(s: Service) -> dict:
    return {"id": s.id, "name": s.name, "device_type": s.device_type,
            "price": s.price, "active": s.active}


@app.get("/api/admin/services")
def admin_services(device_type: str = "", active_only: bool = False,
                   admin: AdminUser = Depends(get_current_admin), db: Session = Depends(get_db)):
    q = db.query(Service)
    if device_type:
        q = q.filter(Service.device_type == device_type)
    if active_only:
        q = q.filter(Service.active.is_(True))
    return [service_out(s) for s in q.order_by(Service.device_type, Service.name).all()]


@app.post("/api/admin/services", status_code=201)
def admin_create_service(body: ServiceIn, admin: AdminUser = Depends(get_current_admin),
                         db: Session = Depends(get_db)):
    if body.device_type not in ("celular", "console", "computador", "outros"):
        raise HTTPException(400, "device_type deve ser celular, console, computador ou outros")
    if body.price < 0:
        raise HTTPException(400, "Preço não pode ser negativo")
    s = Service(name=body.name.strip(), device_type=body.device_type,
                price=body.price, active=body.active)
    db.add(s)
    db.commit()
    db.refresh(s)
    return service_out(s)


@app.put("/api/admin/services/{sid}")
def admin_update_service(sid: int, body: ServiceIn, admin: AdminUser = Depends(get_current_admin),
                         db: Session = Depends(get_db)):
    s = db.query(Service).filter(Service.id == sid).first()
    if not s:
        raise HTTPException(404, "Serviço não encontrado")
    if body.device_type not in ("celular", "console", "computador", "outros"):
        raise HTTPException(400, "device_type deve ser celular, console, computador ou outros")
    s.name, s.device_type, s.price, s.active = body.name.strip(), body.device_type, body.price, body.active
    db.commit()
    db.refresh(s)
    return service_out(s)


@app.delete("/api/admin/services/{sid}")
def admin_delete_service(sid: int, admin: AdminUser = Depends(get_current_admin),
                         db: Session = Depends(get_db)):
    s = db.query(Service).filter(Service.id == sid).first()
    if not s:
        raise HTTPException(404, "Serviço não encontrado")
    if db.query(OSServiceItem).filter(OSServiceItem.service_id == sid).count():
        # Não apaga: desativa, para OS antigas manterem o histórico.
        s.active = False
        db.commit()
        return {"ok": True, "message": "Serviço desativado (já usado em OS — não apagado)."}
    db.delete(s)
    db.commit()
    return {"ok": True}


# ---------- admin: caixa ----------
PAYMENT_METHODS = ["dinheiro", "pix", "cartao_debito", "cartao_credito", "mercado_pago"]


def cash_out(e: CashEntry) -> dict:
    return {"id": e.id, "kind": e.kind, "origin": e.origin, "origin_id": e.origin_id,
            "amount": e.amount, "method": e.method, "description": e.description,
            "created_at": e.created_at.isoformat() if e.created_at else None}


@app.get("/api/admin/cash")
def admin_cash(date_from: str = "", date_to: str = "", method: str = "",
               admin: AdminUser = Depends(get_current_admin), db: Session = Depends(get_db)):
    q = db.query(CashEntry)
    if date_from:
        q = q.filter(func.date(CashEntry.created_at) >= date_from)
    if date_to:
        q = q.filter(func.date(CashEntry.created_at) <= date_to)
    if method:
        q = q.filter(CashEntry.method == method)
    return [cash_out(e) for e in q.order_by(CashEntry.created_at.desc()).all()]


@app.post("/api/admin/cash", status_code=201)
def admin_create_cash(body: CashIn, admin: AdminUser = Depends(get_current_admin),
                      db: Session = Depends(get_db)):
    if body.kind not in ("entrada", "saida"):
        raise HTTPException(400, "kind deve ser entrada ou saida")
    if body.amount <= 0:
        raise HTTPException(400, "Valor precisa ser maior que zero")
    e = CashEntry(kind=body.kind, origin="manual", origin_id=None, amount=round(body.amount, 2),
                  method=body.method, description=body.description, created_by=admin_label(admin))
    db.add(e)
    db.commit()
    db.refresh(e)
    return cash_out(e)


@app.get("/api/admin/cash/summary")
def admin_cash_summary(date_from: str = "", date_to: str = "",
                       admin: AdminUser = Depends(get_current_admin), db: Session = Depends(get_db)):
    """Resumo do caixa: saldo, entradas/saídas, por método e por período.

    Sem datas, resume o dia de hoje. O relatório de OS pagas no período e o
    ticket médio vêm junto — é o "fechamento do dia" da loja.
    """
    today = datetime.now(timezone.utc).date().isoformat()
    date_from = date_from or today
    date_to = date_to or today
    q = db.query(CashEntry).filter(func.date(CashEntry.created_at) >= date_from,
                                  func.date(CashEntry.created_at) <= date_to)
    entries = q.all()
    total_in = sum(e.amount for e in entries if e.kind == "entrada")
    total_out = sum(e.amount for e in entries if e.kind == "saida")
    by_method: dict[str, float] = {}
    for e in entries:
        by_method[e.method] = by_method.get(e.method, 0) + (e.amount if e.kind == "entrada" else -e.amount)
    os_paid = db.query(ServiceOrder).filter(
        ServiceOrder.status == "entregue", ServiceOrder.paid.is_(True),
        func.date(ServiceOrder.updated_at) >= date_from,
        func.date(ServiceOrder.updated_at) <= date_to).all()
    os_total = sum((o.price_final or 0) for o in os_paid)
    return {"date_from": date_from, "date_to": date_to,
            "entradas": round(total_in, 2), "saidas": round(total_out, 2),
            "saldo": round(total_in - total_out, 2),
            "by_method": {k: round(v, 2) for k, v in by_method.items()},
            "entries_count": len(entries),
            "os_pagas": len(os_paid), "os_total": round(os_total, 2),
            "ticket_medio_os": round(os_total / len(os_paid), 2) if os_paid else 0}


# ---------- admin: impressora térmica ----------
@app.get("/api/admin/printer")
def admin_printer_get(admin: AdminUser = Depends(get_current_admin), db: Session = Depends(get_db)):
    ps = get_printer_settings(db)
    return {"name": ps.name, "width_mm": ps.width_mm, "auto_print": ps.auto_print,
            "copies": ps.copies, "qz_host": ps.qz_host, "qz_port": ps.qz_port}


@app.put("/api/admin/printer")
def admin_printer_put(body: PrinterIn, admin: AdminUser = Depends(get_current_admin),
                      db: Session = Depends(get_db)):
    ps = get_printer_settings(db)
    ps.name, ps.width_mm, ps.auto_print, ps.copies = body.name, body.width_mm, body.auto_print, body.copies
    ps.qz_host, ps.qz_port = body.qz_host, body.qz_port
    db.commit()
    db.refresh(ps)
    return {"name": ps.name, "width_mm": ps.width_mm, "auto_print": ps.auto_print,
            "copies": ps.copies, "qz_host": ps.qz_host, "qz_port": ps.qz_port}


# ---------- admin: IMEI / base TAC (offline) ----------
def _require_admin_or_agent(request: Request, db: Session) -> str:
    """Aceita JWT de admin OU X-Agent-Key (para o agente Muse no celular)."""
    key = request.headers.get("X-Agent-Key") or ""
    if AGENT_API_KEY and key and key == AGENT_API_KEY:
        return "agente_muse"
    creds = request.headers.get("Authorization") or ""
    if creds.startswith("Bearer "):
        from .auth import JWT_ALGORITHM, JWT_SECRET, _find_user
        import jwt as _jwt
        try:
            payload = _jwt.decode(creds[7:], JWT_SECRET, algorithms=[JWT_ALGORITHM])
            user = _find_user(db, payload.get("sub") or "")
            if user and user.active:
                return user.username or user.email or "admin"
        except Exception:
            pass
    raise HTTPException(401, "Autenticação necessária (login da loja ou X-Agent-Key)")


@app.get("/api/admin/imei/lookup")
def imei_lookup(imei: str, request: Request, db: Session = Depends(get_db)):
    """Decodifica um IMEI (admin/agente apenas — NÃO é público).
    Ordem: base TAC local (Osmocom -> MoazEb) -> FourZeroTwo (se configurado).
    400 = IMEI inválido; 404 = TAC desconhecido, preencher manualmente."""
    _require_admin_or_agent(request, db)
    try:
        found = decode_imei(db, imei, allow_remote=True)
    except ImeiError as exc:
        raise HTTPException(400, str(exc))
    except TacNotFound:
        raise HTTPException(404, {"detail": MANUAL_FILL_MESSAGE, "manual_fill": True})
    return {**found, "manual_fill": False}


@app.get("/api/admin/tac/status")
def tac_status(admin: AdminUser = Depends(get_current_admin), db: Session = Depends(get_db)):
    counts = dict(db.query(TacDevice.source, func.count()).group_by(TacDevice.source).all())
    return {"total": db.query(TacDevice).count(),
            "by_source": counts,
            "fourzerotwo_configured": fzt_configured(),
            "sources": {
                "osmocom": "Osmocom TAC Database — CC-BY-SA 3.0 — https://tacdb.osmocom.org/",
                "moazeb": "MoazEb tac-database — MIT — https://github.com/MoazEb/tac-database",
                "fourzerotwo": "FourZeroTwo IMEI decoder (fallback opcional) — 3 grátis/dia, depois US$ 0,012/consulta",
            }}


_tac_import_job: dict = {"running": False, "last": None, "error": None}
_tac_import_lock = threading.Lock()


def _run_tac_import():
    from scripts.import_tac import import_tac_files
    db = SessionLocal()
    try:
        stats = import_tac_files(db, "/tmp/oliveira-tac-import/osmocom.csv",
                                 "/tmp/oliveira-tac-import/moazeb.csv")
        _tac_import_job["last"] = stats
    except Exception as exc:  # noqa: BLE001 - erro fica registrado no status
        _tac_import_job["error"] = str(exc)
        log.error("importação TAC falhou: %s", exc)
    finally:
        db.close()
        with _tac_import_lock:
            _tac_import_job["running"] = False


@app.post("/api/admin/tac/import")
def tac_import(background: BackgroundTasks, admin: AdminUser = Depends(get_current_admin)):
    """Importa a base TAC completa (~290 mil TACs) em segundo plano.
    Baixa Osmocom + MoazEb e faz upsert. Acompanhe em GET /api/admin/tac/status."""
    with _tac_import_lock:
        if _tac_import_job["running"]:
            return {"ok": False, "message": "Importação já em andamento."}
        _tac_import_job.update({"running": True, "last": None, "error": None})
    import os as _os
    _os.makedirs("/tmp/oliveira-tac-import", exist_ok=True)
    from scripts.import_tac import MOAZEB_URL, OSMOCOM_URLS, download
    try:
        download(OSMOCOM_URLS, Path("/tmp/oliveira-tac-import/osmocom.csv"))
        download(MOAZEB_URL, Path("/tmp/oliveira-tac-import/moazeb.csv"))
    except Exception as exc:
        with _tac_import_lock:
            _tac_import_job.update({"running": False, "error": str(exc)})
        raise HTTPException(502, f"Falha ao baixar as bases TAC: {exc}")
    background.add_task(_run_tac_import)
    return {"ok": True, "message": "Importação da base TAC iniciada em segundo plano."}


@app.get("/api/admin/tac/import-status")
def tac_import_status(admin: AdminUser = Depends(get_current_admin)):
    return dict(_tac_import_job)


# ---------- admin: pedidos de orçamento ----------
@app.get("/api/admin/budget-requests")
def admin_budget_requests(status: str = "", admin: AdminUser = Depends(get_current_admin),
                          db: Session = Depends(get_db)):
    q = db.query(BudgetRequest)
    if status:
        q = q.filter(BudgetRequest.status == status)
    return [{"id": b.id, "name": b.name, "phone": b.phone, "device_type": b.device_type,
             "brand": b.brand, "model": b.model, "problem": b.problem, "status": b.status,
             "created_at": b.created_at.isoformat() if b.created_at else None}
            for b in q.order_by(BudgetRequest.created_at.desc()).all()]


@app.patch("/api/admin/budget-requests/{bid}")
def admin_budget_update(bid: int, body: BudgetStatusIn, admin: AdminUser = Depends(get_current_admin),
                        db: Session = Depends(get_db)):
    b = db.query(BudgetRequest).filter(BudgetRequest.id == bid).first()
    if not b:
        raise HTTPException(404, "Pedido de orçamento não encontrado")
    if body.status not in ("novo", "respondido", "convertido", "arquivado"):
        raise HTTPException(400, "Status inválido")
    b.status = body.status
    db.commit()
    return {"ok": True, "id": b.id, "status": b.status}


@app.get("/api/admin/notifications")
def admin_notifications(admin: AdminUser = Depends(get_current_admin), db: Session = Depends(get_db)):
    rows = db.query(Notification).order_by(Notification.created_at.desc()).limit(100).all()
    return [{"id": n.id, "os_id": n.os_id, "type": n.type, "status": n.status,
             "recipient": n.recipient, "payload": n.payload, "error": n.error,
             "created_at": n.created_at.isoformat() if n.created_at else None} for n in rows]
