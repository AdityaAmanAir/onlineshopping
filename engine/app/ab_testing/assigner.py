"""
Deterministic A/B variant assignment.

Users are assigned to variants using a hash of (user_id, experiment_id),
ensuring sticky assignments without repeated random draws. Once assigned,
the mapping is persisted in the ab_assignments table.
"""

import hashlib
import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.models.tables import ABExperiment, ABAssignment

logger = logging.getLogger(__name__)

# Default model when no experiment is running
DEFAULT_MODEL = "svd"


def _deterministic_variant(user_id: int, experiment_id: int, traffic_split: float) -> str:
    """
    Hash-based deterministic assignment.
    Returns 'A' if hash falls within the traffic_split fraction, else 'B'.
    """
    raw = f"{user_id}:{experiment_id}".encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    # Convert first 8 hex chars to a float in [0, 1)
    bucket = int(digest[:8], 16) / 0xFFFFFFFF
    return "A" if bucket < traffic_split else "B"


def get_user_variant(db: Session, user_id: int) -> dict:
    """
    Determine which model to use for a given user.

    If there is an active (running) experiment:
        - Check for an existing sticky assignment.
        - If none exists, compute one deterministically and persist it.
        - Return the model name corresponding to the assigned variant.

    If no experiment is running:
        - Return the default model with no variant info.

    Returns:
        dict with keys: model_name, variant (A/B/None), experiment_id (int/None)
    """
    # Find the active experiment (at most one should be running at a time)
    experiment = (
        db.query(ABExperiment)
        .filter(ABExperiment.status == "running")
        .first()
    )

    if experiment is None:
        return {"model_name": DEFAULT_MODEL, "variant": None, "experiment_id": None}

    # Check for existing assignment
    assignment = (
        db.query(ABAssignment)
        .filter(
            ABAssignment.experiment_id == experiment.id,
            ABAssignment.user_id == user_id,
        )
        .first()
    )

    if assignment is None:
        # New assignment
        variant = _deterministic_variant(user_id, experiment.id, experiment.traffic_split)
        assignment = ABAssignment(
            experiment_id=experiment.id,
            user_id=user_id,
            variant=variant,
        )
        db.add(assignment)
        db.commit()
        logger.info("A/B: user %d assigned to variant %s for experiment %d",
                     user_id, variant, experiment.id)

    model_name = experiment.variant_a_model if assignment.variant == "A" else experiment.variant_b_model

    return {
        "model_name": model_name,
        "variant": assignment.variant,
        "experiment_id": experiment.id,
    }
