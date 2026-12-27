# SAGE MVP (SENG 491)

Version 0.2.0, 23.12.2026 (page updated 27.12.2026). This page says what the MVP can do, what it cannot do yet,
and which design changes of the MVP were added to the SRS 1.1 and the SDD 1.1.

Definition of the MVP (project plan v1.1, Section 3): *SAGE Core sends a test to the agent, the agent runs
it and collects its evidence, the connector retrieves the Wazuh alerts, an outcome is assigned, and a
short report is produced*, with 3–5 tests.

## What works

| Step | Module | Requirements |
| --- | --- | --- |
| Create the first Administrator, log in, log out; session ends after 30 minutes | M2 | FR-ADM-01, 03, 04, 06, 09 |
| Enroll a machine with a one-time token; heartbeat, clock offset, Online/Offline, revoke | M3 | FR-ADM-10 to 16 |
| Catalog of 5 Atomic Red Team tests from YAML files; filter; enable and disable | M4 | FR-ADM-25, 27, 28; FR-ANL-01 |
| Create an assessment (targets, tests, waiting period, timeout), save as draft, start, cancel, delete | M5 | FR-ANL-03, 05 to 09 |
| Run the tests one after another: prerequisites, run, wait for alerts, collect, clean up, cool-down | M6, M12 | FR-ANL-10 to 18 |
| Read Sysmon, Security, PowerShell and Defender events; find the process tree of the test | M12 | FR-ANL-14, 15; SW-03 |
| Read the alerts of the test window from the Wazuh indexer (search only); retries | M7 | FR-ANL-22, 27; SW-01 |
| Decide the outcome with the five rules of SRS Table 11 (no AI); confidence; detection time | M8 | FR-ANL-23 to 26 |
| Detection rate, visibility rate, detection times, results by tactic | M9 | FR-ANL-29 to 32 |
| Mask names, send an allow-list of fields to the Reporting Service, show the report with real names | M10 | FR-ANL-37, 42, 43; FR-ADM-21 to 23 |
| Template report; AI-assisted report with output check if a language model is configured | M13 | FR-ANL-38 to 41 |

## What is not in the MVP

HTTPS, user management screens, the Settings screens (Wazuh and reporting are set in `.env`), audit log,
backup, PDF export, comparing assessments, manual outcome change, ATT&CK matrix view, 20 tests and
6 tactics, the Windows service and the single-file agent, storing evidence on disk while SAGE Core is
unreachable, stopping a running test when an assessment is cancelled, schedules, and all other Could features.
They are planned for SENG 492.

## How it was tested

| What | How | State |
| --- | --- | --- |
| Outcome rules, metrics, masking, Wazuh query, event parsing, process tree, report check | Unit tests (`pytest`) | Tested |
| Whole workflow with 5 tests | `demo/e2e.py` with the simulated machine | Tested |
| Atomic Runner with the real Invoke-AtomicRedTeam 2.1.0 | By hand, PowerShell 7 on Linux | Tested |
| Agent on Windows 11 with Sysmon and Defender | – | **Not tested yet: needs the lab** |
| Connector with a real Wazuh 4.14 indexer | – | **Not tested yet: needs the lab** |
| AI-assisted report with a real language model | – | **Not tested yet: needs an account** |

## Simulation mode

Without the lab, `docker-compose.demo.yml` adds a stand-in for Wazuh and a simulated machine. **Nothing is
executed.** The events are made up by the team (`agent/sage_agent/scenario.yaml`), and the stand-in uses
simplified copies of four default Wazuh rules. The outcomes are not written in the scenario: the normal SAGE
code calculates them. The web interface and the report mark everything as SIMULATED. Numbers from this
mode (60% detection rate) are not results of the project.

## Changes that came from the MVP

The first versions of the SRS and the SDD (1.0) were different in these points. Versions 1.1 already include them:

1. **The agent's own PowerShell process is not evidence** (SDD 5.12, FR-ANL-15). In SDD 1.0 the process
   tree started with the PowerShell process that the agent creates. If its events counted, every test would
   leave a trace and *Not Logged* could never happen. Only its child processes count; `conhost.exe` is left out.
   Exception: Defender events that name PowerShell count, because AMSI blocks scripts inside that process.
2. **Correlation starts after the cleanup**, not directly after the evidence arrives (SDD 4.3). Then the
   execution gets its outcome and its cleanup result at the same time.
3. **New column `agents.simulated`** (SDD 6.2.4) for the simulation mode.
4. **ATT&CK version 20.1** is used. Since version 19, the tactic Defense Evasion is split into Stealth and
   Defense Impairment.
5. **New assessment is one page** instead of a four-step wizard (SDD 3.7, 3.8).

## Known limits

- Rule 3 counts every alert of the machine in the test window. A background program, or the PowerShell process
  of the agent itself, could raise an alert that is not about the test. The confidence label (High or Medium)
  shows this; the lab must show how often it happens.
- Defender events count when they name any PowerShell process, not only the one of the test.
- The MVP uses HTTP. Use it only in the isolated lab network.
