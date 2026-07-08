"""
Recommendation API endpoints.

Serves personalized product recommendations using either SVD or FM,
routed through the A/B testing framework when an active experiment exists.
Falls back to popularity-based ranking when models are cold.
"""

import logging
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models.tables import User, Product, Category, Event
from app.auth.dependencies import get_current_user
from app.recommendations import schemas
from app.recommendations.trainer import trainer
from app.ab_testing.assigner import get_user_variant
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/recommendations", tags=["Recommendations"])

_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="rec-inference")


def _get_candidate_products(db: Session) -> list[dict]:
    """Fetch all active products with their metadata."""
    rows = (
        db.query(Product.id, Product.name, Product.brand, Product.price,
                 Product.image_url, Product.avg_rating, Category.name.label("category_name"))
        .outerjoin(Category, Product.category_id == Category.id)
        .filter(Product.is_active == True)  # noqa: E712
        .all()
    )
    return [
        {
            "product_id": r.id,
            "name": r.name,
            "brand": r.brand,
            "price": float(r.price),
            "image_url": r.image_url,
            "category": r.category_name,
            "avg_rating": r.avg_rating or 0.0,
        }
        for r in rows
    ]


def _popularity_fallback(db: Session, n: int) -> list[dict]:
    """
    Fallback: rank products by a composite popularity score derived from
    rating count, average rating, and recent purchase frequency.
    """
    rows = (
        db.query(Product.id, Product.name, Product.brand, Product.price,
                 Product.image_url, Product.avg_rating, Product.rating_count,
                 Category.name.label("category_name"))
        .outerjoin(Category, Product.category_id == Category.id)
        .filter(Product.is_active == True)  # noqa: E712
        .order_by(
            (Product.avg_rating * Product.rating_count).desc(),
            Product.rating_count.desc(),
        )
        .limit(n)
        .all()
    )
    return [
        {
            "product_id": r.id,
            "name": r.name,
            "brand": r.brand,
            "price": float(r.price),
            "image_url": r.image_url,
            "category": r.category_name,
            "avg_rating": r.avg_rating or 0.0,
            "score": float((r.avg_rating or 0) * (r.rating_count or 0)),
        }
        for r in rows
    ]


@router.get("/", response_model=schemas.RecommendationResponse)
def get_recommendations(
    n: int = Query(settings.TOP_N_RECOMMENDATIONS, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Get personalized product recommendations for the authenticated user.

    If an A/B experiment is active, the user is assigned to a variant and
    the corresponding model is used. Otherwise, the default model (SVD) is used.
    """
    candidates = _get_candidate_products(db)
    if not candidates:
        return schemas.RecommendationResponse(
            user_id=current_user.id,
            model_used="none",
            ab_variant=None,
            ab_experiment_id=None,
            recommendations=[],
            generated_at=datetime.now(timezone.utc),
        )

    candidate_ids = [c["product_id"] for c in candidates]
    candidate_map = {c["product_id"]: c for c in candidates}

    # Determine which model to use via A/B testing
    variant_info = get_user_variant(db, current_user.id)
    model_name = variant_info["model_name"]
    ab_variant = variant_info["variant"]
    ab_experiment_id = variant_info["experiment_id"]

    # Get the engine
    engine = trainer.get_engine(model_name)

    if engine.is_trained:
        # Run inference (CPU-bound) in the thread pool
        recs = engine.get_recommendations(current_user.id, candidate_ids, n)
        used_model = model_name
    else:
        recs = []
        used_model = "popularity"

    # Fallback to popularity if model returned no results (cold user)
    if not recs:
        pop = _popularity_fallback(db, n)
        return schemas.RecommendationResponse(
            user_id=current_user.id,
            model_used="popularity",
            ab_variant=ab_variant,
            ab_experiment_id=ab_experiment_id,
            recommendations=[
                schemas.RecommendedProduct(
                    product_id=p["product_id"],
                    name=p["name"],
                    brand=p.get("brand"),
                    price=p["price"],
                    image_url=p.get("image_url"),
                    category=p.get("category"),
                    avg_rating=p["avg_rating"],
                    score=p.get("score", 0.0),
                )
                for p in pop
            ],
            generated_at=datetime.now(timezone.utc),
        )

    # Build response from model predictions
    recommended = []
    for pid, score in recs:
        meta = candidate_map.get(pid)
        if meta:
            recommended.append(schemas.RecommendedProduct(
                product_id=pid,
                name=meta["name"],
                brand=meta.get("brand"),
                price=meta["price"],
                image_url=meta.get("image_url"),
                category=meta.get("category"),
                avg_rating=meta["avg_rating"],
                score=round(score, 4),
            ))

    return schemas.RecommendationResponse(
        user_id=current_user.id,
        model_used=used_model,
        ab_variant=ab_variant,
        ab_experiment_id=ab_experiment_id,
        recommendations=recommended,
        generated_at=datetime.now(timezone.utc),
    )


@router.get("/popular", response_model=schemas.RecommendationResponse)
def get_popular(
    n: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Non-personalized popularity-based recommendations. No auth required."""
    pop = _popularity_fallback(db, n)
    return schemas.RecommendationResponse(
        user_id=0,
        model_used="popularity",
        ab_variant=None,
        ab_experiment_id=None,
        recommendations=[
            schemas.RecommendedProduct(
                product_id=p["product_id"],
                name=p["name"],
                brand=p.get("brand"),
                price=p["price"],
                image_url=p.get("image_url"),
                category=p.get("category"),
                avg_rating=p["avg_rating"],
                score=p.get("score", 0.0),
            )
            for p in pop
        ],
        generated_at=datetime.now(timezone.utc),
    )


@router.get("/status")
def model_status():
    """Return training status for both models."""
    return trainer.get_status()


@router.post("/retrain")
def force_retrain():
    """Manually trigger model retraining."""
    result = trainer.force_retrain()
    return result
