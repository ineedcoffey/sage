"""Command line of the agent.

python -m sage_agent run --core http://sage-core:8080 --token <TOKEN> --module ... --atomics ...
python -m sage_agent run --core http://sage-core:8080 --token <TOKEN> --simulate --wazuh http://mock-wazuh:9200
"""

import argparse
import logging
import os
import platform
import signal
import subprocess
import sys
import threading
from pathlib import Path

import httpx

from sage_agent import __version__
from sage_agent.core_client import CoreClient, enroll
from sage_agent.evidence import WindowsEventCollector
from sage_agent.identity import Identity
from sage_agent.runner import AtomicRunner
from sage_agent.service import AgentService
from sage_agent.simulation import SimulatedMachine

ART = Path("C:/AtomicRedTeam")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sage_agent", description="SAGE Agent")
    parser.add_argument("--version", action="version", version=f"sage-agent {__version__}")
    run = parser.add_subparsers(dest="command", required=True).add_parser("run", help="enroll if needed, then work")
    run.add_argument("--core", required=True, help="address of SAGE Core, e.g. http://10.19.0.10:8080")
    run.add_argument("--token", help="one-time enrollment token (only needed the first time)")
    run.add_argument("--identity", type=Path, default=Path("sage-agent.json"), help="file for the credentials")
    run.add_argument("--platform-name", help="name of this machine in Wazuh, if it is not the host name")
    run.add_argument("--module", type=Path, default=ART / "invoke-atomicredteam/Invoke-AtomicRedTeam.psd1")
    run.add_argument("--atomics", type=Path, default=ART / "atomics", help="local Atomic Red Team library")
    run.add_argument("--simulate", action="store_true", help="demo: run nothing, replay the demo scenario")
    run.add_argument("--host-name", default=None, help="host name in simulation mode")
    run.add_argument("--wazuh", default="http://localhost:9200", help="demo Wazuh server in simulation mode")
    return parser


def _powershell_value(script: str) -> str | None:
    """Ask Windows for a version number; None if it is not available."""
    command = ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=30, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip()[:20] or None


def installed_versions(module: Path) -> dict[str, str | None]:
    sysmon = "(Get-Item (Get-Process Sysmon*)[0].Path).VersionInfo.ProductVersion"
    path = str(module).replace("'", "''")
    return {
        "sysmon_version": _powershell_value(sysmon),
        "invoke_atomicredteam_version": _powershell_value(f"(Test-ModuleManifest '{path}').Version.ToString()"),
    }


def _identity(args: argparse.Namespace, machine: dict) -> Identity:
    if args.token:
        identity = enroll(args.core, args.token, machine)
        identity.save(args.identity)
        print(f"Enrolled as {machine['host_name']} (agent ID {identity.agent_id})")
        return identity
    if args.identity.exists():
        identity = Identity.load(args.identity)
        if identity.simulated != args.simulate:
            raise SystemExit("This identity was enrolled in another mode. Enroll again with a new token.")
        return identity
    raise SystemExit("This machine is not enrolled yet. Create a token in SAGE (Agents > Enroll agent), use --token.")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    if not args.simulate and os.name != "nt":
        print("Real tests run only on Windows. Use --simulate for a demo.", file=sys.stderr)
        return 2

    host_name = (args.simulate and (args.host_name or "WIN11-DEMO")) or platform.node()
    machine = {
        "host_name": host_name,
        "platform_name": args.platform_name,
        "os_version": "Windows 11 (simulated)" if args.simulate else platform.platform()[:100],
        "simulated": args.simulate,
    }
    try:
        identity = _identity(args, machine)
    except httpx.HTTPStatusError as error:
        print(f"Enrollment failed: {error.response.json().get('detail', error)}", file=sys.stderr)
        return 1
    except httpx.HTTPError as error:
        print(f"SAGE Core is not reachable: {error}", file=sys.stderr)
        return 1

    stop = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    if args.simulate:
        runner = collector = SimulatedMachine(host_name, args.wazuh.rstrip("/"))

        def versions() -> dict[str, str | None]:
            return {"sysmon_version": "simulated", "invoke_atomicredteam_version": "simulated"}
    else:
        runner, collector = AtomicRunner(args.module, args.atomics), WindowsEventCollector()

        def versions() -> dict[str, str | None]:
            return installed_versions(args.module)

    logging.info("agent started%s", " in SIMULATION mode: no test is really executed" if args.simulate else "")
    AgentService(CoreClient(identity, stop), runner, collector, stop, versions).run_forever()
    return 0
