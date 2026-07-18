"""
services.py
-----------
All business logic lives here, kept separate from the UI (customer.py /
admin.py) so it can be reused, unit-tested, or exposed later behind a FastAPI
REST layer without touching any NiceGUI code.

Contains:
    - seed_data()                 initial demo catalogue / categories
    - category / product queries
    - bulk (quantity based) discount engine
    - order creation (checkout)
    - product management (price / stock / flags update)
    - dashboard analytics (revenue over time, sales by category, KPIs)
"""

from datetime import datetime, timedelta
from collections import defaultdict

from database import get_session
from models import Category, Product, Customer, Order, OrderItem

# --------------------------------------------------------------------------
# Discount configuration
# --------------------------------------------------------------------------
# Quantity-based bulk discount tiers, evaluated highest-threshold-first.
# Example: 20+ units -> 10% off, 10+ units -> 5% off.
BULK_DISCOUNT_TIERS = [
    (20, 0.10),
    (10, 0.05),
]


def get_bulk_discount_percent(quantity: int) -> float:
    """Return the bulk discount fraction (e.g. 0.10 for 10%) for a quantity."""
    for threshold, pct in BULK_DISCOUNT_TIERS:
        if quantity >= threshold:
            return pct
    return 0.0


def price_breakdown(product: Product, quantity: int) -> dict:
    """
    Compute the full price breakdown a customer should see for a given
    product + quantity combination.
    """
    quantity = max(1, int(quantity))
    original_total = product.original_price * quantity
    discounted_unit_total = product.price * quantity
    bulk_pct = get_bulk_discount_percent(quantity)
    final_total = discounted_unit_total * (1 - bulk_pct)
    savings = original_total - final_total

    return {
        "quantity": quantity,
        "unit_price": product.price,
        "original_total": round(original_total, 2),
        "discounted_total": round(discounted_unit_total, 2),
        "bulk_discount_percent": round(bulk_pct * 100, 1),
        "final_total": round(final_total, 2),
        "savings": round(savings, 2),
    }


# --------------------------------------------------------------------------
# Category / Product catalogue
# --------------------------------------------------------------------------

CATEGORY_SEED = [
    ("Laptops", "💻"),
    ("Keyboards", "⌨️"),
    ("Mouse", "🖱️"),
    ("CPUs", "🧠"),
    ("Monitors", "🖥️"),
    ("Pendrives", "💾"),
    ("SSDs", "💽"),
    ("Speakers", "🔊"),
    ("Headphones", "🎧"),
    ("Smartwatches", "⌚"),
    ("Software Licenses", "🔑"),
    ("Accessories", "🔌"),
    ("Graphics Cards", "🎮"),
    ("RAM", "📊"),
    ("Webcams", "📷"),
]

