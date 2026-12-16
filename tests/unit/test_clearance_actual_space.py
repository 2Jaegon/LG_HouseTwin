"""상부장과 편측 여유: 설치 감사에서 재현한 실제 공간 조건."""
import math

import pytest

from core.models import BBox, Clearance, Dims, Product, Room, RoomObject, ScannedDims, Wall
from recommender.fit import FitConfig, Verdict
from recommender.gaps import measure
from recommender.pose import Pose, check_pose

UP = math.pi / 2
CFG = FitConfig(margin_scanned_mm=0, margin_measured_mm=0)


def room():
    points = [(0, 0), (4, 0), (4, 3), (0, 3)]
    return Room(walls=[Wall(wall_id=f"w{i}", start=a, end=points[(i+1) % 4], thickness_m=.1,
                            scanned=ScannedDims(length_m=math.dist(a, points[(i+1) % 4]), height_m=2.4))
                       for i, a in enumerate(points)], openings=[], objects=[])


def product(side=None, side_total=100, top=0, back=0, h=1790):
    return Product(sku="audit-space", name="공간 검사", category="water_purifier", zone_fit=["kitchen"],
                   install_type="freestanding", product_dims_mm=Dims(w=600, h=h, d=600),
                   clearance_mm=Clearance(side=side, side_total=side_total, top=top, back=back),
                   source_url=None, source_checked_at=None, demo_only=True)


def block(pid, xz, size=(.2, 1.8, .6), base=0, yaw=UP):
    return {"placement_id": pid, "sku": "decor:tallcab", "center_xz": list(xz),
            "size_m": list(size), "base_m": base, "yaw_rad": yaw}


def flank(left, right, yaw=UP, height=1.8, base=0):
    # 제품 폭축 기준으로 양옆의 가장 가까운 면이 각각 left/right mm 떨어진다.
    ux, uz = math.cos(yaw - math.pi / 2), math.sin(yaw - math.pi / 2)
    return [block(pid, (2 + sign*ux*(.4 + mm/1000), 1.5 + sign*uz*(.4 + mm/1000)),
                  size=(.2, height, .6), base=base, yaw=yaw)
            for pid, sign, mm in (("left", -1, left), ("right", 1, right))]


def reasons(result):
    return {r["code"] for r in result.reasons}


def test_top_reports_upper_cabinet_not_distant_ceiling():
    upper = block("upper", (2, 1.5), size=(1, .4, .7), base=1.8)
    gaps = measure(room(), product(side_total=None, top=20), Pose((2, 1.5), UP), CFG, others=[upper])
    assert gaps["top"] == {"mm": 10.0, "need_mm": 20.0, "ok": False, "kind": "placement", "ref": "upper", "line": None, "raw_m": None}


@pytest.mark.parametrize("yaw", [0, UP, .37])
def test_partly_overlapping_rotated_upper_cabinet_counts(yaw):
    upper = block("corner-overlap", (2.28, 1.5), size=(.3, .3, .4), base=1.84, yaw=yaw)
    top = measure(room(), product(side_total=None, top=20), Pose((2, 1.5), UP), CFG, others=[upper])["top"]
    assert top["mm"] == pytest.approx(50)
    assert top["ref"] == "corner-overlap"


def test_nonoverlapping_upper_cabinet_does_not_replace_ceiling():
    upper = block("elsewhere", (3, 1.5), size=(.4, .3, .4), base=1.8)
    top = measure(room(), product(side_total=None), Pose((2, 1.5), UP), CFG, others=[upper])["top"]
    assert top["mm"] == pytest.approx(610)
    assert top["kind"] == "ceiling"


def test_hidden_upper_cabinet_is_ignored():
    upper = block("upper", (2, 1.5), size=(1, .4, .7), base=1.8)
    top = measure(room(), product(side_total=None), Pose((2, 1.5), UP), CFG,
                  others=[upper], hidden=["upper"])["top"]
    assert top["mm"] == pytest.approx(610)


