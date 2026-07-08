from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class CategoryResponse(BaseModel):
    id: int
    name: str
    slug: str
    parent_id: Optional[int]
    icon_url: Optional[str]
    model_config = {"from_attributes": True}


class ProductResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    price: float
    brand: Optional[str]
    category_id: Optional[int]
    category_name: Optional[str] = None
    image_url: Optional[str]
    stock_quantity: int
    avg_rating: float
    rating_count: int
    created_at: datetime
    model_config = {"from_attributes": True}


class ProductListResponse(BaseModel):
    products: list[ProductResponse]
    total: int
    page: int
    page_size: int


class CartItemCreate(BaseModel):
    product_id: int
    quantity: int = Field(default=1, ge=1)


class CartItemResponse(BaseModel):
    id: int
    product_id: int
    product_name: str
    product_price: float
    product_image_url: Optional[str]
    quantity: int
    added_at: datetime


class CartResponse(BaseModel):
    items: list[CartItemResponse]
    total_amount: float
    item_count: int


class OrderCreate(BaseModel):
    """Place an order from the current cart contents."""
    pass


class OrderResponse(BaseModel):
    id: int
    total_amount: float
    status: str
    created_at: datetime
    items: list[dict]
    model_config = {"from_attributes": True}


class RatingCreate(BaseModel):
    product_id: int
    rating: float = Field(..., ge=1.0, le=5.0)
    review_text: Optional[str] = None


class RatingResponse(BaseModel):
    id: int
    user_id: int
    product_id: int
    rating: float
    review_text: Optional[str]
    created_at: datetime
    model_config = {"from_attributes": True}


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
