"""Seed categories + products — real items from the current Wix site (Dec 2026).
price=None means 'consultar' on the storefront. Run: python -m app.seed

v2 taxonomy:
  Games > Jogos, Acessórios, Controles, Consoles
  Celulares > Novos, Seminovos, Carregadores
  PC Gamer > Computadores, Acessórios
  Áudio > Caixas de som, Fones, Outros
"""
from .database import SessionLocal, engine, Base
from .models import Category, Product, Service, TacDevice

# O seed TAC mora em backend/data/tac_seed.csv no repo. No Docker, o volume
# ./data:/app/backend/data esconde esse arquivo — o Dockerfile também o copia
# para backend/app/tac_seed.csv, que é o segundo caminho procurado.
TAC_SEED_CANDIDATES = [
    "backend/data/tac_seed.csv",
    "data/tac_seed.csv",
    "app/tac_seed.csv",
    "/app/backend/data/tac_seed.csv",
    "/app/backend/app/tac_seed.csv",
]

# (name, slug, parent_slug or None)
CATEGORIES = [
    ("Games", "games", None),
    ("Celulares", "celulares", None),
    ("PC Gamer", "pc-gamer", None),
    ("Áudio", "audio", None),
    ("Jogos", "jogos", "games"),
    ("Acessórios", "acessorios", "games"),
    ("Controles", "controles", "games"),
    ("Consoles", "consoles", "games"),
    ("Novos", "novos", "celulares"),
    ("Seminovos", "seminovos", "celulares"),
    ("Carregadores", "carregadores", "celulares"),
    ("Computadores", "computadores", "pc-gamer"),
    ("Acessórios", "acessorios-pc", "pc-gamer"),
    ("Caixas de som", "caixas-de-som", "audio"),
    ("Fones", "fones", "audio"),
    ("Outros", "outros-audio", "audio"),
]

