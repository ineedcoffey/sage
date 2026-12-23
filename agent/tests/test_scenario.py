from pathlib import Path

import yaml

from sage_agent.simulation import SCENARIO


def test_scenario_and_catalog_have_the_same_tests():
    files = (Path(__file__).parents[2] / "catalog/tests").glob("*.yaml")
    catalog = {t["test_guid"]: t["technique_id"] for t in (yaml.safe_load(f.read_text("utf-8")) for f in files)}
    scenario = yaml.safe_load(SCENARIO.read_text("utf-8"))["tests"]
    assert {guid: test["technique_id"] for guid, test in scenario.items()} == catalog
