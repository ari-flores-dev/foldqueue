"""Tests for reading pLDDT out of structure files."""

from pathlib import Path

from app.parsing.structures import ResidueConfidence, plddt_from_pdb
from app.predictors.mock import mock_pdb

FIXTURES = Path(__file__).parent / "fixtures"


def test_reads_one_score_per_residue_across_chains() -> None:
    scores = plddt_from_pdb((FIXTURES / "two_chains.pdb").read_bytes())

    assert scores == [
        ResidueConfidence(chain="A", residue_index=1, residue_name="MET", plddt=35.5),
        ResidueConfidence(chain="A", residue_index=2, residue_name="ALA", plddt=92.25),
        ResidueConfidence(chain="B", residue_index=1, residue_name="GLY", plddt=71.0),
    ]


def test_mock_structure_parses_back_to_its_sequence() -> None:
    sequence = "MADQLTEEQIAEFKEAFSLX"

    scores = plddt_from_pdb(mock_pdb(sequence).encode())

    assert [s.residue_name for s in scores][:3] == ["MET", "ALA", "ASP"]
    assert len(scores) == len(sequence)
    assert [s.plddt for s in scores[4:6]] == [40.0, 90.0]  # low ends, confident middle
