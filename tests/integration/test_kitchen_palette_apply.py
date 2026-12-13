"""설계안에 마감 조합(팔레트)을 한 번에 입히기 (계획 작업 5). 색만 바뀌고 배치·치수·판정은 그대로여야 한다. AI 호출 없음."""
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

K1 = "pal_k01_marble_oak"
pytestmark = pytest.mark.slow  # 집 세 개에 설계안을 만들고 입혀 봐서 10초 넘게 걸린다


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    svc = Service(storage=tmp_path_factory.mktemp("st") / "st")
    main.app.dependency_overrides[main.get_service] = lambda: svc
    c = TestClient(main.app)
    pids = {k: svc.create_project_from_plan(b"\x89PNG\r\n\x1a\n", f"{k}.png", name=k, reader=lambda *a, plan=SPACES[k]: plan)["project_id"]
            for k in ("wide", "narrow", "mid")}
    for k, want_island in (("wide", True), ("narrow", False)):
        cands = c.post(f"/api/projects/{pids[k]}/assembly/candidates", json={}).json()["candidates"]
        best = next(x for x in cands if bool(x["island"]) == want_island)
        r = c.post(f"/api/projects/{pids[k]}/assembly/candidates/apply", json={"spec": best["spec"]})
        assert r.status_code == 200, r.text
    yield c, pids
    main.app.dependency_overrides.clear()


def placements(project):
    return [x for x in project["scene_state"]["placements"] if x.get("cab")]


def snapshot(project):
    return sorted((x["placement_id"], str(x["center_xz"]), x["yaw_rad"], str(x["size_m"]), str(x["cab"]["outer_mm"]),
                   str(x["cab"]["parts"]), str(x.get("verdict")), str(x.get("cab_check"))) for x in placements(project))


def finishes(project):
    return {x["placement_id"]: x["cab"]["finish"] for x in placements(project)}


def test_palette_changes_only_finishes(env):
    c, pids = env
    pid = pids["wide"]
    before = c.get(f"/api/projects/{pid}").json()
    r = c.post(f"/api/projects/{pid}/assembly/palette", json={"palette_id": K1})
    assert r.status_code == 200, r.text
    counts = r.json()["palette_counts"]
    assert counts["island"] > 0 and counts["lower"] > 0
    after = c.get(f"/api/projects/{pid}").json()
    assert snapshot(after) == snapshot(before)  # 위치·치수·부재·판정 그대로
    asm = after["scene_state"]["kitchen_assembly"]
    assert asm["palette_id"] == K1
    island = set(asm["island"].get("placement_ids") or [asm["island"]["placement_id"]])  # 추천 조합의 섬은 장 하나
    fin = finishes(after)
    assert island and all(fin[i]["front"] == "marble_white_panel" and fin[i]["accent"] == "oak_medium"
                          and fin[i]["top"] == "steel_brushed" and fin[i]["handle"] == "groove_oak" for i in island)
    runs = {cb["placement_id"]: cb for run in asm["runs"] for cb in run["cabinets"] if cb.get("placement_id")}
    walls = [i for i, cb in runs.items() if cb["tier"] == "wall" and i not in island and i in fin]
    assert walls and all(fin[i]["front"] == "warmwhite_matte" and fin[i]["handle"] == "push" for i in walls)
    assert all("accent" not in fin[i] for i in walls)  # 팔레트에 없는 걸레받이 포인트는 남기지 않는다


def test_palette_without_island_skips_island_group(env):
    c, pids = env
    r = c.post(f"/api/projects/{pids['narrow']}/assembly/palette", json={"palette_id": K1})
    assert r.status_code == 200, r.text
    assert r.json()["palette_counts"]["island"] == 0
    assert r.json()["palette_counts"]["lower"] > 0


def test_unknown_palette_and_no_assembly_are_refused(env):
    c, pids = env
    r = c.post(f"/api/projects/{pids['wide']}/assembly/palette", json={"palette_id": "pal_k99_nope"})
    assert 400 <= r.status_code < 500 and "없는 마감 조합" in r.text
    r = c.post(f"/api/projects/{pids['mid']}/assembly/palette", json={"palette_id": K1})
    assert 400 <= r.status_code < 500 and "빌트인 설계안이 없어요" in r.text
    assert c.post(f"/api/projects/{pids['wide']}/assembly/palette", json={"palette_id": K1, "x": 1}).status_code == 422


def test_palette_list_api(env):
    c, _ = env
    r = c.get("/api/kitchen-palettes")
    assert r.status_code == 200
    k1 = next(p for p in r.json()["palettes"] if p["palette_id"] == K1)
    assert k1["groups"]["island"]["front"] == "marble_white_panel"
    assert k1["observed"] and all(x["status"] == "interpretation" for x in k1["principles"])


def test_undo_restores_previous_finishes(env):
    c, pids = env
    pid = pids["wide"]
    c.post(f"/api/projects/{pid}/assembly/finish", json={"front": "beige_matte"})
    before = finishes(c.get(f"/api/projects/{pid}").json())
    assert c.post(f"/api/projects/{pid}/assembly/palette", json={"palette_id": K1}).status_code == 200
    assert finishes(c.get(f"/api/projects/{pid}").json()) != before
    assert c.post(f"/api/projects/{pid}/assembly/undo").status_code == 200
    assert finishes(c.get(f"/api/projects/{pid}").json()) == before
