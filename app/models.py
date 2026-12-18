import enum
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Enum, Float, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ProductStatus(str, enum.Enum):
    active = "active"
    out_of_stock = "out_of_stock"
    discontinued = "discontinued"
    pending_review = "pending_review"


class QuoteStatus(str, enum.Enum):
    pending = "pending"
    accepted = "accepted"
    rejected = "rejected"
    expired = "expired"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    company_name: Mapped[str] = mapped_column(String(200))
    hashed_password: Mapped[str] = mapped_column(String(255))
    is_admin: Mapped[bool] = mapped_column(default=False)
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    quotes: Mapped[list["Quote"]] = relationship(back_populates="customer")


class Product(Base):
    """Catalogue item with inventory, pricing and data-quality fields."""

    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    ean_gtin: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    brand: Mapped[str] = mapped_column(String(100), index=True)
    category: Mapped[str] = mapped_column(String(100), index=True)
    sub_category: Mapped[str | None] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text)
    specifications: Mapped[dict] = mapped_column(JSON, default=dict)
    images: Mapped[list] = mapped_column(JSON, default=list)

    stock_level: Mapped[int] = mapped_column(Integer, default=0)
    wholesale_price: Mapped[float] = mapped_column(Numeric(12, 2))
    retail_price: Mapped[float] = mapped_column(Numeric(12, 2))
    cost_basis: Mapped[float | None] = mapped_column(Numeric(12, 2))
    location_id: Mapped[str | None] = mapped_column(String(50))

    confidence_score: Mapped[float] = mapped_column(Float, default=1.0)
    source_type: Mapped[str | None] = mapped_column(String(50))
    status: Mapped[ProductStatus] = mapped_column(Enum(ProductStatus), default=ProductStatus.active)

    weight_kg: Mapped[float | None] = mapped_column(Float)
    dimensions: Mapped[dict | None] = mapped_column(JSON)
    shipping_class: Mapped[str | None] = mapped_column(String(50))

    last_updated: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    quotes: Mapped[list["Quote"]] = relationship(back_populates="product")


class Quote(Base):
    """A wholesale customer's price request for a quantity of one product."""

    __tablename__ = "quotes"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[float] = mapped_column(Numeric(12, 2))
    status: Mapped[QuoteStatus] = mapped_column(Enum(QuoteStatus), default=QuoteStatus.pending)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    customer: Mapped[User] = relationship(back_populates="quotes")
    product: Mapped[Product] = relationship(back_populates="quotes")
