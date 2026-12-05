#!/usr/bin/env bash
# backend/scripts/run_parity_server.sh – Starts the API for a disposable parity run.
# Depends on: TEST_DATABASE_URL supplied by the caller and backend Python dependencies.
# Exports: none. This script never reads or prints backend/.env values.

set -euo pipefail

# Require a caller-provided test connection so parity runs cannot silently target production data.
if [[ -z "${TEST_DATABASE_URL:-}" ]]; then
  echo "TEST_DATABASE_URL must be set for a parity server run." >&2
  exit 2
fi

# Keep all runtime settings process-local and use a deterministic test-only signing secret when absent.
export APP_ENV="test"
export DATABASE_URL="${TEST_DATABASE_URL}"
export JWT_SECRET="${JWT_SECRET:-parity-test-secret-key-at-least-32-bytes}"
export JWT_EXPIRE_MINUTES="${JWT_EXPIRE_MINUTES:-60}"
export CORS_ORIGINS="${CORS_ORIGINS:-http://127.0.0.1:5500,http://localhost:5500}"

# Apply schema migrations and seed through the development reset route after the server starts.
alembic upgrade head
exec uvicorn app.main:app --host 127.0.0.1 --port "${PARITY_PORT:-8000}"
