"""Request and response bodies. Input validation happens here, at the API boundary."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# The 20 standard amino acids plus X (unknown)
AMINO_ACIDS = set("ACDEFGHIKLMNPQRSTVWYX")
MIN_LENGTH = 16
MAX_LENGTH = 2700
# Longest sequence each engine accepts
ENGINE_MAX_LENGTH = {"esmfold": 400, "mock": MAX_LENGTH}


class PredictRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    sequence: str
    engine: Literal["esmfold", "mock"] = "esmfold"

    @field_validator("sequence")
    @classmethod
    def check_sequence(cls, value: str) -> str:
        # Accept pasted sequences with spaces, line breaks or lowercase letters
        sequence = "".join(value.split()).upper()
        invalid = sorted(set(sequence) - AMINO_ACIDS)
        if invalid:
            raise ValueError(
                f"invalid residue letters {', '.join(invalid)}; "
                "use the 20 standard amino acids or X"
            )
        if not MIN_LENGTH <= len(sequence) <= MAX_LENGTH:
            raise ValueError(
                f"sequence has {len(sequence)} residues; must be {MIN_LENGTH}-{MAX_LENGTH}"
            )
        return sequence

    @model_validator(mode="after")
    def check_engine_limit(self) -> "PredictRequest":
        limit = ENGINE_MAX_LENGTH[self.engine]
        if len(self.sequence) > limit:
            raise ValueError(
                f"sequence has {len(self.sequence)} residues; "
                f"engine '{self.engine}' accepts at most {limit}"
            )
        return self


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    protein_id: int
    kind: str
    engine: str
    status: str
    attempts: int
    max_attempts: int
    error: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
