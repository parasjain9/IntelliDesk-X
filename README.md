# IntelliDesk X

**Autonomous Customer Support Intelligence & Incident Discovery Platform**

> **Status:** Active development. The FastAPI backend, ML pipelines, RAG orchestration layer, and React web frontend foundation are implemented and passing local unit/build checks. Live PostgreSQL + `pgvector` deployment, real LLM provider testing, full frontend feature pages, and Flutter mobile development are still upcoming.

## Overview

IntelliDesk X turns raw customer support tickets into actionable operational intelligence by combining:

- **Ticket & Incident Management:** FastAPI + SQLAlchemy 2.x + PostgreSQL CRUD APIs with Alembic migrations.
- **Authentication & RBAC:** Argon2 password hashing (`pwdlib`), Bearer JWT authentication (`PyJWT`), and backend-enforced role checks (`customer`, `agent`, `admin`).
- **ML Inference Services:**
  - **Queue Classification:** TF-IDF + balanced `LinearSVC` (`ml/artifacts/queue_tfidf_linear_svc_balanced.joblib`).
  - **Priority Prediction:** TF-IDF + balanced `LinearSVC` predicting `low`, `medium`, `high` (`ml/artifacts/priority_tfidf_linear_svc.joblib`).
  - **Sentiment Analysis:** Pretrained multilingual DistilBERT (`lxyuan/distilbert-base-multilingual-cased-sentiments-student`, inference only).
  - **Similar Ticket Retrieval:** Cosine similarity over `paraphrase-multilingual-MiniLM-L12-v2` embeddings.
- **Automated Incident Discovery:** Admin-triggered DBSCAN clustering (`metric="cosine"`) over unassigned tickets.
- **RAG Pipeline & Orchestrator:** `pgvector` (`VECTOR(384)`) knowledge store, async OpenAI-compatible LLM adapter with prompt-injection delimiters, and unified `/api/v1/intelligence/analyze` orchestration with isolated component failure handling.
- **Web Frontend Foundation (`frontend/`):** React 19 + Vite 6 + TypeScript + Tailwind CSS v4 with centralized Axios client, authentication UI, responsive dark-sidebar shell, and real-data Overview dashboard.

## Architecture

```text
IntelliDesk-X/
├── backend/
│   ├── alembic/                 # Migrations (0001 initial schema, 0002 pgvector knowledge_chunks)
│   ├── app/
│   │   ├── api/routes/          # auth, tickets, incidents, predictions, rag, intelligence
│   │   ├── core/                # config, database, security
│   │   ├── models/              # User, Ticket, Incident, KnowledgeChunk
│   │   ├── schemas/             # Pydantic v2 request/response contracts
│   │   └── services/            # business logic, ml/, rag/, intelligence/
│   ├── tests/                   # 181 pytest tests (SQLite in-memory & mocked ML/LLM)
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/                 # Centralized Axios client & typed endpoint wrappers
│   │   ├── auth/                # Token storage, AuthContext, ProtectedRoute
│   │   ├── components/          # Reusable UI design system & navigation shell
│   │   ├── hooks/               # useAuth, useToast, useOverviewData
│   │   ├── layouts/             # AuthLayout & AppLayout
│   │   ├── pages/               # Login, Register, Overview, planned module views
│   │   ├── styles/              # Tailwind v4 design tokens
│   │   ├── types/               # TypeScript contracts matching backend schemas
│   │   └── utils/               # Classname & formatting helpers
│   ├── .env.example
│   └── package.json
├── ml/
│   ├── artifacts/               # Serialized models & retrieval files (gitignored)
│   ├── colab/                   # Colab data preparation script (CSVs gitignored)
│   ├── data/                    # Raw & processed datasets (gitignored)
│   ├── evaluation/              # Metrics JSON & distribution charts
│   ├── preprocessing/           # Leak-free train/val/test preparation
│   ├── retrieval/               # Retrieval corpus & embedding builder
│   └── training/                # Baseline, balanced, and priority training scripts
└── docs/
```

## Technology Stack

- **Backend:** Python 3.14, FastAPI, SQLAlchemy 2.x, PostgreSQL + `psycopg` v3 + `pgvector`, Alembic, Pydantic v2, `pwdlib[argon2]`, `PyJWT`, `httpx`
- **ML / NLP:** `scikit-learn`, `joblib`, `numpy`, `pandas`, `torch`, `transformers`, `sentence-transformers`
- **Frontend:** React 19, Vite 6, TypeScript 5.8, Tailwind CSS v4, React Router 7, Axios, Lucide React
- **Testing:** `pytest` (backend), `tsc -b` + `vite build` (frontend)

## Local Setup

### 1. Backend

From the repository root:

