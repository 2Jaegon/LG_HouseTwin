"""천장 마감은 가전 몸체와 별개이며, 같은 부재를 모든 출력에서 사용한다."""
import copy
import json
import math
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.service_runs import RunMixin
from core.service_asm_edit import AsmEditMixin
from recommender.assembly import rule
from recommender.cabinet import normalize
from recommender.runs import layout
from worker.glb import boxes_for_room
from core.models import Room

ROOT = Path(__file__).resolve().parents[2]
WALL = {"wall_id": "w", "start": (0, 0), "end": (5, 0), "thickness_m": .1,
        "inward_hint": (2, 2), "openings": [], "ceiling": {"mm": 2700, "ok": True, "confirmed": True, "src": "실측"}}


def cabinet(kind="wall", **kw):
    return normalize({"kind": kind, **kw})


def run_layout(cab, ceiling=None, openings=()):
    wall = {**WALL, "openings": list(openings), "ceiling": ceiling if ceiling is not None else WALL["ceiling"]}
    tier = "wall" if cab["kind"] in ("wall", "hood_cab") else "base"
    return layout(wall, {"rows": {tier: [{"id": "c", "s_mm": 0, "fill": True}]},
                         "start_mm": {"base": 0, "wall": 0}}, {"c": cab})


def finish(cab, ceiling=None, **kw):
    from recommender.ceiling_finish import plan_finish
    return plan_finish(cab, ceiling if ceiling is not None else WALL["ceiling"], **kw)


def overlap(a, b):
    return all(min(a[i + 3], b[i + 3]) - max(a[i], b[i]) > 1e-7 for i in range(3))


@pytest.mark.parametrize("kind", ["wall", "pantry", "fridge", "oven_tall", "hood_cab"])
def test_wall_furniture_gets_separate_parts_up_to_ceiling(kind):
    cab = cabinet(kind)
    before = copy.deepcopy(cab)
    m = run_layout(cab)["modules"][0]
    assert m.get("ceiling_finish", {}).get("parts"), "천장까지 이어지는 실제 부재가 필요하다"
    p = m["ceiling_finish"]
    assert max(x["box"][4] for x in p["parts"]) + cab.get("base_mm", 0) == 2700
    assert all(x["box"][1] >= cab["outer_mm"]["h"] for x in p["parts"])
    assert cab == before  # 몸체 치수와 원본은 바뀌지 않는다


def test_scan_source_and_unknown_ceiling_are_preserved_without_stale_parts():
    cab = cabinet()
    cab["top_fill_mm"] = 999
    p = finish(cab, {"mm": 2600, "ok": True, "confirmed": False, "src": "스캔"})
    assert p["ceiling"]["confirmed"] is False
    assert p["ceiling"]["src"] == "스캔"
    assert p["state"] == "on" and any(x["code"] == "ceiling_unconfirmed" for x in p["checks"])
    unknown = finish(cab, {"mm": None, "ok": False, "confirmed": False, "src": None})
    assert unknown["state"] == "need_ceiling" and unknown["parts"] == []
    assert unknown["height_mm"] is None


def test_finish_recomputes_gap_after_height_change_and_keeps_base_worktop_height():
    cab = cabinet()
    assert finish(cab, {**WALL["ceiling"], "mm": 2800})["height_mm"] == 650
    assert finish(cab, {**WALL["ceiling"], "mm": 2500})["height_mm"] == 350
    for kind in ("base", "sink", "cooktop_base", "island_storage"):
        c = cabinet(kind)
        assert finish(c)["parts"] == []
        assert c["outer_mm"]["h"] <= 910


def test_functional_island_marker_survives_normalization_and_never_fills():
    c = cabinet("fridge", parts={"island": True})
    assert c["parts"]["island"] is True
    assert finish(c)["state"] == "none"


@pytest.mark.parametrize("kind", ["fridge", "oven_tall", "hood_cab"])
def test_appliance_finish_stays_open_for_air_and_service_and_does_not_verify_installation(kind):
    # 냉장고는 위 수납장 없이 칸이 장 윗면까지 열려 있을 때만 (위 수납장이 있으면 아래 테스트)
    p = finish(cabinet(kind, parts={"upper_h": 0}) if kind == "fridge" else cabinet(kind))
    assert p["parts"] and all(x.get("removable") for x in p["parts"])
    # 옛 전면 슬랫의 50% 개방률은 제조사 기준이 아니었다. 새 수납 부재는 분리된 공기/덕트 통로를 비운다.
    assert p["design_voids_mm"]
    assert all(not overlap(x["box"], v) for x in p["parts"] for v in p["design_voids_mm"])
    assert p["ventilation"]["state"] == "unknown"
    assert p["installation_verified"] is False
    assert any(x["code"] == "finish_ventilation" and x["status"] == "check" for x in p["checks"])


