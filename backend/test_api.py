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
    assert all(p["category"] == "celular" for p in r.json())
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
