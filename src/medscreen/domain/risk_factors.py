"""Risk features in the CDC BRFSS 2015 encoding, and what they mean for a person.

Feature codes (HighBP, BMI, ...) are the column names the model was trained on.
"""
from medscreen.domain.questionnaire import Questionnaire, Sex

Features = dict[str, float]

NAMES = {
    "HighBP": "high blood pressure", "HighChol": "high cholesterol", "BMI": "body mass index (BMI)",
    "Smoker": "smoking (lifetime)", "Stroke": "past stroke",
    "HeartDiseaseorAttack": "heart disease or heart attack", "PhysActivity": "physical activity",
    "Fruits": "daily fruit", "Veggies": "daily vegetables", "HvyAlcoholConsump": "heavy alcohol use",
    "GenHlth": "general health", "MentHlth": "days of poor mental health",
    "PhysHlth": "days of poor physical health", "DiffWalk": "difficulty walking", "Sex": "sex", "Age": "age",
}

# What a person can actually change (Smoker means "100+ cigarettes in a lifetime", so it is not here)
CHANGEABLE = {"BMI", "PhysActivity", "Fruits", "Veggies", "HvyAlcoholConsump"}

# The healthy value of a yes/no feature. A healthy value is never shown as a risk factor, even if
# the model gives it a positive contribution.
HEALTHY = {"HighBP": 0, "HighChol": 0, "Smoker": 0, "Stroke": 0, "HeartDiseaseorAttack": 0,
           "PhysActivity": 1, "Fruits": 1, "Veggies": 1, "HvyAlcoholConsump": 0, "DiffWalk": 0}

GENERAL_HEALTH = {1: "excellent", 2: "very good", 3: "good", 4: "fair", 5: "poor"}
HEALTHY_BMI = 25.0


def age_group(age_years: int) -> int:
    """CDC encoding: 18-24 -> 1, 25-29 -> 2, ... in 5-year steps ..., 80+ -> 13."""
    return 1 if age_years < 25 else min(13, 2 + (age_years - 25) // 5)


def age_group_text(group: int) -> str:
    if group == 1:
        return "18-24 years"
    return "80+ years" if group == 13 else f"{15 + 5 * group}-{19 + 5 * group} years"


def encode(q: Questionnaire) -> Features:
    """Questionnaire (years, cm, kg, yes/no) -> features in the dataset format."""
    return {
        "HighBP": int(q.high_blood_pressure), "HighChol": int(q.high_cholesterol), "BMI": round(q.bmi, 1),
        "Smoker": int(q.smoked_100_cigarettes), "Stroke": int(q.stroke),
        "HeartDiseaseorAttack": int(q.heart_disease), "PhysActivity": int(q.physically_active),
        "Fruits": int(q.daily_fruit), "Veggies": int(q.daily_vegetables),
        "HvyAlcoholConsump": int(q.heavy_alcohol), "GenHlth": q.general_health,
        "MentHlth": q.poor_mental_health_days, "PhysHlth": q.poor_physical_health_days,
        "DiffWalk": int(q.difficulty_walking), "Sex": int(q.sex == Sex.MALE), "Age": age_group(q.age_years),
    }


def is_risk(feature: str, value: float) -> bool:
    """Is this value a real risk factor that makes sense to show to the user?"""
    if feature in HEALTHY:
        return value != HEALTHY[feature]
    if feature == "BMI":
        return value >= HEALTHY_BMI
    if feature == "GenHlth":
        return value >= 3
    if feature in ("MentHlth", "PhysHlth"):
        return value >= 5
    return feature in ("Age", "Sex")  # cannot be changed, but shown for honesty


def value_text(feature: str, value: float) -> str:
    if feature in HEALTHY:
        return "yes" if value == 1 else "no"
    if feature == "Age":
        return age_group_text(int(value))
    if feature == "Sex":
        return "male" if value == 1 else "female"
    if feature == "GenHlth":
        return GENERAL_HEALTH[int(value)]
    if feature in ("MentHlth", "PhysHlth"):
        return f"{int(value)} days a month"
    return str(value)


def possible_changes(features: Features) -> dict[str, Features]:
    """Lifestyle changes open to this person: label -> features that would change."""
    changes: dict[str, Features] = {}
    if features["BMI"] > HEALTHY_BMI:
        changes["lower BMI to 25"] = {"BMI": HEALTHY_BMI}
    if features["PhysActivity"] == 0:
        changes["become physically active"] = {"PhysActivity": 1}
    if features["Fruits"] == 0:
        changes["eat fruit every day"] = {"Fruits": 1}
    if features["Veggies"] == 0:
        changes["eat vegetables every day"] = {"Veggies": 1}
    if features["HvyAlcoholConsump"] == 1:
        changes["drink less alcohol"] = {"HvyAlcoholConsump": 0}
    return changes
