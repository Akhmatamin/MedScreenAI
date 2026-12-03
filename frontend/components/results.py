import base64

import pandas as pd
import streamlit as st

LEVEL_COLOR = {"low": "green", "medium": "orange", "high": "red"}
URGENCY_BOX = {"routine": st.success, "soon": st.warning, "urgent": st.error}


def show_results(result: dict, photo: bytes | None) -> None:
    card = result["card"]
    st.divider()
    URGENCY_BOX[card["urgency"]](f"### {card['title']}\n**Urgency:** {card['urgency_label']}")
    if card["contradiction"]:
        st.info("⚠️ The questionnaire and the photo disagree. This is an important finding: "
                "have both results checked by a doctor.")
    st.markdown("**What to do:**\n" + "\n".join(f"{i}. {a}" for i, a in enumerate(card["actions"], 1)))

    left, right = st.columns(2, gap="large")
    with left:
        _show_risk(result["ml"])
    with right:
        _show_eye(result["eye"], photo)

    st.info(card["note"])
    with st.expander("Case card (this is what RAG + LLM receive)"):
        st.json(card)


def _show_risk(ml: dict | None) -> None:
    st.subheader("Questionnaire: diabetes risk")
    if ml is None:
        st.write("Not calculated: diabetes is already diagnosed.")
        return
    c1, c2 = st.columns(2)
    c1.markdown(f"#### Risk: :{LEVEL_COLOR[ml['level']]}[{ml['level']}]")
    c2.metric("Probability", f"{ml['risk']:.0%}", help="Share of people with diabetes among those with a similar profile")
    times = ml["times_average"]
    comparison = (f"**{times:.1f} times the** average" if times >= 1.1 else
                  "**below** the average" if times <= 0.9 else "about the average")
    st.markdown(f"This is {comparison} ({ml['base_rate']:.0%}). Out of 100 people with a similar profile, "
                f"about **{round(ml['risk'] * 100)}** have diabetes.")
    st.markdown("**What raises the risk the most:**")
    for factor in ml["top_factors"]:
        st.write(f"• {factor['name']} ({factor['value_text']})")
    if not ml["top_factors"]:
        st.write("No notable risk factors.")
    if ml["what_if"]:
        st.markdown("**What you can change:**")
        table = pd.DataFrame(ml["what_if"])
        for column in ("risk_before", "risk_after"):
            table[column] = table[column].map("{:.1%}".format)
        st.dataframe(table.rename(columns={"change": "Change", "risk_before": "Risk now", "risk_after": "Risk after"}),
                     hide_index=True, width="stretch")


def _show_eye(eye: dict | None, photo: bytes | None) -> None:
    st.subheader("Eye photo")
    if eye is None:
        st.write("No photo uploaded.")
        return
    {"referable": st.error, "normal": st.success}.get(eye["status"], st.warning)(eye["message"])
    if eye["confidence"] is not None:
        st.caption(f"Model confidence: {eye['confidence']:.0%}")
    c1, c2 = st.columns(2)
    c1.image(photo, caption="Your photo", width="stretch")
    if eye["gradcam_png_base64"]:
        c2.image(base64.b64decode(eye["gradcam_png_base64"]), caption="Where the model looked (Grad-CAM)",
                 width="stretch")
