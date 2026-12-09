"""Tests for creating and reading prediction jobs."""

import pytest
from fastapi.testclient import TestClient

# Human Calmodulin-1, first 40 residues
SEQUENCE = "MADQLTEEQIAEFKEAFSLFDKDGDGTITTKELGTVMRSL"


def submit(client: TestClient, **overrides):
    body = {"name": "Calmodulin-1", "sequence": SEQUENCE} | overrides
    return client.post("/v1/jobs/predict", json=body)


def test_create_job_returns_202_and_a_queued_job(client: TestClient) -> None:
    response = submit(client)

    assert response.status_code == 202
    job = response.json()
    assert job["status"] == "queued"
    assert job["kind"] == "predict"
    assert job["engine"] == "esmfold"
    assert job["attempts"] == 0


def test_get_job_returns_the_saved_job(client: TestClient) -> None:
    created = submit(client).json()

    response = client.get(f"/v1/jobs/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_get_unknown_job_returns_404(client: TestClient) -> None:
    assert client.get("/v1/jobs/999999").status_code == 404


def test_same_sequence_is_stored_as_one_protein(client: TestClient) -> None:
    first = submit(client).json()
    # Lowercase with line breaks, as pasted from a FASTA file
    pasted = SEQUENCE[:20].lower() + "\n" + SEQUENCE[20:].lower()
    second = submit(client, sequence=pasted).json()

    assert second["id"] != first["id"]
    assert second["protein_id"] == first["protein_id"]


@pytest.mark.parametrize(
    ("sequence", "engine", "message"),
    [
        ("MADQLTEEQIAEFKEAFSLB1", "esmfold", "invalid residue letters 1, B"),
        ("MADQLTEEQ", "esmfold", "sequence has 9 residues; must be 16-2700"),
        ("A" * 2701, "mock", "sequence has 2701 residues; must be 16-2700"),
        ("A" * 401, "esmfold", "engine 'esmfold' accepts at most 400"),
    ],
)
def test_bad_sequences_return_422(
    client: TestClient, sequence: str, engine: str, message: str
) -> None:
    response = submit(client, sequence=sequence, engine=engine)

    assert response.status_code == 422
    assert message in response.json()["detail"][0]["msg"]


def test_long_sequence_is_accepted_by_mock_engine(client: TestClient) -> None:
    assert submit(client, sequence="A" * 401, engine="mock").status_code == 202


def test_unknown_engine_returns_422(client: TestClient) -> None:
    assert submit(client, engine="alphafold9").status_code == 422
