"""Checks for extra appliances in a scratch planning scene."""
import copy
import math

import pytest

from core.kitchen_area import foot_inside
from core.models import Room
from core.plan_appliances import place_extras
from core.service import Service
from recommender.pose import can_sit, product_size


@pytest.fixture
def scene(tmp_path):
    svc = Service(storage=tmp_path / "st")
    room = Room.model_validate({"walls": [{"wall_id": "w1", "start": [0, 0], "end": [8, 0],
        "scanned": {"length_m": 8, "height_m": 2.6}}], "floor": [[0, 0], [8, 0], [8, 7], [0, 7]]})
    q = svc._new_project("p_extra", "extra", {}, None)
    return svc, room, q


def test_tabletop_purifier_uses_actual_counter_and_is_repeatable(scene):
    svc, room, q = scene
    prod = next(p for p in svc.catalog.products if p.category == "water_purifier" and can_sit(p))
    q["scene_state"]["placements"].append({"placement_id": "prep", "sku": "decor:basecab",
        "center_xz": [3, .5], "size_m": [1.6, .85, .8], "yaw_rad": math.pi/2, "kind": "decor"})
    spec = {"scope": "kitchen", "walls": [{"wall_id": "w1"}], "area": [room.floor]}
    extra = [{"sku": prod.sku}, {"sku": prod.sku}]
    other = copy.deepcopy(q)
    placed, issues = place_extras(svc, room, q, spec, extra)
    assert len(placed) == 2, issues
    assert all(x["on"] == "prep" and x["base_m"] == .85 for x in placed)
    assert len({x["placement_id"] for x in placed}) == 2
    assert placed[0]["center_xz"] != placed[1]["center_xz"]
    assert (placed, issues) == place_extras(svc, room, other, spec, extra)
    assert q["scene_state"]["placements"][1:] == placed
    svc._rejudge_all(room, q)
    assert all(x["verdict"] != "no_fit" for x in placed)


@pytest.mark.parametrize(("top_m", "fits"), [(.85945, True), (.8498, False)])
def test_scanned_surface_keeps_exact_support_height_for_oven(scene, top_m, fits):
    from core.models import RoomObject

    svc, room, q = scene
    table = RoomObject(object_id="scan-table", category="table", position=[3., top_m - .4, 3.],
                       bbox_m={"w": 1.7, "h": .8, "d": 1.})
    room = room.model_copy(update={"objects": [table]})
    spec = {"scope": "kitchen", "walls": [{"wall_id": "w1"}], "area": [room.floor]}
    placed, issues = place_extras(svc, room, q, spec, [{"sku": "ML39BW"}])
    assert bool(placed) is fits, issues
    if fits:
        oven, = placed
        svc._rejudge_all(room, q)
        assert oven["on"] == table.object_id
        assert oven["base_m"] == pytest.approx(top_m, abs=1e-6)
        assert oven["verdict"] != "no_fit", oven["reasons"]
        assert not svc._planned_appliance_clearance(room, q, [oven])


def test_free_product_stays_in_selected_polygon_and_respects_dining(scene):
    svc, room, q = scene
    prod = next(p for p in svc.catalog.products if p.category == "washer" and product_size(p))
    area = [[[2, 2], [6, 2], [6, 5], [2, 5]]]
    spec = {"scope": "space", "walls": [], "area": area}
    other = copy.deepcopy(q)
    placed, issues = place_extras(svc, room, q, spec, [{"sku": prod.sku}])
    assert len(placed) == 1, issues
    assert foot_inside(placed[0], area)
    other["scene_state"]["kitchen_assembly"] = {"dining_reservation": {"clearance_polygons_m": area}}
    placed, issues = place_extras(svc, room, other, spec, [{"sku": prod.sku}])
    assert not placed and any(x["level"] == "no" for x in issues)
    assert not other["scene_state"]["placements"]


def test_narrow_wall_range_does_not_fall_back_to_another_wall(scene):
    svc, room, q = scene
    prod = next(p for p in svc.catalog.products if p.category == "refrigerator" and product_size(p))
    spec = {"scope": "wall", "walls": [{"wall_id": "w1"}], "wall_range_mm": [2500, 2600]}
    placed, issues = place_extras(svc, room, q, spec, [{"sku": prod.sku}])
    assert not placed and any(x["level"] == "no" for x in issues)
    assert not q["scene_state"]["placements"]


def test_built_in_purifier_requires_a_real_cabinet_and_cannot_share_it(scene):
    svc, room, q = scene
    spec = {"scope": "kitchen", "walls": [{"wall_id": "w1"}], "area": [room.floor]}
    extra = [{"sku": "WU923AS"}]
    assert not place_extras(svc, room, q, spec, extra)[0]
    cfg = svc._cab_cfg({"kind": "sink", "outer_mm": {"w": 900, "h": 900, "d": 600}})
    q["scene_state"]["placements"].append({"placement_id": "sink", "sku": "decor:cab_sink",
        "center_xz": [3, .4], "size_m": [.9, .9, .6], "yaw_rad": math.pi/2, "kind": "decor",
        "cab": cfg, "base_m": 0})
    cramped = copy.deepcopy(q)
    cramped["scene_state"]["placements"][0]["cab"].update(
        mode="existing", measured_mm={"w": 100, "h": 100, "d": 100})
    assert not place_extras(svc, room, cramped, spec, extra)[0]
    placed, issues = place_extras(svc, room, q, spec, extra * 2)
    assert len(placed) == 1, issues
    assert any(x["level"] == "no" for x in issues)
    assert placed[0]["center_xz"] == [3, .4]
    svc._rejudge_all(room, q)
    assert all(x["verdict"] != "no_fit" for x in q["scene_state"]["placements"])


