# report-api and report-worker containers of the Reporting Service (SDD 2.7).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY pyproject.toml alembic.ini ./
COPY sage_reporting ./sage_reporting
COPY migrations ./migrations
RUN pip install --no-cache-dir .

RUN useradd --create-home --uid 10001 sage
USER sage

EXPOSE 8000
CMD ["uvicorn", "sage_reporting.main:app", "--host", "0.0.0.0", "--port", "8000"]
