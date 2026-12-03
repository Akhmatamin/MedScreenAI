"""Diabetes risk model (LightGBM, CDC BRFSS 2015)."""
import json
from pathlib import Path

import joblib
import pandas as pd

from medscreen.domain.risk import RiskThresholds
from medscreen.domain.risk_factors import Features


class LightGBMDiabetesModel:
    def __init__(self, model_path: Path, meta_path: Path):
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        self._model = joblib.load(model_path)
        self._columns = meta["features"]
        self.thresholds = RiskThresholds(**meta["thresholds"])
        self.base_rate = meta["base_rate"]

    def probability(self, features: Features) -> float:
        return float(self._model.predict_proba(self._frame(features))[0, 1])

    def contributions(self, features: Features) -> dict[str, float]:
        values = self._model.predict(self._frame(features), pred_contrib=True)[0][:-1]  # the last one is the bias
        return {name: float(v) for name, v in zip(self._columns, values)}

    def _frame(self, features: Features) -> pd.DataFrame:
        return pd.DataFrame([features])[self._columns].astype(float)
