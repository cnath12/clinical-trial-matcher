# Clinical Trial Matcher 🔬

An AI-powered web application that analyzes patient-doctor conversation transcripts to extract clinical data and find relevant clinical trials on ClinicalTrials.gov.

**[Live Demo →](YOUR_DEPLOYED_URL)**

---

## Overview

This app solves a real healthcare problem: connecting patients with clinical trials they may qualify for. It takes unstructured conversation transcripts and uses a three-stage AI pipeline:

1. **Extract** — Claude analyzes the transcript to extract structured patient data (diagnosis, demographics, biomarkers, medications, etc.)
2. **Search** — The extracted data maps directly to ClinicalTrials.gov API v2 query parameters with progressive broadening fallback
3. **Rank** — Claude scores each trial's relevance to the patient's specific profile

### Architecture

```
Transcript → Claude (extraction) → ClinicalTrials.gov API v2 → Claude (ranking) → UI
```

- **Backend:** Python / FastAPI — handles LLM calls and API orchestration
- **Frontend:** React / Vite / Tailwind — clean, responsive interface
- **AI:** Anthropic Claude (Sonnet) — structured extraction + relevance ranking
- **Data:** ClinicalTrials.gov REST API v2 (public, no auth required)

---

## What I'm Proud Of

### 1. Prompt ↔ API Alignment (Prompt Engineering)

The extraction prompt is engineered to output data that maps **directly** to ClinicalTrials.gov API parameters and enum values. This isn't generic NER — it's purpose-built extraction where every field has a downstream consumer. For example:

- `sex` extracts as `"FEMALE"` / `"MALE"` — directly mapping to the API's `aggFilters=sex:f` parameter
- `intervention_types` extract as `"DRUG"`, `"BIOLOGICAL"`, etc. — matching the `InterventionType` enum exactly
- `age_group` extracts as `"child"` / `"adult"` / `"older"` — mapping to `aggFilters=ages:` values

The prompt also distinguishes between **current** medications, **prior** treatments, and **proposed** interventions because each serves a different role in trial matching (proposed interventions drive the `query.intr` parameter, while prior treatments inform ranking).

### 2. Progressive Query Broadening (Robust Backend)

Clinical trial search is a precision-recall tradeoff. Too many filters → zero results. Too few → noise. The search service implements a three-tier broadening strategy:

1. **Full query** — condition + intervention + location + demographics + study type
2. **Broader** — drop intervention and advanced filters
3. **Broadest** — drop location and sex, keep only condition + age group
4. **Fallback** — condition only

This guarantees useful output for any transcript quality, while preferring precise matches when available.

### 3. Two-Pass LLM Architecture (Intelligent Ranking)

Rather than just returning raw API results, a second Claude pass evaluates each trial against the **full** patient profile — including biomarkers, disease stage, comorbidities, and prior treatments that the ClinicalTrials.gov API can't directly filter on. Each trial gets a 0-100 relevance score and a human-readable rationale explaining why it's a good or poor match.

### Scope Decision for Demo

For this take-home, ranking intentionally uses a **lightweight** approach:
- LLM-first scoring (main ranking signal)
- Minimal deterministic guardrails for only obvious hard disqualifiers (explicit mutation exclusion and wrong-mutation targeting)

This keeps the behavior easier to reason about and avoids overfitting/over-filtering for edge populations (such as Stage IIIA treatment-naive EGFR NSCLC). A production version would add a richer recall-first eligibility layer and criterion-level match explanations.

---

## Setup & Run Locally

### Prerequisites

