"""Seed products — real items from the current Wix site (Dec 2026).
price=None means 'consultar' on the storefront. Run: python -m app.seed
"""
from .database import SessionLocal, engine, Base
from .models import Product

# (name, category, price, old_price, status, description, warranty_months, featured)
PRODUCTS = [
    ("PS4 Slim 500GB + 15 jogos + 2 controles", "console", 1899.00, None, "in_stock", "PS4 Slim 500GB com 15 jogos e 2 controles. Seminovo revisado.", 3, True),
    ("PS4 Slim + 2 controles novos + 4 jogos", "console", None, None, "in_stock", "PS4 Slim com 2 controles novos e 4 jogos.", 3, True),
    ("PS4 Fat Uncharted — firmware modificado", "console", None, None, "in_stock", "PS4 Fat edição Uncharted com firmware modificado.", 3, False),
    ("PS4 Pro Spider-Man", "console", None, None, "in_stock", "PS4 Pro edição Spider-Man.", 3, False),
    ("PS3 Super Slim", "console", None, None, "in_stock", "PlayStation 3 Super Slim.", 3, False),
    ("PS2 + 2 controles (OPL)", "console", None, None, "in_stock", "PlayStation 2 com 2 controles e OPL.", 3, False),
    ("PS2 Fat Silver Prestige", "console", None, None, "in_stock", "PlayStation 2 Fat Silver Prestige.", 3, False),
    ("PS5 Slim — firmware modificada", "console", None, None, "in_stock", "PS5 Slim com firmware modificada.", 3, True),
    ("PS5 Slim — placa GTA 6", "console", None, None, "in_stock", "PS5 Slim com placa temática GTA 6. Garantia de 1 ano.", 12, True),
    ("PS5 Slim CFI-2114", "console", None, None, "in_stock", "PS5 Slim modelo CFI-2114.", 12, False),
    ("PS5 Slim 30 Anos", "console", None, None, "in_stock", "PS5 Slim edição comemorativa 30 Anos.", 12, False),
    ("PlayStation Portal 30 Anos", "console", None, None, "in_stock", "PlayStation Portal edição 30 Anos.", 12, False),
    ("GTA VI — PS5", "jogo", None, None, "in_stock", "GTA VI para PS5. Consulte disponibilidade e pré-venda.", None, True),
    ("Xbox 360 500GB — 144 jogos", "console", None, None, "in_stock", "Xbox 360 500GB com 144 jogos.", 3, False),
    ("Xbox Series S", "console", None, None, "out_of_stock", "Xbox Series S. No momento sem estoque — consulte.", 3, False),
    ("Xbox One S", "console", None, None, "out_of_stock", "Xbox One S. No momento sem estoque — consulte.", 3, False),
    ("Controle Xbox Series S — Shock Blue", "acessorio", None, None, "in_stock", "Controle sem fio Xbox Series S, cor Shock Blue.", 3, False),
    ("Controle PS4", "acessorio", None, None, "in_stock", "Controle DualShock 4 para PS4.", 3, False),
    ("Nintendo Switch Lite — desbloqueado", "console", None, None, "in_stock", "Nintendo Switch Lite desbloqueado.", 3, False),
    ("Nintendo Switch OLED", "console", None, None, "in_stock", "Nintendo Switch OLED.", 3, False),
    ("Nintendo 64", "console", None, None, "in_stock", "Nintendo 64 clássico.", 3, False),
    ("JBL PartyBox Club 120", "audio", None, None, "in_stock", "Caixa de som JBL PartyBox Club 120.", None, False),
    ("JBL Boombox 3", "audio", None, None, "in_stock", "Caixa de som JBL Boombox 3.", None, False),
    ("Power bank por indução 5000mAh", "acessorio", 79.99, None, "in_stock", "Power bank com carregamento por indução, 5000mAh.", None, False),
    ("Fone i12 TWS", "acessorio", 59.99, None, "in_stock", "Fone de ouvido Bluetooth i12 TWS.", None, False),
    ("Fire TV Stick HD", "acessorio", None, None, "in_stock", "Amazon Fire TV Stick HD.", None, False),
    ("PC Gamer RX 550 4GB", "pc", 2499.99, None, "in_stock", "PC Gamer com RX 550 4GB. Setup completo (com periféricos) por R$ 3.599,99 — consulte.", None, True),
    ("PC Gamer i3-12100F + RX 5500 XT 8GB", "pc", 3599.99, None, "in_stock", "i3-12100F, RX 5500 XT 8GB, 16GB RAM, SSD 240GB + HD 1TB.", None, True),
    ("PC Gamer RTX 3090", "pc", None, None, "in_stock", "PC Gamer com RTX 3090. Consulte a configuração completa.", None, False),
    ("Realme C61", "celular", 699.99, None, "in_stock", "Smartphone Realme C61.", None, False),
    ("POCO C85", "celular", 799.99, None, "out_of_stock", "POCO C85. No momento sem estoque — consulte.", None, False),
    ("POCO X8 Pro", "celular", 2999.99, 3499.99, "in_stock", "POCO X8 Pro. De R$ 3.499,99 por R$ 2.999,99.", None, True),
    ("iPhone 8 Plus", "celular", 799.99, None, "out_of_stock", "iPhone 8 Plus seminovo. No momento sem estoque.", 12, False),
    ("iPhone 11", "celular", 1099.99, None, "in_stock", "iPhone 11 seminovo.", 12, False),
    ("iPhone XS Branco Pérola", "celular", 799.99, None, "in_stock", "iPhone XS Branco Pérola, seminovo.", 12, False),
    ("iPhone 12 PRODUCT RED", "celular", 1199.99, None, "in_stock", "iPhone 12 PRODUCT RED, seminovo.", 12, False),
    ("iPhone 15 Pro 256GB", "celular", 4199.99, None, "in_stock", "iPhone 15 Pro 256GB. Garantia de 6 meses.", 6, True),
]


def slugify(name: str) -> str:
    import re, unicodedata
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return s[:120]


def seed(db=None):
    db = db or SessionLocal()
    created = 0
    for name, cat, price, old, status, desc, warranty, featured in PRODUCTS:
        slug = slugify(name)
        if db.query(Product).filter(Product.slug == slug).first():
            continue
        db.add(Product(name=name, slug=slug, category=cat, price=price, old_price=old,
                       status=status, description=desc, warranty_months=warranty,
                       featured=featured, specs={}))
        created += 1
    db.commit()
    print(f"seed: {created} produtos criados ({len(PRODUCTS)} no catálogo)")
    return created


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    seed()
