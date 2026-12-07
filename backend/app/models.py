"""SQLAlchemy models: Category, Product, Customer, ServiceOrder, OSHistory,
Order, Sale, Notification, AdminUser."""
import enum
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Enum, ForeignKey, Integer, JSON, String, Text, Float, Boolean
from sqlalchemy.orm import relationship

from .database import Base


def now():
    return datetime.now(timezone.utc)


class ProductStatus(str, enum.Enum):
    IN_STOCK = "in_stock"
    OUT_OF_STOCK = "out_of_stock"
    CONSULTAR = "consultar"


class OSStatus(str, enum.Enum):
    RECEBIDO = "recebido"
    EM_ANALISE = "em_analise"
    AGUARDANDO_APROVACAO = "aguardando_aprovacao"
    APROVADO = "aprovado"
    AGUARDANDO_PECA = "aguardando_peca"
    EM_REPARO = "em_reparo"
    PRONTO = "pronto"
    ENTREGUE = "entregue"
    CANCELADO = "cancelado"


OS_LABELS = {
    "recebido": "Recebido",
    "em_analise": "Em análise",
    "aguardando_aprovacao": "Aguardando aprovação",
    "aprovado": "Aprovado",
    "aguardando_peca": "Aguardando peça",
    "em_reparo": "Em reparo",
    "pronto": "Pronto para retirada",
    "entregue": "Entregue",
    "cancelado": "Cancelado",
}

# Ordered timeline for the public tracker (cancelado is shown separately).
OS_TIMELINE = ["recebido", "em_analise", "aguardando_aprovacao", "aprovado",
               "em_reparo", "pronto", "entregue"]


class Category(Base):
    """Top-level category (parent_id NULL) or subcategory (parent_id set).

    Seeded taxonomy (v2):
      Games > Jogos, Acessórios, Controles, Consoles
      Celulares > Novos, Seminovos, Carregadores
      PC Gamer > Computadores, Acessórios
      Áudio > Caixas de som, Fones, Outros
    """
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(80), nullable=False)
    slug = Column(String(80), unique=True, index=True, nullable=False)
    parent_id = Column(Integer, ForeignKey("categories.id"), nullable=True, index=True)
    sort_order = Column(Integer, default=0)
    created_at = Column(DateTime, default=now)
    parent = relationship("Category", remote_side=[id], backref="children")


class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    slug = Column(String(255), unique=True, index=True, nullable=False)
    # category: top-level slug (games, celulares, pc-gamer, audio) — kept for
    # backward compatibility with v1 clients. subcategory: subcategory slug.
    category = Column(String(80), nullable=False, index=True)
    subcategory = Column(String(80), default="", index=True)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    price = Column(Float, nullable=True)  # None = consultar
    old_price = Column(Float, nullable=True)
    stock = Column(Integer, default=1)
    status = Column(String(30), default=ProductStatus.IN_STOCK.value)
    description = Column(Text, default="")
    specs = Column(JSON, default=dict)
    warranty_months = Column(Integer, nullable=True)
    image_url = Column(String(500), default="")
    featured = Column(Boolean, default=False)
    created_at = Column(DateTime, default=now)
    updated_at = Column(DateTime, default=now, onupdate=now)


class Customer(Base):
    __tablename__ = "customers"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    phone = Column(String(40), nullable=False, index=True)  # digits only, ex: 5547991794545
    whatsapp = Column(String(40), default="")
    email = Column(String(255), default="")
    cpf = Column(String(20), default="")
    address = Column(Text, default="")
    created_at = Column(DateTime, default=now)
    updated_at = Column(DateTime, default=now, onupdate=now)
    orders = relationship("ServiceOrder", back_populates="customer")


