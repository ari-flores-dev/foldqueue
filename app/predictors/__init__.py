"""Engines by name. Add a new engine here once it implements Predictor."""

from app.predictors.base import Predictor
from app.predictors.mock import MockPredictor

PREDICTORS: dict[str, Predictor] = {"mock": MockPredictor()}
