<div align="center">

# SAGE

### Simulated Attack Generation and Evaluation

**Does your security monitoring notice an attacker who is already inside?**<br>
SAGE runs safe attack techniques, checks what was logged and what raised an alert, and explains the gaps.

[![CI](https://github.com/ineedcoffey/sage/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ineedcoffey/sage/actions/workflows/ci.yml)
![Version 0.2.0 (MVP)](https://img.shields.io/badge/version-0.2.0_(MVP)-2563eb)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)
![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![MITRE ATT&CK 20.1](https://img.shields.io/badge/MITRE_ATT%26CK-20.1-c8102e)

[Quick start](#quick-start) · [How it works](#how-it-works) · [Architecture](#architecture) · [Status](#project-status) · [Documents](#documents) · [Team](#team)

<img src="docs/images/results.png" alt="Results page of a demo assessment on a simulated machine" width="850">

<sub><b>Simulation, not lab results.</b> No test was executed and the team made up the events. The 60% detection rate and
80% visibility rate only show that the software works; they say nothing about a real system.</sub>

</div>

---

## About

SAGE follows an **assume-breach** approach: it assumes that an attacker is already on a machine inside the network.
It runs safe versions of real attack techniques from [Atomic Red Team](https://github.com/redcanaryco/atomic-red-team),
mapped to [MITRE ATT&CK](https://attack.mitre.org/), on Windows target machines. Then it compares the local evidence
with the alerts of the security platform ([Wazuh](https://wazuh.com/) in the first release).

- **Clear outcomes:** every test ends with one result that points to the likely gap.
- **Rules, not AI, decide:** five fixed rules calculate the outcome, so it can be explained and tested.
- **Privacy by design:** names are masked, and only an allow-list of fields goes to the Reporting Service.
- **Useful reports:** likely causes and recommendations in plain language, with optional AI-assisted explanations.
- **Safety first:** only reviewed tests are in the catalog, and the agent never runs commands that come from the network.

SAGE is the SENG 491–492 Graduation Project of Group 19, Software Engineering Department, Çankaya University.

## How it works

```mermaid
flowchart LR
    A["Select machines<br/>and tests"] --> B["Agent runs<br/>the test"]
    B --> C["Collect local<br/>evidence"]
    C --> D["Clean up"]
    D --> E["Read Wazuh<br/>alerts"]
    E --> F["Apply the<br/>five rules"]
    F --> G["Metrics<br/>and report"]
```

| Outcome | Meaning | What it tells you |
| --- | --- | --- |
| 🔵 **Prevented** | A security control blocked the test | The protection works |
| 🟢 **Detected** | The security platform raised an alert | The detection works |
| 🟠 **Logged Only** | Events exist, but no alert was raised | A detection rule is likely missing |
| 🔴 **Not Logged** | No evidence was found in the local logs | Logging is likely missing |

A test that did not run as intended is marked **Invalid** and does not count in the metrics. The rules are the core of
the project: [`rules.py`](core/sage_core/m08_correlation_classification/rules.py).

<details>
<summary><b>More screenshots</b> (simulated machine)</summary>
<br>

**Evidence and matched alerts of one test**

<img src="docs/images/execution.png" alt="Outcome, matched alert and local events of one test" width="800">

**Assessment report**

<img src="docs/images/report.png" alt="Template report with summary, missed techniques and recommendations" width="800">

</details>

A 77-second [demo video](docs/demo/SAGE_MVP_demo.mp4) shows the whole workflow in simulation mode (no sound; the
waiting time is shown 12x faster).

## Quick start

You only need **Docker with Docker Compose v2** (Docker Desktop on Windows or macOS). The demo needs no lab: it uses a
simulated machine and a stand-in for Wazuh, and **nothing is executed**.

```bash
git clone https://github.com/ineedcoffey/sage.git
cd sage
docker compose -f docker-compose.yml -f docker-compose.demo.yml up --build --detach
```

1. Open <http://localhost:8080> and create the Administrator account (password: at least 12 characters).
2. Go to **Agents > Enroll agent**, copy the second command (simulated machine), and run it in a terminal in this
   folder. After a few seconds `WIN11-DEMO` is Online.
3. Go to **Assessments > New assessment**. Enter a name, select `WIN11-DEMO` and the tests, set the alert waiting
   period to 30 seconds, and start. Five tests take about 4 minutes.
4. Open a test to see its evidence and alerts, then open the **Report** tab.

To stop the demo (add `--volumes` to delete all data):

```bash
docker compose -f docker-compose.yml -f docker-compose.demo.yml down
```

### With real machines

> [!WARNING]
> Use SAGE only in an **isolated lab**, on machines with a snapshot. The tests are safe versions of attack techniques,
> but they change the machine for a short time and trigger security products. The MVP uses plain HTTP; HTTPS is planned
> for SENG 492.

1. Copy `.env.example` to `.env` and change the default passwords and keys.
2. Enter the address, the read-only account, and the CA file of the Wazuh indexer (`WAZUH_*`).
3. Start SAGE with `docker compose up --build --detach`.
4. Install the agent on the Windows machines: [agent/README.md](agent/README.md).

**AI-assisted reports (optional):** set `LLM_BASE_URL`, `LLM_API_KEY`, and `LLM_MODEL`. Without them SAGE writes
template reports.

## Architecture

```mermaid
flowchart LR
    U["Web interface<br/>React"]
    subgraph Core["SAGE Core"]
        N["nginx"] --> API["core-api<br/>FastAPI"]
        API --> DB[("core-db<br/>PostgreSQL")]
        W["core-worker"] --> DB
    end
    subgraph Target["Windows target machine"]
        AG["SAGE Agent"]
    end
    subgraph RS["Reporting Service"]
        RA["report-api<br/>FastAPI"] --> RDB[("report-db<br/>PostgreSQL")]
        RW["report-worker"] --> RDB
    end
    WZ["Wazuh indexer"]
    LLM["Language model<br/>(optional)"]
    U --> N
    AG -->|"tasks, evidence"| N
    W -->|"search alerts"| WZ
    W -->|"masked results"| RA
    RW -.-> LLM
```

| Component | Folder | Technology | Modules |
| --- | --- | --- | --- |
| **SAGE Core** | [`core/`](core/sage_core/README.md) | FastAPI, background worker, PostgreSQL 16, nginx | M2–M11 |
| **Web interface** | [`web-ui/`](web-ui/README.md) | React, TypeScript, Vite | M1 |
| **SAGE Agent** | [`agent/`](agent/README.md) | Python 3.12, Invoke-AtomicRedTeam | M12 |
| **Reporting Service** | [`reporting-service/`](reporting-service/README.md) | FastAPI, background worker, PostgreSQL 16 | M13 |
| **Test catalog** | [`catalog/`](catalog/README.md) | YAML files from a fixed Atomic Red Team commit | M4 data |
| **Demo** | `demo/` | Stand-in for Wazuh, end-to-end check | – |

The modules M1–M13 are described in Section 4 of the [SDD](docs/SENG491_Group19_SDD.pdf). `common/` is reserved for
shared code and is still empty.

## Project status

*Last updated: 27.12.2026*

The **MVP (0.2.0)** covers the whole workflow, from enrolling a machine to the report, with 5 tests from 4 tactics.

| Functional requirements (SRS 1.1) | Count |
| --- | --- |
| ✅ Implemented | 45 |
| 🟡 Partly implemented | 13 |
| ⏳ Planned for SENG 492 | 20 |
| **Total** | **78** |

| Tested | Not tested yet |
| --- | --- |
| Outcome rules, metrics, masking, and evidence parsing (unit tests) | Agent on real Windows 11 machines |
| Whole workflow in **simulation mode** (end-to-end) | Connector with a real Wazuh server |
| Test runner with the real Invoke-AtomicRedTeam (by hand, on Linux) | AI-assisted report with a real language model |

**Next step:** run the MVP in the school lab with real Windows 11 machines and a real Wazuh server.
[docs/MVP.md](docs/MVP.md) lists what works, what is missing, and the known limits.

### Roadmap

| ID | Milestone | Date |
| --- | --- | --- |
| M1 | SRS, project plan, and SDD submitted | 16.12.2026 |
| M2 | Running skeleton submitted | 18.12.2026 |
| M3 | SENG 491 presentation and MVP demo | 28–31.12.2026 (date TBD) |
| M4 | All Must requirements complete | 04.04.2027 |
| M5 | Release candidate | 29.05.2027 |
| M6 | Final presentation and demo | 07.06.2027 (date TBD) |

These are the milestones of the project plan, not the modules M1–M13.

## Development

Run the checks of a Python component (`core`, `reporting-service`, or `agent`) in a virtual environment:

```bash
cd core
pip install -e ".[dev]"
ruff check . && pytest
```

Build the web interface:

```bash
cd web-ui
npm ci && npm run build
```

[GitHub Actions](.github/workflows/ci.yml) runs these checks and a **smoke test**: it starts everything with Docker
Compose, enrolls the simulated machine, runs the five tests, and checks the outcomes, the report, and the masking.

Before you open a pull request, read [CONTRIBUTING.md](CONTRIBUTING.md) for the branch, commit, and review rules.

## Documents

| Document | Version |
| --- | --- |
| [Literature / Market Research](docs/SENG491_Group19_LiteratureReview.pdf) | 2.0 |
| [Software Requirements Specification (SRS)](docs/SENG491_Group19_SRS.pdf) | 1.1 |
| [Software Design Description (SDD)](docs/SENG491_Group19_SDD.pdf) | 1.1 |
| [Project Plan](docs/SENG491_Group19_ProjectPlan.pdf) | 1.1 |
| [Running Skeleton](docs/SENG491_Group19_Skeleton.pdf) | 12.12.2026 (state before the MVP) |
| [MVP document](docs/SENG491_Group19_MVP.pdf) | 0.2.0 |
| [MVP: scope, tests, and limits](docs/MVP.md) | 0.2.0 |

## Team

| Member | Role |
| --- | --- |
| **Ali Baran Gündoğan** | Security, lab and technical lead |
| **Ahmet Buğra Kara** | Backend lead |
| **Arda Erdem** | Frontend lead |
| **Zeynep Kara** | Coordination and reporting lead |

**Advisors:** Mehmet Reşit Tolun, Atila Bostan

## License

The team has not chosen a license yet.

<sub>MITRE ATT&CK is a trademark of The MITRE Corporation.</sub>
