"""Real portable SKU preview/apply/reload uses a tabletop, never an invented cutout/base cabinet."""
import importlib.util
import math
from pathlib import Path

_spec = importlib.util.spec_from_file_location("portable_catalog_fixture", Path(__file__).with_name("test_catalog_strict.py"))
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
env = _module.env


def table(env, sku="decor:table"):
    _, svc, pid = env
    p = svc.get_project(pid)
    p["scene_state"]["placements"] = [{"placement_id": "support", "sku": sku, "center_xz": [3., 3.],
                                     "yaw_rad": math.pi/2, "size_m": [2., .85, 1.], "base_m": 0}]
    svc._save_project(p)


def payload(sku="HEI1V9E", surface=True, strict=True):
    return {"sku": sku, "center_xz": [3., 3.], "yaw_rad": math.pi/2, "snap": False, "slot": False,
            "strict": strict, "base_m": .85 if surface else 0,
            **({"installation_surface": {"kind": "countertop", "id": "support"}} if surface and strict else {})}


def test_portable_table_preview_apply_reload_has_no_cutout_or_automatic_cabinet(env):
    c, svc, pid = env
    table(env)
    preview = c.post(f"/api/projects/{pid}/pose-check", json=payload())
    assert preview.status_code == 200, preview.text
    checked = preview.json()
    assert checked["verdict"] == "conditional", checked
    assert checked["on"] == "support" and checked["base_m"] == .85
    assert not any(x["code"] in ("surface_missing", "needs_counter", "countertop_installation_unverified") for x in checked["reasons"])
    assert len(svc.get_project(pid)["scene_state"]["placements"]) == 1
    applied = c.post(f"/api/projects/{pid}/placements", json=payload())
    assert applied.status_code == 200, applied.text
    x = applied.json()["placement"]
    assert not x.get("drop_m") and x["on"] == "support" and x["base_m"] == .85
    scene = c.get(f"/api/projects/{pid}").json()["scene_state"]
    assert [p["sku"] for p in scene["placements"]] == ["decor:table", "HEI1V9E"]
    assert x["placement_id"] not in scene.get("cooktops", {})
    assert next(p for p in scene["placements"] if p["sku"] == "HEI1V9E")["base_m"] == .85
    checks = c.get(f"/api/projects/{pid}/install-check").json()
    item = next(i for i in checks["items"] if i["placement_id"] == x["placement_id"])
    types = {i["type"] for i in item["feasibility"]["checks"]}
    assert not ({"cutout", "installation_kit"} & types)
    assert "portable_support_unverified" in types and "outlet_capacity" in types


def test_portable_floor_commit_is_blocked_without_adding_cabinet(env):
    c, svc, pid = env
    out = c.post(f"/api/projects/{pid}/placements", json=payload(surface=False))
    assert out.status_code == 422
    assert svc.get_project(pid)["scene_state"]["placements"] == []


def test_legacy_portable_placement_never_invents_base_cabinet(env):
    c, svc, pid = env
    out = c.post(f"/api/projects/{pid}/placements", json=payload(surface=False, strict=False))
    assert out.status_code == 200, out.text
    scene = svc.get_project(pid)["scene_state"]
    assert [p["sku"] for p in scene["placements"]] == ["HEI1V9E"]
    assert scene["placements"][0]["verdict"] == "no_fit"
    assert not scene.get("cooktops")


def test_builtin_still_rejects_unprocessed_table(env):
    c, _, pid = env
    table(env)
    out = c.post(f"/api/projects/{pid}/pose-check", json=payload("BEI3ANBLE"))
    assert out.status_code == 200
    assert out.json()["verdict"] == "no_fit"
    assert any(x["code"] == "surface_missing" for x in out.json()["reasons"])


def test_builtin_keeps_counter_and_below_surface_geometry(env):
    c, _, pid = env
    table(env, "decor:basecab")
    out = c.post(f"/api/projects/{pid}/pose-check", json=payload("BEI3ANBLE"))
    assert out.status_code == 200
    checked = out.json()
    assert checked["on"] == "support"
    assert checked.get("drop_m", 0) > 0
    assert any(x["code"] == "countertop_installation_unverified" for x in checked["reasons"])
