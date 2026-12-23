# One image for both core-api and core-worker (same code base, SDD 2).
# Build context: repository root, because the image also contains the test catalog.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CATALOG_DIR=/app/catalog

WORKDIR /app
COPY core/pyproject.toml core/alembic.ini ./
COPY core/sage_core ./sage_core
COPY core/migrations ./migrations
COPY catalog ./catalog
RUN pip install --no-cache-dir .

RUN useradd --create-home --uid 10001 sage
USER sage

EXPOSE 8000
CMD ["uvicorn", "sage_core.main:app", "--host", "0.0.0.0", "--port", "8000"]
