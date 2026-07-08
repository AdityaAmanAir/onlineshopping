"""
Event ingestion service with implicit rating computation.

Converts behavioral signals (view, click, cart, purchase) into numerical
interaction weights used by the recommendation models.
"""

import logging
from typing import Optional

import pandas as pd
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.tables import Event, Rating
from app.config import settings

logger = logging.getLogger(__name__)

# Maps event types to implicit rating weights
EVENT_WEIGHTS = {
    "view": settings.WEIGHT_VIEW,
    "click": settings.WEIGHT_CLICK,
    "add_to_cart": settings.WEIGHT_CART,
    "purchase": settings.WEIGHT_PURCHASE,
}


def build_interaction_matrix(db: Session) -> pd.DataFrame:
    """
    Build a unified interaction matrix from explicit ratings and implicit behavioral events.

    Returns a DataFrame with columns [user_id, product_id, rating] where rating is
    the maximum signal strength per user-product pair:
        - Explicit ratings are used at face value (1.0-5.0).
        - Implicit signals are mapped via EVENT_WEIGHTS.
        - When both exist, the higher value wins.
    """
    # Explicit ratings
    explicit = db.query(Rating.user_id, Rating.product_id, Rating.rating).all()
    explicit_df = pd.DataFrame(explicit, columns=["user_id", "product_id", "rating"])

    # Implicit from events (exclude search events that lack a product_id)
    events = (
        db.query(Event.user_id, Event.product_id, Event.event_type)
        .filter(Event.product_id.isnot(None))
        .filter(Event.event_type != "search")
        .all()
    )
    events_df = pd.DataFrame(events, columns=["user_id", "product_id", "event_type"])

    if events_df.empty and explicit_df.empty:
        return pd.DataFrame(columns=["user_id", "product_id", "rating"])

    if not events_df.empty:
        events_df["rating"] = events_df["event_type"].map(EVENT_WEIGHTS)
        # Take the max weight per user-product pair
        implicit_df = events_df.groupby(["user_id", "product_id"], as_index=False)["rating"].max()
    else:
        implicit_df = pd.DataFrame(columns=["user_id", "product_id", "rating"])

    # Merge explicit and implicit, keeping the higher rating
    combined = pd.concat([explicit_df, implicit_df], ignore_index=True)
    combined = combined.groupby(["user_id", "product_id"], as_index=False)["rating"].max()

    return combined


def build_item_features(db: Session) -> pd.DataFrame:
    """
    Build item feature descriptors for hybrid models (LightFM).
    Each row is (product_id, feature_name) where feature_name encodes
    the category slug and price bucket.
    """
    from app.models.tables import Product, Category

    products = (
        db.query(Product.id, Product.brand, Product.price, Category.slug)
        .outerjoin(Category, Product.category_id == Category.id)
        .filter(Product.is_active == True)  # noqa: E712
        .all()
    )

    rows = []
    for pid, brand, price, cat_slug in products:
        if cat_slug:
            rows.append({"product_id": pid, "feature_name": f"cat:{cat_slug}"})
        if brand:
            rows.append({"product_id": pid, "feature_name": f"brand:{brand.lower().replace(' ', '_')}"})

        # Price buckets
        price_float = float(price) if price else 0
        if price_float < 500:
            bucket = "price:budget"
        elif price_float < 2000:
            bucket = "price:mid"
        elif price_float < 5000:
            bucket = "price:premium"
        else:
            bucket = "price:luxury"
        rows.append({"product_id": pid, "feature_name": bucket})

    return pd.DataFrame(rows, columns=["product_id", "feature_name"])


def get_user_event_stats(db: Session, user_id: int) -> dict:
    """Aggregate event counts for a user."""
    counts = (
        db.query(Event.event_type, func.count(Event.id))
        .filter(Event.user_id == user_id)
        .group_by(Event.event_type)
        .all()
    )
    stats = {et: 0 for et in ["search", "view", "click", "add_to_cart", "purchase"]}
    for event_type, count in counts:
        stats[event_type] = count

    unique_products = (
        db.query(func.count(func.distinct(Event.product_id)))
        .filter(Event.user_id == user_id, Event.product_id.isnot(None))
        .scalar()
    )

    return {
        "total_events": sum(stats.values()),
        "views": stats.get("view", 0),
        "clicks": stats.get("click", 0),
        "cart_adds": stats.get("add_to_cart", 0),
        "purchases": stats.get("purchase", 0),
        "searches": stats.get("search", 0),
        "unique_products_interacted": unique_products or 0,
    }
