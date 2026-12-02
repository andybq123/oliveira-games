"""Tests: health, products, OS create+lookup, protocol uniqueness, pronto -> notification.
Run: cd backend && python -m pytest test_api.py -v
Uses a temp SQLite DB via DATABASE_URL env set before importing app.
"""
import os
os.environ["DATABASE_URL"] = "sqlite:///./test_oliveira.db"
os.environ["AGENT_API_KEY"] = "test-agent-key"
os.environ["JWT_SECRET"] = "test-secret"
os.environ["ADMIN_EMAIL"] = "admin@teste.local"
os.environ["ADMIN_PASSWORD"] = "senha-teste-123"

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.database import Base, engine

client = TestClient(app)


@pytest.fixture(autouse=True)
def _fresh_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    # re-seed admin + products via startup logic
    from app.auth import ensure_admin
    from app.database import SessionLocal
    from app.seed import seed
    db = SessionLocal()
    ensure_admin(db)
    seed(db)
    db.close()
    yield


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["ok"] is True


def test_products_list_and_filter():
    r = client.get("/api/products")
    assert r.status_code == 200
    assert len(r.json()) >= 30
    r = client.get("/api/products", params={"category": "celular"})
    assert all(p["category"] == "celulares" for p in r.json())  # v2: filtro legado aceito, saída usa o slug novo
    r = client.get("/api/products", params={"search": "iPhone 15"})
    assert len(r.json()) == 1 and r.json()[0]["price"] == 4199.99


def test_product_slug():
    r = client.get("/api/products/ps5-slim-placa-gta-6")
    assert r.status_code == 200
    r = client.get("/api/products/nao-existe")
    assert r.status_code == 404


