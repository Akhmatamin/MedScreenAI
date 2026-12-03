"""Triage: turns the ML and DL results into one case card.

The CODE decides here, not the LLM. The LLM only explains the card, based on documents (RAG).
"""
from dataclasses import dataclass
from enum import StrEnum

from medscreen.domain.errors import InvalidQuestionnaire
from medscreen.domain.retina import EyeAssessment, EyeStatus
from medscreen.domain.risk import RiskAssessment, RiskLevel, WhatIf

CARD_NOTE = "Informational estimate, not a diagnosis. The decision is made by a doctor."


class Urgency(StrEnum):
    ROUTINE = "routine"
    SOON = "soon"
    URGENT = "urgent"


URGENCY_LABELS = {Urgency.ROUTINE: "routine check-up", Urgency.SOON: "within the next few weeks",
                  Urgency.URGENT: "as soon as possible"}


@dataclass(frozen=True)
class CardFactor:
    name: str
    value: str


@dataclass(frozen=True)
class CardRisk:
    risk: float
    level: RiskLevel
    times_average: float
    top_factors: list[CardFactor]
    what_if: list[WhatIf]


@dataclass(frozen=True)
class CardEye:
    status: EyeStatus
    prob_referable: float | None
    confidence: float | None
    message: str


@dataclass(frozen=True)
class CaseCard:
    """Everything the assistant knows about the user: numbers and facts only, no images."""
    scenario: str
    title: str
    urgency: Urgency
    urgency_label: str
    contradiction: bool
    actions: list[str]
    rag_queries: list[str]
    ml: CardRisk | None
    eye: CardEye | None
    has_diabetes: bool
    note: str = CARD_NOTE


@dataclass(frozen=True)
class Scenario:
    title: str
    urgency: Urgency
    actions: tuple[str, ...]
    queries: tuple[str, ...]
    contradiction: bool = False


SCENARIOS = {
    "diabetes_dr": Scenario(
        "Diabetes + signs of retinopathy", Urgency.URGENT,
        ("See an ophthalmologist as soon as possible",
         "Discuss blood sugar (HbA1c) and blood pressure control with an endocrinologist"),
        ("treatment of diabetic retinopathy", "blood glucose control in diabetic retinopathy")),
    "diabetes_eye_ok": Scenario(
        "Diabetes, no signs of retinopathy in the photo", Urgency.ROUTINE,
        ("Keep having your eyes examined at least once a year", "Keep blood sugar and blood pressure under control"),
        ("how often to have eyes examined with diabetes", "prevention of diabetes complications")),
    "diabetes_no_eye": Scenario(
        "Diabetes, no usable eye result", Urgency.SOON,
        ("Have a fundus examination: with diabetes it is recommended every year",),
        ("how often to have eyes examined with diabetes", "diabetic retinopathy symptoms")),
    "high_risk_dr": Scenario(
        "Elevated diabetes risk + signs of retinopathy", Urgency.URGENT,
        ("Take a blood sugar test (HbA1c, fasting glucose)", "See an ophthalmologist and an endocrinologist"),
        ("diagnosis of diabetes HbA1c test", "diabetic retinopathy what to do")),
    "contradiction": Scenario(
        "Contradiction: the questionnaire risk is low, but the photo shows signs of retinopathy", Urgency.URGENT,
        ("Take a blood sugar test (HbA1c): diabetes may have gone unnoticed",
         "See an ophthalmologist: similar changes also happen with high blood pressure"),
        ("undiagnosed diabetes", "causes of diabetic retinopathy", "diagnosis of diabetes HbA1c test"),
        contradiction=True),
    "high_risk_eye_ok": Scenario(
        "High diabetes risk, the eye looks fine for now", Urgency.SOON,
        ("Take a blood sugar test (HbA1c)", "Start changing your lifestyle (see \"What you can change\")"),
        ("prevention of type 2 diabetes", "diagnosis of diabetes HbA1c test")),
    "medium_risk": Scenario(
        "Medium diabetes risk", Urgency.SOON,
        ("Check your blood sugar at the next planned check-up", "Prevention: weight, activity, nutrition"),
        ("prevention of type 2 diabetes", "diabetes screening in adults")),
    "high_risk": Scenario(
        "High diabetes risk", Urgency.SOON,
        ("Take a blood sugar test (HbA1c)", "Have a fundus examination"),
        ("prevention of type 2 diabetes", "diagnosis of diabetes HbA1c test")),
    "low_risk": Scenario(
        "Low diabetes risk", Urgency.ROUTINE,
        ("Keep up a healthy lifestyle", "Have routine check-ups for your age"),
        ("healthy lifestyle diabetes prevention",)),
}

