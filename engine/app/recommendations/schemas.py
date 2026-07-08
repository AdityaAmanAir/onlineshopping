from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class RecommendedProduct(BaseModel):
    product_id: int
    name: str
    brand: Optional[str]
    price: float
    image_url: Optional[str]
    category: Optional[str]
    avg_rating: float
    score: float  # model prediction score

    model_config = {"from_attributes": True}


class RecommendationResponse(BaseModel):
    user_id: int
    model_used: str  # "svd", "fm", "popularity"
    ab_variant: Optional[str]  # "A", "B", or None
    ab_experiment_id: Optional[int]
    recommendations: list[RecommendedProduct]
    generated_at: datetime


class ModelStatus(BaseModel):
    model_name: str
    trained: bool
    last_trained: Optional[datetime]
    training_samples: int
    model_file_path: Optional[str]
