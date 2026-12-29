# AgenticHire AI

**[Project page: demo video, screenshots and how it is built →](https://marwin87.github.io/agentic-hire-ai/)**

<img src="assets/banner.jpg" width="900" height="297"/>

An AI-powered agent system that autonomously searches, validates, evaluates, and tailors job applications using a multi-agent LangGraph architecture combined with RAG and Vision-based CV understanding.

## Preview

<table>
  <tr>
    <td align="center">
      <img src="assets/search.jpg" width="420" alt="The search screen — CV added and the job described, ready to start" /><br/>
      <em>Add your CV, say what you are looking for, start the search</em>
    </td>
    <td align="center">
      <img src="assets/agents.jpg" width="420" alt="A search in progress — the Validator checking offers in the second search round" /><br/>
      <em>A search in progress — see which agent is working and on what</em>
    </td>
  </tr>
</table>
<table>
  <tr>
    <td align="center">
      <img src="assets/theme_light.jpg" width="260" alt="Search screen after a finished run — Light theme" />
      <img src="assets/theme_dark.jpg" width="260" alt="Search screen after a finished run — Dark theme" />
      <img src="assets/theme_cyber.jpg" width="260" alt="Search screen after a finished run — Cyber theme" />
    </td>
  </tr>
  <tr>
    <td align="center">
      <em>Light, Dark and Cyber themes</em>
    </td>
  </tr>
</table>
<p align="center">
  <img src="assets/results.jpg" width="420" alt="Results with match scores, matching skills, gaps and a verdict" /><br/>
  <em>Results — what fits, what is missing, is it worth it</em>
</p>
<p align="center">
  <img src="assets/jobs.jpg" width="420" alt="Job history — discovered jobs with match scores and per-job actions" /><br/>
  <em>My Jobs — match scores and per-job actions</em>
</p>

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Orchestration** | [LangGraph](https://langchain-ai.github.io/langgraph/) |
| **Backend API** | FastAPI (async, JWT auth) |
| **Frontend** | Next.js 16 (App Router, TypeScript) |
| **Database** | PostgreSQL 17 + pgvector |
| **LLMs / Vision** | OpenRouter (OpenAI, Google, Anthropic models) |
| **RAG** | pgvector embeddings stored in PostgreSQL |
| **CV Parsing** | pdf2image + Vision LLM OCR (PDF) · python-docx text extraction (DOCX) |
| **Dependency Management** | uv (Python), npm (Node.js) |
| **Job Discovery** | [OrioSearch](https://www.oriosearch.org/) |
| **Web Scraping** | Playwright (headless Chromium, SPA rendering) |

---

## Key Features

### Autonomous Job Discovery
A Scout Agent searches and scrapes job postings from external sources using search and scraping tools, with deduplication across retry cycles. The scraper uses Playwright (headless Chromium) to render JavaScript-heavy SPAs, extracts structured job data via Schema.org JSON-LD when available, and detects listing pages — returning individual job URLs for the agent to scrape one by one.

### Job Validation Layer
Every discovered job is validated before further processing: checks URL reachability, detects expired/closed postings via LLM, and limits results to a configurable target count.

### Controlled Agent Loop
A safe retry mechanism tracks scout run counts and seen job URLs, re-running search if not enough valid jobs are found, stopping after configurable limits.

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
- Search screen: three simple steps, the four agents on stage (the one at work lights up), and a live job board — Discovered → Verified → Scored → Your matches
- Results with a match score, matching and missing skills, and the Tailor's verdict for each shortlisted job
- Activity log with per-agent filtering and copy; results restored on navigation and reload
- CV upload, search criteria, and score threshold lock while a workflow is running; a run can be stopped
- Light, Dark, and Cyber themes, switchable from the nav bar and persisted per session
- Configurable score threshold per search
- Job history page showing match scores from DB, with per-job delete and clear-all
- Clear button to reset the search conversation (active only when no workflow is running)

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
║   │ job search  │     │ URL + LLM check  │                  ║
║   │ scraping    │◀────│ should_rescout() │                  ║
║   └─────────────┘     └────────┬─────────┘                  ║
║                                │ proceed                     ║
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
│   │   ├── tools/
│   │   │   ├── search.py           # job_search_tool (OrioSearch)
│   │   │   ├── scrape.py           # scrape_webpage_tool (Playwright + JSON-LD)
│   │   │   ├── job_validator.py    # HTTP + LLM expiration check
│   │   │   ├── vectordb.py         # CVVectorManager (PDF→embeddings→pgvector)
│   │   │   └── job_parser.py       # Search results → JobOffer (LLM)
│   │   ├── api/
│   │   │   ├── main.py             # FastAPI app, CORS, lifespan
│   │   │   ├── schemas.py          # Request/response Pydantic schemas
│   │   │   ├── dependencies.py     # FastAPI dependency injection
│   │   │   └── routes/
│   │   │       ├── auth.py         # /api/signup, /login, /refresh, /logout
│   │   │       ├── cv.py           # /api/upload_cv, /api/cv/status
│   │   │       ├── workflows.py    # /api/workflows/search-jobs[/stream] (SSE)
│   │   │       ├── jobs.py         # /api/jobs (list, delete)
│   │   │       ├── search.py       # /api/search/status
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
│   │   │   ├── state.py            # AgenticHireState TypedDict + JobOffer model
│   │   │   └── validation.py       # Shared validation schemas
│   │   ├── config/
│   │   │   ├── settings.py         # AppConfig via pydantic-settings
│   │   │   └── logging.py          # loguru setup
│   │   ├── utils/
│   │   │   ├── cv_log.py           # CV logging helpers
│   │   │   └── progress.py         # Progress tracking utilities
│   │   └── graph.py                # LangGraph definition + conditional logic
│   ├── tests/                  # pytest; mirrors src/, plus integration/
│   ├── scripts/                # Demo database seeding
│   ├── alembic/                # Database migrations
│   ├── alembic.ini
│   ├── Dockerfile              # API multi-stage build
│   ├── docker-entrypoint.sh
│   └── pyproject.toml
├── frontend/                   # Next.js 16 App Router
│   ├── app/
│   │   ├── dashboard/          # Search page, jobs history
│   │   ├── login/              # Auth pages
│   │   ├── signup/
│   │   └── api/                # Proxy route handlers
│   ├── context/                # ThemeProvider (Light/Dark/Cyber), WorkflowStateProvider
│   ├── lib/                    # agent-config, workflow-types, workflow-events, score-badge, api helpers
│   ├── components/             # UI components (mission/ dashboard, NavLinks, ThemeToggle, LogoutButton)
│   ├── hooks/                  # useWorkflowStream, useCvUpload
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

### 1. OpenRouter (required)

AgenticHire uses [OpenRouter](https://openrouter.ai/) to access LLMs (GPT-4o, Gemini, etc.) for job matching, CV parsing, and agent reasoning.

1. Create a free account at [openrouter.ai](https://openrouter.ai/)
2. Generate an API key under **Keys** in your dashboard
3. Set it as `AGENTIC_HIRE_OPENROUTER_API_KEY` in your `.env`

### 2. OrioSearch (required)

AgenticHire uses [OrioSearch](https://www.oriosearch.org/) as its job discovery service. It must be running locally before you start the workflow.

1. Follow the [OrioSearch setup guide](https://www.oriosearch.org/) to run it on port `8000`
2. The app connects to it at `http://localhost:8000` by default (Docker: `host.docker.internal:8000`)

### 3. JWT Secret (required)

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
# Edit .env: set AGENTIC_HIRE_OPENROUTER_API_KEY and AGENTIC_HIRE_JWT_SECRET_KEY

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
| `AGENTIC_HIRE_OPENROUTER_API_KEY` | API key for LLM access via OpenRouter |
| `AGENTIC_HIRE_JWT_SECRET_KEY` | JWT signing secret (generate: `python -c 'import secrets; print(secrets.token_urlsafe(32))'`) |
| `AGENTIC_HIRE_DATABASE_URL` | PostgreSQL connection string (`postgresql+asyncpg://...`) |

**Optional keys:**

| Variable | Default | Description |
|---|---|---|
| `AGENTIC_HIRE_ORIOSEARCH_BASE_URL` | `http://localhost:8000` | OrioSearch job discovery service |
| `AGENTIC_HIRE_CORS_ALLOWED_ORIGINS` | `["http://localhost:3000","http://localhost:8000"]` | Browser origins allowed to call the API (JSON array) |
| `AGENTIC_HIRE_MAX_VALID_OFFERS` | `10` | Target number of jobs per workflow run |
| `AGENTIC_HIRE_MAX_SCOUT_RUNS` | `3` | Maximum rescout attempts |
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

---

## OrioSearch

The Scout Agent requires a locally running [OrioSearch](https://www.oriosearch.org/) instance for job discovery. Start it on port 8000 before running the workflow. When using Docker Compose, the API container reaches it via `host.docker.internal:8000`.
