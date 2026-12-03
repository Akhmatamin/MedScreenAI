import pytest

from medscreen.domain.questionnaire import Questionnaire, Sex

HEALTHY = dict(  # noqa: C408
    age_years=30, height_cm=170, weight_kg=65, sex=Sex.FEMALE, high_blood_pressure=False, high_cholesterol=False,
    stroke=False, heart_disease=False, difficulty_walking=False, general_health=1, poor_mental_health_days=0,
    poor_physical_health_days=0, physically_active=True, smoked_100_cigarettes=False, daily_fruit=True,
    daily_vegetables=True, heavy_alcohol=False)
RISKY = HEALTHY | dict(  # noqa: C408
    age_years=65, weight_kg=110, sex=Sex.MALE, high_blood_pressure=True, high_cholesterol=True, general_health=5,
    difficulty_walking=True, physically_active=False, daily_fruit=False)


@pytest.fixture
def healthy() -> Questionnaire:
    return Questionnaire(**HEALTHY)


@pytest.fixture
def risky() -> Questionnaire:
    return Questionnaire(**RISKY)