class ServiceOrder(Base):
    __tablename__ = "service_orders"
    id = Column(Integer, primary_key=True, index=True)
    protocol = Column(String(30), unique=True, index=True, nullable=False)  # OG-2026-0001
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    device_type = Column(String(40), nullable=False)  # celular, console, computador, outro
    brand = Column(String(80), default="")
    model = Column(String(255), default="")
    serial_imei = Column(String(100), default="")
    problem = Column(Text, nullable=False)
    diagnosis = Column(Text, default="")
    status = Column(String(30), default=OSStatus.RECEBIDO.value, index=True)
    price_estimate = Column(Float, nullable=True)
    price_final = Column(Float, nullable=True)  # total calculado (serviços + peças + mão de obra - desconto)
    # v4: OS completa (celular, console ou computador)
    technician = Column(String(255), default="")  # técnico responsável
    checklist = Column(JSON, default=dict)  # estado físico na entrada: tela, traseira, botões, bateria, acessórios, observações
    labor_price = Column(Float, default=0)  # valor da mão de obra
    discount = Column(Float, default=0)  # desconto em R$
    warranty_days = Column(Integer, default=90)  # garantia do serviço em dias
    paid = Column(Boolean, default=False)  # cliente pagou?
    payment_method = Column(String(40), default="")  # dinheiro | pix | cartao_debito | cartao_credito
    photos = Column(JSON, default=list)  # list of /uploads/os/{protocol}/file.jpg
    approval_token = Column(String(64), default="", index=True)  # v6: link público do orçamento
    created_by = Column(String(30), default="loja")  # loja | agente_muse | site
    notes = Column(Text, default="")  # internal comments (never shown publicly)
    created_at = Column(DateTime, default=now)
    updated_at = Column(DateTime, default=now, onupdate=now)
    customer = relationship("Customer", back_populates="orders")
    notifications = relationship("Notification", back_populates="service_order")
    history = relationship("OSHistory", back_populates="service_order",
                           order_by="OSHistory.created_at")


class OSHistory(Base):
    """Status timeline for a service order (v2). One row per transition,
    plus the initial 'recebido' row created with the OS."""
    __tablename__ = "os_history"
    id = Column(Integer, primary_key=True, index=True)
    os_id = Column(Integer, ForeignKey("service_orders.id"), nullable=False, index=True)
    from_status = Column(String(30), default="")
    to_status = Column(String(30), nullable=False)
    note = Column(Text, default="")
    created_by = Column(String(80), default="")  # admin e-mail or "agente_muse"
    created_at = Column(DateTime, default=now)
    service_order = relationship("ServiceOrder", back_populates="history")


class Order(Base):
    """Online sale (Mercado Pago or WhatsApp reservation)."""
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    customer_name = Column(String(255), default="")
    customer_phone = Column(String(40), default="")
    qty = Column(Integer, default=1)
    total = Column(Float, nullable=False)
    payment_method = Column(String(40), nullable=False)  # mercado_pago | whatsapp_reserva
    mp_preference_id = Column(String(255), default="")
    mp_payment_id = Column(String(255), default="")
    status = Column(String(30), default="pendente")  # pendente, pago, reservado, cancelado
    created_at = Column(DateTime, default=now)
    updated_at = Column(DateTime, default=now, onupdate=now)
    product = relationship("Product")


class Sale(Base):
    """Counter (physical store) sale — v2 sales module.

    items: [{product_id, name, qty, unit_price}] — product snapshot kept so
    the sale survives later product edits/deletes.
    channel: fisica | online (online sales are also mirrored here when they
    are confirmed; the raw Order rows remain the source for MP/webhook).
    payment_method: dinheiro | pix | cartao | mercado_pago
    status: pendente | pago | cancelado | entregue
    """
    __tablename__ = "sales"
    id = Column(Integer, primary_key=True, index=True)
    channel = Column(String(20), default="fisica", index=True)
    items = Column(JSON, default=list)
    total = Column(Float, nullable=False, default=0)
    payment_method = Column(String(40), default="dinheiro")
    status = Column(String(30), default="pago", index=True)
    customer_name = Column(String(255), default="")
    customer_phone = Column(String(40), default="")
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=True)
    created_at = Column(DateTime, default=now)
    updated_at = Column(DateTime, default=now, onupdate=now)


