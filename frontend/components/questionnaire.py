from dataclasses import dataclass

import streamlit as st

GENERAL_HEALTH = {1: "excellent", 2: "very good", 3: "good", 4: "fair", 5: "poor"}


@dataclass(frozen=True)
class Submission:
    questionnaire: dict
    image: bytes | None
    has_diabetes: bool


def _yes_no(column, question: str, default: bool = False) -> bool:
    return column.radio(question, ["No", "Yes"], index=int(default), horizontal=True) == "Yes"


def questionnaire_form() -> Submission | None:
    """Returns the answers when the user presses the button."""
    with st.form("questionnaire"):
        left, right = st.columns([3, 2], gap="large")
        with left:
            has_diabetes = st.checkbox("I have already been diagnosed with diabetes",
                                       help="Then the questionnaire risk is not calculated, only the eye is checked")
            answers = _about_you() | _health() | _lifestyle()
        with right:
            st.markdown("**Fundus photo** (optional)")
            st.caption("A colour photo of the retina from an ophthalmologist or an optician.")
            upload = st.file_uploader("Upload a photo", type=["jpg", "jpeg", "png"], label_visibility="collapsed")
        submitted = st.form_submit_button("Check", type="primary", width="stretch")
    return Submission(answers, upload.getvalue() if upload else None, has_diabetes) if submitted else None


def _about_you() -> dict:
    c1, c2, c3 = st.columns(3)
    return {"age_years": c1.number_input("Age (years)", value=45, step=1),
            "height_cm": c2.number_input("Height (cm)", value=170, step=1),
            "weight_kg": c3.number_input("Weight (kg)", value=75, step=1),
            "sex": c1.radio("Sex", ["female", "male"], format_func=str.capitalize, horizontal=True)}


def _health() -> dict:
    st.markdown("**Health**")
    c1, c2 = st.columns(2)
    answers = {
        "high_blood_pressure": _yes_no(c1, "Has a doctor said your blood pressure is high?"),
        "high_cholesterol": _yes_no(c2, "Has a doctor said your cholesterol is high?"),
        "stroke": _yes_no(c1, "Have you had a stroke?"),
        "heart_disease": _yes_no(c2, "Heart disease or a heart attack?"),
        "difficulty_walking": _yes_no(c1, "Is it hard to walk or climb stairs?"),
        "general_health": st.select_slider("General health", options=list(GENERAL_HEALTH), value=3,
                                           format_func=GENERAL_HEALTH.get)}
    c1, c2 = st.columns(2)
    answers["poor_mental_health_days"] = c1.slider("Days of poor mental health in the last month", 0, 30, 0)
    answers["poor_physical_health_days"] = c2.slider("Days of poor physical health in the last month", 0, 30, 0)
    return answers


def _lifestyle() -> dict:
    st.markdown("**Lifestyle**")
    c1, c2 = st.columns(2)
    return {"physically_active": _yes_no(c1, "Any physical activity in the last month?", default=True),
            "smoked_100_cigarettes": _yes_no(c2, "Smoked 100+ cigarettes in your life?"),
            "daily_fruit": _yes_no(c1, "Do you eat fruit every day?", default=True),
            "daily_vegetables": _yes_no(c2, "Do you eat vegetables every day?", default=True),
            "heavy_alcohol": _yes_no(c1, "A lot of alcohol (men >14, women >7 drinks a week)?")}
