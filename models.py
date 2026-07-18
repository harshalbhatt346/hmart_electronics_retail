"""
models.py
---------
SQLAlchemy ORM models for HMart Electronics Retail Management System.

Tables:
    Category    - product categories (Laptops, Keyboards, ...)
    Product     - electronics inventory
    Customer    - simple customer records (used for dashboard "Customers" KPI)
    Order       - a placed order (a cart checkout)
    OrderItem   - line items belonging to an Order
"""

from datetime import datetime

from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Boolean,
    ForeignKey,
    DateTime,
)
from sqlalchemy.orm import relationship

from database import Base


class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)
    icon = Column(String(10), default="📦")  # emoji used as a lightweight "image"

    products = relationship("Product", back_populates="category")

    def __repr__(self):
        return f"<Category {self.name}>"


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    brand = Column(String(100), nullable=False, default="Generic")
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=False)

    price = Column(Float, nullable=False)              # current selling price
    original_price = Column(Float, nullable=False)      # MRP / strike-through price
    stock = Column(Integer, default=0, nullable=False)

    rating = Column(Float, default=4.0)
    is_flash_sale = Column(Boolean, default=False)
    is_trending = Column(Boolean, default=False)

    created_at = Column(DateTime, default=datetime.utcnow)

    category = relationship("Category", back_populates="products")

    @property
    def discount_percent(self) -> int:
        """Percentage off the original / MRP price, rounded to nearest int."""
        if self.original_price and self.original_price > 0:
            return round((1 - (self.price / self.original_price)) * 100)
        return 0

    @property
    def stock_status(self) -> str:
        if self.stock <= 0:
            return "out_of_stock"
        if self.stock <= 5:
            return "low_stock"
        return "in_stock"

    def __repr__(self):
        return f"<Product {self.name} ({self.brand})>"


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True)
    name = Column(String(150), nullable=False)
    email = Column(String(150), unique=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True)
    customer_name = Column(String(150), default="Guest")

    subtotal_amount = Column(Float, default=0)   # before bulk discount
    total_amount = Column(Float, default=0)      # after bulk discount (amount charged)
    total_savings = Column(Float, default=0)     # MRP - amount charged

    created_at = Column(DateTime, default=datetime.utcnow)

    items = relationship(
        "OrderItem", back_populates="order", cascade="all, delete-orphan"
    )


class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=True)

    # denormalised snapshot fields so historical orders stay intact even if
    # a product is later edited/removed
    product_name = Column(String(200))
    category_name = Column(String(100))

    quantity = Column(Integer, nullable=False)
    unit_price = Column(Float, nullable=False)
    bulk_discount_percent = Column(Float, default=0)
    line_total = Column(Float, nullable=False)

    order = relationship("Order", back_populates="items")
