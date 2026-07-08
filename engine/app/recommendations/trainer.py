"""
Background model trainer.

Runs in a separate thread, periodically retrains both SVD and FM models
using the latest interaction data, and serializes them to disk.
Thread-safe access to model instances is managed via a threading lock.
"""

import logging
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Optional

from app.config import settings
from app.database import SessionLocal
from app.events.service import build_interaction_matrix, build_item_features
from app.recommendations.svd_engine import SVDEngine
from app.recommendations.fm_engine import FMEngine

logger = logging.getLogger(__name__)

# Thread pool for offloading CPU-bound inference from the async event loop
_inference_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="ml-inference")


class ModelTrainer:
    """
    Manages the lifecycle of recommendation models:
    - Loading from disk on startup
    - Periodic retraining in a background thread
    - Thread-safe model swaps (readers never see a partially-trained model)
    """

    def __init__(self):
        self._svd = SVDEngine()
        self._fm = FMEngine()
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._trainer_thread: Optional[threading.Thread] = None
        self._last_trained: Optional[datetime] = None
        self._training_samples = 0

        self._svd_path = os.path.join(settings.MODEL_DIR, "svd_model.pkl")
        self._fm_path = os.path.join(settings.MODEL_DIR, "fm_model.pkl")

    @property
    def svd(self) -> SVDEngine:
        return self._svd

    @property
    def fm(self) -> FMEngine:
        return self._fm

    @property
    def last_trained(self) -> Optional[datetime]:
        return self._last_trained

    def startup(self) -> None:
        """Load persisted models and start the background training loop."""
        os.makedirs(settings.MODEL_DIR, exist_ok=True)

        # Attempt to load previously trained models
        with self._lock:
            svd_loaded = self._svd.load(self._svd_path)
            fm_loaded = self._fm.load(self._fm_path)

        if svd_loaded:
            logger.info("Loaded SVD model from disk")
        if fm_loaded:
            logger.info("Loaded FM model from disk")

        # If no models on disk, do an immediate training pass
        if not svd_loaded or not fm_loaded:
            logger.info("No pre-trained models found; running initial training pass")
            self._train_models()

        # Start periodic retraining
        self._stop_event.clear()
        self._trainer_thread = threading.Thread(
            target=self._training_loop,
            name="model-trainer",
            daemon=True,
        )
        self._trainer_thread.start()
        logger.info("Background model trainer started (interval=%d min)", settings.RETRAIN_INTERVAL_MINUTES)

    def shutdown(self) -> None:
        """Stop the background training loop."""
        self._stop_event.set()
        if self._trainer_thread and self._trainer_thread.is_alive():
            self._trainer_thread.join(timeout=10)
        _inference_pool.shutdown(wait=False)
        logger.info("Model trainer stopped")

    def _training_loop(self) -> None:
        """Runs in a daemon thread; wakes up every RETRAIN_INTERVAL_MINUTES to retrain."""
        interval = settings.RETRAIN_INTERVAL_MINUTES * 60
        while not self._stop_event.is_set():
            self._stop_event.wait(timeout=interval)
            if self._stop_event.is_set():
                break
            logger.info("Periodic retraining triggered")
            self._train_models()

    def _train_models(self) -> None:
        """Fetch latest data and retrain both models."""
        db = SessionLocal()
        try:
            interactions_df = build_interaction_matrix(db)
            item_features_df = build_item_features(db)
        finally:
            db.close()

        if interactions_df.empty:
            logger.info("No interaction data available for training")
            return

        logger.info("Training models on %d interactions", len(interactions_df))

        # Train new instances, then swap under lock (readers see old models until swap completes)
        new_svd = SVDEngine()
        new_fm = FMEngine()

        svd_ok = new_svd.fit(interactions_df, item_features_df)
        fm_ok = new_fm.fit(interactions_df, item_features_df)

        with self._lock:
            if svd_ok:
                self._svd = new_svd
                self._svd.save(self._svd_path)
            if fm_ok:
                self._fm = new_fm
                self._fm.save(self._fm_path)
            self._last_trained = datetime.now(timezone.utc)
            self._training_samples = len(interactions_df)

        logger.info("Training complete. SVD=%s, FM=%s", "OK" if svd_ok else "SKIP", "OK" if fm_ok else "SKIP")

    def force_retrain(self) -> dict:
        """Manually trigger a retraining pass. Returns status summary."""
        self._train_models()
        return {
            "svd_trained": self._svd.is_trained,
            "fm_trained": self._fm.is_trained,
            "last_trained": self._last_trained.isoformat() if self._last_trained else None,
            "training_samples": self._training_samples,
        }

    def get_engine(self, model_name: str):
        """Return the engine instance for the given model name."""
        if model_name == "svd":
            return self._svd
        elif model_name == "fm":
            return self._fm
        else:
            raise ValueError(f"Unknown model: {model_name}")

    def get_status(self) -> dict:
        return {
            "svd": {
                "trained": self._svd.is_trained,
                "training_samples": self._svd._training_samples,
            },
            "fm": {
                "trained": self._fm.is_trained,
                "training_samples": self._fm._training_samples,
            },
            "last_trained": self._last_trained.isoformat() if self._last_trained else None,
            "retrain_interval_minutes": settings.RETRAIN_INTERVAL_MINUTES,
        }


# Module-level singleton accessible from routers
trainer = ModelTrainer()
