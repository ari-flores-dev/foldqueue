"""Job routes. Thin: validate input (via schemas), call a service, shape the response."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import JobOut, PredictRequest
from app.services import jobs

router = APIRouter(prefix="/v1/jobs", tags=["jobs"])
Db = Annotated[Session, Depends(get_db)]


@router.post("/predict", status_code=status.HTTP_202_ACCEPTED, response_model=JobOut)
def create_predict_job(request: PredictRequest, db: Db):
    """Queue a structure prediction. Returns 202 because the work happens later."""
    return jobs.create_predict_job(db, request)


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: int, db: Db):
    job = jobs.get_job(db, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"job {job_id} not found")
    return job
