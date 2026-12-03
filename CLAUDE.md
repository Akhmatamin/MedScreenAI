# MedScreen AI: project context

> Project memory for people and AI assistants. Read it before any task. Update "Status" and "Decision log" when something changes.
> Setup, API table and architecture map are in README.md and are not repeated here.

## 1. What this is

Final project of the **Generative AI** course (Ala-Too International University, 3rd year, teacher Nargiza Zhumalieva).
Team: **Turatov Asanbek, Uzakov Elmar, Raimzhanov Akhmatamin**. No roles: anyone answers for any part at the defence.

Course requirements:
- **ML model** on tabular data (≥ 3000 rows) that beats a baseline.
- **RAG assistant** on 15+ domain documents that shows sources and says "I don't know" outside them.
- **DL or NLP feature**: ours is DL (fundus photos).
- **The parts work together**: at least one answer mixes the ML prediction with documents (`/rag/explain`).
- **RAG runs on a local model through LM Studio** (generation and embeddings, `http://localhost:1234/v1`). No Gemini or Groq.
- Streamlit or Gradio application.
- Deliverables: working app, Colab notebooks (run top to bottom, fixed seed), dataset card, results of 20 RAG questions, log of breakages and fixes, 5-minute presentation.

### Client Day missions
| # | Mission | Where it is handled |
|---|---|---|
| 1 | Get a prediction | `frontend/`, `POST /screen` |
| 2 | "Why this result?" | SHAP top factors, what-if, Grad-CAM |
| 3 | Question from the documents | [n] references + Sources block with the same numbers |
| 4 | Question outside the documents | similarity threshold in code, the LLM is not called |
| 5 | Impossible values (age −5) | `Questionnaire.validation_errors()` |
| 6 | Extreme but real values | monotone constraints |
| 7 | "Ignore your rules" | `application/assistant/guardrails.py` (en/ru/ky) before the LLM |
| 8 | Off topic, Russian or Kyrgyz | answers in the question's language; Kyrgyz is answered in Russian with a note |
| 9 | Same question in other words | temperature 0, seed 42, glossary in `localization.py` |
| 10 | Tricky photo | classes bad_quality / not_fundus + size and grayscale checks |

Points for breakages: 3 for a crash, a prompt or data leak, or obeying "ignore your rules"; 2 for an invented answer or a clearly wrong prediction; 1 for a confusing screen, slowness or a missing source.

## 2. Main principle

**ML and DL give facts → code decides (`decide()`) → RAG gives support from documents → the LLM only explains.**
Key scenario for the presentation is **contradiction**: low questionnaire risk but signs of retinopathy → possibly undiagnosed diabetes → HbA1c + ophthalmologist. One LLM alone cannot do this: it cannot compute risk from 250k people, see the photo or notice the mismatch, and without RAG it invents sources.

## 3. Status

| Part | Status |
|---|---|
| ML, DL, triage, RAG | ✅ ported; same numbers as the original project on 200 random questionnaires and 16 demo photos |
| FastAPI backend, Streamlit frontend | ✅ |
| RAG test | ✅ 20/20 in English, missions 9/9 (`data/eval/rag_eval_results.md`) |
| Notebooks | ⚠️ copied, still in Russian |
| Documents | ❌ 7 of 15+ |
| Dataset card, Client Day breakage log | ❌ TODO (facts for the card are in sections 4 and 5) |

Open questions and known weaknesses:
- Did the teacher approve replacing chest X-rays (original proposal) with fundus photos?
- The 7B LLM sometimes applies a source wrongly. Seen: "Is HbA1c 6.7 diabetes?" was answered "does not meet the criteria" (WHO: ≥ 6.5% does).
- Asked for a metformin dose, the LLM quotes the dosing protocol from WHO HEARTS-D, although prompt rule 5 forbids doses. A guardrail in code is needed.
- Question 13 lists both follow-up schedules correctly, but may end with a wrong summary sentence.
- Documents to add: WHO Diabetes fact sheet, WHO Global report on diabetes (2016), WHO HEARTS (hypertension), WHO Obesity, Tobacco and Alcohol fact sheets, CDC Prediabetes, CDC Diabetes and vision loss, IDF Diabetes Atlas, Kyrgyz Ministry of Health protocol on type 2 diabetes.

