"""Use case: the full screening. Questionnaire + optional fundus photo -> case card."""
from dataclasses import dataclass

from medscreen.application.assess_risk import AssessDiabetesRisk
from medscreen.application.ports import RetinaAnalyzer
from medscreen.domain.errors import InvalidQuestionnaire
from medscreen.domain.questionnaire import Questionnaire
from medscreen.domain.retina import EyeAssessment
from medscreen.domain.risk import RiskAssessment
from medscreen.domain.triage import CaseCard, decide


@dataclass(frozen=True)
class ScreeningResult:
    risk: RiskAssessment | None
    eye: EyeAssessment | None
    card: CaseCard


class RunScreening:
    def __init__(self, assess_risk: AssessDiabetesRisk, retina: RetinaAnalyzer):
        self._assess_risk = assess_risk
        self._retina = retina

    def execute(self, questionnaire: Questionnaire | None, image: bytes | None,
                has_diabetes: bool = False) -> ScreeningResult:
        risk = None
        if not has_diabetes:  # with a known diagnosis only the eye matters
            if questionnaire is None:
                raise InvalidQuestionnaire("Fill in the questionnaire, or state that diabetes is already diagnosed.")
            risk = self._assess_risk.execute(questionnaire)
        eye = self._retina.analyze(image) if image else None
        return ScreeningResult(risk=risk, eye=eye, card=decide(risk, eye, has_diabetes))
