"""Job logic. Routes call these functions; only services touch the database."""

import hashlib

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Job, Protein
from app.schemas import PredictRequest


def create_predict_job(db: Session, request: PredictRequest) -> Job:
    """Save the protein (once per unique sequence) and a queued prediction job."""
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
    return job


def get_job(db: Session, job_id: int) -> Job | None:
    return db.get(Job, job_id)