# (name, category_slug, subcategory_slug, price, old_price, status,
#  description, warranty_months, featured)
PRODUCTS = [
    ("PS4 Slim 500GB + 15 jogos + 2 controles", "games", "consoles", 1899.00, None, "in_stock", "PS4 Slim 500GB com 15 jogos e 2 controles. Seminovo revisado.", 3, True),
    ("PS4 Slim + 2 controles novos + 4 jogos", "games", "consoles", None, None, "in_stock", "PS4 Slim com 2 controles novos e 4 jogos.", 3, True),
    ("PS4 Fat Uncharted — firmware modificado", "games", "consoles", None, None, "in_stock", "PS4 Fat edição Uncharted com firmware modificado.", 3, False),
    ("PS4 Pro Spider-Man", "games", "consoles", None, None, "in_stock", "PS4 Pro edição Spider-Man.", 3, False),
    ("PS3 Super Slim", "games", "consoles", None, None, "in_stock", "PlayStation 3 Super Slim.", 3, False),
    ("PS2 + 2 controles (OPL)", "games", "consoles", None, None, "in_stock", "PlayStation 2 com 2 controles e OPL.", 3, False),
    ("PS2 Fat Silver Prestige", "games", "consoles", None, None, "in_stock", "PlayStation 2 Fat Silver Prestige.", 3, False),
    ("PS5 Slim — firmware modificada", "games", "consoles", None, None, "in_stock", "PS5 Slim com firmware modificada.", 3, True),
    ("PS5 Slim — placa GTA 6", "games", "consoles", None, None, "in_stock", "PS5 Slim com placa temática GTA 6. Garantia de 1 ano.", 12, True),
    ("PS5 Slim CFI-2114", "games", "consoles", None, None, "in_stock", "PS5 Slim modelo CFI-2114.", 12, False),
    ("PS5 Slim 30 Anos", "games", "consoles", None, None, "in_stock", "PS5 Slim edição comemorativa 30 Anos.", 12, False),
    ("PlayStation Portal 30 Anos", "games", "consoles", None, None, "in_stock", "PlayStation Portal edição 30 Anos.", 12, False),
    ("GTA VI — PS5", "games", "jogos", None, None, "in_stock", "GTA VI para PS5. Pré-venda — consulte disponibilidade.", None, True),
    ("Xbox 360 500GB — 144 jogos", "games", "consoles", None, None, "in_stock", "Xbox 360 500GB com 144 jogos.", 3, False),
    ("Xbox Series S", "games", "consoles", None, None, "out_of_stock", "Xbox Series S. No momento sem estoque — consulte.", 3, False),
    ("Xbox One S", "games", "consoles", None, None, "out_of_stock", "Xbox One S. No momento sem estoque — consulte.", 3, False),
    ("Controle Xbox Series S — Shock Blue", "games", "controles", None, None, "in_stock", "Controle sem fio Xbox Series S, cor Shock Blue.", 3, False),
    ("Controle PS4", "games", "controles", None, None, "in_stock", "Controle DualShock 4 para PS4.", 3, False),
    ("Nintendo Switch Lite — desbloqueado", "games", "consoles", None, None, "in_stock", "Nintendo Switch Lite desbloqueado.", 3, False),
    ("Nintendo Switch OLED", "games", "consoles", None, None, "in_stock", "Nintendo Switch OLED.", 3, False),
    ("Nintendo 64", "games", "consoles", None, None, "in_stock", "Nintendo 64 clássico.", 3, False),
    ("JBL PartyBox Club 120", "audio", "caixas-de-som", None, None, "in_stock", "Caixa de som JBL PartyBox Club 120.", None, False),
    ("JBL Boombox 3", "audio", "caixas-de-som", None, None, "in_stock", "Caixa de som JBL Boombox 3.", None, False),
    ("Power bank por indução 5000mAh", "celulares", "carregadores", 79.99, None, "in_stock", "Power bank com carregamento por indução, 5000mAh.", None, False),
    ("Fone i12 TWS", "audio", "fones", 59.99, None, "in_stock", "Fone de ouvido Bluetooth i12 TWS.", None, False),
    ("Fire TV Stick HD", "audio", "outros-audio", None, None, "in_stock", "Amazon Fire TV Stick HD.", None, False),
    ("PC Gamer RX 550 4GB", "pc-gamer", "computadores", 2499.99, None, "in_stock", "PC Gamer com RX 550 4GB. Setup completo (com periféricos) por R$ 3.599,99 — consulte.", None, True),
    ("PC Gamer i3-12100F + RX 5500 XT 8GB", "pc-gamer", "computadores", 3599.99, None, "in_stock", "i3-12100F, RX 5500 XT 8GB, 16GB RAM, SSD 240GB + HD 1TB.", None, True),
    ("PC Gamer RTX 3090", "pc-gamer", "computadores", None, None, "in_stock", "PC Gamer com RTX 3090. Consulte a configuração completa.", None, False),
    ("Realme C61", "celulares", "seminovos", 699.99, None, "in_stock", "Smartphone Realme C61 seminovo, revisado.", None, False),
    ("POCO C85", "celulares", "seminovos", 799.99, None, "out_of_stock", "POCO C85. No momento sem estoque — consulte.", None, False),
    ("POCO X8 Pro", "celulares", "novos", 2999.99, 3499.99, "in_stock", "POCO X8 Pro novo. De R$ 3.499,99 por R$ 2.999,99.", None, True),
    ("iPhone 8 Plus", "celulares", "seminovos", 799.99, None, "out_of_stock", "iPhone 8 Plus seminovo. No momento sem estoque.", 12, False),
    ("iPhone 11", "celulares", "seminovos", 1099.99, None, "in_stock", "iPhone 11 seminovo.", 12, False),
    ("iPhone XS Branco Pérola", "celulares", "seminovos", 799.99, None, "in_stock", "iPhone XS Branco Pérola, seminovo.", 12, False),
    ("iPhone 12 PRODUCT RED", "celulares", "seminovos", 1199.99, None, "in_stock", "iPhone 12 PRODUCT RED, seminovo.", 12, False),
    ("iPhone 15 Pro 256GB", "celulares", "novos", 4199.99, None, "in_stock", "iPhone 15 Pro 256GB lacrado. Garantia de 6 meses.", 6, True),
]

