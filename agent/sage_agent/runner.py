"""Atomic Runner: runs one test from the local Atomic Red Team library (SDD 4.12).

The commands of a test come only from the library on this machine. SAGE Core
sends a test GUID, never a command (DC-03, SEC-05).
"""

import os
import re
import shutil
import signal
import subprocess
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import yaml

OUTPUT_LIMIT = 64 * 1024  # FR-ANL-12
HELPER_TIMEOUT_SECONDS = 120  # prerequisite check and cleanup


class InvalidExecution(Exception):
    """The execution is Invalid; the text is the reason that the user sees."""


@dataclass(frozen=True)
class LocalTest:
    guid: str
    technique_id: str
    has_cleanup: bool


@dataclass(frozen=True)
class RunResult:
    started_at: datetime
    ended_at: datetime
    exit_code: int | None
    output: str
    root_pid: int  # the PowerShell process that the agent started


class AtomicRunner:
    def __init__(self, module: Path, atomics: Path, powershell: str | None = None) -> None:
        self.module = module.resolve()  # Invoke-AtomicRedTeam.psd1
        self.atomics = atomics.resolve()  # folder with T1082/T1082.yaml ...
        self.powershell = powershell or shutil.which("powershell.exe") or shutil.which("pwsh") or "powershell.exe"
        self._tests = self._read_library()

    def _read_library(self) -> dict[str, LocalTest]:
        tests = {}
        for file in self.atomics.glob("T*/T*.yaml"):
            data = yaml.safe_load(file.read_text(encoding="utf-8"))
            for test in data["atomic_tests"]:
                guid = str(uuid.UUID(test["auto_generated_guid"]))
                cleanup = bool(test["executor"].get("cleanup_command"))
                tests[guid] = LocalTest(guid, data["attack_technique"], cleanup)
        return tests

    def find(self, guid: str) -> LocalTest:
        if guid not in self._tests:
            raise InvalidExecution("test not in local library")
        return self._tests[guid]

    def check_prerequisites(self, test: LocalTest) -> None:
        output = self._invoke(test, "-CheckPrereqs", HELPER_TIMEOUT_SECONDS).output
        if "Prerequisites not met" in output:
            raise InvalidExecution("prerequisites not met")
        if "Prerequisites met" not in output:
            raise InvalidExecution("prerequisite check failed")

    def execute(self, test: LocalTest, timeout: int) -> RunResult:
        return self._invoke(test, "", timeout)

    def cleanup(self, test: LocalTest) -> str:
        if not test.has_cleanup:
            return "NOT_DEFINED"
        try:
            output = self._invoke(test, "-Cleanup", HELPER_TIMEOUT_SECONDS).output
        except InvalidExecution:
            return "FAILED"
        return "SUCCEEDED" if "Done executing cleanup" in output else "FAILED"

    def _command(self, test: LocalTest, mode: str) -> list[str]:
        def quote(path: Path) -> str:
            return "'" + str(path).replace("'", "''") + "'"

        script = (
            f"$ErrorActionPreference='Stop'; Import-Module {quote(self.module)}; "
            f"Invoke-AtomicTest {test.technique_id} -TestGuids {test.guid} {mode} "
            f"-PathToAtomicsFolder {quote(self.atomics)} -TimeoutSeconds 3600 -NoExecutionLog -Confirm:$false"
        )
        return [self.powershell, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script]

    def _invoke(self, test: LocalTest, mode: str, timeout: int) -> RunResult:
        started_at = datetime.now(UTC)
        process = subprocess.Popen(
            self._command(test, mode),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=os.name != "nt",
        )
        try:
            raw, _ = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired as error:
            stop_process_tree(process)
            raise InvalidExecution("timeout") from error
        ended_at = datetime.now(UTC)
        output = raw.decode("utf-8", errors="replace")
        found = re.search(r"Exit code: (-?\d+)", output)
        exit_code = int(found.group(1)) if found else None
        return RunResult(started_at, ended_at, exit_code, output[:OUTPUT_LIMIT], process.pid)


def stop_process_tree(process: subprocess.Popen) -> None:
    """Stop the test and everything it started (FR-ANL-13)."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True, check=False)
    else:
        os.killpg(process.pid, signal.SIGKILL)
    process.communicate()
