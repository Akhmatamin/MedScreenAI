import api_client
import streamlit as st
from api_client import ApiError

from components.errors import show_error


def show_assistant(card: dict | None) -> None:
    st.divider()
    st.subheader("💬 Explanation and questions about WHO, CDC and ICO documents")
    try:
        status = api_client.assistant_status()
    except ApiError as e:
        show_error(e)
        return
    if not status["available"]:
        st.info(f"The document assistant is unavailable: {status['message']}")
        st.button("Reconnect to LM Studio")  # a click reruns the page and checks the status again
        return
    st.caption(f"Local model: `{status['llm']}` · embeddings: `{status['embed_model']}` (LM Studio)")
    _show_explanation(card)
    _show_chat(card)


def _show_explanation(card: dict | None) -> None:
    if card is None:
        st.caption("Complete the check above to have your result explained. You can ask questions without it.")
        return
    if "explanation" not in st.session_state:
        if not st.button("Explain my result", type="primary"):
            return
        with st.spinner("Searching the documents and preparing an explanation..."):
            try:
                st.session_state["explanation"] = api_client.explain(card)
            except ApiError as e:
                show_error(e)
                return
        st.rerun()  # redraw the page without the button
    with st.container(border=True):
        st.markdown("#### Explanation of your result")
        _show_answer(st.session_state["explanation"])


def _show_chat(card: dict | None) -> None:
    chat = st.session_state.setdefault("chat", [])
    for question, answer in chat:
        st.chat_message("user").markdown(question)
        with st.chat_message("assistant"):
            _show_answer(answer)

    question = st.chat_input("Ask about diabetes, tests, eyes, nutrition or activity")
    if not question:
        return
    st.chat_message("user").markdown(question)
    with st.chat_message("assistant"):
        with st.spinner("Searching the documents..."):
            try:
                answer = api_client.ask(question, card)
            except ApiError as e:
                show_error(e)
                return
        _show_answer(answer)
    chat.append((question, answer))


def _show_answer(answer: dict) -> None:
    st.markdown(answer["text"])
    if answer["unverified_numbers"]:
        st.caption("⚠️ The answer has numbers that are neither in the sources nor in your result: "
                   + ", ".join(answer["unverified_numbers"]) + ". Check them against the source.")
    if answer["status"] != "ok":
        return
    with st.expander("Sources"):
        for source in answer["sources"]:
            st.markdown(f"**[{source['number']}] {source['title']}**, p. {source['page']} · similarity {source['score']}")
            st.caption(source["text"][:400] + ("…" if len(source["text"]) > 400 else ""))
    st.caption("Information from documents, not a diagnosis. The decision is made by a doctor.")
