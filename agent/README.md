# M12 SAGE Agent

The agent runs on each Windows target machine. It runs the selected Atomic Red Team tests, collects
the local evidence (Sysmon, Security, PowerShell, Defender), cleans up, and sends the results to SAGE
Core. It never executes commands that come from the network (DC-03), and it opens every connection itself.

- **SDD:** Section 4.12 (low-level design: 5.12); target machines: Section 2.4
- **Owners (project plan):** Ali Baran Gündoğan (endpoint part: execution, process tree, evidence,
  cleanup); Ahmet Buğra Kara (communication part: enrollment, polling, retries)
- **Main interfaces:** `/agent/v1` of SAGE Core; Invoke-AtomicRedTeam; Windows event log API

## Running skeleton

Python 3.12 package with one command that sends a heartbeat to SAGE Core:

```bash
pip install -e ".[dev]"
python -m sage_agent heartbeat --core http://localhost:8080
```

Planned later: enrollment, task polling, Atomic Runner, Evidence Collector, Local Store,
the Windows service, and the PyInstaller single-file build.