def test_raised_product_uses_its_actual_top_and_nearest_of_two_shelves():
    p = product(side_total=None, h=300)
    shelves = [block("high", (2, 1.5), size=(1, .05, .7), base=1.6),
               block("near", (2, 1.5), size=(1, .05, .7), base=1.25)]
    top = measure(room(), p, Pose((2, 1.5), UP), CFG, others=iter(shelves), base=.9)["top"]
    assert top["mm"] == pytest.approx(50)
    assert top["ref"] == "near"


def test_scanned_shelf_underside_is_reported_and_can_be_hidden():
    r = room()
    r.objects = [RoomObject(object_id="shelf", category="cabinet", bbox_m=BBox(w=.8, h=.05, d=.7),
                            position=(2, 1.825, 1.5), yaw_rad=.2)]
    top = measure(r, product(side_total=None), Pose((2, 1.5), UP), CFG)["top"]
    assert top["mm"] == pytest.approx(10)
    assert top["ref"] == "shelf" and top["kind"] == "object"
    assert measure(r, product(side_total=None), Pose((2, 1.5), UP), CFG, hidden=["shelf"])["top"]["kind"] == "ceiling"


def test_overlapping_underside_never_reports_negative_free_height():
    upper = block("penetrates", (2, 1.5), size=(1, .4, .7), base=1.78)
    top = measure(room(), product(side_total=None), Pose((2, 1.5), UP), CFG, others=[upper])["top"]
    assert top["mm"] == 0 and top["ref"] == "penetrates"


@pytest.mark.parametrize("left,right", [(40, 40), (40, 60), (99, 99)])
@pytest.mark.parametrize("yaw", [UP, 0, .4])
def test_one_side_requirement_is_not_sum_or_half_split(left, right, yaw):
    result = check_pose(room(), product(), Pose((2, 1.5), yaw), CFG, others=flank(left, right, yaw))
    assert result.verdict == Verdict.NO_FIT
    assert "side_clearance_blocked" in reasons(result)


@pytest.mark.parametrize("left,right", [(100, 0), (0, 100), (40, 100), (100, 40), (150, 20)])
def test_either_side_can_satisfy_the_requirement_at_boundary(left, right):
    result = check_pose(room(), product(), Pose((2, 1.5), UP), CFG, others=flank(left, right))
    assert result.verdict == Verdict.FIT


def test_independent_each_side_requirement_still_applies():
    result = check_pose(room(), product(side=20), Pose((2, 1.5), UP), CFG, others=flank(100, 10))
    assert result.verdict == Verdict.NO_FIT
    assert "clearance_blocked" in reasons(result)


def test_hidden_side_blocker_does_not_make_the_requirement_fail():
    result = check_pose(room(), product(), Pose((2, 1.5), UP), CFG, others=flank(40, 40), hidden=["left"])
    assert result.verdict == Verdict.FIT


def test_side_blockers_below_raised_surface_do_not_count():
    host = {"id": "counter", "top_m": .9, "center_xz": [2, 1.5], "yaw_rad": 0, "w": 2, "d": 1.5}
    result = check_pose(room(), product(h=300), Pose((2, 1.5), UP), CFG,
                        others=flank(40, 40, height=.8), host=host)
    assert result.verdict == Verdict.FIT


def test_side_measurement_preserves_each_side_and_adds_one_side_requirement():
    gaps = measure(room(), product(), Pose((2, 1.5), UP), CFG, others=flank(40, 60))
    assert gaps["left"]["mm"] == pytest.approx(40)
    assert gaps["right"]["mm"] == pytest.approx(60)
    assert gaps["left"]["need_mm"] is None
    assert gaps["side_any"]["need_mm"] == 100
    assert gaps["side_any"]["mm"] == pytest.approx(60)
    assert gaps["side_any"]["ok"] is False

def test_required_total_width_does_not_turn_one_side_gap_into_two_symmetric_gaps():
    p = product()
    p.required_space_mm = Dims(w=700)
    result = check_pose(room(), p, Pose((2, 1.5), UP), CFG, others=flank(100, 0))
    assert result.verdict == Verdict.FIT


