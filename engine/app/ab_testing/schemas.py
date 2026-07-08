from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class ExperimentCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=100)
    description: Optional[str] = None
    variant_a_model: str = Field(default="svd", pattern="^(svd|fm)$")
    variant_b_model: str = Field(default="fm", pattern="^(svd|fm)$")
    traffic_split: float = Field(default=0.5, ge=0.0, le=1.0)


class ExperimentResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    variant_a_model: str
    variant_b_model: str
    traffic_split: float
    status: str
    winner: Optional[str]
    start_date: Optional[datetime]
    end_date: Optional[datetime]
    created_at: datetime
    assignment_count_a: int = 0
    assignment_count_b: int = 0

    model_config = {"from_attributes": True}


class ExperimentStart(BaseModel):
    """Body for starting an experiment."""
    pass


class ExperimentConclude(BaseModel):
    """Conclude an experiment and optionally override the winner."""
    override_winner: Optional[str] = Field(None, pattern="^[AB]$")


class AnalysisResult(BaseModel):
    experiment_id: int
    experiment_name: str
    status: str
    metrics: dict
    sample_sizes: dict
    statistical_tests: dict
    recommendation: str  # e.g., "Variant B is significantly better" or "No significant difference"
    sufficient_data: bool
