# 🩺 MedScreen AI

Informational screening for diabetes and diabetic retinopathy. The application:

1. **estimates diabetes risk** from a questionnaire and explains what drives it;
2. **checks a fundus photo** for signs of diabetic retinopathy;
3. **explains the result and answers questions** from WHO, CDC and ICO documents, with references.

> ⚠️ **This is not a diagnosis.** MedScreen AI only suggests whether to see a doctor, and which one. The decision is made by a doctor.

Final project of the Generative AI course, Ala-Too International University.

## How it works

```
Streamlit (frontend/) ──HTTP──► FastAPI (src/medscreen/api)
                                   │
questionnaire ──► LightGBM: diabetes risk + factors ────────┐
                                                            ├─► decide() ──► case card ──► RAG + LLM ──► explanation
fundus photo ──► EfficientNet-B0 (separate process) ────────┘                                            with sources
```

The models provide facts, code (`decide()`) picks the scenario and urgency, RAG finds support in the documents, and the LLM only explains. The LLM never calculates or decides anything.

Why both models matter: the questionnaire may say the risk is low while the photo shows signs of retinopathy. The application notices this contradiction and recommends an HbA1c test and an ophthalmologist.

| Part | Data | Test result |
|---|---|---|
| ML: diabetes risk | CDC BRFSS 2015, 253,680 people | ROC-AUC 0.825, recall 0.805 |
| DL: fundus photo | DDR plus non-fundus images | ROC-AUC 0.974, recall 0.906 |
| RAG | 7 documents, 1001 chunks | 20 of 20 questions ([results](data/eval/rag_eval_results.md)) |

## Run it

You need [uv](https://docs.astral.sh/uv/getting-started/installation/), [LM Studio](https://lmstudio.ai/download) (only for explanations and chat) and, on macOS, `brew install libomp`.

1. Install the dependencies. Trained models and the document index are included.

   ```bash
   uv sync
   ```

2. In LM Studio load **qwen2.5-7b-instruct-1m** (context length at least 8192) and **bge-m3** (`text-embedding-bge-m3`), then press **Developer → Start Server**.

3. Start the backend: http://127.0.0.1:8000, interactive API docs at http://127.0.0.1:8000/docs.

   ```bash
   make api
   ```

4. Start the frontend in a second terminal: http://localhost:8501.

   ```bash
   make ui
   ```

Example photos are in `data/demo_images/`. Settings are listed in [.env.example](.env.example).

## API

| Method and path | Input | Output |
|---|---|---|
| `POST /api/v1/ml/predict` | questionnaire (JSON) | diabetes risk, factors, what-if |
| `POST /api/v1/dl/predict` | `image` (multipart) | photo status, Grad-CAM (base64 PNG) |
| `POST /api/v1/screen` | `questionnaire` (JSON string), `image`, `has_diabetes` (multipart) | both results + case card |
| `GET /api/v1/rag/status` | | is LM Studio ready |
| `POST /api/v1/rag/explain` | `{card}` | explanation with sources |
| `POST /api/v1/rag/chat` | `{question, card?}` | answer with sources |
| `GET /health` | | `{"status": "ok"}` |

Every error looks like `{"code", "message", "details"}`: 422 for bad input, 503 when a model or LM Studio is unavailable.

## Architecture

Clean architecture: dependencies point only inwards, and `tests/test_architecture.py` enforces it.

```
src/medscreen/
├── domain/          pure Python: questionnaire, risk factors, triage rules (decide), errors
├── application/     use cases and ports (interfaces); assistant/ holds guardrails, prompts, checks
├── infrastructure/  implementations: ml/ LightGBM, dl/ PyTorch worker, rag/ LM Studio, index, PDF
├── api/             FastAPI: routers, HTTP schemas, error mapping
├── cli/             build the index, evaluate RAG
├── container.py     the only place where use cases meet implementations
└── config.py        settings
frontend/            Streamlit, talks to the backend only over HTTP
models/  data/  notebooks/  tests/
```

| I want to... | Change |
|---|---|
| replace the risk model | new class with the `DiabetesModel` port, one line in `container.py` |
| replace the retina model | new class with the `RetinaAnalyzer` port, one line in `container.py` |
| use a vector database | new class with the `Retriever` port |
| use another LLM server | new class with the `ChatModel` port |
| add or change a triage scenario | `domain/triage.py` |
| add an endpoint | `api/routers/` |
| replace Streamlit | any client of the HTTP API |

## Tests and RAG maintenance

```bash
make test
```

After adding a PDF to `data/documents/` describe it in `sources.json`. Then, with LM Studio running, run these in order and restart the API:

```bash
make index
```

```bash
make calibrate
```

```bash
make eval
```

Do the same after changing the embedding model.

## Troubleshooting

| Problem | Solution |
|---|---|
| `libomp` not found (macOS) | `brew install libomp` |
| "The MedScreen API is not responding" | Start the backend: `make api` |
| "The document assistant is unavailable" | Start the LM Studio server, load both models, press "Reconnect to LM Studio" |
| The index was built with another embedding model | Load `bge-m3` or rebuild the index |
| Segmentation fault (macOS) | Never import `torch` in the API process: PyTorch runs only in `infrastructure/dl/worker.py` |

## Limitations

- **Questionnaire:** self-reported US data from 2015. Accuracy may differ for other populations.
- **Photos:** the model knows only retinopathy and was trained on colour fundus camera photos. The data has no patient IDs, so photos of one person may be in both train and test, and real accuracy may be lower.
- **Assistant:** answers only from `data/documents/`. A 7B local model can still misread a source: the interface shows the sources and flags numbers it cannot verify.

## Data and licenses

- [CDC Diabetes Health Indicators](https://archive.ics.uci.edu/dataset/891/cdc+diabetes+health+indicators): CC BY 4.0 (UCI), CC0 (Kaggle)
- [DDR](https://www.kaggle.com/datasets/mariaherrerot/ddrdataset): CC BY 4.0
- [Chest X-Ray Pneumonia](https://www.kaggle.com/datasets/paultimothymooney/chest-xray-pneumonia): CC BY 4.0
- Imagenette (a subset of ImageNet): educational use only
- RAG documents: see [sources.json](data/documents/sources.json)