def test_scanned_high_side_furniture_does_not_block_lower_product_side_clearance():
    r = room()
    r.objects = [RoomObject(object_id=pid, category="cabinet", bbox_m=BBox(w=.2, h=.2, d=.6),
                            position=(x, 2.1, 1.5)) for pid, x in (("left-high", 1.56), ("right-high", 2.44))]
    result = check_pose(r, product(), Pose((2, 1.5), UP), CFG)
    assert result.verdict == Verdict.FIT


def test_neighbor_rendered_overhang_is_part_of_top_obstacle():
    upper = block("upper-overhang", (2.6, 1.5), size=(.4, .4, .7), base=1.8)
    upper["env_m"] = {"left": .15}
    top = measure(room(), product(side_total=None), Pose((2, 1.5), UP), CFG, others=[upper])["top"]
    assert top["ref"] == "upper-overhang"
    assert top["mm"] == pytest.approx(10)

@pytest.mark.parametrize("left,right,expected", [(200, 0, Verdict.FIT), (99, 100, Verdict.NO_FIT)])
def test_larger_total_width_is_checked_without_forcing_symmetric_gaps(left, right, expected):
    p = product()
    p.required_space_mm = Dims(w=800)
    result = check_pose(room(), p, Pose((2, 1.5), UP), CFG, others=flank(left, right))
    assert result.verdict == expected


@pytest.mark.parametrize("left,right", [(99.9, 99.9), (99.6, 20)])
def test_one_side_below_official_minimum_does_not_gain_display_tolerance(left, right):
    result = check_pose(room(), product(), Pose((2, 1.5), UP), CFG, others=flank(left, right))
    assert result.verdict == Verdict.NO_FIT
    assert "side_clearance_blocked" in reasons(result)


def test_missing_side_boundaries_remain_unconfirmed():
    r = Room(walls=[], openings=[], objects=[], floor=[(0, 0), (4, 0), (4, 3), (0, 3)])
    gaps = measure(r, product(), Pose((2, 1.5), UP), CFG)
    assert gaps["side_any"]["mm"] is None and gaps["side_any"]["ok"] is None
    result = check_pose(r, product(), Pose((2, 1.5), UP), CFG)
    assert result.verdict == Verdict.CONDITIONAL
    assert "side_clearance_unknown" in reasons(result)

@pytest.mark.parametrize("left,right,expected", [(40, 40, Verdict.NO_FIT), (100, 40, Verdict.FIT)])
def test_real_wd520mh_catalog_uses_one_side_installation_clearance(left, right, expected):
    import json
    from core import config
    products = json.loads((config.ROOT / "data/catalog/products.json").read_text(encoding="utf-8"))["products"]
    p = Product.model_validate(next(p for p in products if p["sku"] == "WD520MH"))
    assert p.clearance_mm.side_total == 100
    obs = []
    for pid, sign, gap in (("left", -1, left), ("right", 1, right)):
        distance = p.product_dims_mm.w / 2000 + .1 + gap / 1000
        obs.append(block(pid, (2 + sign * distance, 1.5), size=(.2, p.product_dims_mm.h / 1000, .7)))
    result = check_pose(room(), p, Pose((2, 1.5), UP), CFG, others=obs)
    assert result.verdict == expected
    assert ("side_clearance_blocked" in reasons(result)) == (expected == Verdict.NO_FIT)


def test_real_s836mee022_top_gap_uses_upper_cabinet_underside():
    import json
    from core import config
    products = json.loads((config.ROOT / "data/catalog/products.json").read_text(encoding="utf-8"))["products"]
    p = Product.model_validate(next(p for p in products if p["sku"] == "S836MEE022"))
    upper = block("actual-upper", (2, 1.5), size=(1.1, .3, .9), base=p.product_dims_mm.h / 1000 + .01)
    top = measure(room(), p, Pose((2, 1.5), UP), CFG, others=[upper])["top"]
    assert top["mm"] == pytest.approx(10)
    assert top["need_mm"] == 20 and top["ok"] is False and top["ref"] == "actual-upper"