# (name, brand, category, price, original_price, stock, flash_sale, trending)
PRODUCT_SEED = [
    ("HMart Aero 15 Laptop", "HMart", "Laptops", 54999, 64999, 24, True, True),
    ("ProBook X3 Laptop", "Devcore", "Laptops", 72999, 79999, 12, False, True),
    ("UltraSlim 14 Laptop", "Nimbus", "Laptops", 46999, 52999, 30, False, False),
    ("Mech K1 Mechanical Keyboard", "KeyForge", "Keyboards", 2499, 3499, 60, True, False),
    ("Silent Type Wireless Keyboard", "HMart", "Keyboards", 1299, 1799, 80, False, False),
    ("Vortex RGB Gaming Keyboard", "KeyForge", "Keyboards", 3299, 3999, 20, False, True),
    ("Glide Wireless Mouse", "HMart", "Mouse", 599, 899, 150, False, False),
    ("Raptor Gaming Mouse", "Nimbus", "Mouse", 1499, 1999, 45, True, True),
    ("Ergo Vertical Mouse", "Devcore", "Mouse", 1099, 1399, 25, False, False),
    ("Core Nova i5 12th Gen CPU", "CoreTech", "CPUs", 18999, 21999, 18, False, True),
    ("Core Nova i7 12th Gen CPU", "CoreTech", "CPUs", 28999, 33999, 10, False, False),
    ("RyzeMax 7 CPU", "RyzeCore", "CPUs", 24999, 28999, 15, True, False),
    ("ViewPro 24-inch Monitor", "HMart", "Monitors", 8999, 10999, 40, False, False),
    ("UltraWide 34-inch Monitor", "Nimbus", "Monitors", 32999, 37999, 8, False, True),
    ("GameView 27-inch 144Hz Monitor", "Devcore", "Monitors", 17999, 21999, 22, True, True),
    ("SwiftDrive 64GB Pendrive", "HMart", "Pendrives", 599, 799, 200, False, False),
    ("SwiftDrive 128GB Pendrive", "HMart", "Pendrives", 899, 1199, 180, True, False),
    ("TurboStore 256GB Pendrive", "Nimbus", "Pendrives", 1499, 1899, 90, False, False),
    ("Velocity 512GB SSD", "CoreTech", "SSDs", 3999, 4999, 55, False, True),
    ("Velocity 1TB SSD", "CoreTech", "SSDs", 6999, 8499, 35, True, True),
    ("NVMe Pro 1TB SSD", "RyzeCore", "SSDs", 8999, 10999, 20, False, False),
    ("BassBox Bluetooth Speaker", "HMart", "Speakers", 1999, 2699, 65, False, True),
    ("PartyPod Portable Speaker", "Nimbus", "Speakers", 2999, 3799, 30, True, False),
    ("SoundWave Home Speaker", "Devcore", "Speakers", 4999, 5999, 18, False, False),
    ("EchoFit Wireless Headphones", "HMart", "Headphones", 1799, 2499, 70, True, True),
    ("StudioPro ANC Headphones", "Devcore", "Headphones", 5999, 7499, 25, False, True),
    ("BassLine Wired Headphones", "Nimbus", "Headphones", 799, 1099, 100, False, False),
    ("PulseFit Smartwatch", "HMart", "Smartwatches", 2499, 3299, 50, False, True),
    ("PulseFit Pro Smartwatch", "HMart", "Smartwatches", 4499, 5499, 20, True, False),
    ("TrackR GPS Smartwatch", "Devcore", "Smartwatches", 6999, 8499, 12, False, False),
    ("Windows 11 Home License", "Microsoft", "Software Licenses", 8999, 10999, 500, False, False),
    ("Office 365 Personal (1 Yr)", "Microsoft", "Software Licenses", 4199, 4999, 500, True, True),
    ("Total Security Antivirus (1 Yr)", "SecureNet", "Software Licenses", 799, 1299, 300, False, False),
    ("Laptop Backpack 25L", "HMart", "Accessories", 1499, 1999, 85, False, False),
    ("USB-C Multiport Hub", "Devcore", "Accessories", 1899, 2499, 60, True, False),
    ("Laptop Cooling Pad", "Nimbus", "Accessories", 999, 1399, 40, False, False),
    ("RadeonX RX 6600 Graphics Card", "RyzeCore", "Graphics Cards", 24999, 28999, 10, False, True),
    ("GeForceX RTX 3060 Graphics Card", "CoreTech", "Graphics Cards", 34999, 39999, 6, True, True),
    ("GeForceX RTX 4060 Graphics Card", "CoreTech", "Graphics Cards", 42999, 47999, 5, False, False),
    ("VelocityRAM 8GB DDR4", "CoreTech", "RAM", 1699, 2199, 120, False, False),
    ("VelocityRAM 16GB DDR4", "CoreTech", "RAM", 3199, 3999, 90, True, True),
    ("VelocityRAM 32GB DDR5", "RyzeCore", "RAM", 7999, 9499, 30, False, False),
    ("ClearView HD Webcam", "HMart", "Webcams", 1299, 1799, 55, False, False),
    ("StreamPro 4K Webcam", "Devcore", "Webcams", 3499, 4299, 20, True, True),
]