def test_fridge_bay_with_storage_above_gets_a_closed_ceiling_box():
    # 냉장고 위에 수납장이 있으면 천장 수납장은 냉장고 공기 길에 있지 않다. 예전엔 앞 위·아래 40 mm와 뒤 80 mm를 비워
    # 위에서 보면 가로 틈과 뒤 틈이 보였다 (지예 12-22)
    cab = cabinet("fridge")
    assert cab["parts"]["upper_h"] > 0
    p = finish(cab)
    assert p["design_voids_mm"] == [] and p["ventilation"]["state"] == "not_applicable"
    assert not any(x["code"] == "finish_ventilation" for x in p["checks"])
    h, d, gap = cab["outer_mm"]["h"], cab["outer_mm"]["d"], p["height_mm"]
    doors = [x for x in p["parts"] if x.get("door")]
    assert doors and all(x["box"][1] == h + 2 and x["box"][4] == h + gap - 2 for x in doors)
    body = [x for x in p["parts"] if x["role"] == "body"]
    assert min(x["box"][2] for x in body) == -d / 2 and any(x["name"].endswith("_back") for x in body)


def test_reserved_manufacturer_ventilation_and_service_spaces_are_not_closed():
    cab = cabinet("fridge")
    # 장 로컬 mm 좌표: 실제 설치 자료에서 주어진 공기/정비 통로를 부재에서 뺀다.
    voids = [[-479, 2320, 330, 100, 2420, 360], [-100, 2400, 330, 479, 2550, 360]]
    cab["installation_voids_mm"] = voids
    p = finish(cab)
    assert p["reserved_voids_mm"] == voids
    assert all(not overlap(x["box"], v) for x in p["parts"] for v in voids)


@pytest.mark.parametrize("void", [[0] * 6, [0, 0, 0, 2, 3], [0, 0, 0, 2, 3, float("nan")]])
def test_invalid_reserved_space_is_not_silently_accepted(void):
    with pytest.raises(ValueError):
        finish({**cabinet(), "installation_voids_mm": [void]})


def test_openings_and_low_ceiling_block_finish_and_do_not_grow_appliance():
    cab = cabinet("fridge")
    low = run_layout(cab, {**WALL["ceiling"], "mm": 2200})
    assert low["modules"][0]["fill_state"] == "above_ceiling"
    assert any(i["level"] == "no" and i["code"] == "above_ceiling" for i in low["issues"])
    window = {"opening_id": "win", "type": "window", "wall_id": "w", "offset_m": 0, "width_m": .9,
              "height_m": .4, "sill_m": 2.4}
    m = run_layout(cab, openings=[window])["modules"][0]
    assert m["fill_state"] == "blocked_opening"
    assert m["ceiling_finish"]["parts"] == []
    assert finish(cab, enabled=False)["state"] == "off"


def test_zero_gap_has_no_degenerate_boards():
    assert finish(cabinet(), {**WALL["ceiling"], "mm": 2150})["parts"] == []


def test_clear_explicit_ceiling_falls_back_to_scan_or_unknown_and_preserves_origin():
    p = {"scene_state": {"kitchen": {"ceiling_mm": 2900}}}
    RunMixin._kitchen_apply(p, {"ceiling_mm": None})
    assert "ceiling_mm" not in p["scene_state"]["kitchen"]
    w = SimpleNamespace(scanned=SimpleNamespace(height_m=2.6), measured=None)
    room = SimpleNamespace(wall=lambda wid: w)
    c = RunMixin._ceiling(None, room, p, "w")
    assert c["mm"] == 2600 and c["confirmed"] is False and c["origin"] == "scan"
    w.scanned.height_m = None
    c = RunMixin._ceiling(None, room, p, "w")
    assert c["mm"] is None and c["ok"] is False and c["origin"] == "unknown"
    w.measured = SimpleNamespace(height_m=2.7)
    assert RunMixin._ceiling(None, room, p, "w")["origin"] == "measured"
    RunMixin._kitchen_apply(p, {"ceiling_mm": 2800})
    assert RunMixin._ceiling(None, room, p, "w")["origin"] == "reported"


