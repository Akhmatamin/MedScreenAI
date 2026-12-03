"""MedScreen AI user interface. Run: uv run streamlit run frontend/app.py (the API must be running)."""
import api_client
import streamlit as st
from api_client import ApiError
from components.assistant import show_assistant
from components.errors import show_error
from components.questionnaire import questionnaire_form
from components.results import show_results

st.set_page_config(page_title="MedScreen AI", page_icon="🩺", layout="wide")
st.title("🩺 MedScreen AI")
st.caption("Informational estimate of diabetes risk and retina condition. Not a diagnosis.")

submission = questionnaire_form()
if submission:
    for key in ("result", "photo", "explanation", "chat"):  # a new check starts from a clean page
        st.session_state.pop(key, None)
    try:
        with st.spinner("Checking..."):
            st.session_state["result"] = api_client.screen(
                submission.questionnaire, submission.image, submission.has_diabetes)
            st.session_state["photo"] = submission.image
    except ApiError as e:
        show_error(e)

# the result lives in session_state, so it stays on the page while the user is chatting
result = st.session_state.get("result")
if result:
    show_results(result, st.session_state["photo"])
show_assistant(result["card"] if result else None)