def seed_data() -> None:
    """Populate the database with demo categories/products/customers if empty."""
    session = get_session()
    try:
        if session.query(Category).count() > 0:
            return  # already seeded

        name_to_category = {}
        for name, icon in CATEGORY_SEED:
            cat = Category(name=name, icon=icon)
            session.add(cat)
            name_to_category[name] = cat
        session.flush()

        for (name, brand, cat_name, price, orig, stock, flash, trending) in PRODUCT_SEED:
            session.add(
                Product(
                    name=name,
                    brand=brand,
                    category_id=name_to_category[cat_name].id,
                    price=price,
                    original_price=orig,
                    stock=stock,
                    is_flash_sale=flash,
                    is_trending=trending,
                    rating=round(3.8 + (hash(name) % 12) / 10, 1),
                )
            )

        # A handful of demo customers so the "Customers" KPI has a starting value.
        first_names = ["Aarav", "Vivaan", "Diya", "Ishaan", "Ananya", "Kabir",
                        "Myra", "Reyansh", "Saanvi", "Vihaan"]
        for i in range(250):
            fname = first_names[i % len(first_names)]
            session.add(
                Customer(name=f"{fname} #{i+1}", email=f"customer{i+1}@example.com")
            )

        session.commit()
    finally:
        session.close()


def get_categories() -> list[Category]:
    session = get_session()
    try:
        return session.query(Category).order_by(Category.name).all()
    finally:
        session.close()


def get_products(category: str | None = None, search: str | None = None) -> list[dict]:
    """
    Return a list of plain dicts (not ORM objects) representing products,
    so the calling UI code can safely use them after the session closes.
    """
    session = get_session()
    try:
        query = session.query(Product).join(Category)
        if category and category != "All":
            query = query.filter(Category.name == category)
        if search:
            like = f"%{search.strip()}%"
            query = query.filter(
                (Product.name.ilike(like)) | (Product.brand.ilike(like))
            )
        products = query.order_by(Product.is_flash_sale.desc(), Product.name).all()

        result = []
        for p in products:
            result.append(
                {
                    "id": p.id,
                    "name": p.name,
                    "brand": p.brand,
                    "category": p.category.name,
                    "icon": p.category.icon,
                    "price": p.price,
                    "original_price": p.original_price,
                    "discount_percent": p.discount_percent,
                    "stock": p.stock,
                    "stock_status": p.stock_status,
                    "rating": p.rating,
                    "is_flash_sale": p.is_flash_sale,
                    "is_trending": p.is_trending,
                }
            )
        return result
    finally:
        session.close()


def get_product_by_id(product_id: int) -> Product | None:
    session = get_session()
    try:
        return session.query(Product).filter(Product.id == product_id).first()
    finally:
        session.close()


def update_product(
    product_id: int,
    price: float | None = None,
    original_price: float | None = None,
    stock: int | None = None,
    is_flash_sale: bool | None = None,
    is_trending: bool | None = None,
) -> bool:
    """Admin-side update. Returns True on success."""
    session = get_session()
    try:
        product = session.query(Product).filter(Product.id == product_id).first()
        if not product:
            return False
        if price is not None:
            product.price = float(price)
        if original_price is not None:
            product.original_price = float(original_price)
        if stock is not None:
            product.stock = int(stock)
        if is_flash_sale is not None:
            product.is_flash_sale = is_flash_sale
        if is_trending is not None:
            product.is_trending = is_trending
        session.commit()
        return True
    finally:
        session.close()


# --------------------------------------------------------------------------
# Checkout / Orders
# --------------------------------------------------------------------------

