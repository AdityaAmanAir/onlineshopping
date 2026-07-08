from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from enum import Enum


class EventType(str, Enum):
    SEARCH = "search"
    VIEW = "view"
    CLICK = "click"
    ADD_TO_CART = "add_to_cart"
    PURCHASE = "purchase"


class EventCreate(BaseModel):
    product_id: Optional[int] = None
    event_type: EventType
    search_query: Optional[str] = None
    session_id: str = Field(..., min_length=1, max_length=64)
    device: Optional[str] = Field(None, pattern="^(mobile|desktop|tablet)$")
    duration_seconds: Optional[int] = Field(None, ge=0)
    metadata_json: Optional[str] = None


class EventBatchCreate(BaseModel):
    events: list[EventCreate]


class EventResponse(BaseModel):
    id: int
    user_id: int
    product_id: Optional[int]
    event_type: str
    search_query: Optional[str]
    session_id: str
    device: Optional[str]
    duration_seconds: Optional[int]
    timestamp: datetime

    model_config = {"from_attributes": True}


class EventStats(BaseModel):
    total_events: int
    views: int
    clicks: int
    cart_adds: int
    purchases: int
    searches: int
    unique_products_interacted: int
