"""
Abstract base class for recommendation engines.

Every engine must implement fit(), predict(), and get_recommendations()
so the trainer and router can treat SVD and FM interchangeably.
"""

from abc import ABC, abstractmethod
from typing import Optional

import pandas as pd


class BaseRecommendationEngine(ABC):
    """Contract that all recommendation engines must satisfy."""

    @abstractmethod
    def fit(self, interactions_df: pd.DataFrame, item_features_df: Optional[pd.DataFrame] = None) -> bool:
        """
        Train the model on interaction data.

        Args:
            interactions_df: DataFrame with columns [user_id, product_id, rating].
            item_features_df: Optional DataFrame with columns [product_id, feature_name].

        Returns:
            True if training succeeded, False if insufficient data.
        """
        ...

    @abstractmethod
    def get_recommendations(self, user_id: int, candidate_product_ids: list[int], n: int = 20) -> list[tuple[int, float]]:
        """
        Generate top-N recommendations for a user.

        Args:
            user_id: Database user ID.
            candidate_product_ids: Product IDs eligible for recommendation (active, in-stock).
            n: Number of recommendations to return.

        Returns:
            List of (product_id, score) tuples sorted descending by score.
        """
        ...

    @abstractmethod
    def save(self, path: str) -> None:
        """Serialize the trained model to disk."""
        ...

    @abstractmethod
    def load(self, path: str) -> bool:
        """Load a previously serialized model. Returns True on success."""
        ...

    @property
    @abstractmethod
    def is_trained(self) -> bool:
        """Whether the model has been trained and is ready for inference."""
        ...

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable model identifier (e.g. 'svd', 'fm')."""
        ...
