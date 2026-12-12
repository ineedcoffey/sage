# M13 Reporting Service

Writes the AI-assisted report from the **masked** results that SAGE Core sends. It never receives raw logs or original names.

- **SDD:** Section 4.13 (low-level design: 5.13); deployment: Section 2.7
- **Owner (project plan):** Zeynep Kara
- **Main interfaces:** `/rs/v1` REST API; `LLMProvider` interface

## Running skeleton

- `report-api` (FastAPI) with `GET /rs/v1/health`, which checks its own PostgreSQL 16 database.
- Started by the root `docker compose up --build`; published on http://localhost:8081.
- Planned later (SDD 2.7): `report-worker` (prompt building, LLM calls, output checks) and an
  nginx container with TLS. In production this service runs on its own cloud server.

## Develop and test

```bash
pip install -e ".[dev]"
pytest
ruff check .
```
