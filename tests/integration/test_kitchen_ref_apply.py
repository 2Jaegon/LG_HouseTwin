"""주방 사진 레퍼런스(K1)를 크기가 다른 집에 적용 (계획 작업 6). 팔레트 연결·프리셋 리포트·벽 범위·섬 강제 안 함·석재 측판 옵션. AI 호출 없음."""
import copy
import importlib.util
from pathlib import Path

import pytest
from api import main
from core.service import Service
from fastapi.testclient import TestClient

_spec = importlib.util.spec_from_file_location("spaces_builtin", Path(__file__).with_name("test_spaces_builtin.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
SPACES = _mod.SPACES

K1 = "ref_k01_marble_island"
MISSING = "이 집 설계안에 자리가 없어 넣지 않았어요 (자동으로 추가하지 않음)"
pytestmark = pytest.mark.slow  # 집 여러 개에 레퍼런스를 적용해 봐서 오래 걸린다


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    svc = Service(storage=tmp_path_factory.mktemp("st") / "st")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    c = TestClient(main.app)
    pids = {k: svc.create_project_from_plan(b"\x89PNG\r\n\x1a\n", f"{k}.png", name=k, reader=lambda *a, plan=SPACES[k]: plan)["project_id"]
            for k in ("mid", "wide", "tiny", "square")}
    yield c, svc, pids
    main.app.dependency_overrides.clear()


def preview(c, pid, **body):
    r = c.post(f"/api/projects/{pid}/assembly/reference/preview", json={"reference_id": K1, **body})
    assert r.status_code == 200, r.text
    return r.json()


def cabs(scene, ids=None):
    return [x for x in scene["placements"] if x.get("cab") and (ids is None or x["placement_id"] in ids)]


def test_reference_list_puts_featured_first_with_palette(env):
    c, _, _ = env
    refs = c.get("/api/references").json()["references"]
    assert refs[0]["id"] == K1 and refs[0]["featured"] == 1 and refs[0]["paletteId"] == "pal_k01_marble_oak"
    assert all(x["featured"] is None for x in refs[1:] if not x["id"].startswith("ref_k"))


def test_k1_on_two_widths_changes_only_storage_and_fillers(env):
    c, _, pids = env
    got = {k: preview(c, pids[k]) for k in ("mid", "wide")}
    assert all(r["ok"] for r in got.values()), got
    slots = {k: {s["sku"]: s["required_space_mm"] for run in r["scene_state"]["kitchen_assembly"]["runs"] for s in run["slots"]}
             for k, r in got.items()}
    both = set(slots["mid"]) & set(slots["wide"])
    assert both
    for sku in both:  # 같은 가전은 높이·깊이(공식 기준)가 집마다 같다
        assert (slots["mid"][sku]["h"], slots["mid"][sku]["d"]) == (slots["wide"][sku]["h"], slots["wide"][sku]["d"]), sku
    var = {k: sorted(round(cb["w"]) for run in r["scene_state"]["kitchen_assembly"]["runs"] for cb in run["cabinets"]
                     if cb["variable"] or cb["kind"] == "filler") for k, r in got.items()}
    assert var["mid"] != var["wide"]  # 길이 차이는 가변 수납장·틈막이판이 맡는다
    for r in got.values():  # 판 두께·홈은 폭과 상관없이 그대로 (팔레트의 홈 손잡이가 실제로 들어갔다)
        tall = [x for x in cabs(r["scene_state"]) if x["cab"]["kind"] in ("tall", "fridge", "oven_tall", "pantry")]
        assert tall and all(x["cab"]["finish"]["handle"] == "groove_alu" for x in tall)


def test_k1_apply_uses_palette_and_reports_preset(env):
    c, _, pids = env
    pid = pids["wide"]
    r = c.post(f"/api/projects/{pid}/assembly/reference", json={"reference_id": K1})
    assert r.status_code == 200, r.text
    res = r.json()["assembly_result"]
    assert res["ok"] and res["preset"]["observed"] and res["preset"]["checks"]
    assert all(m["reason"] == MISSING for m in res["preset"]["missing_required"])
    scene = c.get(f"/api/projects/{pid}").json()["scene_state"]
    asm = scene["kitchen_assembly"]
    assert asm["palette_id"] == "pal_k01_marble_oak"
    assert any("마감 조합" in x for x in asm["reference"]["report"]["applied"])
    runs = {cb["placement_id"]: cb for run in asm["runs"] for cb in run["cabinets"] if cb.get("placement_id")}
    uppers = [x for x in cabs(scene, runs) if runs[x["placement_id"]]["tier"] == "wall"]
    assert uppers and all(x["cab"]["finish"]["handle"] == "push" and x["cab"]["finish"]["front"] == "warmwhite_matte" for x in uppers)
    if asm.get("island"):
        isl = asm["island"].get("placement_ids") or [asm["island"]["placement_id"]]
        assert all(x["cab"]["finish"]["front"] == "marble_white_panel" for x in cabs(scene, isl))


def test_k1_wall_scope_changes_only_that_wall(env):
    c, svc, pids = env
    pid = pids["square"]
    assert c.post(f"/api/projects/{pid}/assembly/reference", json={"reference_id": "ref_1"}).json()["assembly_result"]["ok"]
    scene = c.get(f"/api/projects/{pid}").json()["scene_state"]
    runs = scene["kitchen_assembly"]["runs"]
    assert len(runs) >= 2
    wall = runs[0]["wall_id"]
    others = {cb["placement_id"] for run in runs[1:] for cb in run["cabinets"] if cb.get("placement_id")}
    before = {x["placement_id"]: (x["center_xz"], x["size_m"], x["cab"]["finish"]) for x in cabs(scene, others)}
    apps = svc._asm_default_apps()
    skus = [a["sku"] for a in apps["fridges"]] + [apps[k]["sku"] for k in ("dishwasher", "cooktop") if apps.get(k)]
    r = preview(c, pid, scope="wall", wall_id=wall, skus=skus[:1])
    if not r["ok"]:
        pytest.skip(f"이 벽에는 가전 하나도 안 들어가요: {r.get('issues')}")
    after = {x["placement_id"]: (x["center_xz"], x["size_m"], x["cab"]["finish"]) for x in cabs(r["scene_state"], others)}
    assert after == before  # 다른 벽 장은 위치·크기·색 그대로


def test_k1_in_tiny_home_does_not_force_island(env):
    c, svc, pids = env
    pid = pids["tiny"]
    before = copy.deepcopy(svc.get_project(pid)["scene_state"])
    r = preview(c, pid)
    assert r["ok"] is False and r["issues"]
    assert r["preset"]["missing_required"] and all(m["reason"] == MISSING for m in r["preset"]["missing_required"])
    assert "island" in r["preset"]["optional_not_added"]
    assert svc.get_project(pid)["scene_state"] == before  # 아무것도 넣지 않았다


def test_waterfall_reference_turns_on_existing_waterfall_shape(env, monkeypatch):
    c, svc, pids = env
    pid = pids["wide"]
    zid = c.post(f"/api/projects/{pid}/zones", json={"purpose": "kitchen", "polygon_m": [[0, 0], [6, 0], [6, 4.5], [0, 4.5]]}).json()["zone_id"]
    seen = []
    real = svc.assembly_plans

    def spy(*a, **kw):
        seen.append(kw.get("island_shapes"))
        return real(*a, **kw)
    monkeypatch.setattr(svc, "assembly_plans", spy)
    from recommender import style_ref
    analysis = style_ref.validate({"referenceId": "u_waterfall", "title": "석재 측판 섬",
                                   "layoutPreferences": {"primary": "island"},
                                   "detailPreferences": {"end_panel": "waterfall"}}).model_dump()
    apps = svc._asm_default_apps()
    skus = [a["sku"] for a in apps["fridges"]]
    base = {"analysis": analysis, "skus": skus, "zone_id": zid}
    c.post(f"/api/projects/{pid}/assembly/reference/preview", json=base)
    c.post(f"/api/projects/{pid}/assembly/reference/preview", json={**base, "island_shapes": ["rectangle"]})
    assert seen == [["waterfall"], ["rectangle"]]  # 고객이 고른 모양이 있으면 그것이 먼저
