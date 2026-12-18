from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_session
from ..models import Product, ProductStatus, User
from ..schemas import ProductCreate, ProductOut, ProductPage, ProductUpdate, StockUpdate
from ..security import get_current_user, require_admin

router = APIRouter(prefix="/products", tags=["Products"])


async def get_product_or_404(product_id: int, session: AsyncSession) -> Product:
    product = await session.get(Product, product_id)
    if product is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product not found")
    return product


@router.get("", response_model=ProductPage)
async def list_products(
    q: str | None = Query(None, description="Search brand, description or EAN"),
    category: str | None = None,
    brand: str | None = None,
    min_price: Decimal | None = Query(None, ge=0),
    max_price: Decimal | None = Query(None, ge=0),
    status_: ProductStatus | None = Query(None, alias="status"),
    in_stock: bool | None = None,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session),
    _: User = Depends(get_current_user),
):
    """Filtered, paginated catalogue (wholesale prices are visible to signed-in customers only)."""
    stmt = select(Product)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Product.brand.ilike(like), Product.description.ilike(like), Product.ean_gtin == q))
    if category:
        stmt = stmt.where(Product.category == category)
    if brand:
        stmt = stmt.where(Product.brand == brand)
    if min_price is not None:
        stmt = stmt.where(Product.wholesale_price >= min_price)
    if max_price is not None:
        stmt = stmt.where(Product.wholesale_price <= max_price)
    if status_:
        stmt = stmt.where(Product.status == status_)
    if in_stock is not None:
        stmt = stmt.where(Product.stock_level > 0 if in_stock else Product.stock_level == 0)

    total = await session.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = await session.scalars(stmt.order_by(Product.last_updated.desc(), Product.id).limit(limit).offset(offset))
    return ProductPage(items=list(rows), total=total or 0, limit=limit, offset=offset)


@router.get("/{product_id}", response_model=ProductOut)
async def get_product(
    product_id: int, session: AsyncSession = Depends(get_session), _: User = Depends(get_current_user)
):
    return await get_product_or_404(product_id, session)


@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
async def create_product(
    data: ProductCreate, session: AsyncSession = Depends(get_session), _: User = Depends(require_admin)
):
    if await session.scalar(select(Product).where(Product.ean_gtin == data.ean_gtin)):
        raise HTTPException(status.HTTP_409_CONFLICT, "A product with this EAN/GTIN already exists")
    product = Product(**data.model_dump())
    if product.stock_level == 0:
        product.status = ProductStatus.out_of_stock
    session.add(product)
    await session.commit()
    await session.refresh(product)
    return product


@router.patch("/{product_id}", response_model=ProductOut)
async def update_product(
    product_id: int,
    data: ProductUpdate,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_admin),
):
    product = await get_product_or_404(product_id, session)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(product, field, value)
    await session.commit()
    await session.refresh(product)
    return product


@router.put("/{product_id}/stock", response_model=ProductOut, tags=["Stock"])
async def update_stock(
    product_id: int,
    data: StockUpdate,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_admin),
):
    """Set the stock level or adjust it by a delta. Status follows stock automatically."""
    if (data.stock_level is None) == (data.delta is None):
        raise HTTPException(422, "Send exactly one of stock_level or delta")
    product = await get_product_or_404(product_id, session)
    new_level = data.stock_level if data.stock_level is not None else product.stock_level + data.delta
    if new_level < 0:
        raise HTTPException(status.HTTP_409_CONFLICT, "Stock cannot go below zero")
    product.stock_level = new_level
    if product.status != ProductStatus.discontinued:
        product.status = ProductStatus.active if new_level > 0 else ProductStatus.out_of_stock
    await session.commit()
    await session.refresh(product)
    return product
