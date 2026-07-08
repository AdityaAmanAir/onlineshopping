"""
ORM table definitions for the recommendation engine.

Tables:
    User, Category, Product, Rating, Event, CartItem, Order, OrderItem,
    SearchHistory, ABExperiment, ABAssignment, ABMetric
"""

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, relationship


def _utcnow():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    username = Column(String(100), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    first_name = Column(String(100), nullable=True)
    last_name = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)
    is_active = Column(Boolean, default=True)

    ratings = relationship("Rating", back_populates="user", lazy="dynamic")
    events = relationship("Event", back_populates="user", lazy="dynamic")
    cart_items = relationship("CartItem", back_populates="user", lazy="dynamic")
    orders = relationship("Order", back_populates="user", lazy="dynamic")
    search_history = relationship("SearchHistory", back_populates="user", lazy="dynamic")
    ab_assignments = relationship("ABAssignment", back_populates="user", lazy="dynamic")


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------

class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), unique=True, nullable=False)
    slug = Column(String(100), unique=True, nullable=False, index=True)
    parent_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    icon_url = Column(String(500), nullable=True)

    parent = relationship("Category", remote_side=[id], lazy="joined")
    products = relationship("Product", back_populates="category", lazy="dynamic")


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------

class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=True)
    price = Column(Numeric(10, 2), nullable=False)
    brand = Column(String(100), nullable=True, index=True)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=True, index=True)
    image_url = Column(String(500), nullable=True)
    stock_quantity = Column(Integer, default=0)
    avg_rating = Column(Float, default=0.0)
    rating_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=_utcnow)
    is_active = Column(Boolean, default=True)

    category = relationship("Category", back_populates="products")
    ratings = relationship("Rating", back_populates="product", lazy="dynamic")
    events = relationship("Event", back_populates="product", lazy="dynamic")


# ---------------------------------------------------------------------------
# Ratings (explicit)
# ---------------------------------------------------------------------------

class Rating(Base):
    __tablename__ = "ratings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    rating = Column(Float, nullable=False)
    review_text = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utcnow)

    user = relationship("User", back_populates="ratings")
    product = relationship("Product", back_populates="ratings")

    __table_args__ = (
        UniqueConstraint("user_id", "product_id", name="uq_user_product_rating"),
        CheckConstraint("rating >= 1.0 AND rating <= 5.0", name="ck_rating_range"),
    )


# ---------------------------------------------------------------------------
# Behavioral Events (unified tracking table)
# ---------------------------------------------------------------------------

class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=True, index=True)
    event_type = Column(String(20), nullable=False, index=True)  # search, view, click, add_to_cart, purchase
    search_query = Column(String(500), nullable=True)
    session_id = Column(String(64), nullable=False, index=True)
    device = Column(String(20), nullable=True)  # mobile, desktop, tablet
    duration_seconds = Column(Integer, nullable=True)
    metadata_json = Column(Text, nullable=True)  # JSON string for flexible extra data
    timestamp = Column(DateTime, default=_utcnow, index=True)
    ab_variant = Column(String(1), nullable=True)  # A or B, set when recommendations are served
    ab_experiment_id = Column(Integer, ForeignKey("ab_experiments.id"), nullable=True)

    user = relationship("User", back_populates="events")
    product = relationship("Product", back_populates="events")

    __table_args__ = (
        Index("ix_events_user_type", "user_id", "event_type"),
        Index("ix_events_user_product", "user_id", "product_id"),
    )


# ---------------------------------------------------------------------------
# Cart
# ---------------------------------------------------------------------------

class CartItem(Base):
    __tablename__ = "cart"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    quantity = Column(Integer, default=1)
    added_at = Column(DateTime, default=_utcnow)

    user = relationship("User", back_populates="cart_items")
    product = relationship("Product")

    __table_args__ = (
        UniqueConstraint("user_id", "product_id", name="uq_cart_user_product"),
    )


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------

class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    total_amount = Column(Numeric(10, 2), nullable=False)
    status = Column(String(20), default="pending")  # pending, confirmed, shipped, delivered, cancelled
    created_at = Column(DateTime, default=_utcnow)

    user = relationship("User", back_populates="orders")
    items = relationship("OrderItem", back_populates="order", lazy="joined")


class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=False)

    order = relationship("Order", back_populates="items")
    product = relationship("Product")


# ---------------------------------------------------------------------------
# Search History
# ---------------------------------------------------------------------------

class SearchHistory(Base):
    __tablename__ = "search_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    query = Column(String(500), nullable=False)
    results_count = Column(Integer, default=0)
    clicked_product_id = Column(Integer, ForeignKey("products.id"), nullable=True)
    timestamp = Column(DateTime, default=_utcnow, index=True)

    user = relationship("User", back_populates="search_history")
    clicked_product = relationship("Product")


# ---------------------------------------------------------------------------
# A/B Testing
# ---------------------------------------------------------------------------

class ABExperiment(Base):
    __tablename__ = "ab_experiments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), unique=True, nullable=False)
    description = Column(Text, nullable=True)
    variant_a_model = Column(String(50), nullable=False, default="svd")
    variant_b_model = Column(String(50), nullable=False, default="fm")
    traffic_split = Column(Float, default=0.5)  # fraction routed to variant A
    status = Column(String(20), default="draft")  # draft, running, completed
    winner = Column(String(1), nullable=True)  # A or B after conclusion
    start_date = Column(DateTime, nullable=True)
    end_date = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_utcnow)

    assignments = relationship("ABAssignment", back_populates="experiment", lazy="dynamic")
    metrics = relationship("ABMetric", back_populates="experiment", lazy="dynamic")


class ABAssignment(Base):
    __tablename__ = "ab_assignments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    experiment_id = Column(Integer, ForeignKey("ab_experiments.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    variant = Column(String(1), nullable=False)  # A or B
    assigned_at = Column(DateTime, default=_utcnow)

    experiment = relationship("ABExperiment", back_populates="assignments")
    user = relationship("User", back_populates="ab_assignments")

    __table_args__ = (
        UniqueConstraint("experiment_id", "user_id", name="uq_experiment_user"),
    )


class ABMetric(Base):
    __tablename__ = "ab_metrics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    experiment_id = Column(Integer, ForeignKey("ab_experiments.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    variant = Column(String(1), nullable=False)
    metric_name = Column(String(50), nullable=False)  # ctr, conversion_rate, revenue, avg_rating
    metric_value = Column(Float, nullable=False)
    recorded_at = Column(DateTime, default=_utcnow)

    experiment = relationship("ABExperiment", back_populates="metrics")
    user = relationship("User")

    __table_args__ = (
        Index("ix_ab_metrics_experiment_variant", "experiment_id", "variant"),
    )
