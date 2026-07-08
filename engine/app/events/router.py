"""
Event tracking API endpoints.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app.models.tables import User, Event
from app.auth.dependencies import get_current_user
from app.events import schemas
from app.events.service import get_user_event_stats

router = APIRouter(prefix="/events", tags=["Event Tracking"])


@router.post("/track", response_model=schemas.EventResponse, status_code=status.HTTP_201_CREATED)
def track_event(
    payload: schemas.EventCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Record a single behavioral event for the authenticated user."""
    event = Event(
        user_id=current_user.id,
        product_id=payload.product_id,
        event_type=payload.event_type.value,
        search_query=payload.search_query,
        session_id=payload.session_id,
        device=payload.device,
        duration_seconds=payload.duration_seconds,
        metadata_json=payload.metadata_json,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


@router.post("/track/batch", status_code=status.HTTP_201_CREATED)
def track_events_batch(
    payload: schemas.EventBatchCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Record multiple events in a single request for reduced round trips."""
    events = []
    for e in payload.events:
        event = Event(
            user_id=current_user.id,
            product_id=e.product_id,
            event_type=e.event_type.value,
            search_query=e.search_query,
            session_id=e.session_id,
            device=e.device,
            duration_seconds=e.duration_seconds,
            metadata_json=e.metadata_json,
        )
        events.append(event)
    db.add_all(events)
    db.commit()
    return {"ingested": len(events)}


@router.get("/history", response_model=list[schemas.EventResponse])
def get_event_history(
    event_type: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve the authenticated user's event history with optional type filter."""
    query = db.query(Event).filter(Event.user_id == current_user.id)
    if event_type:
        query = query.filter(Event.event_type == event_type)
    query = query.order_by(Event.timestamp.desc()).offset(offset).limit(limit)
    return query.all()


@router.get("/stats", response_model=schemas.EventStats)
def get_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Aggregate event statistics for the authenticated user."""
    return get_user_event_stats(db, current_user.id)
