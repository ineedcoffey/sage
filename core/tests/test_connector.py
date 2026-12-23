import json
from datetime import UTC, datetime

import httpx
import pytest

from sage_core.m07_security_platform_connector import connector as module
from sage_core.m07_security_platform_connector.connector import ConnectorError, WazuhConnector

START, END = datetime(2026, 12, 23, 14, 0, tzinfo=UTC), datetime(2026, 12, 23, 14, 3, tzinfo=UTC)


def hit(number: int) -> dict:
    rule = {"id": "92031", "level": 3, "description": "Discovery", "mitre": {"id": ["T1087"]}}
    source = {"timestamp": "2026-12-23T14:01:00.123+0000", "agent": {"name": "WIN11-T1"}, "rule": rule}
    return {"_id": f"a{number}", "_source": source, "sort": [number]}


def wazuh(handler) -> WazuhConnector:
    return WazuhConnector("https://w:9200", "reader", "x", "wazuh-alerts-*", transport=httpx.MockTransport(handler))


def test_query_and_paging(monkeypatch):
    monkeypatch.setattr(module, "PAGE_SIZE", 2)
    pages, queries = [[hit(1), hit(2)], [hit(3)]], []

    def handler(request: httpx.Request) -> httpx.Response:
        queries.append(json.loads(request.content))
        assert request.url.path == "/wazuh-alerts-*/_search"
        return httpx.Response(200, json={"hits": {"hits": pages[len(queries) - 1]}})

    alerts = wazuh(handler).find_alerts("WIN11-T1", START, END, 3)
    assert [alert.alert_id for alert in alerts] == ["a1", "a2", "a3"]
    assert alerts[0].technique_ids == ["T1087"] and alerts[0].time.utcoffset().total_seconds() == 0
    assert queries[1]["search_after"] == [2]
    name, period, level = queries[0]["query"]["bool"]["filter"]
    assert name == {"term": {"agent.name": "WIN11-T1"}}
    assert period["range"]["timestamp"]["gte"] == "2026-12-23T14:00:00.000+00:00"
    assert level == {"range": {"rule.level": {"gte": 3}}}


@pytest.mark.parametrize(
    ("status", "text"), [(401, "authentication failed"), (403, "insufficient permissions"), (500, "HTTP 500")]
)
def test_errors_are_clear(status, text):
    with pytest.raises(ConnectorError, match=text):
        wazuh(lambda _: httpx.Response(status)).find_alerts("x", START, END, 3)


def test_unreachable():
    def handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    with pytest.raises(ConnectorError, match="host unreachable"):
        wazuh(handler).find_alerts("x", START, END, 3)
