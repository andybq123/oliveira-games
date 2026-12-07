"""Tests: health, products, OS create+lookup, protocol uniqueness, pronto -> notification.
Run: cd backend && python -m pytest test_api.py -v
Uses a temp SQLite DB via DATABASE_URL env set before importing app.
"""
import os
os.environ["DATABASE_URL"] = "sqlite:///./test_oliveira.db"
os.environ["AGENT_API_KEY"] = "test-agent-key"
os.environ["JWT_SECRET"] = "test-secret"
os.environ["ADMIN_USERNAME"] = "admin"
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
    _demo_products(_login())
    r = client.get("/api/products")
    assert r.status_code == 200
    assert len(r.json()) == len(_DEMO_PRODUCTS)
    r = client.get("/api/products", params={"category": "celular"})
    assert all(p["category"] == "celulares" for p in r.json())  # v2: filtro legado aceito, saída usa o slug novo
    r = client.get("/api/products", params={"search": "iPhone 15"})
    assert len(r.json()) == 1 and r.json()[0]["price"] == 4199.99


def test_product_slug():
    _demo_products(_login())
    r = client.get("/api/products/ps5-slim-placa-gta-6")
    assert r.status_code == 200
    r = client.get("/api/products/nao-existe")
    assert r.status_code == 404


