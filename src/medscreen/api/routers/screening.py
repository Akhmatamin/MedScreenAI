from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from medscreen.api.dependencies import ContainerDep, read_image
from medscreen.api.errors import ERROR_RESPONSES
from medscreen.api.schemas import CaseCardSchema, EyeOut, QuestionnaireIn, RiskOut, ScreeningOut

router = APIRouter(tags=["screening"], responses=ERROR_RESPONSES)


@router.post("/ml/predict")
def predict_risk(questionnaire: QuestionnaireIn, container: ContainerDep) -> RiskOut:
    """Diabetes risk from the questionnaire."""
    return RiskOut.model_validate(container.assess_risk.execute(questionnaire.to_domain()))


@router.post("/dl/predict")
def predict_eye(image: Annotated[UploadFile, File()], container: ContainerDep) -> EyeOut:
    """Fundus photo check."""
    return EyeOut.from_domain(container.retina.analyze(read_image(image, container.settings.max_image_mb)))


@router.post("/screen")
def screen(container: ContainerDep,
           questionnaire: Annotated[str | None, Form(description="QuestionnaireIn as a JSON string")] = None,
           has_diabetes: Annotated[bool, Form(description="Already diagnosed: the questionnaire is not used")] = False,
           image: Annotated[UploadFile | None, File(description="Colour fundus photo, optional")] = None,
           ) -> ScreeningOut:
    """Full screening: questionnaire + optional photo -> case card."""
    answers = None
    if questionnaire and not has_diabetes:
        try:
            answers = QuestionnaireIn.model_validate_json(questionnaire).to_domain()
        except ValidationError as e:
            raise RequestValidationError(e.errors()) from e
    photo = read_image(image, container.settings.max_image_mb) if image else None
    result = container.screening.execute(answers, photo, has_diabetes)
    return ScreeningOut(ml=RiskOut.model_validate(result.risk) if result.risk else None,
                        eye=EyeOut.from_domain(result.eye) if result.eye else None,
                        card=CaseCardSchema.model_validate(result.card))
