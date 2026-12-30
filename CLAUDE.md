# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

@AGENTS.md

## Git Workflow

**Commit Protocol**: When making code changes, always stage files with `git add` but **do NOT auto-commit**. Instead:

1. Stage changes: `git add <files>`
2. Show the user:
   ```
   Changes are ready to commit:
   Commit message: <proposed-message>
   ```
3. Wait for user approval before running `git commit`

This gives you control over what gets committed and the final commit message. Only commit if you explicitly approve or say "go ahead and commit".

**Rationale**: Auto-committing can bundle unrelated changes or use suboptimal messages. You own the git history.

**Exception**: Skip this if you explicitly say "commit as is" or "go ahead and commit" in your message.

## Project Overview

**AgenticHire AI** is an autonomous multi-agent job application system using LangGraph. It discovers jobs, validates them, scores their relevance to a candidate's CV, and generates tailored application insights. The system combines RAG (Retrieval-Augmented Generation) with Vision-based PDF parsing to understand CVs semantically.

### Core Concept

The workflow follows a LangGraph state machine:
1. **Scout** → one LLM call turns the criteria and CV into a search query; portal adapters fetch offers from pracuj.pl, NoFluffJobs and JustJoin
2. **Validate Jobs** → drops offers without a description or past their `validThrough` date (no LLM)
3. **Orchestrator (Matchmaker)** → scores job relevance (0.0-1.0) using CV context retrieved from pgvector and the user's preferences
4. **Tailor** → generates final evaluation text per job

The system includes:
- **Vision-based CV parsing**: PDF → Images → Vision LLM → text embeddings → pgvector
- **Semantic job matching**: Uses RAG to retrieve relevant CV sections before scoring
- **Grounded offers**: title, company and description are read from the portal's schema.org `JobPosting`, never written by a model

## Development Setup

For installation, environment setup, and run commands, see @README.md.

### Configuration
All settings in `backend/src/config/settings.py` (class `AppConfig`). Override via:
1. `.env` file (highest priority)
2. Environment variables prefixed with `AGENTIC_HIRE_` (e.g., `AGENTIC_HIRE_MAX_VALID_OFFERS=10`)
3. Direct edits to settings.py

**Environment Variables**: Copy `.env.example` to `.env` and populate with your API keys and configuration.

**Model provider**: `AGENTIC_HIRE_LLM_PROVIDER` is `ollama` (default, local) or `openrouter`. `AGENTIC_HIRE_OPENROUTER_API_KEY` is needed only for `openrouter`. The API starts without a usable provider and reports it at `GET /api/llm/status`.

**Key config fields**:
- `max_valid_offers`: Target number of jobs to process (default: 10)
- `preferred_job_portals`: Portal adapters to search (`pracuj`, `nofluffjobs`, `justjoin`)
- `*_model_name`: Different models per agent (scout uses faster model, tailor uses higher temperature)

## Testing

Python code lives in `backend/`; run `uv` commands from there, and read `src/`, `tests/` paths below as relative to it.

### Run All Tests
```bash
uv run pytest
```

### Run Specific Test File
```bash
uv run pytest tests/test_graph.py -v
```

### Run Single Test
```bash
uv run pytest tests/test_graph.py::test_graph_is_linear -v
```

### Test Structure
- `tests/test_graph*.py`: LangGraph wiring and node logic (job validation)
- `tests/{agents,api,auth,config,db,tools,utils}/`: mirror `src/`
- `tests/integration/`: tests needing a real PostgreSQL

Tests use mocking heavily (`unittest.mock`) to avoid actual API calls.

## Architecture Deep Dive

### State Management (TypedDict Pattern)
**File**: `src/schema/state.py`

The `AgenticHireState` is a TypedDict that flows through all LangGraph nodes. Key fields:
- `found_jobs`: Annotated list appended to by Scout (using `operator.add`)
- `valid_jobs`: Filtered list after validation
- `shortlisted_jobs`: Jobs passing Orchestrator score threshold (≥0.6)
- `rejected_jobs`: Invalid/expired jobs (tracked for deduplication)

**Pydantic JobOffer Model**: Structured representation with id, title, company, description, url, salary_range, match_score, analysis.

### LangGraph Workflow (src/graph.py)

**Nodes** (linear: scout → validate_jobs → orchestrator → tailor):
1. **scout** (ScoutAgent): Returns `found_jobs`. Raises `ScoutError` (message shown to the user) when no portal gives offers.
2. **validate_jobs**: Pure function dropping expired or empty offers and limiting to `max_offers`. Returns `valid_jobs`, `rejected_jobs`, status.
3. **orchestrator** (OrchestratorAgent): Scores each valid job using RAG-retrieved CV context. Returns `shortlisted_jobs`.
4. **tailor** (TailorAgent): Generates final evaluation text per shortlisted job. Returns `applications` dict.

