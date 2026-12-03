"""HTTP client for the MedScreen API. The frontend knows nothing else about the backend."""
import json
import os

import httpx

API_URL = os.environ.get("MEDSCREEN_API_URL", "http://127.0.0.1:8000").rstrip("/")


class ApiError(Exception):
    def __init__(self, message: str, details: list[str] | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or []


def _request(method: str, path: str, timeout: float, **kwargs) -> dict:
    try:
        response = httpx.request(method, f"{API_URL}/api/v1{path}", timeout=timeout, **kwargs)
    except httpx.TimeoutException as e:
        raise ApiError("The server is taking too long to answer. Please try again.") from e
    except httpx.TransportError as e:
        raise ApiError(f"The MedScreen API is not responding at {API_URL}. Start it with: make api") from e
    if response.is_success:
        return response.json()
    try:
        error = response.json()
        raise ApiError(error["message"], error.get("details"))
    except (ValueError, KeyError, TypeError) as e:
        raise ApiError(f"Server error ({response.status_code}). Please try again.") from e


def screen(questionnaire: dict, image: bytes | None, has_diabetes: bool) -> dict:
    data = {"has_diabetes": str(has_diabetes).lower(), "questionnaire": json.dumps(questionnaire)}
    files = {"image": ("photo", image, "application/octet-stream")} if image is not None else None
    return _request("POST", "/screen", timeout=120, data=data, files=files)


def assistant_status() -> dict:
    return _request("GET", "/rag/status", timeout=20)


def ask(question: str, card: dict | None) -> dict:
    return _request("POST", "/rag/chat", timeout=600, json={"question": question, "card": card})


def explain(card: dict) -> dict:
    return _request("POST", "/rag/explain", timeout=600, json={"card": card})
