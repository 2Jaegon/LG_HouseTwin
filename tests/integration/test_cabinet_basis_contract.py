"""Actual API rule identity distinguishes registered cabinet rules from body/clearance comparisons."""
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("cab_basis_fixture", Path(__file__).with_name("test_catalog_strict.py"))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)
env = fixture.env


@pytest.mark.parametrize("sku,width,expected_rule,expected_need", [
    ("D646GBB021", 900, None, 914),
    ("D646GBB021", 914, None, None),
    ("T873MEE111", 1100, None, 1014),
    ("G646GBB031", 922, "fitmax-g646", 922),
])
def test_api_keeps_rule_identity_and_registered_dimensions(env, sku, width, expected_rule, expected_need):
    client, _, pid = env
    response = client.post(f"/api/projects/{pid}/cabinets", json={"kind":"fridge","mode":"existing","sku":sku,
        "center_xz":[3,3],"measured_mm":{"w":width,"h":1900,"d":1000}})
    assert response.status_code == 200, response.text
    check = response.json()["placement"]["cab_check"]
    assert check["rule_id"] == expected_rule
    if expected_need is not None:
        assert next(axis for axis in check["axes"] if axis["axis"] == "w")["need_mm"] == expected_need
    if expected_rule:
        assert check["source_title"] and check["source_url"]
    elif sku == "D646GBB021":
        assert check["verdict"] == ("no_fit" if width < 914 else "unknown")
