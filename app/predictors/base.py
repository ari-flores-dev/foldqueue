"""The interface every prediction engine implements."""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class PredictedStructure:
    data: bytes  # the structure file's contents
    format: str  # "pdb" or "cif"


class Predictor(ABC):
    @abstractmethod
    def predict(self, sequence: str) -> PredictedStructure:
        """Predict the structure of one protein chain."""
