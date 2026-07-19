"""
ElectroMart - business logic layer.

UI modules (customer.py / admin.py) call into this layer only; they never
touch a SQLAlchemy session directly. That keeps persistence swappable and
lets the pricing/discount logic be unit-tested independent of NiceGUI.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import func

from database import get_session
from models import Customer, Order, OrderItem, Product

# ---------------------------------------------------------------- discounts
# Checked high -> low; the first tier the quantity qualifies for wins.
DISCOUNT_TIERS = [
    (2, 10.0),   # 2 or more units of a product -> 10% off
    (1, 5.0),    # 1 or more units -> 5% off
]


def discount_for_quantity(quantity: int) -> float:
    for min_qty, pct in DISCOUNT_TIERS:
        if quantity >= min_qty:
            return pct
    return 0.0


@dataclass
class PriceBreakdown:
    unit_price: float
    quantity: int
    original_total: float
    quantity_discount_pct: float
    final_total: float
    savings: float


def price_breakdown(unit_price: float, original_price: float, quantity: int) -> PriceBreakdown:
    quantity = max(1, quantity)
    original_total = round(original_price * quantity, 2)
    discount_pct = discount_for_quantity(quantity)
    subtotal_after_product_discount = unit_price * quantity
    final_total = round(subtotal_after_product_discount * (1 - discount_pct / 100), 2)
    savings = round(original_total - final_total, 2)
    return PriceBreakdown(
        unit_price=unit_price,
        quantity=quantity,
        original_total=original_total,
        quantity_discount_pct=discount_pct,
        final_total=final_total,
        savings=savings,
    )


# ---------------------------------------------------------------- catalogue
def list_categories() -> list[str]:
    session = get_session()
    try:
        rows = session.query(Product.category).distinct().order_by(Product.category).all()
        return [r[0] for r in rows]
    finally:
        session.close()


def list_products(search: str = "", category: str = "All") -> list[dict]:
    session = get_session()
    try:
        q = session.query(Product)
        if category and category != "All":
            q = q.filter(Product.category == category)
        if search:
            like = f"%{search.strip()}%"
            q = q.filter((Product.name.ilike(like)) | (Product.brand.ilike(like)))
        q = q.order_by(Product.is_flash_sale.desc(), Product.is_trending.desc(), Product.name)
        return [_product_to_dict(p) for p in q.all()]
    finally:
        session.close()


def get_product(product_id: int) -> Optional[dict]:
    session = get_session()
    try:
        p = session.get(Product, product_id)
        return _product_to_dict(p) if p else None
    finally:
        session.close()


def _product_to_dict(p: Product) -> dict:
    return {
        "id": p.id,
        "name": p.name,
        "brand": p.brand,
        "category": p.category,
        "image_url": p.image_url,
        "price": p.price,
        "original_price": p.original_price,
        "cost_price": p.cost_price,
        "stock": p.stock,
        "rating": p.rating,
        "is_flash_sale": p.is_flash_sale,
        "is_trending": p.is_trending,
        "discount_percent": p.discount_percent,
    }


# ---------------------------------------------------------------- admin CRUD
def update_product(product_id: int, price: float, stock: int,
                    original_price: Optional[float] = None) -> None:
    if price < 0 or stock < 0:
        raise ValueError("Price and stock must be zero or positive")
    session = get_session()
    try:
        p = session.get(Product, product_id)
        if not p:
            raise ValueError(f"Product {product_id} not found")
        p.price = price
        p.stock = stock
        if original_price is not None:
            p.original_price = original_price
        session.commit()
    finally:
        session.close()


# ---------------------------------------------------------------- orders
def place_order(product_id: int, quantity: int, customer_id: Optional[int] = None) -> dict:
    session = get_session()
    try:
        p = session.get(Product, product_id)
        if not p:
            raise ValueError("Product not found")
        if quantity < 1:
            raise ValueError("Quantity must be at least 1")
        if p.stock < quantity:
            raise ValueError(f"Only {p.stock} unit(s) of {p.name} left in stock")

        breakdown = price_breakdown(p.price, p.original_price, quantity)

        order = Order(
            customer_id=customer_id,
            total_amount=breakdown.final_total,
            total_savings=breakdown.savings,
            created_at=datetime.utcnow(),
        )
        session.add(order)
        session.flush()

        session.add(OrderItem(
            order_id=order.id,
            product_id=p.id,
            quantity=quantity,
            unit_price=p.price,
            discount_percent=breakdown.quantity_discount_pct,
            subtotal=breakdown.final_total,
        ))

        p.stock -= quantity
        session.commit()

        return {
            "order_id": order.id,
            "product_name": p.name,
            "quantity": quantity,
            "final_total": breakdown.final_total,
            "savings": breakdown.savings,
        }
    finally:
        session.close()


# ---------------------------------------------------------------- dashboard
def dashboard_summary() -> dict:
    session = get_session()
    try:
        total_revenue = session.query(func.coalesce(func.sum(Order.total_amount), 0.0)).scalar()
        total_orders = session.query(func.count(Order.id)).scalar()
        inventory_value = session.query(
            func.coalesce(func.sum(Product.price * Product.stock), 0.0)
        ).scalar()
        product_count = session.query(func.count(Product.id)).scalar()
        customer_count = session.query(func.count(Customer.id)).scalar()
        low_stock_count = session.query(func.count(Product.id)).filter(Product.stock <= 5).scalar()
        return {
            "total_revenue": round(total_revenue or 0, 2),
            "total_orders": total_orders or 0,
            "inventory_value": round(inventory_value or 0, 2),
            "product_count": product_count or 0,
            "customer_count": customer_count or 0,
            "low_stock_count": low_stock_count or 0,
        }
    finally:
        session.close()


def revenue_last_n_days(n: int = 30) -> list[dict]:
    session = get_session()
    try:
        since = datetime.utcnow() - timedelta(days=n)
        rows = (
            session.query(
                func.date(Order.created_at).label("day"),
                func.sum(Order.total_amount).label("revenue"),
            )
            .filter(Order.created_at >= since)
            .group_by(func.date(Order.created_at))
            .order_by(func.date(Order.created_at))
            .all()
        )
        return [{"day": r.day, "revenue": round(r.revenue or 0, 2)} for r in rows]
    finally:
        session.close()


def sales_by_category() -> list[dict]:
    session = get_session()
    try:
        rows = (
            session.query(
                Product.category.label("category"),
                func.sum(OrderItem.subtotal).label("revenue"),
            )
            .join(OrderItem, OrderItem.product_id == Product.id)
            .group_by(Product.category)
            .order_by(func.sum(OrderItem.subtotal).desc())
            .all()
        )
        return [{"category": r.category, "revenue": round(r.revenue or 0, 2)} for r in rows]
    finally:
        session.close()


def all_products_for_admin() -> list[dict]:
    return list_products()
