"""What the user tells us about themselves, and which values are possible."""
from dataclasses import dataclass
from enum import StrEnum


class Sex(StrEnum):
    FEMALE = "female"
    MALE = "male"


# field -> (label, min, max)
RANGES = {
    "age_years": ("Age", 18, 100),
    "height_cm": ("Height", 120, 230),
    "weight_kg": ("Weight", 30, 300),
    "general_health": ("General health", 1, 5),
    "poor_mental_health_days": ("Days of poor mental health", 0, 30),
    "poor_physical_health_days": ("Days of poor physical health", 0, 30),
}
BMI_RANGE = (12, 70)


@dataclass(frozen=True)
class Questionnaire:
    age_years: int
    height_cm: float
    weight_kg: float
    sex: Sex
    high_blood_pressure: bool
    high_cholesterol: bool
    stroke: bool
    heart_disease: bool
    difficulty_walking: bool
    general_health: int  # 1 = excellent ... 5 = poor
    poor_mental_health_days: int  # in the last 30 days
    poor_physical_health_days: int
    physically_active: bool
    smoked_100_cigarettes: bool  # in the whole life, so it cannot be "undone"
    daily_fruit: bool
    daily_vegetables: bool
    heavy_alcohol: bool

    @property
    def bmi(self) -> float:
        return self.weight_kg / (self.height_cm / 100) ** 2

    def validation_errors(self) -> list[str]:
        """Messages for the user; an empty list means the questionnaire is fine."""
        errors = []
        for field, (label, low, high) in RANGES.items():
            value = getattr(self, field)
            if not low <= value <= high:
                errors.append(f"{label} = {value}: must be between {low} and {high}")
        if not errors and not BMI_RANGE[0] <= self.bmi <= BMI_RANGE[1]:
            errors.append(f"BMI = {self.bmi:.1f} looks unrealistic, please check height and weight")
        return errors