# Legacy v1 category values -> v2 (category, subcategory). Used to migrate
# products created under v1 (console/celular/pc/jogo/acessorio/audio).
LEGACY_MAP = {
    "console": ("games", "consoles"),
    "celular": ("celulares", "seminovos"),
    "pc": ("pc-gamer", "computadores"),
    "jogo": ("games", "jogos"),
    "acessorio": ("games", "acessorios"),
    "audio": ("audio", "outros-audio"),
}


def slugify(name: str) -> str:
    import re, unicodedata
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return s[:120]


def seed_categories(db) -> dict:
    """Create categories/subcategories if missing. Returns {slug: Category}."""
    by_slug = {c.slug: c for c in db.query(Category).all()}
    for name, slug, parent_slug in CATEGORIES:
        if slug in by_slug:
            continue
        parent = by_slug.get(parent_slug) if parent_slug else None
        cat = Category(name=name, slug=slug,
                       parent_id=parent.id if parent else None,
                       sort_order=len(by_slug))
        db.add(cat)
        db.flush()
        by_slug[slug] = cat
    db.commit()
    return by_slug


# (nome, tipo de aparelho, preço de exemplo em R$)
# Preços de exemplo — editáveis no admin (tabela de serviços). Não são preços
# de tabela oficial; a loja ajusta conforme o mercado.
SERVICES = [
    ("Troca de bateria", "celular", 149.90),
    ("Troca de conector de carga", "celular", 129.90),
    ("Troca de tela", "celular", 349.90),
    ("Troca de alto-falante", "celular", 99.90),
    ("Atualização / software", "celular", 59.90),
    ("Limpeza interna + troca de pasta térmica", "console", 199.90),
    ("Troca de leitor de disco", "console", 299.90),
    ("Troca de controle (reparo)", "console", 149.90),
    ("Troca de HD/SSD", "console", 249.90),
    ("Formatação + backup", "computador", 149.90),
    ("Troca de SSD", "computador", 199.90),
    ("Troca de memória RAM", "computador", 99.90),
    ("Limpeza interna", "computador", 119.90),
    ("Troca de fonte", "computador", 179.90),
]


def seed_services(db=None):
    """Cria a tabela de serviços fixos (v4) se estiver vazia."""
    db = db or SessionLocal()
    if db.query(Service).count() > 0:
        return 0
    for name, device_type, price in SERVICES:
        db.add(Service(name=name, device_type=device_type, price=price, active=True))
    db.commit()
    print(f"seed_services: {len(SERVICES)} serviços fixos criados")
    return len(SERVICES)


def seed_tac(db=None):
    """Carrega o seed TAC (backend/data/tac_seed.csv, ~4,8 mil TACs reais)
    quando a tabela tac_devices está vazia. A base completa (~290 mil)
    vem depois via scripts/import_tac.py (admin)."""
    import csv
    import os
    db = db or SessionLocal()
    if db.query(TacDevice).count() > 0:
        return 0
    path = next((p for p in TAC_SEED_CANDIDATES if os.path.exists(p)), None)
    if not path:
        print("seed_tac: tac_seed.csv não encontrado; base TAC vazia (importe pelo admin)")
        return 0
    created = 0
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            tac = (row.get("tac") or "").strip()
            if len(tac) != 8 or not tac.isdigit():
                continue
            db.add(TacDevice(tac=tac, brand=row.get("brand", "").strip(),
                             model=row.get("model", "").strip(),
                             specs=(row.get("specs") or "")[:500],
                             source=row.get("source", "moazeb").strip() or "moazeb"))
            created += 1
    db.commit()
    print(f"seed_tac: {created} TACs carregados de {path}")
    return created


