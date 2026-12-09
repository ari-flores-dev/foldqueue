"""Tests for running a prediction job, as the worker does."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Job, Prediction, ResidueScore
from app.schemas import PredictRequest
from app.services import jobs

SEQUENCE = "MADQLTEEQIAEFKEAFSLFDKDGDGTITTKELGTVMRSL"  # 40 residues


def queued_job(db: Session, engine: str = "mock") -> Job:
    return jobs.create_predict_job(
        db, PredictRequest(name="Calmodulin-1", sequence=SEQUENCE, engine=engine)
    )


def test_creating_a_job_queues_the_task(db: Session, sent_tasks: list) -> None:
    job = queued_job(db)

    assert sent_tasks == [("run_prediction", [job.id])]


def test_run_stores_structure_and_scores(db: Session, stored_files: dict) -> None:
    job = queued_job(db)

    jobs.run_prediction_job(db, job.id)

    db.refresh(job)
    assert job.status == "succeeded"
    assert job.attempts == 1
    assert job.started_at is not None and job.finished_at is not None

    prediction = db.scalars(select(Prediction).where(Prediction.job_id == job.id)).one()
    assert prediction.structure_key == f"jobs/{job.id}/rank_0.pdb"
    assert prediction.structure_key in stored_files
    # 10 end residues at 40 and 30 middle residues at 90
    assert prediction.mean_plddt == round((10 * 40 + 30 * 90) / 40, 2)

    count = db.scalar(select(func.count()).where(ResidueScore.prediction_id == prediction.id))
    assert count == len(SEQUENCE)


def test_running_twice_does_not_duplicate(db: Session) -> None:
    job = queued_job(db)

    jobs.run_prediction_job(db, job.id)
    jobs.run_prediction_job(db, job.id)

    db.refresh(job)
    assert job.attempts == 1
    assert db.scalar(select(func.count()).where(Prediction.job_id == job.id)) == 1


def test_unavailable_engine_fails_the_job_with_a_message(db: Session) -> None:
    job = queued_job(db, engine="esmfold")

    jobs.run_prediction_job(db, job.id)

    db.refresh(job)
    assert job.status == "failed"
    assert job.error == "engine 'esmfold' is not available yet"
    assert job.finished_at is not None
