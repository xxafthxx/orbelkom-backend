from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_session
from ..models import Product, ProductStatus, Quote, QuoteStatus, User
from ..schemas import QuoteCreate, QuoteOut, QuoteStatusUpdate
from ..security import get_current_user, require_admin

router = APIRouter(prefix="/quotes", tags=["Quotes"])

QUOTE_VALID_DAYS = 30
# Volume discounts on the wholesale price: (minimum quantity, discount).
VOLUME_TIERS = [(500, Decimal("0.10")), (100, Decimal("0.05"))]


def unit_price_for(product: Product, quantity: int) -> Decimal:
    price = Decimal(product.wholesale_price)
    for min_qty, discount in VOLUME_TIERS:
        if quantity >= min_qty:
            return (price * (1 - discount)).quantize(Decimal("0.01"))
    return price


def to_out(quote: Quote) -> QuoteOut:
    return QuoteOut(
        id=quote.id,
        customer_id=quote.customer_id,
        product_id=quote.product_id,
        quantity=quote.quantity,
        unit_price=Decimal(quote.unit_price),
        total=(Decimal(quote.unit_price) * quote.quantity).quantize(Decimal("0.01")),
        status=quote.status,
        notes=quote.notes,
        created_at=quote.created_at,
        expires_at=quote.expires_at,
    )


@router.post("", response_model=QuoteOut, status_code=status.HTTP_201_CREATED)
async def create_quote(
    data: QuoteCreate, session: AsyncSession = Depends(get_session), user: User = Depends(get_current_user)
):
    """Request a quote. The price comes from the catalogue and volume tiers, never from the client."""
    product = await session.get(Product, data.product_id)
    if product is None or product.status == ProductStatus.discontinued:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product not available")
    if product.stock_level < data.quantity:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Only {product.stock_level} in stock")
    quote = Quote(
        customer_id=user.id,
        product_id=product.id,
        quantity=data.quantity,
        unit_price=unit_price_for(product, data.quantity),
        notes=data.notes,
        expires_at=datetime.now(timezone.utc) + timedelta(days=QUOTE_VALID_DAYS),
    )
    session.add(quote)
    await session.commit()
    await session.refresh(quote)
    return to_out(quote)


@router.get("", response_model=list[QuoteOut])
async def list_quotes(session: AsyncSession = Depends(get_session), user: User = Depends(get_current_user)):
    """Customers see their own quotes; admins see all of them."""
    stmt = select(Quote).order_by(Quote.created_at.desc())
    if not user.is_admin:
        stmt = stmt.where(Quote.customer_id == user.id)
    return [to_out(q) for q in await session.scalars(stmt)]


@router.patch("/{quote_id}/status", response_model=QuoteOut)
async def set_quote_status(
    quote_id: int,
    data: QuoteStatusUpdate,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(require_admin),
):
    """Accepting a quote reserves its stock."""
    quote = await session.get(Quote, quote_id)
    if quote is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Quote not found")
    if quote.status != QuoteStatus.pending:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Quote is already {quote.status.value}")
    if data.status == QuoteStatus.accepted:
        product = await session.get(Product, quote.product_id)
        if product.stock_level < quote.quantity:
            raise HTTPException(status.HTTP_409_CONFLICT, "Not enough stock left to accept this quote")
        product.stock_level -= quote.quantity
        if product.stock_level == 0:
            product.status = ProductStatus.out_of_stock
    quote.status = data.status
    await session.commit()
    await session.refresh(quote)
    return to_out(quote)
