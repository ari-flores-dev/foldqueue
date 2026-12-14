"""Read per-residue confidence (pLDDT) out of structure files."""

import io
from dataclasses import dataclass

from Bio.PDB import PDBParser


@dataclass
class ResidueConfidence:
    chain: str
    residue_index: int
    residue_name: str
    plddt: float


def plddt_from_pdb(data: bytes) -> list[ResidueConfidence]:
    """AlphaFold and ESMFold store pLDDT in each atom's B-factor column.

    Every atom in a residue carries the same value, so one atom per residue is enough:
    the C-alpha when present, otherwise the residue's first atom.
    """
    structure = PDBParser(QUIET=True).get_structure("prediction", io.StringIO(data.decode()))
    model = next(structure.get_models())  # predictions hold one model per file
    scores = []
    for chain in model:
        for residue in chain:
            atom = residue["CA"] if "CA" in residue else next(residue.get_atoms())
            scores.append(
                ResidueConfidence(
                    chain=chain.id,
                    residue_index=residue.id[1],
                    residue_name=residue.get_resname(),
                    plddt=atom.get_bfactor(),
                )
            )
    return scores