# Dados reais da loja (v5) — semeados nas configurações da loja; tudo
# editável depois no admin (aba Loja). Nada aqui é segredo.
DEFAULT_STORE = {
    "name": "Oliveira Games e Telefonia",
    "whatsapp_number": "5547991794545",
    "whatsapp_display": "(47) 99179-4545",
    "email": "oliveirabqx1717@gmail.com",
    "address": "Travessa Guilherme Krieger Júnior, nº 20, sala 2 – Centro I, Brusque/SC",
    "cep": "CEP 88350-010",
    "reference": "Próximo à Lemus Calçados",
    "hours": "Seg–sex 08–18h · Sáb 08–15h · Dom e feriados fechado",
    "instagram": "@oliveirabqx",
    "instagram_url": "https://www.instagram.com/oliveirabqx/",
    "facebook_url": "https://www.facebook.com/profile.php?id=100043805220273",
    "cnpj": "",
    "welcome_message": "",
    "since": "Desde 2012",
}


def seed_store_settings(db=None):
    """Cria a linha única de configurações da loja (v5) se não existir.
    Nunca sobrescreve dados já editados pelo admin."""
    from .models import StoreSettings
    db = db or SessionLocal()
    if db.query(StoreSettings).first():
        return 0
    db.add(StoreSettings(id=1, **DEFAULT_STORE))
    db.commit()
    print("seed_store_settings: dados da loja criados (editáveis no admin > Loja)")
    return 1


def migrate_products_taxonomy(db, cats):
    """Reclassifica produtos antigos (v1) para a taxonomia v2, sem criar nada."""
    for p in db.query(Product).all():
        if p.category in LEGACY_MAP and p.subcategory in ("", None):
            cat, sub = LEGACY_MAP[p.category]
            p.category, p.subcategory = cat, sub
            p.category_id = cats[sub].id if sub in cats else cats[cat].id
    db.commit()


def seed_demo_products(db, cats) -> int:
    """Catálogo de demonstração (37 produtos do site Wix) — v5: SÓ quando
    SEED_DEMO=true. A instalação limpa (padrão) NÃO semeia produtos."""
    created = 0
    for name, cat, sub, price, old, status, desc, warranty, featured in PRODUCTS:
        slug = slugify(name)
        p = db.query(Product).filter(Product.slug == slug).first()
        if p:
            p.category, p.subcategory = cat, sub
            p.category_id = cats[sub].id if sub in cats else cats[cat].id
            continue
        db.add(Product(name=name, slug=slug, category=cat, subcategory=sub,
                       category_id=cats[sub].id if sub in cats else cats[cat].id,
                       price=price, old_price=old, status=status, description=desc,
                       warranty_months=warranty, featured=featured, specs={}))
        created += 1
    migrate_products_taxonomy(db, cats)
    db.commit()
    print(f"seed: {created} produtos criados ({len(PRODUCTS)} no catálogo)")
    return created


def seed(db=None):
    """Seed da instalação LIMPA (v5, padrão): taxonomia, serviços fixos de
    assistência, base TAC e dados da loja. Produtos, clientes, OS, vendas e
    caixa NÃO são semeados — a loja cadastra o que é dela. Para a
    demonstração com os 37 produtos do site antigo, SEED_DEMO=true."""
    import os
    db = db or SessionLocal()
    cats = seed_categories(db)
    created = 0
    if os.environ.get("SEED_DEMO", "").lower() == "true":
        created = seed_demo_products(db, cats)
    else:
        migrate_products_taxonomy(db, cats)
    seed_services(db)
    seed_tac(db)
    seed_store_settings(db)
    return created


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    seed()
    seed_tac()
