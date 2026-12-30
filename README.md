# AgenticHire AI

**[Project page: demo video, screenshots and how it is built →](https://marwin87.github.io/agentic-hire-ai/)**

<img src="assets/banner.jpg" width="900" height="297"/>

An AI-powered agent system that autonomously searches, validates, evaluates, and tailors job applications using a multi-agent LangGraph architecture combined with RAG and Vision-based CV understanding.

## Your CV stays with you

A CV holds your name, contact details and work history. AgenticHire AI runs on **local models through [Ollama](https://ollama.com/) by default, and that is what we recommend**: the CV is read, embedded and matched on your own machine, with no API key and no cost per call.

| | **Ollama (recommended)** | **OpenRouter (optional)** |
|---|---|---|
| Your CV and preferences | processed on the machine that runs Ollama | **sent to external models** |
| Cost | free | paid per call |
| Speed | depends on your hardware | fast on any machine |

Choose OpenRouter only if you are comfortable sending your document to an external LLM. The app says so in a warning on every dashboard page while it is in use.

What still leaves your machine with Ollama:

- **The job search itself.** The portals receive the search query (job title, seniority, city, remote). If your request names no job, the title comes from your CV. The CV is not sent.
- **Ollama cloud models** (`…-cloud`, `…:cloud`) run outside your machine. The app treats them as external and warns you.

---

## Preview

<table>
  <tr>
    <td align="center">
      <img src="assets/search.jpg" width="420" alt="The search screen — CV added and the job described, ready to start" /><br/>
      <em>Add your CV, say what you are looking for, start the search</em>
    </td>
    <td align="center">
      <img src="assets/agents.jpg" width="420" alt="A search in progress — the Validator checking the offers the Scout found" /><br/>
      <em>A search in progress — see which agent is working and on what</em>
    </td>
  </tr>
</table>
<table>
  <tr>
    <td align="center">
      <img src="assets/theme_light.jpg" width="420" alt="Search screen after a finished run — Light theme" />
    </td>
    <td align="center">
      <img src="assets/theme_dark.jpg" width="420" alt="Search screen after a finished run — Dark theme" />
    </td>
  </tr>
  <tr>
    <td align="center" colspan="2">
      <em>Light and dark themes</em>
    </td>
  </tr>
</table>
<table>
  <tr>
    <td align="center">
      <img src="assets/results.jpg" width="420" alt="Results with match scores, matching skills, gaps and a verdict" /><br/>
      <em>Results — what fits, what is missing, is it worth it</em>
    </td>
    <td align="center">
      <img src="assets/jobs.jpg" width="420" alt="Job history — discovered jobs with match scores and per-job actions" /><br/>
      <em>My Jobs — match scores and per-job actions</em>
    </td>
  </tr>
</table>

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Orchestration** | [LangGraph](https://langchain-ai.github.io/langgraph/) |
| **Backend API** | FastAPI (async, JWT auth) |
| **Frontend** | Next.js 16 (App Router, TypeScript) |
| **Database** | PostgreSQL 17 + pgvector |
| **LLMs / Vision** | Ollama (local, default) or OpenRouter (cloud) |
| **RAG** | pgvector embeddings stored in PostgreSQL |
| **CV Parsing** | pdf2image + Vision LLM OCR (PDF) · python-docx text extraction (DOCX) |
| **Dependency Management** | uv (Python), npm (Node.js) |
| **Job Discovery** | Adapters for pracuj.pl, NoFluffJobs and JustJoin (schema.org `JobPosting`) |
| **Web Scraping** | httpx; Playwright (headless Chromium) for pracuj.pl |

---

## Key Features

### Autonomous Job Discovery
The Scout Agent turns your criteria and CV into a search query and runs it on pracuj.pl, NoFluffJobs and JustJoin, using each portal's own filters. Title, company and description are read from the offer page's schema.org `JobPosting` data, never written by a model.

### Job Validation Layer
Offers without a description or past their validity date are dropped, and the results are limited to a configurable target count.

### Orchestrator (Matchmaker)
Evaluates job suitability using RAG-retrieved CV context, LLM-based scoring (0.0–1.0), and a configurable score threshold for shortlisting.

### Vision-Based CV Understanding
Instead of fragile PDF text extraction, the system uses a Vision LLM pipeline:

```
PDF → Images → Vision LLM → Clean Text → Chunking → Embeddings → PostgreSQL/pgvector
```

CVs can also be uploaded as `.docx` (modern Word Open XML). DOCX files skip the
Vision-OCR step entirely — text and heading structure are extracted directly
from the document via `python-docx`, then chunked and embedded the same way.
Legacy `.doc` files are not supported.

### Tailor Agent
Generates a concise final evaluation per shortlisted job using orchestrator reasoning and CV context.

### Next.js Web UI
Full-featured web interface with:
- JWT-based authentication (sign up, login, sign out)
- CV upload (PDF or DOCX) with persistence across sessions
- Search screen: a three-step guided form (CV, preferences, selectivity) led by the four agents: who is speaking, what to do next and what the team has finished
- Results grouped by match, with matching and missing skills and the Tailor's explanation for each recommendation
- Live progress: the agents say what they are working on, and reading a CV shows a progress bar page by page
- Team activity log: every step grouped by agent with its duration, filters including warnings, and copy
- About page with the model provider, the models in use and the Ollama connection status
- Results restored on navigation and reload
- CV upload, search criteria, and score threshold lock while a workflow is running; a run can be stopped
- Light and dark themes, switchable from the nav bar and persisted per session
- Configurable score threshold per search
- Job history page showing match scores from DB, with per-job delete and clear-all

---

## Architecture

```
╔══════════════════════════════════════════════════════════════╗
║                        ENTRY POINTS                          ║
╠══════════════════════════════════════════════════════════════╣
║   Next.js UI (port 3000)                                     ║
╚═══════════════════════╦══════════════════════════════════════╝
                        ║  HTTP / SSE
                        ▼
╔══════════════════════════════════════════════════════════════╗
║                    FastAPI (port 8001)                        ║
║  /api/signup  /api/login  /api/upload_cv  /api/jobs          ║
║  /api/workflows/search-jobs[/stream]                         ║
╚═══════════════════════╦══════════════════════════════════════╝
                        ║
                        ▼
╔══════════════════════════════════════════════════════════════╗
║                  LANGGRAPH WORKFLOW                           ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║   ┌─────────────┐     ┌──────────────────┐                  ║
║   │ SCOUT AGENT │────▶│ VALIDATE JOBS    │                  ║
║   │ job portals │     │ expiry, content  │                  ║
║   └─────────────┘     └────────┬─────────┘                  ║
║                                │                             ║
║                                ▼                             ║
║                       ┌─────────────────┐                   ║
║                       │  ORCHESTRATOR   │                   ║
║                       │  RAG scoring    │                   ║
║                       │  (0.0 → 1.0)    │                   ║
║                       └────────┬────────┘                   ║
║                                │                             ║
║                                ▼                             ║
║                       ┌─────────────────┐                   ║
║                       │  TAILOR AGENT   │                   ║
║                       │  final eval     │                   ║
║                       └────────┬────────┘                   ║
║                                ▼ END                         ║
╚══════════════════════════════════════════════════════════════╝
                        ║
                        ▼
╔══════════════════════════════════════════════════════════════╗
║                      PERSISTENCE                             ║
╠══════════════════════════════════════════════════════════════╣
║  PostgreSQL 17 + pgvector                                    ║
║  • users, cv_files, cv_embeddings, jobs, evaluations tables  ║
║  • CV embeddings via pgvector                                ║
║  • match scores + tailor summaries persisted after each run  ║
╚══════════════════════════════════════════════════════════════╝
```

---

## Project Structure

```
agentic-hire-ai/
├── backend/                    # Python: API and agents
│   ├── src/
│   │   ├── agents/
│   │   │   ├── agents.py           # AgentFactory singleton
│   │   │   ├── scout.py            # Job discovery agent
│   │   │   ├── orchestrator.py     # Scoring/matching agent
│   │   │   └── tailor.py           # Evaluation generation agent
│   │   ├── llm/                    # one strategy per model provider
│   │   │   ├── __init__.py         # get_provider(), llm_status()
│   │   │   ├── base.py             # LLMProvider interface
│   │   │   ├── ollama.py           # Local models (default)
│   │   │   └── openrouter.py       # Cloud models (optional)
│   │   ├── tools/
│   │   │   ├── portals.py          # Job portal adapters (JSON-LD)
│   │   │   └── vectordb.py         # CVVectorManager (PDF→embeddings→pgvector)
│   │   ├── api/
│   │   │   ├── main.py             # FastAPI app, CORS, lifespan
│   │   │   ├── schemas.py          # Request/response Pydantic schemas
│   │   │   ├── dependencies.py     # FastAPI dependency injection
│   │   │   └── routes/
│   │   │       ├── auth.py         # /api/signup, /login, /refresh, /logout
│   │   │       ├── cv.py           # /api/upload_cv, /api/cv/status
│   │   │       ├── workflows.py    # /api/workflows/search-jobs[/stream] (SSE)
│   │   │       ├── jobs.py         # /api/jobs (list, delete)
│   │   │       ├── llm.py          # /api/llm/status
│   │   │       └── testing.py      # /api/internal (internal test endpoints)
│   │   ├── auth/
│   │   │   └── utils.py            # JWT helpers
│   │   ├── db/
│   │   │   ├── models.py           # SQLAlchemy ORM models
│   │   │   ├── repositories.py     # Async repository pattern
│   │   │   ├── database.py         # Engine, session factory, init_db/close_db
│   │   │   └── __init__.py         # Re-exports init_db, close_db, repositories
│   │   ├── services/
│   │   │   └── workflow.py         # Job search use case shared by both search endpoints
│   │   ├── schema/
│   │   │   └── state.py            # AgenticHireState TypedDict + JobOffer model
│   │   ├── config/
│   │   │   ├── settings.py         # AppConfig via pydantic-settings
│   │   │   ├── _auth.py, _db.py, _llm.py, _scraper.py  # Settings by area
│   │   │   └── logging.py          # loguru setup
│   │   ├── utils/
│   │   │   ├── cv_log.py           # CV ingestion log and progress
│   │   │   ├── hashing.py          # File hashes (skip re-reading the same CV)
│   │   │   └── progress.py         # Live agent events for the UI
│   │   └── graph.py                # LangGraph definition and validation node
│   ├── tests/                  # pytest; mirrors src/, plus integration/
│   ├── scripts/                # Demo data seeding, live portal check
│   ├── alembic/                # Database migrations
│   ├── alembic.ini
│   ├── Dockerfile              # API multi-stage build
│   ├── docker-entrypoint.sh
│   └── pyproject.toml
├── frontend/                   # Next.js 16 App Router
│   ├── app/
│   │   ├── dashboard/          # Search page, jobs history, About
│   │   ├── login/              # Auth pages
│   │   ├── signup/
│   │   └── api/                # Proxy route handlers
│   ├── context/                # Theme, workflow state and model status providers
│   ├── lib/                    # agent config, team messages, CV progress, log grouping, API helpers
│   ├── components/             # UI components (search/ page, LlmGate, NavLinks, ThemeToggle, UserMenu)
│   ├── hooks/                  # useWorkflowStream, useCvUpload
│   ├── tests/                  # Playwright: UI (mocked API) and e2e
│   └── Dockerfile
├── scripts/                    # Screenshots, demo video, demo stack
├── site/                       # GitHub Pages project page
├── data/cv/                    # Uploaded CVs (PDF or DOCX, gitignored)
├── assets/                     # Images and demo video (README + site)
├── context/                    # Planning docs and change history
├── docker-compose.yml          # db + api + frontend services
└── .env.example
```

---

## Prerequisites

Before running the application, you need to set up the following external services:

### 1. A model provider (required)

**Ollama (default, recommended)**: models run on your machine, so your CV is not sent to an external model (see [Your CV stays with you](#your-cv-stays-with-you)). Install [Ollama](https://ollama.com/) (the desktop app is enough, keep it running), then pull the two models (about 8 GB):

```bash
ollama pull qwen3.5:9b
ollama pull bge-m3
```

On a 16 GB Apple M1 laptop, reading a 3-page PDF CV takes about 4.5 minutes (once per file) and a search with 3 offers about 2.5 minutes, so set `AGENTIC_HIRE_MAX_VALID_OFFERS=3`. A stronger machine can use more offers or a larger model.

**OpenRouter (optional)**: cloud models, paid per call. **Your CV and search preferences are sent to external models**, so use it only if you accept that. Get a key at [openrouter.ai](https://openrouter.ai/) and set in `.env`:

```
AGENTIC_HIRE_LLM_PROVIDER=openrouter
AGENTIC_HIRE_OPENROUTER_API_KEY=sk-or-v1-...
```

Embeddings of different models cannot be compared: after switching the provider, upload your CV again. While the provider is not usable, the web UI says why and blocks search. The About page (user menu) lists the models in use and whether Ollama is connected.

With Docker, Ollama still runs on the host; the API reaches it at `host.docker.internal:11434` (override with `DOCKER_OLLAMA_BASE_URL`). On Linux, Ollama listens only on 127.0.0.1 by default: start it with `OLLAMA_HOST=0.0.0.0` so the container can reach it.

### 2. JWT Secret (required)

Used to sign authentication tokens. Generate one before first run:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Set the output as `AGENTIC_HIRE_JWT_SECRET_KEY` in your `.env`.

---

## Getting Started

### Option A — Docker (recommended)

Requires Docker Desktop. All services (PostgreSQL, API, frontend) start together.

```bash
# 1. Copy and fill in required env vars
cp .env.example .env
# Edit .env: set AGENTIC_HIRE_JWT_SECRET_KEY (and the provider, if not Ollama)

# 2. Start everything
docker compose up

# Frontend:  http://localhost:3000
# API:       http://localhost:8001
```

**Stop:**
```bash
docker compose down
```

**Wipe data (including database):**
```bash
docker compose down -v
```

### Option B — Local development

**Prerequisites:** Python 3.13+, Node.js 24+, PostgreSQL 17 with pgvector, uv

```bash
# Python dependencies
cd backend
uv sync
uv run playwright install chromium   # browser for pracuj.pl

# Node dependencies
cd ../frontend && npm ci && cd ..

# Copy and configure env (.env stays in the repository root)
cp .env.example .env
# In .env change the database host from `db` to `localhost` in AGENTIC_HIRE_DATABASE_URL

# Run database migrations
cd backend
uv run alembic upgrade head

# Start API (terminal 1)
uv run uvicorn src.api.main:app --reload --port 8001

# Start frontend (terminal 2)
cd frontend && npm run dev        # from the repository root
# Open http://localhost:3000
```

---

## Configuration

All settings live in `backend/src/config/settings.py` (class `AppConfig`). Override via `.env` (highest priority) or environment variables prefixed `AGENTIC_HIRE_`.

Every setting, with its default, is listed in [`.env.example`](.env.example). Docker Compose passes the whole `.env` to the API container.

**Required keys:**

| Variable | Description |
|---|---|
| `AGENTIC_HIRE_JWT_SECRET_KEY` | JWT signing secret (generate: `python -c 'import secrets; print(secrets.token_urlsafe(32))'`) |
| `AGENTIC_HIRE_DATABASE_URL` | PostgreSQL connection string (`postgresql+asyncpg://...`) |

**Optional keys:**

| Variable | Default | Description |
|---|---|---|
| `AGENTIC_HIRE_LLM_PROVIDER` | `ollama` | `ollama` (local, recommended) or `openrouter` (sends your CV to external models) |
| `AGENTIC_HIRE_OPENROUTER_API_KEY` | empty | Needed for `openrouter` |
| `AGENTIC_HIRE_CORS_ALLOWED_ORIGINS` | `["http://localhost:3000","http://localhost:8000"]` | Browser origins allowed to call the API (JSON array) |
| `AGENTIC_HIRE_MAX_VALID_OFFERS` | `10` | Target number of jobs per workflow run |
| `AGENTIC_HIRE_PREFERRED_JOB_PORTALS` | `["pracuj","nofluffjobs","justjoin"]` | Job portals to search (JSON array) |
| `AGENTIC_HIRE_LOG_LEVEL` | `DEBUG` | Logging level (`DEBUG`, `INFO`, `ERROR`) |
| `AGENTIC_HIRE_ENVIRONMENT` | `development` | Runtime environment: `development` or `production` |

---

## Development

### Run tests

Python commands run from `backend/`. Tests in `tests/integration/` need a running PostgreSQL.

```bash
uv run pytest
uv run pytest --ignore=tests/integration      # no database needed
uv run pytest tests/test_graph.py -v          # single file
uv run pytest tests/test_graph.py::test_name  # single test
```

### Check the job portals
Calls the live sites and prints what each adapter reads, for when a portal changes its pages.
```bash
uv run python -m scripts.check_portals
```

### Type check & lint
```bash
uv run mypy src/
uv run ruff format .
uv run ruff check .
cd ../frontend && npm run type-check
```

### Pre-commit hooks
```bash
uv tool install pre-commit
pre-commit install
```

### Database migrations
```bash
uv run alembic upgrade head       # apply migrations
uv run alembic revision --autogenerate -m "description"  # create new migration
```