@pytest.mark.parametrize("ceiling,expected", [(2700, 1000), (2400, 900), (None, 600)])
def test_height_refit_uses_effective_wall_ceiling_even_after_explicit_value_cleared(ceiling, expected):
    # 저장된 3000 높이에 맞췄던 장을 스캔/미확인 상태로 되돌린다.
    cab = cabinet("wall", outer_mm={"w": 600, "h": 1000, "d": 370}, base_mm=1500)
    cab["top_fill_mm"] = 500
    x = {"placement_id": "u", "cab": cab, "size_m": [.6, 1., .37]}
    p = {"scene_state": {"kitchen": {}, "placements": [x]}}
    asm = {"runs": [{"wall_id": "w", "cabinets": [{"placement_id": "u", "type": "upper"}]}]}
    effective = {"mm": ceiling, "ok": ceiling is not None, "confirmed": False, "src": "스캔" if ceiling else None}
    svc = SimpleNamespace(_asm=lambda p: asm, _ceiling=lambda *args: effective, _cab_cfg=normalize,
                          _runs_sync=lambda *args: None)
    AsmEditMixin._asm_fit_ceiling(svc, SimpleNamespace(), p)
    assert x["cab"]["outer_mm"]["h"] == min(rule("upper_h_max"), expected)


def test_run_placement_replaces_stale_finish_and_never_scales_linked_appliance():
    cab = cabinet("fridge")
    cab["ceiling_finish"] = {"parts": [{"box": [0, 0, 0, 1, 1, 1]}]}
    cab["top_fill_mm"] = 999
    x = {"placement_id": "c", "cab": cab}
    appliance = {"placement_id": "a", "sku": "LG_SELECTED", "in_cab": "c", "size_m": [.912, 1.86, .7]}
    p = {"scene_state": {"placements": [x, appliance]}}
    run = {"run_id": "r", "wall_id": "w", "rows": {"base": [{"id": "c", "s_mm": 0, "fill": True}]}}
    wall = {**WALL, "wall_ids": ["w"]}
    RunMixin._run_place(None, None, p, run, {"c": cab}, wall)
    assert x["cab"]["ceiling_finish"]["ceiling"]["mm"] == 2700
    assert x["cab"]["top_fill_mm"] == 400
    unknown = {**wall, "ceiling": {"mm": None, "ok": False}}
    RunMixin._run_place(None, None, p, run, {"c": x["cab"]}, unknown)
    assert x["cab"]["ceiling_finish"]["parts"] == []
    assert not x["cab"].get("top_fill_mm")
    assert appliance["size_m"] == [.912, 1.86, .7]


def test_canonical_geometry_agrees_between_web_worker_glb_and_keeps_body_size(tmp_path):
    cab = cabinet("hood_cab")
    cab["ceiling_finish"] = finish(cab)
    cab["top_fill_mm"] = cab["ceiling_finish"]["height_mm"]
    script = tmp_path / "ceiling.mjs"
    script.write_text('import {layout} from ' + json.dumps((ROOT / "apps/web/js/cabinet.js").as_uri()) +
                      '; console.log(JSON.stringify(layout(JSON.parse(process.argv[2])).parts.filter(x=>x.ceiling_finish)));', encoding="utf-8")
    js = json.loads(subprocess.run(["node", str(script), json.dumps(cab)], capture_output=True, text=True, check=True).stdout)
    assert [p["box"] for p in js] == [p["box"] for p in cab["ceiling_finish"]["parts"]]
    room = Room.model_validate_json((ROOT / "data/samples/synthetic_room.room.json").read_text())
    for yaw in (math.pi / 2, 0, -.8):
        pl = {"placement_id": "pl_1", "sku": "__cab_hood", "cab": cab, "size_m": [.6, .4, .35],
              "base_m": 1.6, "center_xz": [2, 1], "yaw_rad": yaw}
        boxes = boxes_for_room(room, {"placements": [pl]})
        body = [b for b in boxes if b["name"].startswith("cabinet:pl_1:")]
        assert len(body) > 4 and pl["size_m"] == [.6, .4, .35]
        assert all(b["center"][1] + b["size"][1]/2 <= 2.0 + 1e-9 for b in body)
        parts = [b for b in boxes if b.get("part") == "ceiling_finish"]
        assert len(parts) == len(js)
        for local, world in zip(js, parts):
            assert world["color"] == "#F3EFE7"  # 웹 front 마감 팔레트와 같은 색
            b, q = local["box"], yaw - math.pi / 2
            x, y, z = [(b[i] + b[i + 3]) / 2000 for i in range(3)]
            assert world["center"] == pytest.approx([2 + math.cos(q)*x - math.sin(q)*z, 1.6+y,
                                                       1 + math.sin(q)*x + math.cos(q)*z])
            assert world["size"] == pytest.approx([(b[i+3]-b[i])/1000 for i in range(3)])
