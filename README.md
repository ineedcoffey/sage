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

## Current status (23.12.2026)

- Done: literature / market review, Software Requirements Specification (SRS 1.0), project plan (1.1),
  Software Design Description (SDD 1.0), and the running skeleton.
- Done: **MVP** – the whole workflow with 5 tests: enroll a machine, run the tests, collect evidence, read the
  alerts, decide the outcome, show the results, write a report. See **[docs/MVP.md](docs/MVP.md)** for what
  works, what is missing, and what has been tested.
- **Not tested yet:** the agent on real Windows 11 machines, the connector with a real Wazuh server, and the
  AI-assisted report with a real language model. So far the whole workflow has run only in **simulation mode**.
- **Not written yet:** SRS 1.1 and SDD 1.1. The MVP differs from SRS 1.0 and SDD 1.0 in a few points, listed in
  [docs/MVP.md](docs/MVP.md#differences-from-srs-10-and-sdd-10).
- Next: run the MVP on the school lab with real Windows 11 machines and a real Wazuh server.

![Results of the demo assessment (simulated machine)](docs/images/results.png)

*Simulation, **not lab results**: no test was executed, and the team made up the events. The 60% detection rate and
80% visibility rate only show that the software works; they say nothing about a real system.*

## Architecture

SAGE has four components (SDD Section 2). Modules M1–M13 are described in SDD Section 4.

| Component | Folder | Containers / form | Modules |
| --- | --- | --- | --- |
| SAGE Core | `core/` | `nginx`, `core-api` (FastAPI), `core-worker`, `core-db` (PostgreSQL 16) | M2–M11 in `core/sage_core/` |
| Web interface | `web-ui/` | React + Vite, served by nginx | M1 |
| SAGE Agent | `agent/` | Python 3.12 package for Windows (later: Windows service, single executable) | M12 |
| Reporting Service | `reporting-service/` | `report-api` (FastAPI), `report-worker`, `report-db` (PostgreSQL 16) | M13 |
| Security Platform Connector | `core/sage_core/m07_security_platform_connector/` | module of SAGE Core | M7 |
| Test catalog data | `catalog/` | YAML files from a fixed Atomic Red Team commit | M4 data |
| Shared code | `common/` | Still empty | – |
| Demo | `demo/`, `docker-compose.demo.yml` | Stand-in for Wazuh, end-to-end check | – |
| Documents | `docs/` | Literature review, SRS, SDD, project plan, running skeleton (PDF), MVP scope, demo video | – |

Every component has its own README or a description at the top of each file. The outcome rules, the core of the
project, are in [`core/sage_core/m08_correlation_classification/rules.py`](core/sage_core/m08_correlation_classification/rules.py).
The full API is described at `/docs` of core-api when it runs without nginx.

## How to run

The only requirement is Docker with Docker Compose v2 (Docker Desktop on Windows/macOS).

### Demo without the lab

```bash
git clone https://github.com/ineedcoffey/sage.git
cd sage
docker compose -f docker-compose.yml -f docker-compose.demo.yml up --build --detach
```

1. Open http://localhost:8080 and create the Administrator account (password: at least 12 characters).
2. **Agents > Enroll agent**, copy the second command (simulated machine), and run it in a terminal in this
   folder. After a few seconds `WIN11-DEMO` is Online.
3. **Assessments > New assessment**: enter a name, select `WIN11-DEMO`, select the tests, set the alert waiting
   period to 30 seconds, and start. Five tests take about 4 minutes.
4. Open a test to see its evidence and alerts, then open the **Report** tab.

Stop with `docker compose -f docker-compose.yml -f docker-compose.demo.yml down`
(add `--volumes` to delete all data).

### With real machines

Only in an isolated lab. Copy `.env.example` to `.env`, enter the address, the read-only account, and the CA file of
the Wazuh indexer, and start with `docker compose up --build --detach`. Then install the agent on the Windows machines:
[agent/README.md](agent/README.md).

For AI-assisted reports, enter `LLM_BASE_URL`, `LLM_API_KEY`, and `LLM_MODEL`. Without them SAGE writes template reports.

The MVP uses **plain HTTP**. HTTPS (TLS 1.2+, SDD Section 2) comes in SENG 492.

### Tests and CI

GitHub Actions runs on every push and pull request: `ruff` and `pytest` for core, reporting-service, and
agent; `npm ci` and `npm run build` for web-ui; and a **smoke test** that starts everything with Docker Compose and
runs `demo/e2e.py`: it enrolls the simulated machine, runs the five tests, and checks the outcomes, the report, and
the masking.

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

| Document | Version |
| --- | --- |
| [Literature / Market Research](docs/SENG491_Group19_LiteratureReview.pdf) | 2.0 |
| [Software Requirements Specification (SRS)](docs/SENG491_Group19_SRS.pdf) | 1.0 (1.1 is not written yet) |
| [Software Design Description (SDD)](docs/SENG491_Group19_SDD.pdf) | 1.0 (1.1 is not written yet) |
| [Project Plan](docs/SENG491_Group19_ProjectPlan.pdf) | 1.1 |
| [Running Skeleton](docs/SENG491_Group19_Skeleton.pdf) | 12.12.2026; describes the state before the MVP |
| [MVP: scope, tests, and limits](docs/MVP.md) | 0.2.0 |
| [Demo video](docs/demo/SAGE_MVP_demo.mp4) (77 seconds, no sound) | 23.12.2026; simulated machine, not lab results; the waiting time is shown 12x faster |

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