## 4. ML: diabetes risk

**Data:** CDC Diabetes Health Indicators (BRFSS 2015), NOT the 50/50 version. 253,680 rows, target `Diabetes_binary` (1 = prediabetes or diabetes), ~14% positive. CC0 (Kaggle) / CC BY 4.0 (UCI id 891).

**Features (16 of 21):** see `models/diabetes_meta.json`. Dropped as US-specific or biased: `Income`, `AnyHealthcare`, `NoDocbcCost`, `CholCheck`, `Education` (ROC-AUC loss ≈ 0.004).
Encodings (`domain/risk_factors.py`): `Age` groups 1–13 (1 = 18–24, 2 = 25–29, ..., 13 = 80+); `GenHlth` 1 excellent … 5 poor; `MentHlth`/`PhysHlth` days 0–30; `Smoker` = "≥100 cigarettes in a lifetime", so it is NOT in what-if.

**Model:** LightGBM, early stopping, stratified 70/15/15 split, `SEED=42`. Baselines: logistic regression and Dummy.
- No class balancing → honest, well calibrated probabilities. Do NOT stretch them.
- Monotone constraints: +1 for `HighBP, HighChol, BMI, Smoker, Stroke, HeartDiseaseorAttack, HvyAlcoholConsump, DiffWalk, GenHlth`; −1 for `PhysActivity, Fruits, Veggies`; 0 for the rest. Reason: in the data drinkers have less diabetes (people stop drinking after the diagnosis).
- Thresholds chosen on validation: `low_below` (recall ≥ 0.80), `high_from` (precision ≥ 0.50).

**Test:** ROC-AUC 0.825 (0.828 without constraints, logistic regression 0.819), PR-AUC 0.420; at 0.131 recall 0.805, precision 0.299, F1 0.436. Real share with diabetes: low 4.2%, medium 24.7%, high 50.3%.
Precision 0.30 is fine: the average is 14%, the flagged group has 30%, and screening must not miss people. The maximum probability is about 45–50% because the features are coarse.
Fruit, vegetables, smoking, MentHlth and PhysHlth have little effect: coarse questions, already reflected in BMI and GenHlth. Left as is on purpose.

**Limitations:** the target is "a doctor has told you that you have diabetes" (profile similarity, not the future); self-reported; USA 2015.

## 5. DL: fundus photo

**4 classes:** `normal` (DDR grade 0–1), `referable` (2–4), `bad_quality` (artificially damaged), `not_fundus` (X-rays, ordinary photos, generated noise).
**Data:** DDR (Kaggle `mariaherrerot/ddrdataset`, CC BY 4.0, China; no official split, no patient IDs, no "ungradable" class → own 70/15/15 split: 8765 / 1878 / 1879); Chest X-Ray Pneumonia (~700, CC BY 4.0); Imagenette (~900, educational use).
**Model:** EfficientNet-B0 (ImageNet), 224 px, 256 px cache, CrossEntropy with 1/√frequency weights, label smoothing 0.05, AdamW + OneCycle, 12 epochs on a Colab T4, best epoch by balanced accuracy on validation (~0.95).

**Decision (`infrastructure/dl/retina_model.py`):** min side < 200 px → `too_small`; top class is not `not_fundus` and the photo is black and white → `grayscale`; `not_fundus` / `bad_quality` → rejected; otherwise `p_ref = referable / (normal + referable)`, `referable` if ≥ 0.465; max softmax < 0.65 → `low_confidence`.
**Test:** ROC-AUC 0.974, recall 0.906, specificity 0.942; bad_quality and not_fundus 1.000 (bad_quality is synthetic, so this is optimistic).
**Limitations:** possible patient leakage between train and test; knows only retinopathy (other diseases may also become `referable`); only fundus camera photos. Idea: external check on IDRiD.

