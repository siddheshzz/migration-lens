# syntax=docker/dockerfile:1
#
# Migration Lens — one image with the web UI and the API.
#
#   docker compose up --build        → http://localhost:8000
#
# Stage 1 builds the React UI with Node; stage 2 runs FastAPI (Python),
# which serves both the API (/api/v1) and the built UI (/).

# ── Stage 1: build the web UI ────────────────────────────────────────────────
FROM node:22-bookworm-slim AS ui
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ── Stage 2: Python runtime ──────────────────────────────────────────────────
FROM python:3.12-slim-bookworm AS app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Dependencies first so code-only changes rebuild fast.
COPY pyproject.toml Readme.md ./
COPY src/ ./src/
RUN pip install ".[sql,api]"

COPY configs/ ./configs/
COPY data/demo/ ./data/demo/
COPY --from=ui /ui/dist ./frontend/dist

ENV MIGRATION_LENS_FRONTEND_DIST=/app/frontend/dist \
    MIGRATION_LENS_DATA_DIR=/app/data/workspace

# Run as a normal user, not root.
RUN useradd --create-home --uid 10001 app \
    && mkdir -p /app/data/workspace \
    && chown -R app:app /app/data
USER app

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health', timeout=4)"

CMD ["uvicorn", "migration_lens.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
