"""End-to-end tests of the HTTP API with the real ML and DL models. LM Studio is not needed."""
import io
import json
import sys

import pytest
from conftest import HEALTHY, RISKY
from fastapi.testclient import TestClient
from PIL import Image

from medscreen.api.main import create_app
from medscreen.config import ROOT, Settings
from medscreen.container import Container

pytestmark = pytest.mark.models
PHOTO = (ROOT / "data" / "demo_images" / "Fundus_photograph-normal_retina_EDA06.jpeg").read_bytes()


@pytest.fixture(scope="module")
def container():
    return Container(Settings(lmstudio_url="http://127.0.0.1:9/v1"))  # nothing listens on this port


@pytest.fixture(scope="module")
def client(container):
    with TestClient(create_app(container)) as client:
        yield client


def png(size=(300, 300), colour=(120, 30, 10)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, colour).save(buffer, format="PNG")
    return buffer.getvalue()


def screen(client, questionnaire=None, image=None, has_diabetes=False):
    data = {"has_diabetes": str(has_diabetes).lower()}
    if questionnaire:
        data["questionnaire"] = json.dumps(questionnaire)
    return client.post("/api/v1/screen", data=data, files={"image": ("x", image)} if image is not None else None)


def test_risk_prediction(client):
    low = client.post("/api/v1/ml/predict", json=HEALTHY).json()
    high = client.post("/api/v1/ml/predict", json=RISKY).json()
    assert low["level"] == "low" and high["level"] == "high"
    assert low["risk"] < low["base_rate"] < high["risk"]
    assert all(w["risk_after"] < w["risk_before"] for w in high["what_if"])


def test_impossible_values(client):
    response = client.post("/api/v1/ml/predict", json=HEALTHY | {"age_years": -5})
    assert response.status_code == 422
    assert response.json()["details"] == ["Age = -5: must be between 18 and 100"]


def test_malformed_requests(client):
    assert client.post("/api/v1/ml/predict", json={}).json()["code"] == "InvalidRequest"
    assert screen(client, {"age_years": "abc"}).json()["code"] == "InvalidRequest"
    assert client.post("/api/v1/screen", data={"questionnaire": "{not json"}).status_code == 422
    assert screen(client).json()["code"] == "InvalidQuestionnaire"


def test_full_screening_with_photo(client):
    body = screen(client, HEALTHY, PHOTO).json()
    assert body["eye"]["usable"] and body["eye"]["gradcam_png_base64"]
    assert body["card"]["ml"]["level"] == "low"


def test_known_diabetes_ignores_the_questionnaire(client):
    body = screen(client, HEALTHY | {"age_years": -5}, has_diabetes=True).json()
    assert body["ml"] is None and body["card"]["scenario"] == "diabetes_no_eye"


@pytest.mark.parametrize("image, status", [(png((100, 100)), "too_small"), (png(), "not_fundus")])
def test_tricky_photos(client, image, status):
    body = client.post("/api/v1/dl/predict", files={"image": ("x.png", image)}).json()
    assert (body["status"], body["usable"]) == (status, False)


@pytest.mark.parametrize("image", [b"", b"this is not an image"])
def test_broken_files(client, image):
    response = client.post("/api/v1/dl/predict", files={"image": ("x.png", image)})
    assert (response.status_code, response.json()["code"]) == (422, "InvalidImage")


def test_retina_worker_restarts_after_a_crash(client, container):
    container.retina._process.kill()
    container.retina._process.wait()
    assert client.post("/api/v1/dl/predict", files={"image": ("x", PHOTO)}).status_code == 200


def test_assistant_reports_that_lm_studio_is_down(client):
    assert client.get("/api/v1/rag/status").json()["available"] is False
    response = client.post("/api/v1/rag/chat", json={"question": "What is HbA1c?"})
    assert (response.status_code, response.json()["code"]) == (503, "AssistantUnavailable")


def test_torch_never_gets_into_the_api_process(client):
    assert "torch" not in sys.modules