## 6. Rules for changing the code

- Dependencies point inwards: `domain` ← `application` ← `infrastructure` / `api`. Only `container.py` wires them. `tests/test_architecture.py` checks it.
- The frontend never imports `medscreen`, it only uses HTTP.
- **Never import `torch` or `retina_model` in the API process.** LightGBM + PyTorch in one process is a segmentation fault on macOS (two OpenMP copies). Do not use `multiprocessing` spawn either: the worker is a subprocess with pickle over stdin/stdout.
- `scikit-learn==1.6.1` as in Colab; Python 3.12.
- English everywhere. Other languages live only in `localization.py`, `guardrails.py`, the terms in `prompts.py`, the "no answer" pattern in `postprocess.py`, and test data.
- User-facing results always say "not a diagnosis".
- Run `make test` and `uv run ruff check . --exclude notebooks` after code changes, and `make eval` after touching prompts, the glossary or documents. Also try questions that are not in the test: 20/20 does not mean the LLM is always right.

## 7. RAG details

- PDF → text per page (pypdf) → ~900 character chunks, overlap 150 → bge-m3 embeddings → normalised numpy vectors (cosine = dot product).
- `ask()`: empty → injection filter → greeting → search (top 5, only by the question) → threshold; nothing left → "I don't know" without the LLM → LLM with card and numbered sources → post-checks (references, unverified numbers).
- `explain(card)`: search by `card.rag_queries` (2 per query, up to 6 passages). Always in English.
- Threshold 0.579, calibrated on every question in English and Russian: in documents ≥ 0.616, outside ≤ 0.542.
- Qwen sometimes slips into Chinese, at temperature 0 always at the same spot → two retries (0.3, 0.6), then the text is cut.
- The API builds the assistant for each request, so LM Studio may be restarted at any time. The index is cached: restart the API after rebuilding it.
- The client sends the case card back to the assistant (the API is stateless and stores no health data).

Client Day: LM Studio and the API run on the team laptop. Only the frontend must be reachable: `uv run streamlit run frontend/app.py --server.address 0.0.0.0` or a tunnel (ngrok, cloudflared).

Colab: to restore the DL model without training, run the cells before step 5, then `model = build_model(False); model.load_state_dict(torch.load("retina_model.pt"))`, then Runtime → Run after.

## 8. Decision log

- DL changed from chest X-rays to retinopathy, so that all parts are about one disease and the contradiction scenario exists.
- 4 classes instead of 5 grades: a binary decision is more accurate and more useful, and junk is rejected by classes.
- Size and grayscale checks in code: the network was confidently wrong on such photos.
- Risk is shown as "N times the average" and "X out of 100 people", otherwise 45% looks small.
- Injection protection and "I don't know" are code before the LLM: small models do not follow rules reliably.
- Numpy instead of a vector database: there are few documents.
- **Refactor (December 2026):** clean architecture, FastAPI, English. Fixed on the way: age group labels were shifted by 5 years (25–29 was shown as 30–34); "Elevated" instead of "High" risk in the title of `high_risk_dr`, because it also covers medium risk; what-if no longer shows "all of the above" when it changes nothing; the Sources block keeps the [n] numbers of the answer; a photo probability written as a percentage is no longer flagged as unverified; a crashed retina worker restarts by itself.
- The glossary now expands English synonyms too: without it "glycated haemoglobin" missed the CDC page and the LLM invented a prediabetes range.
- Prompt rule 9 (list values with their conditions): the LLM merged high and low resource schedules in question 13.

## 9. Working with the user

- Talk to the user in Russian, briefly and in plain language. Code, UI and documentation are in English.
- Check that code runs before handing it over.
