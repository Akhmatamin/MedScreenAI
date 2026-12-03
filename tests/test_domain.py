from dataclasses import replace

import pytest

from medscreen.domain.errors import InvalidQuestionnaire
from medscreen.domain.retina import UNUSABLE, EyeAssessment, EyeStatus
from medscreen.domain.risk import RiskAssessment, RiskFactor, RiskLevel
from medscreen.domain.risk_factors import age_group, age_group_text
from medscreen.domain.triage import decide


def risk(level: RiskLevel) -> RiskAssessment:
    factor = RiskFactor("BMI", "body mass index (BMI)", 31, "31", 0.4, True)
    return RiskAssessment(0.2, level, 0.139, 1.4, {}, [factor], [])


@pytest.mark.parametrize("changes, word", [
    ({"age_years": -5}, "Age"), ({"age_years": 150}, "Age"), ({"weight_kg": 0}, "Weight"),
    ({"height_cm": float("nan")}, "Height"), ({"height_cm": 230, "weight_kg": 30}, "BMI")])
def test_impossible_values_are_reported(healthy, changes, word):
    assert word in replace(healthy, **changes).validation_errors()[0]


def test_valid_questionnaire(healthy):
    assert healthy.validation_errors() == []


@pytest.mark.parametrize("age, group, text", [
    (18, 1, "18-24 years"), (25, 2, "25-29 years"), (44, 5, "40-44 years"), (79, 12, "75-79 years"),
    (80, 13, "80+ years"), (100, 13, "80+ years")])
def test_age_groups_follow_cdc(age, group, text):
    assert age_group(age) == group
    assert age_group_text(group) == text


@pytest.mark.parametrize("level, eye, scenario", [
    ("low", "referable", "contradiction"), ("medium", "referable", "high_risk_dr"),
    ("high", "referable", "high_risk_dr"), ("high", "normal", "high_risk_eye_ok"),
    ("medium", "normal", "medium_risk"), ("low", "normal", "low_risk"),
    ("high", None, "high_risk"), ("medium", "low_confidence", "medium_risk"), ("low", "not_fundus", "low_risk")])
def test_scenarios_without_diagnosis(level, eye, scenario):
    card = decide(risk(RiskLevel(level)), EyeAssessment(EyeStatus(eye)) if eye else None)
    assert card.scenario == scenario
    assert card.contradiction == (scenario == "contradiction")
    assert "weight loss to prevent type 2 diabetes" in card.rag_queries


@pytest.mark.parametrize("eye, scenario", [
    ("referable", "diabetes_dr"), ("normal", "diabetes_eye_ok"), ("bad_quality", "diabetes_no_eye"),
    (None, "diabetes_no_eye")])
def test_scenarios_with_diagnosis(eye, scenario):
    card = decide(None, EyeAssessment(EyeStatus(eye)) if eye else None, has_diabetes=True)
    assert (card.scenario, card.ml) == (scenario, None)


def test_unusable_photo_asks_for_another_one():
    for status in UNUSABLE:
        assert "upload" in decide(risk(RiskLevel.LOW), EyeAssessment(status)).actions[-1]


def test_questionnaire_is_required_without_a_diagnosis():
    with pytest.raises(InvalidQuestionnaire):
        decide(None, EyeAssessment(EyeStatus.NORMAL))
