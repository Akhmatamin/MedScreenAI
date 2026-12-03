"""Result of the fundus photo check."""
from dataclasses import dataclass
from enum import StrEnum

EYE_NOTE = "Informational estimate based on a photo. Not a diagnosis."
MIN_SIDE_PX = 200  # on smaller photos tiny lesions (microaneurysms) are not visible


class EyeStatus(StrEnum):
    NORMAL = "normal"
    REFERABLE = "referable"
    LOW_CONFIDENCE = "low_confidence"
    BAD_QUALITY = "bad_quality"
    NOT_FUNDUS = "not_fundus"
    TOO_SMALL = "too_small"
    GRAYSCALE = "grayscale"


# The photo cannot be used at all
UNUSABLE = {EyeStatus.BAD_QUALITY, EyeStatus.NOT_FUNDUS, EyeStatus.TOO_SMALL, EyeStatus.GRAYSCALE}

MESSAGES = {
    EyeStatus.NORMAL: "No signs of retinopathy that need an eye examination were found.",
    EyeStatus.REFERABLE: "There are signs of diabetic retinopathy. An examination by an ophthalmologist is recommended.",
    EyeStatus.LOW_CONFIDENCE: "The model is not sure about the result. Please show the photo to an ophthalmologist.",
    EyeStatus.BAD_QUALITY: "The photo quality is poor (blurred, too dark or overexposed). Please retake it.",
    EyeStatus.NOT_FUNDUS: "This does not look like a fundus photo. Please upload a photo of the retina.",
    EyeStatus.TOO_SMALL: f"The photo is too small (under {MIN_SIDE_PX} px), so small lesions are not visible. "
                         "Please upload the original.",
    EyeStatus.GRAYSCALE: "The photo is black and white. The model was trained on colour fundus photos. "
                         "Please upload a colour photo.",
}


@dataclass(frozen=True)
class EyeAssessment:
    status: EyeStatus
    prob_referable: float | None = None
    confidence: float | None = None
    confident: bool = False
    probs: dict[str, float] | None = None
    gradcam_png: bytes | None = None  # where the model looked
    note: str = EYE_NOTE

    @property
    def usable(self) -> bool:
        return self.status not in UNUSABLE

    @property
    def message(self) -> str:
        return MESSAGES[self.status]