# Risk feature -> search query for the documents
FACTOR_QUERIES = {
    "HighBP": "blood pressure control and diabetes risk",
    "HighChol": "high cholesterol and type 2 diabetes risk",
    "BMI": "weight loss to prevent type 2 diabetes",
    "PhysActivity": "WHO physical activity recommendations for adults",
    "Fruits": "healthy diet to prevent diabetes",
    "Veggies": "healthy diet to prevent diabetes",
    "HvyAlcoholConsump": "alcohol and diabetes risk",
    "Smoker": "smoking and diabetes complications",
    "Age": "diabetes screening in adults over 45",
    "HeartDiseaseorAttack": "heart disease and diabetes",
    "Stroke": "stroke and diabetes",
}


def _scenario_key(level: RiskLevel | None, eye: EyeStatus | None, has_diabetes: bool) -> str:
    if has_diabetes:
        return {EyeStatus.REFERABLE: "diabetes_dr", EyeStatus.NORMAL: "diabetes_eye_ok"}.get(eye, "diabetes_no_eye")
    if eye == EyeStatus.REFERABLE:
        return "contradiction" if level == RiskLevel.LOW else "high_risk_dr"
    if eye == EyeStatus.NORMAL and level == RiskLevel.HIGH:
        return "high_risk_eye_ok"
    # no photo, an unusable photo or an unsure model: rely on the questionnaire
    return {RiskLevel.HIGH: "high_risk", RiskLevel.MEDIUM: "medium_risk", RiskLevel.LOW: "low_risk"}[level]


def decide(risk: RiskAssessment | None, eye: EyeAssessment | None, has_diabetes: bool = False) -> CaseCard:
    if has_diabetes:
        risk = None  # the diagnosis is already known, so the risk is meaningless
    elif risk is None:
        raise InvalidQuestionnaire("Fill in the questionnaire, or state that diabetes is already diagnosed.")

    key = _scenario_key(risk.level if risk else None, eye.status if eye else None, has_diabetes)
    scenario = SCENARIOS[key]
    actions = list(scenario.actions)
    if eye and eye.status == EyeStatus.LOW_CONFIDENCE:
        actions.append("The model is not sure about the photo: show it to an ophthalmologist")
    if eye and not eye.usable:
        actions.append("The photo could not be analysed: upload a good quality colour fundus photo")

    factors = risk.top_factors if risk else []
    queries = list(scenario.queries) + [FACTOR_QUERIES[f.feature] for f in factors if f.feature in FACTOR_QUERIES]

    return CaseCard(
        scenario=key, title=scenario.title, urgency=scenario.urgency,
        urgency_label=URGENCY_LABELS[scenario.urgency], contradiction=scenario.contradiction,
        actions=actions, rag_queries=list(dict.fromkeys(queries)),
        ml=CardRisk(risk=risk.risk, level=risk.level, times_average=risk.times_average,
                    top_factors=[CardFactor(f.name, f.value_text) for f in factors],
                    what_if=risk.what_if) if risk else None,
        eye=CardEye(status=eye.status, prob_referable=eye.prob_referable,
                    confidence=eye.confidence, message=eye.message) if eye else None,
        has_diabetes=has_diabetes)
