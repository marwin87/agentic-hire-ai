#!/bin/bash
set -e

# Forward SIGTERM to child processes and exit cleanly during the startup phase.
# Without this trap, bash ignores SIGTERM and Docker escalates to SIGKILL (exit 137).
# Once `exec uvicorn` replaces this bash process, uvicorn handles SIGTERM itself.
trap 'echo "Caught SIGTERM during startup, exiting..."; exit 0' SIGTERM SIGINT

echo "Starting AgenticHire AI application..."

# Validate required environment variables before doing anything else.
# Fails fast (<1s) with a clear error instead of a 5+ minute health check timeout.
echo "=== Validating required environment variables ==="
REQUIRED_VARS=("AGENTIC_HIRE_OPENROUTER_API_KEY" "AGENTIC_HIRE_JWT_SECRET_KEY" "AGENTIC_HIRE_DATABASE_URL")
for var in "${REQUIRED_VARS[@]}"; do
    if [ -z "${!var}" ]; then
        echo "ERROR: Required environment variable $var is not set."
        echo "       Set it in your .env file or pass it via docker-compose environment."
        exit 1
    fi
done
echo "✓ All required environment variables are set"

# The database is already healthy here (compose: depends_on service_healthy)
echo "Running database migrations..."
alembic upgrade head

echo "=== Starting FastAPI Server (host: http://localhost:8001) ==="
exec uvicorn src.api.main:app --host 0.0.0.0 --port 8000
