"""Job logic. Routes and tasks call these functions; only services touch the database."""

import hashlib
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import Job, Prediction, Protein, ResidueScore
from app.parsing.structures import plddt_from_pdb
from app.predictors import PREDICTORS
from app.schemas import PredictRequest
from app.services import storage
from app.worker.celery_app import celery_app


def create_predict_job(db: Session, request: PredictRequest) -> Job:
    """Save the protein (once per unique sequence) and a queued job, then queue the work."""
    sequence_hash = hashlib.sha256(request.sequence.encode()).hexdigest()
    protein = db.scalar(select(Protein).where(Protein.sequence_hash == sequence_hash))
    # shortcut: two simultaneous requests for a new sequence can both miss here and one
    # fails on the unique hash; switch to INSERT ... ON CONFLICT if that ever happens.
    if protein is None:
        protein = Protein(name=request.name, sequence=request.sequence, sequence_hash=sequence_hash)
        db.add(protein)
        db.flush()  # assigns protein.id

    job = Job(protein_id=protein.id, kind="predict", engine=request.engine)
    db.add(job)
    db.commit()
    db.refresh(job)  # load server defaults such as created_at
    # Send by name, so this module doesn't import the task module (which imports this one)
    celery_app.send_task("run_prediction", args=[job.id])
    return job


def get_job(db: Session, job_id: int) -> Job | None:
    return db.get(Job, job_id)


def run_prediction_job(db: Session, job_id: int) -> None:
    """Run a queued job: predict, store the file, save the scores. Safe to call twice."""
    # Claim the job in one atomic UPDATE: only a job that is still queued moves to
    # running, so if the same task runs twice, the second run does nothing.
    claimed = db.execute(
        update(Job)
        .where(Job.id == job_id, Job.status == "queued")
        .values(status="running", started_at=datetime.now(UTC), attempts=Job.attempts + 1)
    ).rowcount
    db.commit()
    if not claimed:
        return

    job = db.get(Job, job_id)
    try:
        predictor = PREDICTORS.get(job.engine)
        if predictor is None:
            raise ValueError(f"engine '{job.engine}' is not available yet")

        structure = predictor.predict(job.protein.sequence)
        key = f"jobs/{job.id}/rank_0.{structure.format}"
        storage.put(key, structure.data)

        scores = plddt_from_pdb(structure.data)
        prediction = Prediction(
            job_id=job.id,
            protein_id=job.protein_id,
            mean_plddt=round(sum(s.plddt for s in scores) / len(scores), 2),
            structure_key=key,
            format=structure.format,
        )
        db.add(prediction)
        db.flush()  # assigns prediction.id
        db.add_all(ResidueScore(prediction_id=prediction.id, **vars(s)) for s in scores)
        job.status = "succeeded"
    except Exception as error:
        # shortcut: every error fails the job at once; milestone 4 adds retries for
        # timeouts and server errors.
        db.rollback()
        job.status = "failed"
        job.error = str(error)
    job.finished_at = datetime.now(UTC)
    db.commit()