```bash
# Install backend + ML dependencies into the virtual environment
.venv/bin/pip install -r backend/requirements.txt

# Configure required environment variables (do not commit .env)
export DATABASE_URL="postgresql+psycopg://USER:PASSWORD@localhost:5432/intellidesk_x"
export JWT_SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
export CORS_ALLOWED_ORIGINS="http://localhost:3000,http://localhost:5173"

# Optional: configure OpenAI-compatible LLM provider for RAG endpoints
export LLM_API_KEY="<your-provider-api-key>"
export LLM_BASE_URL="https://api.openai.com/v1"
export LLM_MODEL="gpt-4o-mini"

# Apply migrations to a pgvector-enabled PostgreSQL database
cd backend
../.venv/bin/alembic upgrade head

# Start development server
../.venv/bin/uvicorn app.main:app --reload
```

Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`

Production startup example (behind a reverse proxy / TLS terminator):

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
```

### 2. Frontend

```bash
cd frontend
cp .env.example .env.local
# Edit VITE_API_BASE_URL if the backend is not at http://localhost:8000

npm ci
npm run dev
```

Vite dev server: `http://localhost:5173`

## Required ML Artifacts (Not Tracked in Git)

Large datasets and model artifacts are excluded by `.gitignore` and must be provisioned securely outside Git (e.g., encrypted object storage, release artifacts, or mounting a volume at runtime):

| Path (relative to repo root) | Used By | Status |
| --- | --- | --- |
| `ml/artifacts/queue_tfidf_linear_svc_balanced.joblib` | `POST /api/v1/predictions/queue` | Required (override with `QUEUE_MODEL_PATH`) |
| `ml/artifacts/priority_tfidf_linear_svc.joblib` | `POST /api/v1/predictions/priority` | Required (override with `PRIORITY_MODEL_PATH`) |
| `ml/artifacts/retrieval/retrieval_records.json` | `POST /api/v1/predictions/similar-tickets` | Required (override with `RETRIEVAL_RECORDS_PATH`) |
| `ml/artifacts/retrieval/ticket_embeddings.npy` | `POST /api/v1/predictions/similar-tickets` | Generate via `ml/retrieval/build_retrieval_index.py` (override with `RETRIEVAL_EMBEDDINGS_PATH`) |

Pretrained Hugging Face models downloaded lazily on first inference:
- `lxyuan/distilbert-base-multilingual-cased-sentiments-student` (sentiment analysis)
- `paraphrase-multilingual-MiniLM-L12-v2` (retrieval, incident discovery, RAG embeddings)

## Key Environment Variables

| Variable | Side | Default / Requirement |
| --- | --- | --- |
| `DATABASE_URL` | Backend | Local dev default in `config.py`; **must override in production** |
| `JWT_SECRET_KEY` | Backend | **Required** (no hardcoded fallback) |
| `JWT_ALGORITHM` | Backend | `HS256` |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | Backend | `30` |
| `CORS_ALLOWED_ORIGINS` | Backend | `http://localhost:3000,http://localhost:5173` |
| `LLM_API_KEY` | Backend | **Required** for `/api/v1/rag/ask` |
| `LLM_BASE_URL` | Backend | `https://api.openai.com/v1` |
| `LLM_MODEL` | Backend | `gpt-4o-mini` |
| `LLM_TIMEOUT` | Backend | `30.0` |
| `LLM_MAX_TOKENS` | Backend | `512` |
| `LLM_TEMPERATURE` | Backend | `0.2` |
| `QUEUE_MODEL_PATH` | Backend | `ml/artifacts/queue_tfidf_linear_svc_balanced.joblib` |
| `PRIORITY_MODEL_PATH` | Backend | `ml/artifacts/priority_tfidf_linear_svc.joblib` |
| `RETRIEVAL_RECORDS_PATH` | Backend | `ml/artifacts/retrieval/retrieval_records.json` |
| `RETRIEVAL_EMBEDDINGS_PATH` | Backend | `ml/artifacts/retrieval/ticket_embeddings.npy` |
| `VITE_API_BASE_URL` | Frontend | `http://localhost:8000` (see `frontend/.env.example`) |

## Testing

```bash
# Backend unit & API tests (uses SQLite in-memory & mocked ML/LLM)
cd backend && ../.venv/bin/pytest -v

# Frontend type-check and production build
cd frontend && npm ci && npm run build
```

## Deployment Status

Not yet deployed or verified against a live production environment:
- Backend tests run against isolated SQLite in-memory databases and mocked ML/LLM services (PostgreSQL + `pgvector` migrations validated offline only).
- `ml/artifacts/retrieval/ticket_embeddings.npy` has not yet been generated locally.
- Prediction endpoints under `/api/v1/predictions/*` are currently unauthenticated; review access policy before public deployment.
- Frontend stores the Bearer JWT in `localStorage` because the backend returns tokens in JSON rather than `HttpOnly` cookies (trade-off documented in `frontend/src/auth/tokenStorage.ts`).
- Frontend pages for Tickets, Incidents, Intelligence, Knowledge Base, and Settings are currently preview placeholders awaiting full UI implementation.
