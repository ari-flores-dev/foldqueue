"""Database tables."""

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

JOB_STATUSES = ("queued", "running", "succeeded", "failed", "cancelled")


class Protein(Base):
    __tablename__ = "proteins"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    sequence: Mapped[str] = mapped_column(Text)
    # SHA-256 of the sequence, so the same protein is stored once
    sequence_hash: Mapped[str] = mapped_column(String(64), unique=True)
    uniprot_id: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (CheckConstraint(f"status IN {JOB_STATUSES}", name="ck_jobs_status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    protein_id: Mapped[int] = mapped_column(ForeignKey("proteins.id"))
    kind: Mapped[str] = mapped_column(String(20))  # predict / import / lookup
    engine: Mapped[str] = mapped_column(String(50))
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    attempts: Mapped[int] = mapped_column(default=0)
    max_attempts: Mapped[int] = mapped_column(default=3)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]

    protein: Mapped[Protein] = relationship()


class Prediction(Base):
    """One predicted model. AlphaFold Server imports give 5 ranked models per job."""

    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"), index=True)
    protein_id: Mapped[int] = mapped_column(ForeignKey("proteins.id"), index=True)
    rank: Mapped[int] = mapped_column(default=0)
    mean_plddt: Mapped[float]
    ptm: Mapped[float | None]
    iptm: Mapped[float | None]
    structure_key: Mapped[str] = mapped_column(String(300))  # object key in MinIO
    format: Mapped[str] = mapped_column(String(10))  # pdb / cif


class ResidueScore(Base):
    """Per-residue confidence, so you can query e.g. all residues below pLDDT 50."""

    __tablename__ = "residue_scores"

    prediction_id: Mapped[int] = mapped_column(ForeignKey("predictions.id"), primary_key=True)
    chain: Mapped[str] = mapped_column(String(4), primary_key=True)
    residue_index: Mapped[int] = mapped_column(primary_key=True)
    residue_name: Mapped[str] = mapped_column(String(3))
    plddt: Mapped[float]
