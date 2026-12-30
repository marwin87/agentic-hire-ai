# Stage 1: Builder
FROM python:3.13-slim as builder

WORKDIR /app

# Install build dependencies (gcc, make, etc.)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    make \
    && rm -rf /var/lib/apt/lists/*

# Copy dependency lock file (uv.lock is reproducible, deterministic)
COPY uv.lock pyproject.toml ./

# Install uv in the builder
RUN pip install --no-cache-dir uv

# Sync dependencies into a .venv in /app
# --frozen: fail if lock file is out of date (prevents divergence)
# --compile-bytecode: precompile .pyc files for faster startup
RUN uv sync --frozen --no-dev --compile-bytecode

# The locked Playwright version, for the browser install in the runtime stage
RUN .venv/bin/python -c "from importlib.metadata import version; print(version('playwright'))" > playwright-version

# Stage 2: Runtime
FROM python:3.13-slim

WORKDIR /app

# Install only runtime dependencies (poppler-utils for pdf2image, curl for health checks)
RUN apt-get update && apt-get install -y --no-install-recommends \
    poppler-utils \
    curl \
    libatomic1 \
    && rm -rf /var/lib/apt/lists/*

# Install Playwright's Chromium browser BEFORE copying .venv so this layer is only
# invalidated when the playwright version changes — not on every Python dep update.
# It must be the locked version: each Playwright release looks for its own Chromium.
# Binaries land in ~/.cache/ms-playwright/ (independent of .venv).
COPY --from=builder /app/playwright-version ./
RUN pip install --no-cache-dir "playwright==$(cat playwright-version)" \
    && playwright install --with-deps chromium \
    && pip uninstall -y playwright

# Copy only the virtual environment from builder (reduces image size ~60%)
COPY --from=builder /app/.venv /app/.venv

# Copy source code
COPY src/ ./src/

# Copy database migrations
COPY alembic.ini ./
COPY alembic/ ./alembic/

# Copy and make entrypoint script executable
COPY docker-entrypoint.sh ./
RUN chmod +x /app/docker-entrypoint.sh

# Create data directories (cv will be mounted as a volume at runtime)
ENV AGENTIC_HIRE_CV_UPLOAD_DIR=data/cv
RUN mkdir -p /app/data/cv

# Add .venv to PATH so `python`, `alembic` and `uvicorn` resolve to the virtualenv binaries
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

EXPOSE 8000

CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