- Python 3.11+
- Node.js 18+
- Anthropic API key ([get one here](https://console.anthropic.com/))

### Backend

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY

# Run the server
uvicorn app.main:app --reload --port 8000
```

The API will be available at `http://localhost:8000`. Check `http://localhost:8000/docs` for the interactive API docs.

### Frontend

```bash
cd frontend

# Install dependencies
npm install

# Run dev server
npm run dev
```

The frontend runs at `http://localhost:5173` and automatically proxies `/api` requests to the backend at `http://localhost:8000` (configured in `vite.config.js`).

### Quick Test

1. Open `http://localhost:5173`
2. Click **"Load Sample Transcript"** to load the bundled EGFR post-osimertinib progression demo transcript
3. Click **"Find Matching Trials"**
4. Wait ~15-30 seconds for the full pipeline to complete

Notes:
- The UI hides trials with relevance scores below 50 by default.
- You can expand low-relevance results in the UI for debugging/comparison.

### Automated Testing

Run from `backend/` with your virtualenv activated:

```bash
# Fast deterministic tests (unit + parser + query builder + endpoint validation)
pytest -m "not slow" tests/test_schemas.py tests/test_query_builder.py tests/test_study_parser.py tests/test_integration.py -v

# Full suite (includes live ClinicalTrials.gov + Anthropic-backed tests)
pytest tests -v -s
```

Notes:
- `tests/conftest.py` auto-loads `backend/.env`, so `ANTHROPIC_API_KEY` is available to pytest.
- Tests marked `slow` hit external APIs and are best run in CI/nightly or before release.

### Model A/B Benchmarking (Sonnet vs Haiku)

I added a repeatable benchmark script to compare ranking quality and latency:

```bash
cd backend
source venv/bin/activate
python benchmark_models.py --runs 3
```

What it does:
- Runs in-process pipeline timings (`extract`, `search`, `rank`, `total`)
- Runs `tests/test_ranking.py` as a quality gate for each candidate model
- Prints a go/no-go recommendation

Current outcome (latest run):
- Haiku is materially faster for ranking latency
- Haiku fails one ranking quality assertion in `tests/test_ranking.py`
- So we keep Sonnet as the default ranking model for now

---

## Production Deployment

### Backend → Render

1. Create a new **Web Service** on [Render](https://render.com)
2. Connect your Git repository, point root directory to `backend/`
3. Set runtime to **Docker**
4. Add environment variables:
   - `ANTHROPIC_API_KEY`
   - `CORS_ORIGINS=["https://your-app.vercel.app"]`
   - Optional model overrides:
     - `ANTHROPIC_EXTRACTION_MODEL=claude-sonnet-4-20250514`
     - `ANTHROPIC_RANKING_MODEL=claude-sonnet-4-20250514` (or a faster model for lower latency/cost)
   - Optional reliability tuning:
     - `ANTHROPIC_EXTRACTION_TIMEOUT_SECONDS=60`
     - `ANTHROPIC_RANKING_TIMEOUT_SECONDS=90`
     - `ANTHROPIC_MAX_RETRIES=2`
   - Optional API hardening:
     - `API_AUTH_ENABLED=true`
     - `API_KEYS=["your-shared-api-key"]`
     - `RATE_LIMIT_ENABLED=true`
     - `RATE_LIMIT_REQUESTS=20`
     - `RATE_LIMIT_WINDOW_SECONDS=60`
5. Deploy

### Frontend → Vercel

1. Import your repository on [Vercel](https://vercel.com)
2. Set root directory to `frontend/`
3. Framework preset: **Vite**
4. Add environment variable: `VITE_API_URL=https://your-render-service.onrender.com`
5. Update `frontend/vercel.json` with your Render backend URL
6. Deploy

---

## API Reference

### `POST /api/analyze`

Analyzes a transcript and returns patient data + matching trials.

When API auth is enabled, send header:
- `X-API-Key: <your-shared-api-key>`

Every response includes:
- `X-Request-ID` (for tracing/log correlation)

**Request:**
```json
{
  "transcript": "Dr. Smith: Good morning... [full transcript text]"
}
```

**Response:**
```json
{
  "patient_data": {
    "age": 54,
    "sex": "FEMALE",
    "primary_condition": "Non-Small Cell Lung Cancer",
    "stage": "Stage IIIA",
    "biomarkers": ["EGFR exon 19 deletion", "PD-L1 60%"],
    "...": "..."
  },
  "trials": [
    {
      "nct_id": "NCT12345678",
      "title": "Study of Drug X in EGFR+ NSCLC",
      "relevance_score": 92,
      "relevance_rationale": "Strong match for EGFR-mutated Stage III NSCLC...",
      "...": "..."
    }
  ],
  "query_params_used": { "...": "..." },
  "total_found": 127
}
```

### `GET /health`

Returns `{"status": "ok"}`.

---

## Assumptions

- Transcripts are in English and represent realistic patient-doctor conversations
- The patient is the primary subject (not a caregiver discussing a third party)
- ClinicalTrials.gov API is available and responsive (no caching layer)
- Only **recruiting/upcoming** trials are shown (completed/terminated excluded)
- Claude Sonnet is sufficient for both extraction and ranking
- The COVERAGE and EXPANSION operators are **not used** per ClinicalTrials.gov modernized API limitations
- Deterministic mutation guardrails use lightweight keyword matching and may over-trigger in rare narrative/phrasal contexts (accepted MVP tradeoff)
- Retrieval uses disease-level normalization plus biomarker keyword matching; atypical terminology/synonyms may still reduce recall without a richer medical ontology layer

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12, FastAPI, Uvicorn |
| AI | Anthropic Claude Sonnet, structured prompts |
| Data | ClinicalTrials.gov API v2 |
| Frontend | React 18, Vite, Tailwind CSS, Lucide Icons |
| Deploy | Render (backend Docker), Vercel (frontend) |
