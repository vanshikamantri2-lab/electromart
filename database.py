"""
ElectroMart - database engine/session setup + demo data seeding.

Swap DATABASE_URL (via the ELECTROMART_DB_URL env var) for a Postgres/MySQL
URL in production. Every other file talks to SQLAlchemy sessions only via
get_session(), so nothing else needs to change to scale up.
"""
import os
import random
from datetime import datetime, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from models import Base, Customer, Order, OrderItem, Product

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "electromart.db")
DATABASE_URL = os.environ.get("ELECTROMART_DB_URL", f"sqlite:///{DB_PATH}")

_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=_connect_args, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_session() -> Session:
    """Return a fresh SQLAlchemy session. Callers are responsible for closing it
    (services.py always does this in a try/finally)."""
    return SessionLocal()


# ---------------------------------------------------------------- catalogue
CATEGORIES = [
    "Laptops", "Keyboards", "Mouse", "CPUs", "Monitors", "Pendrives",
    "SSDs", "Speakers", "Headphones", "Smartwatches", "Software Licenses",
    "Accessories", "Cameras", "Televisions", "Gaming",
]

BRANDS = {
    "Laptops": ["Dell", "HP", "Lenovo", "Asus", "Acer"],
    "Keyboards": ["Logitech", "Razer", "HP", "Zebronics"],
    "Mouse": ["Logitech", "Razer", "HP", "Zebronics"],
    "CPUs": ["Intel", "AMD"],
    "Monitors": ["Samsung", "LG", "Dell", "BenQ"],
    "Pendrives": ["SanDisk", "HP", "Kingston"],
    "SSDs": ["Samsung", "WD", "Crucial", "Kingston"],
    "Speakers": ["JBL", "Boat", "Sony", "Zebronics"],
    "Headphones": ["Boat", "JBL", "Sony", "Sennheiser"],
    "Smartwatches": ["Noise", "Boat", "Fire-Boltt", "Fastrack"],
    "Software Licenses": ["Microsoft", "Adobe", "Kaspersky", "McAfee"],
    "Accessories": ["Amazon Basics", "Portronics", "boAt"],
    "Cameras": ["Canon", "Nikon", "Sony", "GoPro"],
    "Televisions": ["Samsung", "LG", "Sony", "Mi"],
    "Gaming": ["Logitech", "Razer", "Sony", "Microsoft"],
}


def _placeholder_image(seed: str) -> str:
    # Deterministic per-seed placeholder so images stay stable across runs.
    return f"https://picsum.photos/seed/{seed}/400/300"


def discount_for_quantity(quantity: int) -> float:
    """Mirrors services.discount_for_quantity. Duplicated (instead of imported)
    to avoid a circular import between database.py and services.py; services.py
    is the single source of truth used at request time."""
    if quantity >= 2:
        return 10.0
    if quantity >= 1:
        return 5.0
    return 0.0


def seed_if_empty(session: Session, force: bool = False) -> None:
    """Populate the database with a demo catalogue + 30 days of sales history."""
    if force:
        session.query(OrderItem).delete()
        session.query(Order).delete()
        session.query(Product).delete()
        session.query(Customer).delete()
        session.commit()

    if session.query(Product).count() > 0:
        return

    random.seed(42)

    products = []
    pid = 1
    for category in CATEGORIES:
        brands = BRANDS.get(category, ["Generic"])
        for i in range(8):  # 8 SKUs per category -> ~120 products
            brand = random.choice(brands)
            original_price = round(random.uniform(500, 120000), -1)
            discount_pct = random.choice([0, 5, 10, 15, 20, 25, 30])
            price = round(original_price * (1 - discount_pct / 100), -1)
            cost_price = round(price * random.uniform(0.6, 0.8), -1)
            stock = random.choice([0, 3, 8, 15, 25, 50, 120])
            noun = category[:-1] if category.endswith("s") else category
            suffix = random.choice(["Pro", "Plus", "Max", "Lite", "Elite", ""])
            products.append(Product(
                id=pid,
                name=f"{brand} {noun} {suffix}".strip(),
                brand=brand,
                category=category,
                image_url=_placeholder_image(f"{category}-{i}"),
                price=price,
                original_price=original_price,
                cost_price=cost_price,
                stock=stock,
                rating=round(random.uniform(3.5, 5.0), 1),
                is_flash_sale=random.random() < 0.15,
                is_trending=random.random() < 0.15,
            ))
            pid += 1
    session.add_all(products)
    session.commit()

    customers = [
        Customer(name=f"Customer {i}", email=f"customer{i}@electromart.test")
        for i in range(1, 41)
    ]
    session.add_all(customers)
    session.commit()

    all_products = session.query(Product).all()
    all_customers = session.query(Customer).all()
    today = datetime.utcnow()

    for day_offset in range(30, 0, -1):
        day = today - timedelta(days=day_offset)
        num_orders = random.randint(15, 60)
        for _ in range(num_orders):
            product = random.choice(all_products)
            qty = random.randint(1, 3)
            disc_pct = discount_for_quantity(qty)
            unit_price = product.price
            subtotal = round(unit_price * qty * (1 - disc_pct / 100), 2)
            savings = round(
                (product.original_price - unit_price) * qty
                + (unit_price * qty * disc_pct / 100),
                2,
            )
            order = Order(
                customer_id=random.choice(all_customers).id,
                total_amount=subtotal,
                total_savings=savings,
                created_at=day,
            )
            session.add(order)
            session.flush()  # get order.id
            session.add(OrderItem(
                order_id=order.id,
                product_id=product.id,
                quantity=qty,
                unit_price=unit_price,
                discount_percent=disc_pct,
                subtotal=subtotal,
            ))
    session.commit()


def init_db(reseed: bool = False) -> None:
    """Create tables (if needed) and seed demo data (if empty or reseed=True).
    Called once from app.py on startup."""
    Base.metadata.create_all(engine)
    session = get_session()
    try:
        seed_if_empty(session, force=reseed)
    finally:
        session.close()
