"""Demo stand-in for a Wazuh server. For demos without the lab only; not part of the product.

- POST /demo/events: the simulated machine forwards its events (the job of the Wazuh agent).
- POST /{index}/_search: the search request that SAGE sends to the real Wazuh indexer.

RULES holds simplified copies of four default rules of Wazuh 4.14 (same ID, level,
description and technique). There is deliberately no rule for schtasks.exe or systeminfo.exe.
"""

import itertools
import os
import re
import secrets
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPBasic, HTTPBasicCredentials

SYSMON = "Microsoft-Windows-Sysmon/Operational"
DEFENDER = "Microsoft-Windows-Windows Defender/Operational"
# (rule ID, level, description, techniques, channel, event ID, field, pattern)
RULES = [
    ("92031", 3, "Discovery activity executed", ["T1087"], SYSMON, 1, "OriginalFileName", r"(?i)^net1?\.exe$"),
    ("92302", 6, "Registry entry to be executed on next logon was modified using command line application reg.exe",
     ["T1547.001"], SYSMON, 13, "TargetObject", r"(?i)\\CurrentVersion\\Run"),
    ("62123", 12, "Windows Defender: Antimalware platform detected potentially unwanted software", [],
     DEFENDER, 1116, "Threat Name", "."),
    ("62124", 3, "Windows Defender: Antimalware platform performed an action to protect you from potentially "
     "unwanted software", [], DEFENDER, 1117, "Threat Name", "."),
]  # fmt: skip

app = FastAPI(title="Mock Wazuh (demo only)")
alerts: list[dict[str, Any]] = []
numbers = itertools.count(1)
basic = HTTPBasic()


def check_login(login: Annotated[HTTPBasicCredentials, Depends(basic)]) -> None:
    user, password = os.getenv("WAZUH_USER", "sage_reader"), os.getenv("WAZUH_PASSWORD", "change-me")
    right_user = secrets.compare_digest(login.username.encode(), user.encode())
    if not (secrets.compare_digest(login.password.encode(), password.encode()) and right_user):
        raise HTTPException(401)


@app.post("/demo/events")
def receive_events(body: dict[str, Any]) -> dict[str, int]:
    before = len(alerts)
    for event in body["events"]:
        for rule_id, level, description, techniques, channel, code, field, pattern in RULES:
            value = event["event_data"].get(field, "")
            if event["channel"] == channel and event["event_code"] == code and re.search(pattern, value):
                now = datetime.now(UTC)
                rule: dict[str, Any] = {"id": rule_id, "level": level, "description": description}
                if techniques:
                    rule["mitre"] = {"id": techniques}
                alerts.append(
                    {
                        "id": f"{now.timestamp():.0f}.{next(numbers)}",
                        "timestamp": now.isoformat(timespec="milliseconds"),
                        "agent": {"name": body["agent_name"]},
                        "rule": rule,
                    }
                )
    return {"alerts": len(alerts) - before}


@app.post("/{index}/_search", dependencies=[Depends(check_login)])
def search(index: str, query: dict[str, Any]) -> dict[str, Any]:
    """Understands exactly the query that WazuhConnector sends."""
    name = period = level = None
    for part in query["query"]["bool"]["filter"]:
        if "term" in part:
            name = part["term"]["agent.name"]
        elif "timestamp" in part["range"]:
            period = [datetime.fromisoformat(part["range"]["timestamp"][key]) for key in ("gte", "lte")]
        else:
            level = part["range"]["rule.level"]["gte"]
    hits = [
        {"_index": index, "_id": alert["id"], "_source": alert, "sort": [alert["timestamp"], alert["id"]]}
        for alert in alerts
        if alert["agent"]["name"] == name
        and period[0] <= datetime.fromisoformat(alert["timestamp"]) <= period[1]
        and alert["rule"]["level"] >= level
    ]
    return {"hits": {"total": {"value": len(hits)}, "hits": hits[: query["size"]]}}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
