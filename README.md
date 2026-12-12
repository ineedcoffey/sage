# SAGE – Simulated Attack Generation and Evaluation

[![CI](https://github.com/ineedcoffey/sage/actions/workflows/ci.yml/badge.svg)](https://github.com/ineedcoffey/sage/actions/workflows/ci.yml)

SAGE measures whether an organization's security monitoring notices attacker behavior. It follows an
**assume-breach** approach: it assumes an attacker is already on a machine inside the network, runs safe
versions of real attack techniques from **Atomic Red Team** (mapped to MITRE ATT&CK) on Windows target
machines, collects the local evidence, and retrieves the alerts of the security platform (**Wazuh** in
the first release). Each test gets one of four outcomes: **Prevented**, **Detected**, **Logged Only**
(events exist but no alert fired: a missing detection rule), or **Not Logged** (no evidence: missing
logging). The outcome is calculated by SAGE's rules, not by AI; an **AI-assisted report**, produced from
masked results, explains the gaps in plain language and suggests improvements.

SENG 491–492 Graduation Project, Software Engineering Department, Çankaya University – Group 19.

## Current status (12.12.2026)

- Done: literature / market review, Software Requirements Specification (SRS), project plan, and
  Software Design Description (SDD).
- Done: **running skeleton** – every component of the SDD exists, starts, and is connected (this repository).
- Next: the **MVP** for the SENG 491 presentation and demo (28–31.12.2026): one test runs end to end on
  the school lab, from SAGE Core to the agent, Wazuh, the outcome, and a short report.

## Architecture

SAGE has four components (SDD Section 2). Modules M1–M13 are described in SDD Section 4.

| Component | Folder | Containers / form | Modules |
| --- | --- | --- | --- |
| SAGE Core | `core/` | `nginx`, `core-api` (FastAPI), `core-worker`, `core-db` (PostgreSQL 16) | M2–M11 in `core/sage_core/` |
| Web interface | `web-ui/` | React + Vite, served by nginx | M1 |
| SAGE Agent | `agent/` | Python 3.12 package (later: Windows service, single executable) | M12 |
| Reporting Service | `reporting-service/` | `report-api` (FastAPI), `report-db` (PostgreSQL 16) | M13 |
| Security Platform Connector | `core/sage_core/m07_security_platform_connector/` | module of SAGE Core | M7 |
| Test catalog data | `catalog/` | YAML files from a fixed Atomic Red Team commit | M4 data |
| Shared code | `common/` | Python package shared by Core and the Reporting Service | – |
| Documents | `docs/` | SRS, SDD, project plan (PDF) | – |

Endpoints in the skeleton:

| Endpoint | Component | Answer |
| --- | --- | --- |
| `GET /api/v1/health` | core-api | `{"status":"ok","database":"ok"}` after a real `SELECT 1` on PostgreSQL (503 if it fails) |
| `POST /agent/v1/heartbeat` | core-api (M3) | 200 with server time and clock offset; nothing is stored yet |
| `GET /rs/v1/health` | report-api (M13) | `{"status":"ok","database":"ok"}` from its own database |

core-worker writes `worker alive` to its log every 10 seconds.

## How to run

Requirements: Docker Engine with Docker Compose v2 (Docker Desktop on Windows/macOS). For development
without Docker: Python 3.12 and Node.js 22 or later.

```bash
git clone https://github.com/ineedcoffey/sage.git
cd sage
cp .env.example .env        # optional: change the local passwords
docker compose up --build
```

Then open:

| Address | What |
| --- | --- |
| http://localhost:8080 | Web UI: "SAGE – running skeleton" with health cards |
| http://localhost:8080/api/v1/health | core-api health (through nginx) |
| http://localhost:8081/rs/v1/health | Reporting Service health |

Send a heartbeat from the agent:

```bash
pip install ./agent
python -m sage_agent heartbeat --core http://localhost:8080
```

Stop with `docker compose down` (add `--volumes` to delete the databases).

The skeleton uses **plain HTTP**. HTTPS (TLS 1.2+ with a lab certificate authority for SAGE Core and a
public certificate for the Reporting Service, SDD Section 2) will be added later.

### Tests and CI

GitHub Actions runs on every push and pull request: `ruff` and `pytest` for core, reporting-service, and
agent; `npm ci` and `npm run build` for web-ui; and a **smoke test** that starts everything with Docker
Compose, checks the health endpoints with `curl`, sends an agent heartbeat, checks the worker log, takes a
screenshot of the web UI, and stops the stack.

## Roadmap

Milestones of the project plan:

| ID | Milestone | Date |
| --- | --- | --- |
| M1 | SRS, project plan, and SDD submitted | 16.12.2026 |
| M2 | Running skeleton submitted | 18.12.2026 |
| M3 | SENG 491 presentation and MVP demo | 28–31.12.2026 (date TBD) |
| M4 | All Must requirements complete | 04.04.2027 |
| M5 | Release candidate | 29.05.2027 |
| M6 | Final presentation and demo | 07.06.2027 (date TBD) |

## Documents

- [Software Requirements Specification (SRS)](docs/SENG491_Group19_SRS.pdf)
- [Software Design Description (SDD)](docs/SENG491_Group19_SDD.pdf)
- [Project Plan](docs/SENG491_Group19_ProjectPlan.pdf)

## Team

| Member | Role |
| --- | --- |
| Ali Baran Gündoğan | Security, lab and technical lead |
| Ahmet Buğra Kara | Backend lead |
| Arda Erdem | Frontend lead |
| Zeynep Kara | Coordination and reporting lead |

Advisors: Mehmet Reşit Tolun, Atila Bostan.

## Working rules

See [CONTRIBUTING.md](CONTRIBUTING.md): branch names, commit messages, pull requests and reviews, and
the weekly status note.

## License

License: to be decided by the team.