def test_general_space_does_not_place_built_in_dishwasher_without_a_cabinet(scene):
    svc, room, q = scene
    placed, issues = place_extras(svc, room, q, {"scope": "space", "area": [room.floor]},
                                  [{"sku": "DUB61TBE"}])
    assert not placed
    assert issues[0]["code"] == "appliance_cabinet_required"


def test_following_product_must_not_block_first_site(scene, monkeypatch):
    svc, room, q = scene
    spec = {"scope": "space", "area": [room.floor]}
    prod = next(p for p in svc.catalog.products if p.category == "washer" and product_size(p))
    assess = svc._appliance_site_pose

    def changed_site(room, project, product, result, exclude=None):
        result = assess(room, project, product, result, exclude)
        if exclude == "new_extra_0" and len(project["scene_state"]["placements"]) > 1:
            from recommender.fit import Verdict
            result.verdict = Verdict.NO_FIT
            result.reasons.append({"code": "appliance_site_test", "label": "이격 거리 부족", "verdict": "no_fit"})
        return result

    monkeypatch.setattr(svc, "_appliance_site_pose", changed_site)
    placed, issues = place_extras(svc, room, q, spec, [{"sku": prod.sku}] * 2)
    assert len(placed) == 1, issues
    assert q["scene_state"]["placements"] == placed
    assert any(x["level"] == "no" for x in issues)


def test_wall_mounted_tv_and_ac_use_actual_wall_and_retain_height(scene):
    svc, room, q = scene
    spec = {"scope": "wall", "walls": [{"wall_id": "w1"}], "wall_range_mm": [2000, 6500]}
    placed, issues = place_extras(svc, room, q, spec, [{"sku": "OLED65C5ENA"}, {"sku": "SW09GS1EES"}])
    assert len(placed) == 2, issues
    assert all(x["installation_surface"] == {"kind": "wall", "id": "w1"} for x in placed)
    assert all(x["hung"] and 2 < x["center_xz"][0] < 6.5 for x in placed)
    heights = [x["base_m"] for x in placed]
    assert 0 < heights[0] < heights[1]
    svc._rejudge_all(room, q)
    assert heights == [x["base_m"] for x in placed]
    assert all(x["verdict"] != "no_fit" for x in placed)


def test_mixed_cabinet_models_and_purifier_use_cabinet_verdict(scene, monkeypatch):
    svc, room, q = scene
    svc.db.put("project", q["project_id"], q)
    models = ["Z386GBB281", "DUB61TBE", "BEI3QKBLOE"]
    apps, skipped = svc._plan_apps(models)
    assert not skipped
    spec = {"scope": "wall", "layout": "straight",
            "walls": [{"wall_id": "w1", "roles": svc._roles(apps, sink=True), "tall_side": "l"}]}
    result, kitchen = svc._try_spec(room, q, spec, apps)
    assert result["ok"], result.get("issues")
    fridge, = [x for x in kitchen["scene_state"]["placements"] if x["sku"] == models[0]]
    assert fridge["in_cab"] and fridge["verdict"] != "no_fit"
    judge = svc._judge

    def reject_generic_fridge_check(room, project, prod, *args, **kwargs):
        assert prod.sku != fridge["sku"], "장 안 냉장고는 독립형 벽 밀착 판정 대상이 아님"
        return judge(room, project, prod, *args, **kwargs)

    monkeypatch.setattr(svc, "_judge", reject_generic_fridge_check)
    placed, issues = place_extras(svc, room, kitchen, spec, [{"sku": "WU923ACB"}])
    assert len(placed) == 1, issues
    assert placed[0]["verdict"] != "no_fit"


def test_preexisting_clearance_failure_does_not_block_unrelated_addition(scene, monkeypatch):
    from recommender.fit import Verdict

    svc, room, q = scene
    spec = {"scope": "space", "area": [room.floor]}
    prod = next(p for p in svc.catalog.products if p.category == "washer" and product_size(p))
    old = {"placement_id": "retained", "sku": prod.sku, "size_m": list(product_size(prod)),
           "center_xz": [2, 4], "yaw_rad": 0., "verdict": "fit"}
    q["scene_state"]["placements"].append(old)
    judge = svc._judge

    def preexisting_failure(*args, **kwargs):
        result = judge(*args, **kwargs)
        result.verdict = Verdict.NO_FIT
        result.reasons.append({"code": "needs_wall", "label": "뒷면을 벽에 붙여야 해요", "verdict": "no_fit"})
        return result

    monkeypatch.setattr(svc, "_judge", preexisting_failure)
    placed, issues = place_extras(svc, room, q, spec, [{"sku": prod.sku}])
    assert len(placed) == 1, issues


