"""
Factorization Machine engine using LightFM.

Implements a hybrid approach that combines collaborative filtering signals
(user-item interactions) with content-based features (category, brand, price bucket)
via a factorization machine architecture with WARP loss.
"""

import logging
import os
import pickle
from typing import Optional

import numpy as np
import pandas as pd
from lightfm import LightFM
from lightfm.data import Dataset as LFMDataset

from app.recommendations.base_engine import BaseRecommendationEngine
from app.config import settings

logger = logging.getLogger(__name__)


class FMEngine(BaseRecommendationEngine):

    def __init__(self):
        self._model = LightFM(
            no_components=settings.FM_N_COMPONENTS,
            loss="warp",
            learning_rate=settings.FM_LEARNING_RATE,
            random_state=42,
        )
        self._trained = False
        self._dataset: Optional[LFMDataset] = None
        self._user_id_map: dict = {}
        self._item_id_map: dict = {}
        self._reverse_item_map: dict = {}
        self._interactions = None
        self._item_features_matrix = None
        self._training_samples = 0

    @property
    def is_trained(self) -> bool:
        return self._trained

    @property
    def name(self) -> str:
        return "fm"

    def fit(self, interactions_df: pd.DataFrame, item_features_df: Optional[pd.DataFrame] = None) -> bool:
        if len(interactions_df) < 10:
            logger.warning("FM: insufficient data (%d interactions), skipping training", len(interactions_df))
            return False

        self._dataset = LFMDataset()

        users = interactions_df["user_id"].unique().tolist()
        items = interactions_df["product_id"].unique().tolist()

        # Collect item features if available
        feature_names = None
        if item_features_df is not None and len(item_features_df) > 0:
            feature_names = item_features_df["feature_name"].unique().tolist()

        self._dataset.fit(users=users, items=items, item_features=feature_names)

        # Build interaction matrix with weights
        interaction_tuples = list(zip(
            interactions_df["user_id"],
            interactions_df["product_id"],
            interactions_df["rating"],
        ))
        self._interactions, _ = self._dataset.build_interactions(interaction_tuples)

        # Build item feature matrix
        if item_features_df is not None and len(item_features_df) > 0:
            # Filter to only items that exist in the dataset
            valid_items = set(items)
            feature_tuples = []
            for _, row in item_features_df.iterrows():
                if row["product_id"] in valid_items:
                    feature_tuples.append((row["product_id"], [row["feature_name"]]))
            if feature_tuples:
                self._item_features_matrix = self._dataset.build_item_features(feature_tuples)

        # Store ID mappings
        user_map, _, item_map, _ = self._dataset.mapping()
        self._user_id_map = dict(user_map) if not isinstance(user_map, dict) else user_map
        self._item_id_map = dict(item_map) if not isinstance(item_map, dict) else item_map
        self._reverse_item_map = {v: k for k, v in self._item_id_map.items()}

        # Train
        self._model.fit(
            self._interactions,
            item_features=self._item_features_matrix,
            epochs=settings.FM_N_EPOCHS,
            num_threads=4,
        )

        self._trained = True
        self._training_samples = len(interactions_df)
        logger.info("FM: trained on %d interactions, %d users, %d items",
                     len(interactions_df), len(users), len(items))
        return True

    def get_recommendations(self, user_id: int, candidate_product_ids: list[int], n: int = 20) -> list[tuple[int, float]]:
        if not self._trained or user_id not in self._user_id_map:
            return []

        internal_uid = self._user_id_map[user_id]

        # Filter candidates to those known to the model
        valid_internal_ids = []
        valid_external_ids = []
        for pid in candidate_product_ids:
            if pid in self._item_id_map:
                valid_internal_ids.append(self._item_id_map[pid])
                valid_external_ids.append(pid)

        if not valid_internal_ids:
            return []

        item_ids_array = np.array(valid_internal_ids, dtype=np.int32)
        scores = self._model.predict(
            internal_uid,
            item_ids_array,
            item_features=self._item_features_matrix,
        )

        results = list(zip(valid_external_ids, scores.astype(float).tolist()))
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:n]

    def save(self, path: str) -> None:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            pickle.dump({
                "model": self._model,
                "dataset": self._dataset,
                "user_id_map": self._user_id_map,
                "item_id_map": self._item_id_map,
                "reverse_item_map": self._reverse_item_map,
                "interactions": self._interactions,
                "item_features_matrix": self._item_features_matrix,
                "trained": self._trained,
                "training_samples": self._training_samples,
            }, f, protocol=pickle.HIGHEST_PROTOCOL)
        logger.info("FM: model saved to %s", path)

    def load(self, path: str) -> bool:
        if not os.path.exists(path):
            return False
        try:
            with open(path, "rb") as f:
                data = pickle.load(f)
            self._model = data["model"]
            self._dataset = data["dataset"]
            self._user_id_map = data["user_id_map"]
            self._item_id_map = data["item_id_map"]
            self._reverse_item_map = data["reverse_item_map"]
            self._interactions = data["interactions"]
            self._item_features_matrix = data["item_features_matrix"]
            self._trained = data["trained"]
            self._training_samples = data.get("training_samples", 0)
            logger.info("FM: model loaded from %s", path)
            return True
        except Exception as e:
            logger.error("FM: failed to load model from %s: %s", path, e)
            return False
