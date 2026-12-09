"""A fake engine for tests and local development: no network, no GPU."""

import time

from Bio.SeqUtils import seq3

from app.predictors.base import PredictedStructure, Predictor


class MockPredictor(Predictor):
    delay_seconds = 2.0  # pretend to work, so you can watch the job's status change

    def predict(self, sequence: str) -> PredictedStructure:
        time.sleep(self.delay_seconds)
        return PredictedStructure(data=mock_pdb(sequence).encode(), format="pdb")


def mock_pdb(sequence: str) -> str:
    """A straight chain of C-alpha atoms, 3.8 Å apart, written as a PDB file.

    Like AlphaFold and ESMFold, pLDDT goes in the B-factor column. The first and last
    five residues get low confidence (40), the rest high (90), as floppy ends often do.
    """
    lines = []
    for i, letter in enumerate(sequence, start=1):
        plddt = 40.0 if i <= 5 or i > len(sequence) - 5 else 90.0
        lines.append(
            f"ATOM  {i:5d}  CA  {seq3(letter).upper()} A{i:4d}    "
            f"{i * 3.8:8.3f}{0.0:8.3f}{0.0:8.3f}{1.0:6.2f}{plddt:6.2f}           C"
        )
    lines.append("END")
    return "\n".join(lines) + "\n"
