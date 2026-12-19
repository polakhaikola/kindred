#!/bin/sh
# Container start: migrate, seed reference data (and demo students in demo mode), serve.
# Render's pre-deploy command needs a paid web service, so migrations run here. Staging
# runs a single instance, so two starts never migrate at once.
set -eu
alembic upgrade head
python -m app.seed
# Made-up demo students: does nothing unless DEMO_MODE is on; refuses in production.
python -m app.seed_demo
# --no-proxy-headers: the client IP comes from X-Forwarded-For via FORWARDED_HOPS
# (app/api/deps.py), never from uvicorn's own proxy handling.
exec uvicorn app.main:create_app --factory --host 0.0.0.0 --port "${PORT:-10000}" \
    --no-proxy-headers --no-server-header