class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True, index=True)
    os_id = Column(Integer, ForeignKey("service_orders.id"), nullable=True)
    type = Column(String(40), nullable=False)  # os_aberta | os_pronta
    channel = Column(String(20), default="whatsapp")
    recipient = Column(String(40), default="")
    status = Column(String(20), default="pending")  # pending | sent | failed
    payload = Column(Text, default="")
    error = Column(Text, default="")
    created_at = Column(DateTime, default=now)
    service_order = relationship("ServiceOrder", back_populates="notifications")


class AdminUser(Base):
    """Usuário do painel da loja (v5: login por usuário, não por e-mail).

    username é único e obrigatório; email é opcional (contato do usuário).
    is_admin: só admins gerenciam outros usuários e as configurações da loja.
    active: False = acesso bloqueado (login recusado). O usuário `admin`
    inicial não pode ser desativado nem excluído.
    """
    __tablename__ = "admin_users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(80), unique=True, index=True, nullable=True)
    email = Column(String(255), unique=True, index=True, nullable=True)
    password_hash = Column(String(255), nullable=False)  # pbkdf2: salt$hash
    name = Column(String(255), default="Admin")
    is_admin = Column(Boolean, default=True)
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=now)


class StoreSettings(Base):
    """Dados da loja (v5) — uma única linha (id=1), editável no admin (aba Loja).

    O site público e a impressão da OS leem daqui (GET /api/store-settings),
    em vez de valores fixos no código. whatsapp_number: só dígitos, com
    código do país (ex.: 5547991794545) — usado nos links wa.me.
    """
    __tablename__ = "store_settings"
    id = Column(Integer, primary_key=True)  # sempre 1
    name = Column(String(255), default="Oliveira Games e Telefonia")
    whatsapp_number = Column(String(40), default="5547991794545")
    whatsapp_display = Column(String(40), default="(47) 99179-4545")
    email = Column(String(255), default="oliveirabqx1717@gmail.com")
    address = Column(String(500), default="Travessa Guilherme Krieger Júnior, nº 20, sala 2 – Centro I, Brusque/SC")
    cep = Column(String(40), default="CEP 88350-010")
    reference = Column(String(255), default="Próximo à Lemus Calçados")
    hours = Column(String(500), default="Seg–sex 08–18h · Sáb 08–15h · Dom e feriados fechado")
    instagram = Column(String(80), default="@oliveirabqx")
    instagram_url = Column(String(500), default="https://www.instagram.com/oliveirabqx/")
    facebook_url = Column(String(500), default="https://www.facebook.com/profile.php?id=100043805220273")
    cnpj = Column(String(40), default="")
    welcome_message = Column(Text, default="")
    since = Column(String(40), default="Desde 2012")
    updated_at = Column(DateTime, default=now, onupdate=now)


class TacDevice(Base):
    """One TAC (first 8 digits of an IMEI) -> device identity (v3, offline).

    Sources: Osmocom TAC Database (CC-BY-SA 3.0, priority on conflicts) and
    MoazEb tac-database (MIT). Populated from backend/data/tac_seed.csv on
    startup (seed) and fully via scripts/import_tac.py (admin import).
    """
    __tablename__ = "tac_devices"
    tac = Column(String(8), primary_key=True, index=True)  # 8 digits
    brand = Column(String(80), nullable=False, index=True)
    model = Column(String(255), nullable=False, default="")
    specs = Column(String(500), default="")
    source = Column(String(20), nullable=False, default="osmocom")  # osmocom | moazeb | fourzerotwo
    updated_at = Column(DateTime, default=now, onupdate=now)


class BudgetRequest(Base):
    """Pedido de orçamento feito pelo site público (v3).

    NÃO é uma OS: o cliente não abre OS. A loja avalia o pedido e, se o
    cliente trouxer o aparelho, abre a OS (admin/agente) e envia o protocolo.
    """
    __tablename__ = "budget_requests"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    phone = Column(String(40), nullable=False, index=True)
    device_type = Column(String(40), default="celular")  # celular | console | computador | outro
    brand = Column(String(80), default="")
    model = Column(String(255), default="")
    problem = Column(Text, default="")
    status = Column(String(30), default="novo", index=True)  # novo | respondido | convertido | arquivado
    created_at = Column(DateTime, default=now)
    updated_at = Column(DateTime, default=now, onupdate=now)