def create_order(cart: dict[int, int], customer_name: str = "Guest") -> dict:
    """
    cart: {product_id: quantity}
    Creates an Order + OrderItems, decrements stock, and returns a summary dict.
    Raises ValueError if any product is out of stock / invalid.
    """
    if not cart:
        raise ValueError("Cart is empty")

    session = get_session()
    try:
        order = Order(customer_name=customer_name or "Guest")
        session.add(order)
        session.flush()

        subtotal = 0.0
        total = 0.0
        savings = 0.0

        for product_id, qty in cart.items():
            product = session.query(Product).filter(Product.id == product_id).first()
            if not product:
                continue
            qty = max(1, int(qty))
            if product.stock < qty:
                raise ValueError(f"Not enough stock for {product.name}")

            breakdown = price_breakdown(product, qty)
            subtotal += breakdown["original_total"]
            total += breakdown["final_total"]
            savings += breakdown["savings"]

            session.add(
                OrderItem(
                    order_id=order.id,
                    product_id=product.id,
                    product_name=product.name,
                    category_name=product.category.name,
                    quantity=qty,
                    unit_price=product.price,
                    bulk_discount_percent=breakdown["bulk_discount_percent"],
                    line_total=breakdown["final_total"],
                )
            )
            product.stock -= qty

        order.subtotal_amount = round(subtotal, 2)
        order.total_amount = round(total, 2)
        order.total_savings = round(savings, 2)
        session.commit()

        return {
            "order_id": order.id,
            "subtotal": order.subtotal_amount,
            "total": order.total_amount,
            "savings": order.total_savings,
        }
    finally:
        session.close()


# --------------------------------------------------------------------------
# Admin dashboard analytics
# --------------------------------------------------------------------------

def get_dashboard_kpis() -> dict:
    session = get_session()
    try:
        all_orders = session.query(Order).all()
        total_revenue = sum(o.total_amount for o in all_orders) if all_orders else 0
        total_orders = len(all_orders)
        inventory_value = sum(
            p.price * p.stock for p in session.query(Product).all()
        )
        products_count = session.query(Product).count()
        customers_count = session.query(Customer).count()

        return {
            "total_revenue": round(total_revenue or 0, 2),
            "total_orders": total_orders,
            "inventory_value": round(inventory_value, 2),
            "products_count": products_count,
            "customers_count": customers_count,
        }
    finally:
        session.close()


def get_revenue_timeseries(days: int = 14) -> list[dict]:
    """Revenue aggregated per calendar day for the last `days` days."""
    session = get_session()
    try:
        since = datetime.utcnow() - timedelta(days=days)
        orders = (
            session.query(Order)
            .filter(Order.created_at >= since)
            .order_by(Order.created_at)
            .all()
        )
        by_day = defaultdict(float)
        for o in orders:
            key = o.created_at.strftime("%Y-%m-%d")
            by_day[key] += o.total_amount

        # ensure every day in the range appears, even with 0 revenue
        series = []
        for i in range(days, -1, -1):
            day = (datetime.utcnow() - timedelta(days=i)).strftime("%Y-%m-%d")
            series.append({"date": day, "revenue": round(by_day.get(day, 0), 2)})
        return series
    finally:
        session.close()


def get_sales_by_category() -> list[dict]:
    session = get_session()
    try:
        items = session.query(OrderItem).all()
        totals = defaultdict(float)
        for item in items:
            totals[item.category_name or "Unknown"] += item.line_total
        return [
            {"category": cat, "revenue": round(val, 2)}
            for cat, val in sorted(totals.items(), key=lambda x: -x[1])
        ]
    finally:
        session.close()


def get_all_products_admin() -> list[dict]:
    """Flat list used to populate the admin product management table."""
    session = get_session()
    try:
        products = session.query(Product).join(Category).order_by(Product.id).all()
        return [
            {
                "id": p.id,
                "name": p.name,
                "brand": p.brand,
                "category": p.category.name,
                "price": p.price,
                "original_price": p.original_price,
                "stock": p.stock,
                "is_flash_sale": p.is_flash_sale,
                "is_trending": p.is_trending,
            }
            for p in products
        ]
    finally:
        session.close()
