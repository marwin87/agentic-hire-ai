# Repository Guidelines

**AgenticHire AI** is an autonomous multi-agent job application system using LangGraph. It discovers jobs, validates them, scores relevance using CV context (RAG), and generates application insights. Python 3.13+, mypy strict mode, pytest.

## Hard Rules

- **Never commit.** No `git commit` (or anything else that creates or rewrites commits), even if a task, plan or skill says to. Stage with `git add` and propose a commit message; the user commits.
- **Never switch or create branches without asking first.** Stay on the current branch.
- **Type hints required on all functions and module-level variables.** Mypy is strict (`disallow_untyped_defs = true`, `check_untyped_defs = true`). A function without a return type annotation will fail CI. Use proper type imports from `typing` and `src.schema` (e.g., `Annotated`, `TypedDict`, `JobOffer`).
- **All tests must use `unittest.mock` for external calls** (APIs, external services, file I/O). Do not attempt real network requests or file writes in test mode.
- **Configuration via `@AppConfig` in `backend/src/config/settings.py`, never hardcoded.** Override via `.env` prefixes `AGENTIC_HIRE_*` (e.g., `AGENTIC_HIRE_MAX_VALID_OFFERS=10`).

## Project Structure

Python lives in `backend/`; the `src/`, `tests/` and `alembic/` paths below are inside it. `.env`, `docker-compose.yml` and `data/` stay in the root.

- `src/agents/` → Scout, Orchestrator, Tailor (bound via `AgentFactory` singleton).
- `src/tools/` → job_search, scrape_webpage, job_validator, CVVectorManager (RAG).
- `src/schema/state.py` → `AgenticHireState` (TypedDict), `JobOffer` (Pydantic model).
- `src/api/` → FastAPI app and routes; `src/db/` → SQLAlchemy models and repositories; `alembic/` → migrations.
- `frontend/` → Next.js web UI (see `frontend/AGENTS.md`).
- `tests/` → pytest fixtures and mocked tests mirroring src layout.
- `data/cv/` → uploaded CVs (gitignored); embeddings live in PostgreSQL (pgvector).
- Entry point: `src/api/main.py` (API).

Full architecture at @CLAUDE.md.

## Build, Test, and Development Commands

```bash
cd backend                        # all uv commands run here
uv sync                           # Install dependencies
uv run ruff format .              # Format code
uv run ruff check .               # Lint
uv run mypy src/                  # Type check
uv run pytest                     # Run all tests (integration needs PostgreSQL)
uv run pytest --ignore=tests/integration   # No database needed
uv run pytest tests/test_graph.py::test_name -v  # Single test
uv run uvicorn src.api.main:app --reload --port 8001  # API

cd ../frontend
npm run lint                      # ESLint
npm run format                    # Prettier (CI runs format:check)
npm run type-check
```

## Pre-commit Hooks

After cloning, install the hooks once:

```bash
uv tool install pre-commit
pre-commit install          # installs pre-commit, commit-msg and pre-push hooks
```

Hooks defined in `.pre-commit-config.yaml`:
- On commit, when `src/`, `tests/` or `scripts/` change: `ruff format`, `ruff check --fix` and `mypy` on `src/` and `scripts/screenshots.py` (tests are not type-checked). Other Python files are only checked by CI.
- On commit message: `conventional-pre-commit` enforces Conventional Commits.
- On push: `pytest` without `tests/integration` (needs a database; CI runs it).

## Coding Style & Naming

- **Format:** `ruff format` (line length 88).
- **Type hints:** Mandatory. Use `typing.Annotated` for LangGraph reducer operators (`operator.add`, custom reducers).
- **Naming:** Lowercase snake_case for functions and variables; PascalCase for classes and Pydantic models. Tool names lowercase (e.g., `job_search_tool`).
- **Descriptive names:** no single-letter names except `_`, no `exc`/`res`/`err`-style abbreviations (ESLint checks the length in `frontend/`).
- **Imports:** Prefer `from typing import` and `from src.schema import` for consistent module structure.

## Testing Guidelines

- **Framework:** pytest with `@pytest.fixture` for state and mock objects (see `tests/test_graph.py:10–32`).
- **Pattern:** Use `@patch()` decorator to mock config, external APIs, and state updates. Cast TypedDict updates with `cast(AgenticHireState, {...})`.
- **Coverage:** No explicit threshold enforced; test coverage for graph edges (rescout logic, validation filters) and tool error cases.
- **Run:** `uv run pytest tests/test_graph.py -v` to run a single file.

## Commit Guidelines & Deployment

Conventional Commits format required: `type(scope): subject` — e.g. `fix(pre-commit): restore project-specific hooks`. Allowed types: `feat`, `fix`, `chore`, `docs`, `refactor`. One-line subject under 72 characters. Reference the PRD FR number in the body when implementing a functional requirement (e.g. `Implements FR-009`).
- **Config:** All secrets in `.env` (required keys: `AGENTIC_HIRE_OPENROUTER_API_KEY`, `AGENTIC_HIRE_JWT_SECRET_KEY`, `AGENTIC_HIRE_DATABASE_URL`). OrioSearch runs locally on port 8000 (`AGENTIC_HIRE_ORIOSEARCH_BASE_URL`, optional). Full env list at @CLAUDE.md.
