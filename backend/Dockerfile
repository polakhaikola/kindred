# Kindred API image (staging from day 10). Build from backend/:  docker build -t kindred-api .
# Two stages: dependencies are installed with uv in the first, and only the virtualenv and
# the app code are copied into the second, which runs as a non-root user.

FROM python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
# Dependencies first, so code changes do not reinstall them.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev
COPY alembic.ini start.sh ./
COPY app ./app
COPY migrations ./migrations

FROM python:3.12-slim
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin kindred
WORKDIR /app
# Owned by root and read-only for the app user: a compromised process cannot change code.
COPY --from=build /app /app
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=10000
USER kindred
EXPOSE 10000
CMD ["./start.sh"]