### Agents (src/agents/)

**AgentFactory** (agents.py): Central factory pattern for consistent LLM/tool initialization. Models come from the provider strategy in `src/llm/` (`get_provider().chat_model(role)`). Returns singleton-like instances via `get_agent_factory()`.

**ScoutAgent** (scout.py):
- One structured LLM call produces a `SearchQuery` (keyword, seniority, remote, city)
- Runs the portal adapters in parallel, takes offers from each in turn and drops duplicates
- A failing portal is reported in the activity log; the others still count

**OrchestratorAgent** (orchestrator.py):
- Uses `CVVectorManager.get_context_async()` to retrieve relevant CV chunks via semantic search (RAG)
- Scores each job using structured LLM output (MatchRating: score + reasoning)
- Only shortlists jobs with score ≥ 0.6
- Stores match_score and analysis reasoning in JobOffer for downstream use

**TailorAgent** (tailor.py):
- Generates single-sentence evaluation per shortlisted job
- Uses orchestrator reasoning + CV context + job description in prompt
- Stores output in `applications` dict keyed by job_id

### Tools (src/tools/)

**Portal adapters** (portals.py):
- Per portal: listing URL with filters, offer link pattern, fetcher
- justjoin.it and nofluffjobs.com over `httpx`; pracuj.pl needs Playwright (Cloudflare)
- `parse_offer` reads schema.org `JobPosting` (also inside `@graph`)
- Check the live portals with `uv run python -m scripts.check_portals` (from `backend/`)

**CVVectorManager** (vectordb.py):
- Manages CV ingestion pipeline: PDF → base64 images → Vision LLM OCR → text → chunking → embeddings → pgvector
- Hash-based caching (only re-ingest if CV file changes)
- `ingest_cv_async()`: Full pipeline; `get_context_async(query)`: Semantic search retrieval
- Embeddings persist in PostgreSQL (pgvector)

### Configuration & Logging

**src/config/settings.py**: Pydantic BaseSettings with env file support. All magic numbers/prompts centralized here.

**src/config/logging.py**: loguru setup. Debug mode adds file/function/line info; production is compact.

## Key Design Patterns

### Annotated State Fields with Operators
Used to aggregate values across multiple node executions:
```python
found_jobs: Annotated[List[JobOffer], operator.add]  # Appends on each Scout run
rejected_jobs: Annotated[List[JobOffer], operator.add]
```

### Factory Pattern for Agent Initialization
`AgentFactory` ensures all agents share consistent LLM configuration and tool bindings. Called via `get_agent_factory()` singleton-like getter.

### Structured Output with Pydantic
Agents use `llm.with_structured_output(Pydantic_Model)` to enforce typed responses. Examples:
- `MatchRating` for orchestrator scoring
- `SearchQuery` for the Scout

### RAG Before Scoring
Orchestrator always calls `CVVectorManager.get_context_async()` before invoking LLM judgment. This retrieves semantically relevant CV sections, improving accuracy.

## Common Development Tasks

### Adding a Job Portal
1. Add a `Portal` entry to `PORTALS` in `src/tools/portals.py` and its name to `preferred_job_portals`
2. Cover its URL building in `tests/tools/test_portals.py`
3. Run `uv run python -m scripts.check_portals`

### Modifying Agent Behavior
Edit prompt strings in agent `__call__` methods (e.g., `_PLAN_PROMPT` in `scout.py`). Use system + human message pattern with `langchain_core.messages`.

### Changing Model Selection
Settings are in `src/config/_llm.py`; each provider in `src/llm/` reads its own.
- Ollama: `ollama_chat_model_name` (Scout, Orchestrator, Tailor), `ollama_vision_model_name`, `ollama_embedding_model_name`
- OpenRouter: `scout_model_name`, `orchestrator_model_name`, `tailor_model_name`, `vision_model_name`, `embedded_model_name`
- `MatchRating.score` stays the last field: a local model that scores before reasoning answers 0.60 to everything

## Linting & Code Style

**Ruff** (format + lint) runs as pre-commit hooks (`.pre-commit-config.yaml`, see AGENTS.md). Manually:
```bash
uv run ruff format .
uv run ruff check .
```

## Notes for Future Development

- **CV Ingestion is slow** (Vision LLM on all PDF pages): Consider caching more aggressively or lazy-loading embeddings
- **Portal markup**: a changed listing URL or link format breaks one adapter; it reports the failure instead of returning nothing silently
- **Rate limiting**: No built-in throttling on API calls; add if scaling to many scout runs
- **Pydantic v2 migration**: Using latest pydantic-settings; be careful with validator decorators if updating

