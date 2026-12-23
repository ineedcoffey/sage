"""M7 Security Platform Connector (SDD 4.7): the only code that talks to the SIEM.

Other modules use the SecurityPlatformConnector interface. A connector for
another product can be added later without changing them (DC-05).
"""

import ssl
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol

import httpx

from sage_core import config

PAGE_SIZE = 1000


@dataclass(frozen=True)
class PlatformAlert:
    alert_id: str
    time: datetime
    rule_id: str
    rule_level: int
    rule_description: str
    technique_ids: list[str] = field(default_factory=list)
    data: dict[str, Any] = field(default_factory=dict)


class ConnectorError(Exception):
    """One of the errors of FR-ADM-18, with a text for the user."""


class SecurityPlatformConnector(Protocol):
    def find_alerts(self, agent_name: str, start: datetime, end: datetime, min_level: int) -> list[PlatformAlert]:
        ...


class WazuhConnector:
    """Reads alerts from the Wazuh indexer with search requests only (SEC-08)."""

    def __init__(self, base_url: str, username: str, password: str, index_pattern: str, ca_file: str = "",
                 transport: httpx.BaseTransport | None = None) -> None:  # fmt: skip
        # Certificates are always checked. A private CA must be given as a file (COM-04).
        verify = ssl.create_default_context(cafile=ca_file) if ca_file else True
        self._client = httpx.Client(
            base_url=base_url, auth=(username, password), verify=verify, timeout=30, transport=transport
        )
        self._path = f"/{index_pattern}/_search"

    def find_alerts(self, agent_name: str, start: datetime, end: datetime, min_level: int) -> list[PlatformAlert]:
        query = {
            "size": PAGE_SIZE,
            "sort": [{"timestamp": "asc"}, {"id": "asc"}],
            "query": {
                "bool": {
                    "filter": [
                        {"term": {"agent.name": agent_name}},
                        {"range": {"timestamp": {"gte": _iso(start), "lte": _iso(end)}}},
                        {"range": {"rule.level": {"gte": min_level}}},
                    ]
                }
            },
        }
        return [_to_alert(hit) for hit in self._pages(query)]

    def _pages(self, query: dict[str, Any]) -> Iterator[dict[str, Any]]:
        while True:
            hits = self._search(query)["hits"]["hits"]
            yield from hits
            if len(hits) < PAGE_SIZE:
                return
            query["search_after"] = hits[-1]["sort"]

    def _search(self, query: dict[str, Any]) -> dict[str, Any]:
        try:
            response = self._client.post(self._path, json=query)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as error:
            reason = {401: "authentication failed", 403: "insufficient permissions"}
            status = error.response.status_code
            raise ConnectorError(reason.get(status, f"unexpected answer (HTTP {status})")) from error
        except (httpx.TransportError, ValueError) as error:
            text = "certificate not valid" if "CERTIFICATE" in str(error).upper() else "host unreachable"
            raise ConnectorError(text) from error


def _iso(time: datetime) -> str:
    return time.isoformat(timespec="milliseconds")


def _to_alert(hit: dict[str, Any]) -> PlatformAlert:
    source = hit["_source"]
    rule = source["rule"]
    return PlatformAlert(
        alert_id=hit["_id"],
        time=datetime.fromisoformat(source["timestamp"]),
        rule_id=str(rule["id"]),
        rule_level=int(rule["level"]),
        rule_description=rule.get("description", "")[:500],
        technique_ids=[t[:9] for t in rule.get("mitre", {}).get("id", [])],
        data={"timestamp": source["timestamp"], "agent": source.get("agent"), "rule": rule},
    )


def connector_from_settings() -> SecurityPlatformConnector:
    """MVP: the connection comes from .env. The Settings screen comes in SENG 492."""
    if not config.WAZUH_URL:
        raise ConnectorError("no security platform is configured (WAZUH_URL)")
    return WazuhConnector(
        config.WAZUH_URL, config.WAZUH_USER, config.WAZUH_PASSWORD, config.WAZUH_INDEX_PATTERN,
        config.WAZUH_CA_FILE,
    )  # fmt: skip