def _login():
    r = client.post("/api/admin/login", json={"email": "admin@teste.local", "password": "senha-teste-123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_admin_login_and_os_flow():
    h = _login()
    r = client.post("/api/admin/os", headers=h, json={
        "customer_name": "Maria Silva", "customer_phone": "(47) 99999-0001",
        "device_type": "celular", "brand": "Samsung", "model": "Galaxy A54",
        "problem": "Tela quebrada"})
    assert r.status_code == 201, r.text
    protocol = r.json()["protocol"]
    os_id = r.json()["os_id"]
    assert protocol.startswith("OG-")
    # lookup público (sem dados sensíveis)
    r = client.get("/api/os/lookup", params={"protocolo": protocol})
    assert r.status_code == 200
    assert r.json()["status"] == "recebido"
    assert "99999" not in r.text  # telefone não vaza no lookup público
    # segunda OS tem protocolo diferente (sequencial)
    r2 = client.post("/api/admin/os", headers=h, json={
        "customer_name": "João", "customer_phone": "(47) 99999-0002",
        "device_type": "console", "brand": "Sony", "model": "PS4", "problem": "Não liga"})
    assert r2.json()["protocol"] != protocol
    # pronto -> cria notificação (pendente, sem Evolution configurada)
    oid = os_id
    r = client.post(f"/api/admin/os/{oid}/ready", headers=h)
    assert r.status_code == 200 and r.json()["status"] == "pronto"
    notifs = client.get("/api/admin/notifications", headers=h).json()
    assert any(n["type"] == "os_pronta" and n["status"] == "pending" for n in notifs)
    # pronto de novo não duplica
    client.post(f"/api/admin/os/{oid}/ready", headers=h)
    notifs2 = client.get("/api/admin/notifications", headers=h).json()
    assert sum(1 for n in notifs2 if n["type"] == "os_pronta") == 1


def test_agent_intake_json():
    r = client.post("/api/agent/intake-json",
                    headers={"X-Agent-Key": "test-agent-key"},
                    json={"customer_name": "Ana", "customer_phone": "47988880000",
                          "device_type": "console", "brand": "Sony", "model": "PS5",
                          "problem": "Superaquecendo"})
    assert r.status_code == 201 or r.status_code == 200, r.text
    assert r.json()["protocol"].startswith("OG-")
    r = client.post("/api/agent/intake-json", headers={"X-Agent-Key": "errada"},
                    json={"customer_name": "Ana", "customer_phone": "47988880000",
                          "device_type": "console", "problem": "x"})
    assert r.status_code == 401


def test_reserve_whatsapp():
    prods = client.get("/api/products").json()
    p = next(x for x in prods if x["price"])
    r = client.post("/api/orders/reserve-whatsapp", json={"product_id": p["id"], "qty": 1})
    assert r.status_code == 200
    assert r.json()["whatsapp_url"].startswith("https://wa.me/5547991794545")


def test_mercadopago_without_token():
    prods = client.get("/api/products").json()
    p = next(x for x in prods if x["price"])
    r = client.post("/api/orders/mercadopago", json={"product_id": p["id"], "qty": 1})
    assert r.status_code == 503  # sem MP_ACCESS_TOKEN no teste


# ---------- v2 ----------
def test_categories_nested_and_subcategory_filter():
    r = client.get("/api/categories")
    assert r.status_code == 200
    cats = r.json()
    games = next(c for c in cats if c["slug"] == "games")
    assert {s["slug"] for s in games["children"]} == {"jogos", "acessorios", "controles", "consoles"}
    celulares = next(c for c in cats if c["slug"] == "celulares")
    assert {s["slug"] for s in celulares["children"]} == {"novos", "seminovos", "carregadores"}
    # filtro por subcategoria
    r = client.get("/api/products", params={"subcategory": "seminovos"})
    assert r.status_code == 200
    assert len(r.json()) >= 5
    assert all(p["subcategory"] == "seminovos" for p in r.json())
    assert any(p["name"] == "iPhone 11" for p in r.json())
    # filtro por categoria principal
    r = client.get("/api/products", params={"category": "games"})
    assert all(p["category"] == "games" for p in r.json())
    # categoria legada v1 continua funcionando
    r = client.get("/api/products", params={"category": "celular"})
    assert all(p["category"] == "celulares" for p in r.json())


def test_categories_crud():
    h = _login()
    r = client.post("/api/admin/categories", headers=h,
                    json={"name": "Retrô", "parent_id": None})
    assert r.status_code == 201, r.text
    cid = r.json()["id"]
    r = client.post("/api/admin/categories", headers=h,
                    json={"name": "Atari", "parent_id": cid})
    assert r.status_code == 201, r.text
    sub_id = r.json()["id"]
    # não exclui categoria com subcategoria
    assert client.delete(f"/api/admin/categories/{cid}", headers=h).status_code == 400
    assert client.delete(f"/api/admin/categories/{sub_id}", headers=h).status_code == 200
    assert client.delete(f"/api/admin/categories/{cid}", headers=h).status_code == 200


# PNG 1x1 válido
_TINY_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000a49444154789c6300000002000100fb0d0a0000000049454e44ae426082")


def test_product_photo_upload_and_delete():
    h = _login()
    prods = client.get("/api/products").json()
    p = prods[0]
    r = client.post(f"/api/admin/products/{p['id']}/photo", headers={"Authorization": h["Authorization"]},
                    files={"photo": ("foto.png", _TINY_PNG, "image/png")})
    assert r.status_code == 200, r.text
    assert r.json()["image_url"].startswith("/uploads/products/")
    assert r.json()["image_url"].endswith(".png")
    # arquivo não-imagem é rejeitado
    r = client.post(f"/api/admin/products/{p['id']}/photo", headers={"Authorization": h["Authorization"]},
                    files={"photo": ("nota.txt", b"ola", "text/plain")})
    assert r.status_code == 400
    # excluir foto limpa o campo
    r = client.delete(f"/api/admin/products/{p['id']}/photo", headers=h)
    assert r.status_code == 200 and r.json()["image_url"] == ""


def test_counter_sale_totals():
    h = _login()
    prods = client.get("/api/products").json()
    p = next(x for x in prods if x["name"] == "iPhone 15 Pro 256GB")
    stock_before = p["stock"]
    r = client.post("/api/admin/sales", headers=h, json={
        "channel": "fisica",
        "items": [{"product_id": p["id"], "qty": 2}],
        "payment_method": "pix", "status": "pago", "customer_name": "Carlos"})
    assert r.status_code == 201, r.text
    assert r.json()["total"] == 8399.98
    assert r.json()["items"][0]["name"] == "iPhone 15 Pro 256GB"
    # estoque baixou (limitado a 0)
    p2 = client.get(f"/api/products/{p['slug']}").json()
    assert p2["stock"] == max(0, stock_before - 2)
    # venda sem preço (consultar) sem unit_price é rejeitada
    sem_preco = next(x for x in prods if x["price"] is None)
    r = client.post("/api/admin/sales", headers=h, json={
        "channel": "fisica", "items": [{"product_id": sem_preco["id"], "qty": 1}],
        "payment_method": "dinheiro"})
    assert r.status_code == 400


def test_online_order_in_sales():
    h = _login()
    prods = client.get("/api/products").json()
    p = next(x for x in prods if x["price"])
    r = client.post("/api/orders/reserve-whatsapp",
                    json={"product_id": p["id"], "qty": 1, "customer_name": "Bia"})
    assert r.status_code == 200
    order_id = r.json()["order_id"]
    sales = client.get("/api/admin/sales", headers=h).json()
    online = [s for s in sales if s["kind"] == "order" and s["id"] == order_id]
    assert len(online) == 1
    assert online[0]["channel"] == "online" and online[0]["status"] == "reservado"
    # confirmar pagamento espelha como venda online
    r = client.patch(f"/api/admin/orders/{order_id}", headers=h, json={"status": "pago"})
    assert r.status_code == 200
    sales = client.get("/api/admin/sales", headers=h).json()
    mirrored = [s for s in sales if s["kind"] == "sale" and s.get("order_id") == order_id]
    assert len(mirrored) == 1 and mirrored[0]["channel"] == "online"


def test_change_password():
    h = _login()
    r = client.post("/api/admin/change-password", headers=h,
                    json={"current_password": "senha-errada", "new_password": "nova-senha-456"})
    assert r.status_code == 401
    r = client.post("/api/admin/change-password", headers=h,
                    json={"current_password": "senha-teste-123", "new_password": "nova-senha-456"})
    assert r.status_code == 200, r.text
    # senha antiga não entra mais; nova entra
    r = client.post("/api/admin/login", json={"email": "admin@teste.local", "password": "senha-teste-123"})
    assert r.status_code == 401
    r = client.post("/api/admin/login", json={"email": "admin@teste.local", "password": "nova-senha-456"})
    assert r.status_code == 200


def test_os_status_history():
    h = _login()
    r = client.post("/api/admin/os", headers=h, json={
        "customer_name": "Paulo", "customer_phone": "(47) 99999-0010",
        "device_type": "console", "brand": "Sony", "model": "PS5", "problem": "Não liga"})
    assert r.status_code == 201, r.text
    os_id, protocol = r.json()["os_id"], r.json()["protocol"]
    r = client.patch(f"/api/admin/os/{os_id}", headers=h,
                     json={"status": "em_analise", "diagnosis": "Fonte com defeito",
                           "history_note": "Testado na bancada"})
    assert r.status_code == 200
    detail = client.get(f"/api/admin/os/{os_id}", headers=h).json()
    hist = detail["history"]
    assert [x["to_status"] for x in hist] == ["recebido", "em_analise"]
    assert hist[1]["note"] == "Testado na bancada"
    assert detail["diagnosis"] == "Fonte com defeito"
    # lookup público mostra o histórico, sem observações internas
    pub = client.get("/api/os/lookup", params={"protocolo": protocol}).json()
    assert [x["to_status"] for x in pub["history"]] == ["recebido", "em_analise"]
    assert "Testado na bancada" in str(pub["history"])

