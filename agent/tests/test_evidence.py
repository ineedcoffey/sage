from sage_agent.evidence import DEFENDER, SYSMON, limit_size, mark_attributable, parse_events

ROOT = 4000

# One event in the format that "wevtutil qe ... /f:xml" prints.
SYSMON_XML = """<Event xmlns='http://schemas.microsoft.com/win/2004/08/events/event'><System>
<Provider Name='Microsoft-Windows-Sysmon' Guid='{5770385f-c22a-43e0-bf4c-06f5698ffbd9}'/><EventID>1</EventID>
<TimeCreated SystemTime='2026-12-23T14:04:27.1234567Z'/><Execution ProcessID='2904' ThreadID='4100'/>
<Channel>Microsoft-Windows-Sysmon/Operational</Channel><Computer>WIN11-T1</Computer></System><EventData>
<Data Name='ProcessGuid'>{C1A5B7E2-0000-0000-0000-000000000001}</Data><Data Name='ProcessId'>5120</Data>
<Data Name='Image'>C:\\Windows\\System32\\cmd.exe</Data><Data Name='CommandLine'>cmd.exe /c a &amp; b</Data>
<Data Name='ParentProcessId'>4000</Data></EventData></Event>"""


def test_parse_sysmon_event():
    [event] = parse_events(SYSMON_XML)
    assert (event["channel"], event["event_code"]) == (SYSMON, 1)
    assert event["event_time"] == "2026-12-23T14:04:27.123+00:00"
    assert (event["process_id"], event["parent_process_id"]) == (5120, 4000)
    assert event["process_guid"] == "c1a5b7e2-0000-0000-0000-000000000001"
    assert event["event_data"]["CommandLine"] == "cmd.exe /c a & b"


def start(pid: int, parent: int, image: str) -> dict:
    data = {"Image": image, "ParentProcessGuid": "{G" + str(parent) + "}"}
    return {"channel": SYSMON, "event_code": 1, "process_id": pid, "parent_process_id": parent,
            "process_guid": f"g{pid}", "attributable": False, "event_data": data}  # fmt: skip


def marks(events: list[dict]) -> list[bool]:
    mark_attributable(events, ROOT)
    return [event["attributable"] for event in events]


def test_process_tree():
    events = [
        start(ROOT, 1, r"C:\powershell.exe"),  # started by the agent itself: not evidence of the test
        start(10, ROOT, r"C:\Windows\System32\conhost.exe"),  # console window: not part of the test
        start(11, ROOT, r"C:\Windows\System32\cmd.exe"),
        start(12, 11, r"C:\Windows\System32\net.exe"),  # grandchild
        start(13, 999, r"C:\Windows\explorer.exe"),  # another program
    ]
    registry = {"channel": SYSMON, "event_code": 13, "process_id": 12, "parent_process_id": None,
                "process_guid": "g12", "attributable": False, "event_data": {}}  # fmt: skip
    assert marks([*events, registry]) == [False, False, True, True, False, True]


def test_without_child_events_nothing_is_attributable():
    assert marks([start(ROOT, 1, "powershell.exe")]) == [False]


def test_defender_event_of_powershell_and_of_another_program():
    def block(process: str) -> dict:
        return {"channel": DEFENDER, "event_code": 1116, "process_id": 1, "parent_process_id": None,
                "process_guid": None, "attributable": False, "event_data": {"Process Name": process}}  # fmt: skip

    assert marks([block(r"C:\Windows\powershell.exe"), block(r"C:\Program Files\browser.exe")]) == [True, False]


def test_too_large_package_drops_the_newest_events():
    events = [{"n": 1, "text": "x" * 50}, {"n": 2, "text": "x" * 50}]
    kept, truncated = limit_size(events, limit=100)
    assert [event["n"] for event in kept] == [1] and truncated
