#!/bin/sh
set -eu
if [ -z "${JWT_SECRET:-}" ]; then
  if [ ! -s /data/jwt-secret ]; then
    umask 077
    uv run python -c 'import secrets;print(secrets.token_urlsafe(48))' > /data/jwt-secret
  fi
  export JWT_SECRET="$(cat /data/jwt-secret)"
fi
uv run alembic upgrade head
if [ "${SEED_DEMO:-true}" = true ]; then uv run python -m app.seed; fi
if [ "$#" -gt 0 ]; then exec "$@"; fi
exec uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
