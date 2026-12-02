"""SQLAlchemy models: Product, Customer, ServiceOrder, Order, Notification, AdminUser."""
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
    AGUARDANDO_PECA = "aguardando_peca"
    EM_REPARO = "em_reparo"
    PRONTO = "pronto"
    ENTREGUE = "entregue"
    CANCELADO = "cancelado"


OS_LABELS = {
    "recebido": "Recebido",
    "em_analise": "Em análise",
    "aguardando_peca": "Aguardando peça",
    "em_reparo": "Em reparo",
    "pronto": "Pronto para retirada",
    "entregue": "Entregue",
    "cancelado": "Cancelado",
}


class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    slug = Column(String(255), unique=True, index=True, nullable=False)
    category = Column(String(80), nullable=False, index=True)  # console, celular, pc, acessorio, audio, jogo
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
    price_final = Column(Float, nullable=True)
    photos = Column(JSON, default=list)  # list of /uploads/os/{protocol}/file.jpg
    created_by = Column(String(30), default="loja")  # loja | agente_muse | site
    notes = Column(Text, default="")
    created_at = Column(DateTime, default=now)
    updated_at = Column(DateTime, default=now, onupdate=now)
    customer = relationship("Customer", back_populates="orders")
    notifications = relationship("Notification", back_populates="service_order")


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
    __tablename__ = "admin_users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)  # pbkdf2: salt$hash
    name = Column(String(255), default="Admin")
    created_at = Column(DateTime, default=now)
