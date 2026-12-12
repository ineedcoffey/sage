# One image for both core-api and core-worker (same code base, SDD 2).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY pyproject.toml ./
COPY sage_core ./sage_core
RUN pip install --no-cache-dir .

RUN useradd --create-home --uid 10001 sage
USER sage

EXPOSE 8000
CMD ["uvicorn", "sage_core.main:app", "--host", "0.0.0.0", "--port", "8000"]
