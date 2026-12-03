.PHONY: api ui test index calibrate eval

api:
	uv run uvicorn medscreen.api.main:app --host 127.0.0.1 --port 8000

ui:
	uv run streamlit run frontend/app.py

test:
	uv run pytest

index:
	uv run medscreen-build-index

calibrate:
	uv run medscreen-eval-rag --calibrate

eval:
	uv run medscreen-eval-rag
