from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from .models import ProductStatus, QuoteStatus


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Auth ---------------------------------------------------------------

class UserCreate(BaseModel):
    email: EmailStr
    company_name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=8, max_length=128)


class UserOut(ORM):
    id: int
    email: EmailStr
    company_name: str
    is_admin: bool
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# --- Products -----------------------------------------------------------

class ProductBase(BaseModel):
    ean_gtin: str = Field(min_length=8, max_length=50)
    brand: str
    category: str
    sub_category: str | None = None
    description: str
    specifications: dict = Field(default_factory=dict)
    images: list[str] = Field(default_factory=list)
    wholesale_price: Decimal = Field(gt=0, decimal_places=2)
    retail_price: Decimal = Field(gt=0, decimal_places=2)
    cost_basis: Decimal | None = Field(default=None, ge=0, decimal_places=2)
    location_id: str | None = None
    confidence_score: float = Field(default=1.0, ge=0, le=1)
    source_type: str | None = None
    weight_kg: float | None = Field(default=None, ge=0)
    dimensions: dict | None = None
    shipping_class: str | None = None


class ProductCreate(ProductBase):
    stock_level: int = Field(default=0, ge=0)


class ProductUpdate(BaseModel):
    """Partial update: only the fields sent are changed."""

    brand: str | None = None
    category: str | None = None
    sub_category: str | None = None
    description: str | None = None
    specifications: dict | None = None
    images: list[str] | None = None
    wholesale_price: Decimal | None = Field(default=None, gt=0, decimal_places=2)
    retail_price: Decimal | None = Field(default=None, gt=0, decimal_places=2)
    status: ProductStatus | None = None


class ProductOut(ORM, ProductBase):
    id: int
    stock_level: int
    status: ProductStatus
    last_updated: datetime


class ProductPage(BaseModel):
    items: list[ProductOut]
    total: int
    limit: int
    offset: int


class StockUpdate(BaseModel):
    """Set an absolute level, or adjust by a delta (e.g. -3 after a sale)."""

    stock_level: int | None = Field(default=None, ge=0)
    delta: int | None = None


# --- Quotes -------------------------------------------------------------

class QuoteCreate(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)
    notes: str | None = Field(default=None, max_length=2000)


class QuoteOut(ORM):
    id: int
    customer_id: int
    product_id: int
    quantity: int
    unit_price: Decimal
    total: Decimal
    status: QuoteStatus
    notes: str | None
    created_at: datetime
    expires_at: datetime


class QuoteStatusUpdate(BaseModel):
    status: QuoteStatus
