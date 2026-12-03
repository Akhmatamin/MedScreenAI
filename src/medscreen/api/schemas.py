"""HTTP contracts. Domain objects are converted here, so the domain knows nothing about HTTP."""
import base64

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from medscreen.domain.assistant import AnswerStatus, Language
from medscreen.domain.questionnaire import Questionnaire, Sex
from medscreen.domain.retina import EyeAssessment, EyeStatus
from medscreen.domain.risk import RiskLevel
from medscreen.domain.triage import CaseCard, Urgency


class FromDomain(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------- requests

class QuestionnaireIn(BaseModel):
    """Possible value ranges are checked by the domain, so every client gets the same messages."""
    age_years: int = Field(examples=[45])
    height_cm: float = Field(examples=[170])
    weight_kg: float = Field(examples=[75])
    sex: Sex = Field(examples=["female"])
    high_blood_pressure: bool = False
    high_cholesterol: bool = False
    stroke: bool = False
    heart_disease: bool = False
    difficulty_walking: bool = False
    general_health: int = Field(3, description="1 = excellent ... 5 = poor")
    poor_mental_health_days: int = Field(0, description="in the last 30 days")
    poor_physical_health_days: int = Field(0, description="in the last 30 days")
    physically_active: bool = True
    smoked_100_cigarettes: bool = False
    daily_fruit: bool = True
    daily_vegetables: bool = True
    heavy_alcohol: bool = False

    def to_domain(self) -> Questionnaire:
        return Questionnaire(**self.model_dump())


# ---------------------------------------------------------------- screening

class RiskFactorOut(FromDomain):
    feature: str
    name: str
    value: float
    value_text: str
    impact: float
    changeable: bool


class WhatIfSchema(FromDomain):
    change: str = Field(max_length=200)
    risk_before: float
    risk_after: float


class RiskOut(FromDomain):
    risk: float
    level: RiskLevel
    base_rate: float
    times_average: float
    features: dict[str, float]
    top_factors: list[RiskFactorOut]
    what_if: list[WhatIfSchema]
    note: str


class EyeOut(BaseModel):
    status: EyeStatus
    usable: bool
    message: str
    prob_referable: float | None
    confidence: float | None
    confident: bool
    probs: dict[str, float] | None
    gradcam_png_base64: str | None
    note: str

    @classmethod
    def from_domain(cls, eye: EyeAssessment) -> "EyeOut":
        gradcam = base64.b64encode(eye.gradcam_png).decode() if eye.gradcam_png else None
        return cls(status=eye.status, usable=eye.usable, message=eye.message, prob_referable=eye.prob_referable,
                   confidence=eye.confidence, confident=eye.confident, probs=eye.probs,
                   gradcam_png_base64=gradcam, note=eye.note)


class CardFactorSchema(FromDomain):
    name: str = Field(max_length=200)
    value: str = Field(max_length=200)


class CardRiskSchema(FromDomain):
    risk: float = Field(ge=0, le=1)
    level: RiskLevel
    times_average: float
    top_factors: list[CardFactorSchema] = Field(max_length=10)
    what_if: list[WhatIfSchema] = Field(max_length=10)


class CardEyeSchema(FromDomain):
    status: EyeStatus
    prob_referable: float | None = Field(ge=0, le=1)
    confidence: float | None = Field(ge=0, le=1)
    message: str = Field(max_length=300)


class CaseCardSchema(FromDomain):
    """Returned by /screen and sent back by the client to the assistant, so it is both output and input."""
    scenario: str = Field(max_length=50)
    title: str = Field(max_length=200)
    urgency: Urgency
    urgency_label: str = Field(max_length=100)
    contradiction: bool
    actions: list[str] = Field(max_length=10)
    rag_queries: list[str] = Field(max_length=10)
    ml: CardRiskSchema | None
    eye: CardEyeSchema | None
    has_diabetes: bool
    note: str = Field(max_length=300)

    def to_domain(self) -> CaseCard:
        return TypeAdapter(CaseCard).validate_python(self.model_dump())


class ScreeningOut(BaseModel):
    ml: RiskOut | None
    eye: EyeOut | None
    card: CaseCardSchema


# ---------------------------------------------------------------- assistant

class ExplainIn(BaseModel):
    card: CaseCardSchema


class ChatIn(BaseModel):
    question: str
    card: CaseCardSchema | None = None


class SourceOut(FromDomain):
    number: int
    doc: str
    title: str
    page: int
    text: str
    score: float


class AnswerOut(FromDomain):
    status: AnswerStatus
    text: str
    language: Language
    sources: list[SourceOut]
    cited: list[int]
    unverified_numbers: list[str]


class AssistantStatusOut(BaseModel):
    available: bool
    message: str | None = None
    llm: str | None = None
    embed_model: str | None = None


# ---------------------------------------------------------------- errors

class ErrorOut(BaseModel):
    code: str
    message: str
    details: list[str] = []
