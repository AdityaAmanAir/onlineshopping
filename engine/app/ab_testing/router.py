"""
A/B Testing experiment management endpoints.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models.tables import ABExperiment, ABAssignment
from app.ab_testing import schemas
from app.ab_testing.analyzer import analyze_experiment

router = APIRouter(prefix="/ab", tags=["A/B Testing"])


@router.post("/experiments", response_model=schemas.ExperimentResponse, status_code=status.HTTP_201_CREATED)
def create_experiment(payload: schemas.ExperimentCreate, db: Session = Depends(get_db)):
    """Create a new A/B experiment (starts in 'draft' status)."""
    existing = db.query(ABExperiment).filter(ABExperiment.name == payload.name).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Experiment name already exists")

    experiment = ABExperiment(
        name=payload.name,
        description=payload.description,
        variant_a_model=payload.variant_a_model,
        variant_b_model=payload.variant_b_model,
        traffic_split=payload.traffic_split,
        status="draft",
    )
    db.add(experiment)
    db.commit()
    db.refresh(experiment)

    return _enrich_response(db, experiment)


@router.get("/experiments", response_model=list[schemas.ExperimentResponse])
def list_experiments(db: Session = Depends(get_db)):
    """List all experiments."""
    experiments = db.query(ABExperiment).order_by(ABExperiment.created_at.desc()).all()
    return [_enrich_response(db, e) for e in experiments]


@router.get("/experiments/{experiment_id}", response_model=schemas.ExperimentResponse)
def get_experiment(experiment_id: int, db: Session = Depends(get_db)):
    """Get a single experiment by ID."""
    experiment = db.query(ABExperiment).filter(ABExperiment.id == experiment_id).first()
    if not experiment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experiment not found")
    return _enrich_response(db, experiment)


@router.post("/experiments/{experiment_id}/start", response_model=schemas.ExperimentResponse)
def start_experiment(experiment_id: int, db: Session = Depends(get_db)):
    """
    Transition an experiment from 'draft' to 'running'.
    Only one experiment can be running at a time.
    """
    experiment = db.query(ABExperiment).filter(ABExperiment.id == experiment_id).first()
    if not experiment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experiment not found")
    if experiment.status != "draft":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail=f"Cannot start experiment in '{experiment.status}' status")

    # Ensure no other experiment is running
    running = db.query(ABExperiment).filter(ABExperiment.status == "running").first()
    if running:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail=f"Experiment '{running.name}' is already running. Conclude it first.")

    experiment.status = "running"
    experiment.start_date = datetime.now(timezone.utc)
    db.commit()
    db.refresh(experiment)
    return _enrich_response(db, experiment)


@router.get("/experiments/{experiment_id}/results", response_model=schemas.AnalysisResult)
def get_results(experiment_id: int, db: Session = Depends(get_db)):
    """Run statistical analysis on the experiment and return results."""
    experiment = db.query(ABExperiment).filter(ABExperiment.id == experiment_id).first()
    if not experiment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experiment not found")

    result = analyze_experiment(db, experiment_id)
    return result


@router.post("/experiments/{experiment_id}/conclude", response_model=schemas.ExperimentResponse)
def conclude_experiment(
    experiment_id: int,
    payload: schemas.ExperimentConclude,
    db: Session = Depends(get_db),
):
    """
    Conclude a running experiment. If override_winner is not provided,
    the system determines the winner from statistical analysis.
    """
    experiment = db.query(ABExperiment).filter(ABExperiment.id == experiment_id).first()
    if not experiment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experiment not found")
    if experiment.status != "running":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail=f"Cannot conclude experiment in '{experiment.status}' status")

    # Determine winner
    if payload.override_winner:
        winner = payload.override_winner
    else:
        analysis = analyze_experiment(db, experiment_id)
        rec = analysis.get("recommendation", "")
        if "Variant B" in rec:
            winner = "B"
        elif "Variant A" in rec:
            winner = "A"
        else:
            winner = None  # No significant difference

    experiment.status = "completed"
    experiment.end_date = datetime.now(timezone.utc)
    experiment.winner = winner
    db.commit()
    db.refresh(experiment)
    return _enrich_response(db, experiment)


def _enrich_response(db: Session, experiment: ABExperiment) -> dict:
    """Add assignment counts to the experiment response."""
    count_a = db.query(func.count(ABAssignment.id)).filter(
        ABAssignment.experiment_id == experiment.id, ABAssignment.variant == "A"
    ).scalar() or 0
    count_b = db.query(func.count(ABAssignment.id)).filter(
        ABAssignment.experiment_id == experiment.id, ABAssignment.variant == "B"
    ).scalar() or 0

    return {
        "id": experiment.id,
        "name": experiment.name,
        "description": experiment.description,
        "variant_a_model": experiment.variant_a_model,
        "variant_b_model": experiment.variant_b_model,
        "traffic_split": experiment.traffic_split,
        "status": experiment.status,
        "winner": experiment.winner,
        "start_date": experiment.start_date,
        "end_date": experiment.end_date,
        "created_at": experiment.created_at,
        "assignment_count_a": count_a,
        "assignment_count_b": count_b,
    }
