import streamlit as st
from api_client import ApiError


def show_error(error: ApiError) -> None:
    st.warning("\n".join([error.message, *(f"- {detail}" for detail in error.details)]))