OVENS_32L = ["MLJ32ERS", "MLJ32EWSO", "MLJ32HRS", "MLJ32HWS", "MLJ32MRS", "MLJ32PWSO"]
OVENS_39L = ["ML39BW", "MLJ39ER", "MLJ39EW", "MLJ39EWO", "MLJ39HW", "MLJ39KR", "MLJ39PR", "MLJ39WW"]
KITCHEN = {"scope": "kitchen", "walls": [{"wall_id": "w1"}]}
WALL_FACE = .05  # 벽 중심선에서 안쪽 면까지 (m)


def _counter(q, depth, x=3., ident="prep", width=1.6, far=False):
    """등이 벽면에 닿은 하부장. far=True면 맞은편 벽(z=7)을 등지고 정면이 반대로 간다."""
    z = WALL_FACE + depth / 2
    q["scene_state"]["placements"].append({"placement_id": ident, "sku": "decor:basecab",
        "center_xz": [x, 7 - z if far else z], "size_m": [width, .85, depth],
        "yaw_rad": -math.pi/2 if far else math.pi/2, "kind": "decor"})


def _rear_and_front(x, depth, far=False):
    """오븐 등에서 벽면까지, 오븐 앞면에서 상판 앞끝까지 (mm)."""
    z = 7 - x["center_xz"][1] if far else x["center_xz"][1]
    half = x["size_m"][2] / 2
    return (z - half - WALL_FACE) * 1000, (WALL_FACE + depth - z - half) * 1000


@pytest.mark.parametrize("sku", OVENS_32L)
def test_oven_moves_forward_on_standard_counter_to_keep_rear_clearance(scene, sku):
    svc, room, q = scene
    _counter(q, .6)
    placed, issues = place_extras(svc, room, q, {**KITCHEN, "area": [room.floor]}, [{"sku": sku}])
    assert len(placed) == 1, issues
    rear, front = _rear_and_front(placed[0], .6)
    assert rear >= 100 and front >= -.1
    assert placed[0]["on"] == "prep"
    svc._rejudge_all(room, q)
    assert placed[0]["verdict"] != "no_fit"


@pytest.mark.parametrize("sku", OVENS_39L)
def test_deep_oven_is_still_rejected_when_counter_cannot_keep_rear_clearance(scene, sku):
    svc, room, q = scene
    _counter(q, .6)  # 앞끝까지 당겨도 뒤가 77 mm뿐이다
    placed, issues = place_extras(svc, room, q, {**KITCHEN, "area": [room.floor]}, [{"sku": sku}])
    assert not placed and any(x["level"] == "no" for x in issues)


@pytest.mark.parametrize("sku,short,enough", [("MLJ32ERS", .579, .581), ("MLJ39EW", .622, .624)])
def test_oven_counter_depth_boundary(scene, sku, short, enough):
    svc, room, q = scene
    other = copy.deepcopy(q)
    spec = {**KITCHEN, "area": [room.floor]}
    _counter(q, short)
    assert not place_extras(svc, room, q, spec, [{"sku": sku}])[0]
    _counter(other, enough)
    placed, issues = place_extras(svc, room, other, spec, [{"sku": sku}])
    assert len(placed) == 1, issues


def test_oven_stays_centered_when_center_already_keeps_clearance(scene):
    svc, room, q = scene
    _counter(q, .8)
    placed, issues = place_extras(svc, room, q, {**KITCHEN, "area": [room.floor]}, [{"sku": "MLJ39EW"}])
    assert len(placed) == 1, issues
    assert placed[0]["center_xz"] == pytest.approx([3, WALL_FACE + .4])


def test_forward_spot_follows_counter_front_on_opposite_wall(scene):
    svc, _, q = scene
    room = Room.model_validate({"walls": [{"wall_id": "w2", "start": [8, 7], "end": [0, 7],
        "scanned": {"length_m": 8, "height_m": 2.6}}], "floor": [[0, 0], [8, 0], [8, 7], [0, 7]]})
    _counter(q, .6, far=True)
    placed, issues = place_extras(svc, room, q, {"scope": "kitchen", "walls": [{"wall_id": "w2"}], "area": [room.floor]},
                                  [{"sku": "MLJ32ERS"}])
    assert len(placed) == 1, issues
    rear, front = _rear_and_front(placed[0], .6, far=True)
    assert rear >= 100 and front >= -.1


def test_forward_spots_are_reached_when_many_counters_fail_at_center(scene):
    svc, room, q = scene
    for i in range(8):  # 가운데 자리만 세도 검사 한도(24회)를 넘는다
        _counter(q, .6, x=.9 + i * .85, ident=f"c{i}", width=.8)
    placed, issues = place_extras(svc, room, q, {**KITCHEN, "area": [room.floor]}, [{"sku": "MLJ32ERS"}])
    assert len(placed) == 1, issues
    rear, front = _rear_and_front(placed[0], .6)
    assert rear >= 100 and front >= -.1