class Service(Base):
    """Serviço fixo da tabela de preços (v4) — ex.: troca de bateria.

    device_type: celular | console | computador | outros (qual aparelho atende).
    O preço é o valor de referência; na OS o valor pode ser ajustado (o item
    da OS guarda um snapshot do nome/preço, então a tabela pode mudar sem
    alterar OS antigas).
    """
    __tablename__ = "services"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    device_type = Column(String(40), nullable=False, default="celular", index=True)
    price = Column(Float, nullable=False, default=0)
    active = Column(Boolean, default=True, index=True)
    created_at = Column(DateTime, default=now)
    updated_at = Column(DateTime, default=now, onupdate=now)


class OSServiceItem(Base):
    """Serviço do catálogo aplicado a uma OS (v4). Snapshot de nome/preço."""
    __tablename__ = "os_service_items"
    id = Column(Integer, primary_key=True, index=True)
    os_id = Column(Integer, ForeignKey("service_orders.id"), nullable=False, index=True)
    service_id = Column(Integer, ForeignKey("services.id"), nullable=True)
    name = Column(String(255), nullable=False)
    price = Column(Float, nullable=False, default=0)
    created_at = Column(DateTime, default=now)
    service_order = relationship("ServiceOrder", backref="service_items")


class OSPartItem(Base):
    """Peça utilizada numa OS (v4) — produto do estoque.

    A baixa de estoque acontece quando a OS é marcada como entregue.
    Snapshot de nome/preço unitário para a OS não mudar se o produto mudar.
    """
    __tablename__ = "os_part_items"
    id = Column(Integer, primary_key=True, index=True)
    os_id = Column(Integer, ForeignKey("service_orders.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    name = Column(String(255), nullable=False)
    qty = Column(Integer, nullable=False, default=1)
    unit_price = Column(Float, nullable=False, default=0)
    created_at = Column(DateTime, default=now)
    service_order = relationship("ServiceOrder", backref="part_items")
    product = relationship("Product")


class CashEntry(Base):
    """Lançamento de caixa (v4): entrada ou saída.

    origin: os (OS entregue e paga), venda (venda paga/entregue) ou manual.
    origin_id: id da OS ou da venda (None quando manual).
    method: dinheiro | pix | cartao_debito | cartao_credito | mercado_pago.
    """
    __tablename__ = "cash_entries"
    id = Column(Integer, primary_key=True, index=True)
    kind = Column(String(10), nullable=False, index=True)  # entrada | saida
    origin = Column(String(20), nullable=False, default="manual", index=True)
    origin_id = Column(Integer, nullable=True)
    amount = Column(Float, nullable=False)
    method = Column(String(40), default="dinheiro", index=True)
    description = Column(String(500), default="")
    created_at = Column(DateTime, default=now)
    created_by = Column(String(255), default="")


class PrinterSettings(Base):
    """Configuração da impressora térmica (v4) — uma única linha (id=1).

    A impressão real no navegador é via window.print com layout 80mm.
    A impressão direta ESC/POS bruta exige o QZ Tray no PC da loja
    (ver docs/impressora-termica.md); qz_host/qz_port guardam o endereço
    dele. Sem QZ Tray, o sistema imprime pela tela de impressão do navegador.
    """
    __tablename__ = "printer_settings"
    id = Column(Integer, primary_key=True)  # sempre 1
    name = Column(String(255), default="Impressora térmica")
    width_mm = Column(Integer, default=80)
    auto_print = Column(Boolean, default=False)  # imprimir automaticamente ao criar OS
    copies = Column(Integer, default=2)  # via do cliente + via da assistência
    qz_host = Column(String(255), default="localhost")
    qz_port = Column(Integer, default=8181)
    updated_at = Column(DateTime, default=now, onupdate=now)
