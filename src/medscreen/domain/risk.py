"""Result of the diabetes risk assessment."""
from dataclasses import dataclass
from enum import StrEnum

RISK_NOTE = "Informational estimate based on a CDC survey (USA, 2015). Not a diagnosis."


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass(frozen=True)
class RiskThresholds:
    low_below: float
    high_from: float

    def level(self, probability: float) -> RiskLevel:
        if probability < self.low_below:
            return RiskLevel.LOW
        return RiskLevel.HIGH if probability >= self.high_from else RiskLevel.MEDIUM


@dataclass(frozen=True)
class RiskFactor:
    feature: str
    name: str
    value: float
    value_text: str
    impact: float
    changeable: bool


@dataclass(frozen=True)
class WhatIf:
    change: str
    risk_before: float
    risk_after: float


@dataclass(frozen=True)
class RiskAssessment:
    risk: float
    level: RiskLevel
    base_rate: float
    times_average: float
    features: dict[str, float]
    top_factors: list[RiskFactor]
    what_if: list[WhatIf]
    note: str = RISK_NOTE
