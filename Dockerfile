# One image for the API, the worker, the timetable and the migrations.
FROM ghcr.io/astral-sh/uv:0.14.0-python3.12-trixie-slim AS build
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
# the embedding model is part of the image, so nothing is downloaded while the app runs
RUN .venv/bin/python -c "from fastembed import TextEmbedding; TextEmbedding('sentence-transformers/all-MiniLM-L6-v2', cache_dir='/models')" && chmod -R a+rX /models

FROM python:3.12-slim-trixie
RUN useradd --uid 10001 --no-create-home booksum
WORKDIR /app
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 EMBEDDING_CACHE=/models HF_HUB_OFFLINE=1
COPY --from=build /models /models
COPY --from=build /app/.venv .venv
COPY alembic.ini ./
COPY migrations migrations
COPY app app
COPY static static
USER booksum
EXPOSE 7861
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7861", "--no-access-log", "--no-server-header"]
