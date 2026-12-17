"""A generated cooktop cabinet preserves unknown cutouts and rejects real undersize."""
import pytest
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("cooktop_cab_fixture", Path(__file__).with_name("test_catalog_strict.py"))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)
env = fixture.env


@pytest.mark.parametrize("cutout,verdict", [(0, "unknown"), (560, "unknown"), (559, "no_fit")])
def test_cooktop_cabinet_uses_cutout_not_glass_dimensions_after_reload(env, cutout, verdict):
    client, svc, pid = env
    response = client.post(f"/api/projects/{pid}/cabinets", json={
        "kind": "cooktop_base", "mode": "new", "sku": "BEI3HRBLE",
        "center_xz": [3., 3.], "outer_mm": {"w": 800, "h": 910, "d": 600},
        "parts": {"cutout_w": cutout, "cutout_d": 480 if cutout else 0}})
    assert response.status_code == 200, response.text
    cab = response.json()["placement"]
    assert cab["cab_check"]["verdict"] == verdict, cab["cab_check"]
    placements = client.get(f"/api/projects/{pid}").json()["scene_state"]["placements"]
    saved = next(x for x in placements if x["placement_id"] == cab["placement_id"])
    assert saved["cab"]["parts"]["cutout_w"] == cutout
    assert saved["cab_check"]["verdict"] == verdict
    appliance = next(x for x in placements if x.get("in_cab") == cab["placement_id"])
    assert appliance["size_m"] == [.575, .059, .515]
    if verdict == "no_fit":
        assert appliance["verdict"] == "no_fit"
    else:
        assert appliance["verdict"] != "fit"
