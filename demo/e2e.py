"""End-to-end check of the MVP with a simulated machine.

It does through the API what a user does in the browser: create the administrator, enroll an
agent, run the five tests, and read the results and the report. CI runs it on every pull request.

python demo/e2e.py --core http://localhost:8080 --agent "<command that starts the agent> --token {token}"
"""

import argparse
import shlex
import subprocess
import time

import httpx

ADMIN = {"username": "admin", "display_name": "Demo Admin", "password": "demo-password-123"}
EXPECTED = {
    "T1053.005": "LOGGED_ONLY",
    "T1059.001": "PREVENTED",
    "T1082": "NOT_LOGGED",
    "T1087.001": "DETECTED",
    "T1547.001": "DETECTED",
}


def call(client: httpx.Client, method: str, path: str, **options):
    answer = client.request(method, "/api/v1" + path, **options)
    if answer.is_error:
        raise SystemExit(f"{method} {path}: HTTP {answer.status_code} {answer.text}")
    return answer.json() if answer.content else None


def wait_for(what: str, check, seconds: int):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if result := check():
            return result
        time.sleep(2)
    raise SystemExit(f"Timeout: {what}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--core", default="http://localhost:8080")
    parser.add_argument("--agent", required=True, help="command that starts the agent; {token} is replaced")
    args = parser.parse_args()
    client = httpx.Client(base_url=args.core, timeout=30)

    if call(client, "GET", "/setup")["admin_exists"]:
        call(client, "POST", "/auth/login", json={k: ADMIN[k] for k in ("username", "password")})
    else:
        call(client, "POST", "/setup/admin", json=ADMIN)
    token = call(client, "POST", "/agents/enrollment-tokens")["token"]
    known = {agent["agent_id"] for agent in call(client, "GET", "/agents")}
    agent_process = subprocess.Popen(shlex.split(args.agent.replace("{token}", token)))
    try:
        run(client, known)
    finally:
        agent_process.terminate()
        try:
            agent_process.wait(timeout=30)
        except subprocess.TimeoutExpired:
            agent_process.kill()


def run(client: httpx.Client, known: set[str]) -> None:
    def new_online_agent():
        agents = call(client, "GET", "/agents")
        return next((a for a in agents if a["agent_id"] not in known and a["status"] == "ONLINE"), None)

    agent = wait_for("the agent comes online", new_online_agent, 60)
    print("agent online:", agent["host_name"], "| simulated:", agent["simulated"])

    tests = call(client, "GET", "/tests")
    body = {
        "name": f"End-to-end check {time.strftime('%d.%m.%Y %H:%M:%S')}",
        "agent_ids": [agent["agent_id"]],
        "test_guids": [test["test_guid"] for test in tests],
        "alert_wait_s": 30,
        "test_timeout_s": 60,
    }
    path = "/assessments/" + call(client, "POST", "/assessments", json=body)["assessment_id"]
    call(client, "POST", path + "/start")

    def completed():
        result = call(client, "GET", path + "/results")
        states = (f"{e['test']['technique_id']}={e['outcome'] or e['status']}" for e in result["executions"])
        print("  ", *states, flush=True)
        return result if result["status"] == "COMPLETED" else None

    result = wait_for("the assessment completes", completed, 600)
    outcomes = {e["test"]["technique_id"]: e["outcome"] for e in result["executions"]}
    assert outcomes == EXPECTED, outcomes
    assert result["metrics"]["detection_rate"] == 60.0 and result["metrics"]["visibility_rate"] == 80.0

    def report_ready():
        reports = call(client, "GET", path + "/reports")
        return reports[0] if reports and reports[0]["status"] == "READY" else None

    report = wait_for("the report is ready", report_ready, 60)
    assert "SIMULATED DATA" in report["content_md"] and agent["host_name"] in report["content_md"]
    masked = str(call(client, "GET", path + "/masked-preview"))
    for name in (agent["host_name"], "demo.user", "LAB"):
        assert name not in masked, f"{name} is not masked"
    print("OK: 5 outcomes as expected, detection rate 60%, visibility rate 80%, report ready, names masked")


if __name__ == "__main__":
    main()