def _login():
    r = client.post("/api/admin/login", json={"username": "admin", "password": "senha-teste-123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


_DEMO_PRODUCTS = [
    # (nome, categoria, subcategoria, preço, status)
    ("iPhone 15 Pro 256GB", "celulares", "novos", 4199.99, "in_stock"),
    ("iPhone 11", "celulares", "seminovos", 1099.99, "in_stock"),
    ("iPhone 12 PRODUCT RED", "celulares", "seminovos", 1199.99, "in_stock"),
    ("Realme C61", "celulares", "seminovos", 699.99, "in_stock"),
    ("POCO X8 Pro", "celulares", "novos", 2999.99, "in_stock"),
    ("Fone i12 TWS", "audio", "fones", 59.99, "in_stock"),
    ("PS5 Slim — placa GTA 6", "games", "consoles", None, "in_stock"),
    ("Xbox Series S", "games", "consoles", None, "out_of_stock"),
    ("PC Gamer RX 550 4GB", "pc-gamer", "computadores", 2499.99, "in_stock"),
]


def _demo_products(h):
    """Cria produtos de teste via API (v5: a instalação limpa não semeia produtos)."""
    for name, cat, sub, price, status in _DEMO_PRODUCTS:
        r = client.post("/api/admin/products", headers=h, json={
            "name": name, "category": cat, "subcategory": sub,
            "price": price, "status": status, "stock": 1})
        assert r.status_code == 201, r.text
    return client.get("/api/products").json()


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
    _demo_products(_login())
    prods = client.get("/api/products").json()
    p = next(x for x in prods if x["price"])
    r = client.post("/api/orders/reserve-whatsapp", json={"product_id": p["id"], "qty": 1})
    assert r.status_code == 200
    assert r.json()["whatsapp_url"].startswith("https://wa.me/5547991794545")


def test_mercadopago_without_token():
    _demo_products(_login())
    prods = client.get("/api/products").json()
    p = next(x for x in prods if x["price"])
    r = client.post("/api/orders/mercadopago", json={"product_id": p["id"], "qty": 1})
    assert r.status_code == 503  # sem MP_ACCESS_TOKEN no teste


# ---------- v2 ----------
def test_categories_nested_and_subcategory_filter():
    _demo_products(_login())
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
    assert len(r.json()) >= 3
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
    prods = _demo_products(h)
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
    prods = _demo_products(h)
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
    prods = _demo_products(h)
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
    r = client.post("/api/admin/login", json={"username": "admin", "password": "senha-teste-123"})
    assert r.status_code == 401
    r = client.post("/api/admin/login", json={"username": "admin", "password": "nova-senha-456"})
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


# ---------- v3: IMEI / TAC offline ----------
from app.imei import luhn_check_digit, merge_tac_maps  # noqa: E402


def _imei_for_tac(tac: str) -> str:
    """Monta um IMEI válido (Luhn) para um TAC: TAC + serial 123456 + dígito."""
    first14 = tac + "123456"
    return first14 + luhn_check_digit(first14)


def test_imei_luhn_validation():
    from app.imei import validate_imei, ImeiError
    # IMEI de exemplo da documentação FourZeroTwo — dígito 9 confere
    assert validate_imei("356938035643809") == "356938035643809"
    with pytest.raises(ImeiError):
        validate_imei("356938035643800")  # dígito verificador errado
    with pytest.raises(ImeiError):
        validate_imei("12345")  # curto demais
    with pytest.raises(ImeiError):
        validate_imei("35693803564380")  # 14 dígitos (IMEISV) não aceito


def test_tac_lookup_from_seed():
    h = _login()
    # TAC real do seed (MoazEb): iPhone Air 2025
    imei = _imei_for_tac("35001019")
    r = client.get("/api/admin/imei/lookup", headers=h, params={"imei": imei})
    assert r.status_code == 200, r.text
    assert r.json()["brand"] == "Apple" and r.json()["model"] == "iPhone Air"
    assert r.json()["source"] == "moazeb" and r.json()["manual_fill"] is False
    # TAC real do seed (Osmocom): iPhone 3GS
    r = client.get("/api/admin/imei/lookup", headers=h, params={"imei": _imei_for_tac("01194800")})
    assert r.status_code == 200, r.text
    assert r.json()["brand"] == "Apple" and r.json()["model"] == "iPhone 3GS"
    assert r.json()["source"] == "osmocom"


def test_tac_lookup_moazeb_exclusive_iphone14_pro_max():
    # Caso real: TAC 35446659 = Apple iPhone 14 Pro Max, A2894, 2022.
    # Existe SÓ no MoazEb (não está na Osmocom) — a consulta tem que cair
    # para o MoazEb quando a Osmocom não tem o TAC. (Só o TAC é usado aqui;
    # nenhum IMEI completo aparece em arquivo, comentário ou log.)
    h = _login()
    r = client.get("/api/admin/imei/lookup", headers=h, params={"imei": _imei_for_tac("35446659")})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["brand"] == "Apple" and data["model"] == "iPhone 14 Pro Max"
    assert data["source"] == "moazeb" and data["manual_fill"] is False
    assert "A2894" in data["specs"] and "2022" in data["specs"]


def test_tac_lookup_miss_manual_fill():
    h = _login()
    r = client.get("/api/admin/imei/lookup", headers=h, params={"imei": _imei_for_tac("99999999")})
    assert r.status_code == 404, r.text
    assert r.json()["detail"]["manual_fill"] is True
    assert "manualmente" in r.json()["detail"]["detail"]
    # IMEI inválido dá 400, não 404
    r = client.get("/api/admin/imei/lookup", headers=h, params={"imei": "123"})
    assert r.status_code == 400
    # sem login nem chave de agente, o lookup é negado (não é público)
    assert client.get("/api/admin/imei/lookup", params={"imei": _imei_for_tac("35001019")}).status_code == 401


def test_osmocom_priority_on_conflict():
    # TAC 35174605: Osmocom diz Samsung GALAXY Nexus; MoazEb diz GOOGLE.
    # O seed e o merge devem trazer a versão Osmocom.
    h = _login()
    r = client.get("/api/admin/imei/lookup", headers=h, params={"imei": _imei_for_tac("35174605")})
    assert r.status_code == 200, r.text
    assert r.json()["brand"] == "Samsung" and r.json()["source"] == "osmocom"
    merged = merge_tac_maps({"35174605": ("Samsung", "GALAXY Nexus", "")},
                            {"35174605": ("GOOGLE", "GOOGLE NEXUS", "x")})
    assert merged["35174605"][0] == "Samsung"


def test_tac_status_counts():
    h = _login()
    r = client.get("/api/admin/tac/status", headers=h)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["total"] >= 4000
    assert data["by_source"].get("osmocom", 0) > 2000
    assert data["by_source"].get("moazeb", 0) > 2000
    assert data["fourzerotwo_configured"] is False  # sem chave no teste


def test_public_cannot_create_os():
    # Não existe endpoint público de criação de OS (v3): 404.
    r = client.post("/api/os", json={"customer_name": "X", "customer_phone": "47999990000",
                                     "device_type": "celular", "problem": "tela"})
    assert r.status_code == 404
    # admin sem token também não cria
    r = client.post("/api/admin/os", json={"customer_name": "X", "customer_phone": "47999990000",
                                           "device_type": "celular", "problem": "tela"})
    assert r.status_code == 401


def test_budget_request_does_not_open_os():
    before = client.get("/api/admin/os", headers=_login()).json()
    r = client.post("/api/budget-requests", json={
        "name": "Rita", "phone": "(47) 98888-1111", "device_type": "celular",
        "brand": "Samsung", "model": "Galaxy A54", "problem": "Tela trincada"})
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "novo"
    assert r.json()["whatsapp_url"].startswith("https://wa.me/5547991794545")
    # nenhuma OS foi criada
    after = client.get("/api/admin/os", headers=_login()).json()
    assert len(after) == len(before)
    # a loja vê o pedido no admin e pode mudar o status
    h = _login()
    items = client.get("/api/admin/budget-requests", headers=h).json()
    assert len(items) == 1 and items[0]["name"] == "Rita"
    r = client.patch(f"/api/admin/budget-requests/{items[0]['id']}", headers=h,
                     json={"status": "respondido"})
    assert r.status_code == 200 and r.json()["status"] == "respondido"


def test_agent_intake_autofills_from_imei():
    # intake com IMEI e sem marca/modelo: preenche pela base TAC local
    r = client.post("/api/agent/intake-json",
                    headers={"X-Agent-Key": "test-agent-key"},
                    json={"customer_name": "Lia", "customer_phone": "47988881111",
                          "device_type": "celular",
                          "serial_imei": _imei_for_tac("35001019"),
                          "problem": "Não liga"})
    assert r.status_code in (200, 201), r.text
    h = _login()
    detail = client.get(f"/api/admin/os/{r.json()['os_id']}", headers=h).json()
    assert detail["brand"] == "Apple" and detail["model"] == "iPhone Air"


def test_import_tac_dry_run_on_sample(tmp_path):
    from scripts.import_tac import import_tac_files
    osm = tmp_path / "osmocom.csv"
    osm.write_text("Osmocom TAC database\ntac,name,name,contributor,comment,gsmarena,gsmarena,aka\n"
                   "35174605,Samsung,GALAXY Nexus,x,,,,,\n", encoding="utf-8")
    moa = tmp_path / "moazeb.csv"
    moa.write_text("Brand,TAC,SPECS\nGOOGLE,35174605,\"GOOGLE GALAXY NEXUS, Samsung GT-I9250M\"\n"
                   "APPLE,35001019,\"APPLE IPHONE AIR, N/A, A3518, 2025\"\n", encoding="utf-8")
    from app.database import SessionLocal
    db = SessionLocal()
    try:
        stats = import_tac_files(db, str(osm), str(moa), dry_run=True)
        assert stats["osmocom"] == 1 and stats["moazeb"] == 2 and stats["merged"] == 2
        # import real num banco de teste: Osmocom vence o conflito
        stats = import_tac_files(db, str(osm), str(moa))
        assert stats["imported"] == 2
        row = client.get("/api/admin/imei/lookup", headers=_login(),
                         params={"imei": _imei_for_tac("35174605")}).json()
        assert row["brand"] == "Samsung"
    finally:
        db.close()



# ---------- v4: CPF, serviços fixos, OS completa, caixa, impressora ----------
def test_cpf_valid_and_invalid():
    h = _login()
    # CPF válido conhecido (529.982.247-25): aceita com máscara, guarda formatado na saída
    r = client.post("/api/admin/customers", headers=h, json={
        "name": "Carlos CPF", "phone": "(47) 99999-0100", "cpf": "529.982.247-25"})
    assert r.status_code == 201, r.text
    assert r.json()["cpf"] == "529.982.247-25"
    # CPF com dígito errado é rejeitado
    r = client.post("/api/admin/customers", headers=h, json={
        "name": "Golpista", "phone": "(47) 99999-0101", "cpf": "529.982.247-26"})
    assert r.status_code == 400
    # CPF com todos os dígitos iguais é rejeitado
    r = client.post("/api/admin/customers", headers=h, json={
        "name": "Falso", "phone": "(47) 99999-0102", "cpf": "111.111.111-11"})
    assert r.status_code == 400
    # sem CPF funciona (campo opcional)
    r = client.post("/api/admin/customers", headers=h, json={
        "name": "Sem CPF", "phone": "(47) 99999-0103"})
    assert r.status_code == 201 and r.json()["cpf"] == ""
    # atualização com CPF inválido também é rejeitada
    cid = client.get("/api/admin/customers", headers=h).json()[0]["id"]
    r = client.put(f"/api/admin/customers/{cid}", headers=h, json={"cpf": "123"})
    assert r.status_code == 400


def test_services_seed_and_crud():
    h = _login()
    r = client.get("/api/admin/services", headers=h)
    assert r.status_code == 200, r.text
    services = r.json()
    assert len(services) >= 14  # seed v4: 5 celular + 4 console + 5 computador
    assert any(s["name"] == "Troca de bateria" and s["device_type"] == "celular"
               and s["price"] == 149.90 for s in services)
    assert any(s["name"] == "Limpeza interna + troca de pasta térmica"
               and s["device_type"] == "console" for s in services)
    assert any(s["name"] == "Formatação + backup" and s["device_type"] == "computador"
               for s in services)
    # filtro por tipo de aparelho
    r = client.get("/api/admin/services", headers=h, params={"device_type": "console"})
    assert all(s["device_type"] == "console" for s in r.json())
    # CRUD: criar, editar preço, desativar
    r = client.post("/api/admin/services", headers=h, json={
        "name": "Troca de tela PS5", "device_type": "console", "price": 399.90})
    assert r.status_code == 201, r.text
    sid = r.json()["id"]
    r = client.put(f"/api/admin/services/{sid}", headers=h, json={
        "name": "Troca de tela PS5", "device_type": "console", "price": 379.90, "active": True})
    assert r.status_code == 200 and r.json()["price"] == 379.90
    r = client.delete(f"/api/admin/services/{sid}", headers=h)
    assert r.status_code == 200  # nunca usado em OS: apaga de verdade
    assert client.get("/api/admin/services", headers=h).json() == [
        s for s in client.get("/api/admin/services", headers=h).json() if s["id"] != sid]


def _make_os(h, **over):
    body = {"customer_name": "Dona OS", "customer_phone": "(47) 99999-0200",
            "device_type": "celular", "brand": "Samsung", "model": "Galaxy A54",
            "problem": "Tela quebrada", "technician": "Anderson",
            "checklist": {"tela": "trincada", "traseira": "ok", "botoes": "ok",
                          "bateria": "viciada", "acessorios": "capa", "observacoes": "riscos na lateral"}}
    body.update(over)
    r = client.post("/api/admin/os", headers=h, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_os_complete_with_services_parts_and_total():
    h = _login()
    services = client.get("/api/admin/services", headers=h).json()
    bateria = next(s for s in services if s["name"] == "Troca de bateria")
    tela = next(s for s in services if s["name"] == "Troca de tela")
    prods = _demo_products(h)
    peca = next(p for p in prods if p["name"] == "Fone i12 TWS")
    stock_before = peca["stock"]
    os_ = _make_os(h, services=[{"service_id": bateria["id"]}, {"service_id": tela["id"]}],
                   parts=[{"product_id": peca["id"], "qty": 1}],
                   labor_price=50.0, discount=20.0, warranty_days=90)
    assert os_["total"] == pytest.approx(149.90 + 349.90 + 59.99 + 50.0 - 20.0)
    detail = client.get(f"/api/admin/os/{os_['os_id']}", headers=h).json()
    assert detail["technician"] == "Anderson"
    assert detail["checklist"]["tela"] == "trincada"
    assert detail["checklist"]["acessorios"] == "capa"
    assert len(detail["services"]) == 2 and len(detail["parts"]) == 1
    assert detail["warranty_days"] == 90
    # adicionar serviço avulso e remover um serviço recalcula o total
    r = client.post(f"/api/admin/os/{os_['os_id']}/services", headers=h,
                    json={"name": "Limpeza de conector", "price": 30.0})
    assert r.status_code == 201, r.text
    assert r.json()["total"] == pytest.approx(149.90 + 349.90 + 59.99 + 50.0 - 20.0 + 30.0)
    item_id = r.json()["services"][-1]["id"]
    r = client.delete(f"/api/admin/os/{os_['os_id']}/services/{item_id}", headers=h)
    assert r.status_code == 200 and r.json()["total"] == pytest.approx(149.90 + 349.90 + 59.99 + 50.0 - 20.0)
    # estoque da peça só baixa ao entregar a OS, não antes
    assert client.get(f"/api/products/{peca['slug']}").json()["stock"] == stock_before
    # fluxo completo de status da v4
    for st in ["em_analise", "aguardando_aprovacao", "aprovado", "em_reparo", "pronto"]:
        r = client.patch(f"/api/admin/os/{os_['os_id']}", headers=h, json={"status": st})
        assert r.status_code == 200, r.text
    r = client.patch(f"/api/admin/os/{os_['os_id']}", headers=h,
                     json={"status": "entregue", "paid": True, "payment_method": "pix"})
    assert r.status_code == 200, r.text
    assert client.get(f"/api/products/{peca['slug']}").json()["stock"] == max(0, stock_before - 1)


def test_os_delivered_and_paid_creates_cash_entry():
    h = _login()
    services = client.get("/api/admin/services", headers=h).json()
    bateria = next(s for s in services if s["name"] == "Troca de bateria")
    os_ = _make_os(h, services=[{"service_id": bateria["id"]}], labor_price=10.0)
    total = 149.90 + 10.0
    # entregue sem pagar NÃO gera caixa
    r = client.patch(f"/api/admin/os/{os_['os_id']}", headers=h, json={"status": "entregue"})
    assert r.status_code == 200
    cash = client.get("/api/admin/cash", headers=h).json()
    assert not [e for e in cash if e["origin"] == "os" and e["origin_id"] == os_["os_id"]]
    # marcar paga depois (já entregue) gera o lançamento
    r = client.patch(f"/api/admin/os/{os_['os_id']}", headers=h,
                     json={"status": "entregue", "paid": True, "payment_method": "dinheiro"})
    assert r.status_code == 200
    cash = client.get("/api/admin/cash", headers=h).json()
    entries = [e for e in cash if e["origin"] == "os" and e["origin_id"] == os_["os_id"]]
    assert len(entries) == 1
    assert entries[0]["kind"] == "entrada" and entries[0]["amount"] == pytest.approx(total)
    assert entries[0]["method"] == "dinheiro"
    # idempotente: repetir o PATCH não duplica o lançamento
    client.patch(f"/api/admin/os/{os_['os_id']}", headers=h,
                 json={"status": "entregue", "paid": True, "payment_method": "dinheiro"})
    cash = client.get("/api/admin/cash", headers=h).json()
    assert len([e for e in cash if e["origin"] == "os" and e["origin_id"] == os_["os_id"]]) == 1
    # resumo do caixa do dia reflete a OS paga
    s = client.get("/api/admin/cash/summary", headers=h).json()
    assert s["os_pagas"] == 1 and s["os_total"] == pytest.approx(total)
    assert s["ticket_medio_os"] == pytest.approx(total)
    assert s["saldo"] == pytest.approx(total)


def test_sale_paid_creates_cash_entry_and_manual_cash():
    h = _login()
    prods = _demo_products(h)
    p = next(x for x in prods if x["name"] == "iPhone 15 Pro 256GB")
    r = client.post("/api/admin/sales", headers=h, json={
        "channel": "fisica", "items": [{"product_id": p["id"], "qty": 1}],
        "payment_method": "pix", "status": "pago"})
    assert r.status_code == 201, r.text
    cash = client.get("/api/admin/cash", headers=h).json()
    entries = [e for e in cash if e["origin"] == "venda" and e["origin_id"] == r.json()["id"]]
    assert len(entries) == 1 and entries[0]["amount"] == 4199.99
    # lançamento manual (saída) e resumo por método
    r = client.post("/api/admin/cash", headers=h, json={
        "kind": "saida", "amount": 200.0, "method": "dinheiro",
        "description": "Compra de material de limpeza"})
    assert r.status_code == 201, r.text
    assert r.json()["origin"] == "manual"
    s = client.get("/api/admin/cash/summary", headers=h).json()
    assert s["entradas"] == pytest.approx(4199.99)
    assert s["saidas"] == pytest.approx(200.0)
    assert s["saldo"] == pytest.approx(3999.99)
    assert s["by_method"]["pix"] == pytest.approx(4199.99)
    # valor inválido é rejeitado
    assert client.post("/api/admin/cash", headers=h, json={
        "kind": "entrada", "amount": 0, "method": "pix"}).status_code == 400


def test_os_print_data_includes_cpf_and_totals():
    h = _login()
    services = client.get("/api/admin/services", headers=h).json()
    bateria = next(s for s in services if s["name"] == "Troca de bateria")
    os_ = _make_os(h, customer_cpf="529.982.247-25",
                   services=[{"service_id": bateria["id"]}], labor_price=10.0)
    r = client.get(f"/api/admin/os/{os_['os_id']}/print", headers=h)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["customer"]["cpf"] == "529.982.247-25"
    assert d["total"] == pytest.approx(159.90)
    assert d["store"]["name"] == "Oliveira Games e Telefonia"
    assert d["printer"]["copies"] == 2 and d["printer"]["width_mm"] == 80
    assert d["warranty_days"] == 90 and d["warranty_until"]
    # o lookup PÚBLICO continua sem CPF e sem telefone
    pub = client.get("/api/os/lookup", params={"protocolo": os_["protocol"]}).json()
    assert "529" not in str(pub) and "99999" not in str(pub)
    # sem login, a impressão é negada
    assert client.get(f"/api/admin/os/{os_['os_id']}/print").status_code == 401


def test_printer_settings_crud():
    h = _login()
    r = client.get("/api/admin/printer", headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["width_mm"] == 80 and r.json()["copies"] == 2
    assert r.json()["auto_print"] is False
    r = client.put("/api/admin/printer", headers=h, json={
        "name": "Elgin i9", "width_mm": 80, "auto_print": True, "copies": 2,
        "qz_host": "localhost", "qz_port": 8181})
    assert r.status_code == 200, r.text
    assert r.json()["name"] == "Elgin i9" and r.json()["auto_print"] is True
    # persiste
    assert client.get("/api/admin/printer", headers=h).json()["name"] == "Elgin i9"


def test_os_new_statuses_in_labels():
    h = _login()
    os_ = _make_os(h)
    r = client.patch(f"/api/admin/os/{os_['os_id']}", headers=h,
                     json={"status": "aguardando_aprovacao"})
    assert r.status_code == 200 and r.json()["status_label"] == "Aguardando aprovação"
    r = client.patch(f"/api/admin/os/{os_['os_id']}", headers=h, json={"status": "aprovado"})
    assert r.status_code == 200 and r.json()["status_label"] == "Aprovado"
    # status inexistente é rejeitado
    assert client.patch(f"/api/admin/os/{os_['os_id']}", headers=h,
                        json={"status": "nao_existe"}).status_code == 400


# ---------- v5: instalação limpa, login por usuário, usuários, loja ----------
def test_clean_install_seeds_no_products():
    # Fixture (seed limpo da v5): sem produtos, sem clientes, sem OS.
    assert client.get("/api/products").json() == []
    h = _login()
    assert client.get("/api/admin/customers", headers=h).json() == []
    assert client.get("/api/admin/os", headers=h).json() == []
    assert client.get("/api/admin/sales", headers=h).json() == []
    # Mas a estrutura vem pronta: taxonomia, serviços fixos e dados da loja.
    cats = client.get("/api/categories").json()
    assert {c["slug"] for c in cats} == {"games", "celulares", "pc-gamer", "audio"}
    services = client.get("/api/admin/services", headers=h).json()
    assert len(services) >= 14
    store = client.get("/api/store-settings").json()
    assert store["name"] == "Oliveira Games e Telefonia"
    assert store["whatsapp_number"] == "5547991794545"


def test_seed_demo_flag_seeds_products(monkeypatch):
    # SEED_DEMO=true semeia os 37 produtos do site antigo (demonstração).
    from app.database import SessionLocal
    from app.seed import seed
    monkeypatch.setenv("SEED_DEMO", "true")
    db = SessionLocal()
    try:
        assert seed(db) >= 30
    finally:
        db.close()
    prods = client.get("/api/products").json()
    assert len(prods) >= 30
    assert any(p["name"] == "iPhone 15 Pro 256GB" for p in prods)


def test_login_by_username_and_email():
    # v5: login por usuário (sem e-mail)
    r = client.post("/api/admin/login", json={"username": "admin", "password": "senha-teste-123"})
    assert r.status_code == 200, r.text
    assert r.json()["username"] == "admin" and r.json()["is_admin"] is True
    # compatibilidade: login pelo e-mail antigo ainda funciona
    r = client.post("/api/admin/login", json={"email": "admin@teste.local", "password": "senha-teste-123"})
    assert r.status_code == 200, r.text
    # senha errada e usuário inexistente são recusados
    assert client.post("/api/admin/login", json={"username": "admin", "password": "errada"}).status_code == 401
    assert client.post("/api/admin/login", json={"username": "ninguem", "password": "x"}).status_code == 401
    assert client.post("/api/admin/login", json={"password": "x"}).status_code == 401


def test_no_public_registration():
    # Não existe auto-cadastro em lugar nenhum (v5): 404 — ou 405 em
    # /api/admin/users/register, onde o caminho casa com PUT /users/{uid}
    # mas POST não existe (nenhum usuário é criado em nenhum dos casos).
    for url in ("/api/admin/register", "/api/auth/register", "/api/register",
                "/api/signup"):
        r = client.post(url, json={"username": "hacker", "password": "senha12345"})
        assert r.status_code == 404, url
    r = client.post("/api/admin/users/register", json={"username": "hacker", "password": "senha12345"})
    assert r.status_code in (404, 405)
    assert client.post("/api/admin/login", json={
        "username": "hacker", "password": "senha12345"}).status_code == 401
    # criar usuário sem token também é negado
    r = client.post("/api/admin/users", json={"username": "x", "password": "senha12345"})
    assert r.status_code == 401


def test_admin_user_management():
    h = _login()
    # admin cria um usuário comum (técnico, sem ser admin)
    r = client.post("/api/admin/users", headers=h, json={
        "username": "tecnico1", "name": "Técnico Um", "password": "senha-tec-123",
        "is_admin": False})
    assert r.status_code == 201, r.text
    uid = r.json()["id"]
    assert r.json()["username"] == "tecnico1" and r.json()["is_admin"] is False
    # usuário duplicado é rejeitado
    assert client.post("/api/admin/users", headers=h, json={
        "username": "tecnico1", "password": "outra-senha-123"}).status_code == 400
    # o novo usuário entra (e não é admin)
    r = client.post("/api/admin/login", json={"username": "tecnico1", "password": "senha-tec-123"})
    assert r.status_code == 200 and r.json()["is_admin"] is False
    th = {"Authorization": f"Bearer {r.json()['token']}"}
    # usuário comum NÃO gerencia usuários
    assert client.get("/api/admin/users", headers=th).status_code == 403
    assert client.post("/api/admin/users", headers=th, json={
        "username": "outro", "password": "senha12345"}).status_code == 403
    # mas usa o painel normalmente (ex.: lista OS)
    assert client.get("/api/admin/os", headers=th).status_code == 200
    # admin redefine a senha do técnico
    r = client.put(f"/api/admin/users/{uid}", headers=h, json={"password": "nova-senha-tec-9"})
    assert r.status_code == 200, r.text
    assert client.post("/api/admin/login", json={
        "username": "tecnico1", "password": "senha-tec-123"}).status_code == 401
    assert client.post("/api/admin/login", json={
        "username": "tecnico1", "password": "nova-senha-tec-9"}).status_code == 200
    # proteção do admin inicial: não desativa nem exclui
    admin_id = client.get("/api/admin/users", headers=h).json()[0]["id"]
    assert client.put(f"/api/admin/users/{admin_id}", headers=h, json={"active": False}).status_code == 400
    assert client.delete(f"/api/admin/users/{admin_id}", headers=h).status_code == 400
    # desativar o técnico bloqueia o login dele
    r = client.put(f"/api/admin/users/{uid}", headers=h, json={"active": False})
    assert r.status_code == 200
    assert client.post("/api/admin/login", json={
        "username": "tecnico1", "password": "nova-senha-tec-9"}).status_code == 403
    # excluir o técnico funciona; depois ele não entra mais
    assert client.delete(f"/api/admin/users/{uid}", headers=h).status_code == 200
    assert client.post("/api/admin/login", json={
        "username": "tecnico1", "password": "nova-senha-tec-9"}).status_code == 401


def test_store_settings_crud_and_public():
    h = _login()
    # público: dados reais da loja, sem nada sensível
    r = client.get("/api/store-settings")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["name"] == "Oliveira Games e Telefonia"
    assert d["whatsapp_display"] == "(47) 99179-4545"
    assert d["address"].startswith("Travessa Guilherme Krieger Júnior")
    assert d["hours"].startswith("Seg")
    assert "JWT" not in str(d) and "ADMIN" not in str(d) and "SECRET" not in str(d)
    # admin edita; o público passa a ver os novos dados
    r = client.put("/api/admin/store-settings", headers=h, json={
        "name": "Oliveira Games e Telefonia", "whatsapp_number": "5547991794545",
        "whatsapp_display": "(47) 99179-9999", "email": "oliveirabqx1717@gmail.com",
        "address": d["address"], "cep": d["cep"], "reference": d["reference"],
        "hours": "Seg–sex 08–19h · Sáb 08–15h", "instagram": d["instagram"],
        "instagram_url": d["instagram_url"], "facebook_url": d["facebook_url"],
        "cnpj": "", "welcome_message": "", "since": "Desde 2012"})
    assert r.status_code == 200, r.text
    assert r.json()["whatsapp_display"] == "(47) 99179-9999"
    assert client.get("/api/store-settings").json()["hours"] == "Seg–sex 08–19h · Sáb 08–15h"
    # WhatsApp inválido é rejeitado
    r = client.put("/api/admin/store-settings", headers=h, json={
        **d, "whatsapp_number": "abc"})
    assert r.status_code == 400
    # usuário comum não edita as configurações da loja
    client.post("/api/admin/users", headers=h, json={
        "username": "tec2", "password": "senha-tec-123", "is_admin": False})
    r = client.post("/api/admin/login", json={"username": "tec2", "password": "senha-tec-123"})
    th = {"Authorization": f"Bearer {r.json()['token']}"}
    assert client.put("/api/admin/store-settings", headers=th, json={**d}).status_code == 403
    # sem login, nem lê o endpoint do admin
    assert client.get("/api/admin/store-settings").status_code == 401


def test_ensure_admin_never_overwrites_password():
    # ensure_admin com admin já existente não muda a senha (v5).
    from app.auth import ensure_admin
    from app.database import SessionLocal
    db = SessionLocal()
    try:
        ensure_admin(db)
        ensure_admin(db)
    finally:
        db.close()
    assert client.post("/api/admin/login", json={
        "username": "admin", "password": "senha-teste-123"}).status_code == 200


def test_reset_admin_password_changes_login():
    # v5.2: a lógica usada pelo reset-admin.sh — troca o hash, sem apagar dados.
    from app.auth import reset_admin_password
    from app.database import SessionLocal
    # a senha do ADMIN_PASSWORD funciona antes do reset
    assert client.post("/api/admin/login", json={
        "username": "admin", "password": "senha-teste-123"}).status_code == 200
    db = SessionLocal()
    try:
        reset_admin_password(db, "admin", "nova-senha-456")
    finally:
        db.close()
    # a senha antiga deixa de funcionar e a nova passa a funcionar
    assert client.post("/api/admin/login", json={
        "username": "admin", "password": "senha-teste-123"}).status_code == 401
    assert client.post("/api/admin/login", json={
        "username": "admin", "password": "nova-senha-456"}).status_code == 200


def test_reset_admin_password_creates_admin_when_missing():
    # v5.2: sem nenhum usuário no banco, o reset cria o admin do zero.
    from app.auth import reset_admin_password
    from app.database import SessionLocal
    from app.models import AdminUser
    db = SessionLocal()
    try:
        db.query(AdminUser).delete()
        db.commit()
        assert client.post("/api/admin/login", json={
            "username": "admin", "password": "senha-teste-123"}).status_code == 401
        reset_admin_password(db, "admin", "senha-criada-789")
    finally:
        db.close()
    assert client.post("/api/admin/login", json={
        "username": "admin", "password": "senha-criada-789"}).status_code == 200


def test_public_endpoints_never_expose_installer_commands():
    # v5.2: produção — nenhum endpoint público expõe comandos de instalação/VPS.
    r = client.get("/api/store-settings")
    assert r.status_code == 200
    body = r.text.lower()
    assert "install-vps" not in body and "reset-admin" not in body
    assert "curl -fssl" not in body and "docker compose" not in body


def test_login_usuario_sem_diferenciar_maiusculas():
    r = client.post("/api/admin/login", json={"username": "Admin", "password": "senha-teste-123"})
    assert r.status_code == 200, r.text


def test_login_senha_com_espaco_colado():
    r = client.post("/api/admin/login", json={"username": "admin", "password": " senha-teste-123 "})
    assert r.status_code == 200, r.text


def test_login_senha_errada_continua_recusada():
    r = client.post("/api/admin/login", json={"username": "admin", "password": "senha-errada"})
    assert r.status_code == 401


def test_reset_renomeia_admin_antigo():
    from app.auth import reset_admin_password
    from app.database import SessionLocal
    from app.models import AdminUser
    db = SessionLocal()
    user = db.query(AdminUser).filter(AdminUser.username == "admin").first()
    user.username = "oliveirabqx1717"  # como a migração v4 -> v5 nomeava
    db.commit()
    reset_admin_password(db, "admin", "nova-senha-456")
    db.close()
    r = client.post("/api/admin/login", json={"username": "admin", "password": "nova-senha-456"})
    assert r.status_code == 200, r.text


# ---------- v6: fotos e orçamento por link ----------
def _os_com_valor(h, labor=150.0):
    r = client.post("/api/admin/os", headers=h, json={
        "customer_name": "Carla Souza", "customer_phone": "(47) 98888-0001",
        "device_type": "celular", "brand": "Motorola", "model": "G84",
        "problem": "Não carrega"})
    oid = r.json()["os_id"]
    if labor:
        client.patch(f"/api/admin/os/{oid}", headers=h, json={"status": "em_analise", "labor_price": labor})
    return oid


def test_orcamento_sem_valor_nao_gera_link():
    h = _login()
    oid = _os_com_valor(h, labor=0)
    r = client.post(f"/api/admin/os/{oid}/budget-link", headers=h, json={"send_whatsapp": False})
    assert r.status_code == 400


def test_cliente_aprova_orcamento_pelo_link():
    h = _login()
    oid = _os_com_valor(h)
    r = client.post(f"/api/admin/os/{oid}/budget-link", headers=h, json={"send_whatsapp": False})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "aguardando_aprovacao"
    token = r.json()["budget_url"].rsplit("/", 1)[1]
    pub = client.get(f"/api/budget/{token}")
    assert pub.status_code == 200
    assert pub.json()["total"] == 150.0 and pub.json()["can_decide"] is True
    assert "98888" not in pub.text  # telefone não vaza no link
    r = client.post(f"/api/budget/{token}/decision", json={"approve": True})
    assert r.json()["status"] == "aprovado"
    assert client.get(f"/api/admin/os/{oid}", headers=h).json()["status"] == "aprovado"
    # não dá para responder duas vezes
    assert client.post(f"/api/budget/{token}/decision", json={"approve": False}).status_code == 409


def test_cliente_recusa_orcamento_cancela_os():
    h = _login()
    oid = _os_com_valor(h)
    token = client.post(f"/api/admin/os/{oid}/budget-link", headers=h,
                        json={"send_whatsapp": False}).json()["budget_url"].rsplit("/", 1)[1]
    r = client.post(f"/api/budget/{token}/decision", json={"approve": False, "note": "caro"})
    assert r.json()["status"] == "cancelado"


def test_link_de_orcamento_invalido():
    assert client.get("/api/budget/nao-existe-esse-link-123").status_code == 404
    assert client.get("/api/budget/").status_code in (404, 405)


def test_fotos_da_os_adicionar_e_remover():
    h = _login()
    oid = _os_com_valor(h, labor=0)
    files = [("photos", ("a.jpg", b"\xff\xd8fake", "image/jpeg")),
             ("photos", ("b.png", b"\x89PNGfake", "image/png"))]
    r = client.post(f"/api/admin/os/{oid}/photos", headers=h, files=files)
    assert r.status_code == 200, r.text
    photos = r.json()["photos"]
    assert len(photos) == 2
    r = client.delete(f"/api/admin/os/{oid}/photos", headers=h, params={"path": photos[0]})
    assert r.json()["photos"] == photos[1:]
    bad = client.post(f"/api/admin/os/{oid}/photos", headers=h,
                      files=[("photos", ("x.exe", b"MZ", "application/octet-stream"))])
    assert bad.status_code == 400
    assert client.post(f"/api/admin/os/{oid}/photos", files=files).status_code == 401
