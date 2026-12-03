"""What the use cases need from the outside world. Implementations live in `infrastructure`."""
from typing import Protocol

from medscreen.domain.assistant import Passage
from medscreen.domain.retina import EyeAssessment
from medscreen.domain.risk import RiskThresholds
from medscreen.domain.risk_factors import Features


class DiabetesModel(Protocol):
    thresholds: RiskThresholds
    base_rate: float  # average share of people with diabetes in the dataset

    def probability(self, features: Features) -> float: ...

    def contributions(self, features: Features) -> dict[str, float]:
        """Feature -> how much it pushes the risk up (+) or down (-) for this person."""


class RetinaAnalyzer(Protocol):
    def analyze(self, image: bytes) -> EyeAssessment:
        """Raises InvalidImage or RetinaModelUnavailable."""


class ChatModel(Protocol):
    name: str

    def complete(self, system: str, user: str, temperature: float) -> str:
        """Raises AssistantUnavailable."""


class Retriever(Protocol):
    min_score: float  # below this similarity a passage does not count as an answer

    def search(self, queries: list[str], top_k: int) -> list[Passage]:
        """The best passages over all queries, without duplicates, best first."""
