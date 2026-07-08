"""
SVD-based Collaborative Filtering engine using the Surprise library.

Decomposes the user-item interaction matrix via Singular Value Decomposition
to learn latent factor representations for users and products.
"""

import logging
import os
import pickle
from typing import Optional

import pandas as pd
from surprise import Dataset, Reader, SVD

from app.recommendations.base_engine import BaseRecommendationEngine
from app.config import settings

logger = logging.getLogger(__name__)


class SVDEngine(BaseRecommendationEngine):

    def __init__(self):
        self._model = SVD(
            n_factors=settings.SVD_N_FACTORS,
            n_epochs=settings.SVD_N_EPOCHS,
            lr_all=0.005,
            reg_all=0.02,
            random_state=42,
        )
        self._trained = False
        self._trainset = None
        self._training_samples = 0

    @property
    def is_trained(self) -> bool:
        return self._trained

    @property
    def name(self) -> str:
        return "svd"

    def fit(self, interactions_df: pd.DataFrame, item_features_df: Optional[pd.DataFrame] = None) -> bool:
        """
        Train SVD on interactions. item_features_df is ignored (SVD is pure collaborative filtering).
        """
        if len(interactions_df) < 10:
            logger.warning("SVD: insufficient data (%d interactions), skipping training", len(interactions_df))
            return False

        reader = Reader(rating_scale=(1.0, 5.0))
        data = Dataset.load_from_df(
            interactions_df[["user_id", "product_id", "rating"]].copy(),
            reader,
        )
        trainset = data.build_full_trainset()
        self._model.fit(trainset)
        self._trainset = trainset
        self._trained = True
        self._training_samples = len(interactions_df)

        logger.info("SVD: trained on %d interactions, %d users, %d items",
                     len(interactions_df), trainset.n_users, trainset.n_items)
        return True

    def get_recommendations(self, user_id: int, candidate_product_ids: list[int], n: int = 20) -> list[tuple[int, float]]:
        if not self._trained:
            return []

        predictions = []
        for pid in candidate_product_ids:
            try:
                # Surprise raw IDs must match the type used during training (int)
                pred = self._model.predict(user_id, pid)
                predictions.append((pid, pred.est))
            except Exception:
                continue

        predictions.sort(key=lambda x: x[1], reverse=True)
        return predictions[:n]

    def save(self, path: str) -> None:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            pickle.dump({
                "model": self._model,
                "trainset": self._trainset,
                "trained": self._trained,
                "training_samples": self._training_samples,
            }, f, protocol=pickle.HIGHEST_PROTOCOL)
        logger.info("SVD: model saved to %s", path)

    def load(self, path: str) -> bool:
        if not os.path.exists(path):
            return False
        try:
            with open(path, "rb") as f:
                data = pickle.load(f)
            self._model = data["model"]
            self._trainset = data["trainset"]
            self._trained = data["trained"]
            self._training_samples = data.get("training_samples", 0)
            logger.info("SVD: model loaded from %s", path)
            return True
        except Exception as e:
            logger.error("SVD: failed to load model from %s: %s", path, e)
            return False
