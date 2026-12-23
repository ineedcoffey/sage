# M12 SAGE Agent

The agent runs on each Windows target machine. It runs the selected Atomic Red Team tests, collects
the local evidence (Sysmon, Security, PowerShell, Defender), cleans up, and sends the results to SAGE
Core. It never executes commands that come from the network (DC-03), and it opens every connection itself.

- **SDD:** Section 4.12 (low-level design: 5.12); target machines: Section 2.4
- **Owners (project plan):** Ali Baran Gündoğan (endpoint part: execution, process tree, evidence,
  cleanup); Ahmet Buğra Kara (communication part: enrollment, polling, retries)

| File | Job |
| --- | --- |
| `service.py` | Main loop: takes a task and runs the steps in order |
| `core_client.py` | Talks to SAGE Core; repeats failed messages |
| `runner.py` | Runs a test with Invoke-AtomicTest; timeout; cleanup |
| `evidence.py` | Reads the event logs; finds the events that belong to the test |
| `simulation.py`, `scenario.yaml` | Demo without the lab: nothing is executed |
| `identity.py`, `cli.py` | Stored credentials; command line |

## Install on a lab machine

**Only on an isolated lab machine with a snapshot. Never on your own computer.** The tests are safe versions of
attack techniques, but they change the machine for a short time and trigger security products.

1. Install Python 3.12, Sysmon, and the Wazuh agent.
2. Copy to `C:\AtomicRedTeam` (the target has no internet): the `atomics` folder of Atomic Red Team at the commit
   in `catalog/attack.yaml`, and the module `invoke-atomicredteam` 2.1.0. Install its dependency `powershell-yaml`.
3. In SAGE: Agents > Enroll agent. Then in PowerShell **as Administrator**:

```powershell
pip install .\agent
python -m sage_agent run --core http://<SAGE Core>:8080 --token <TOKEN>
```

If the machine has another name in Wazuh, add `--platform-name <name>`. Later starts need no token.
Stop with Ctrl+C.

## Tests

```bash
pip install -e ".[dev]" && pytest
```
