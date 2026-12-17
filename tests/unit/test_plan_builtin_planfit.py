"""도면 붙박이장은 스캔 높이에 맞추되 근거와 원본 가구를 보존한다."""
import copy

import pytest

from core.models import BBox, PlanBuiltinMetadata, RoomObject, ScannedDims, Wall
from recommender import planfit


def walls(height=2.3):
    points = [(0, 0), (4, 0), (4, 3), (0, 3)]
    return [Wall(wall_id=f"w{i}", start=a, end=b, thickness_m=.1,
                 scanned=ScannedDims(length_m=((a[0]-b[0])**2+(a[1]-b[1])**2)**.5, height_m=height))
            for i, (a, b) in enumerate(zip(points, points[1:]+points[:1]))]


def cabinet(oid="cl1", height=2.4, estimated=("height",), evidence=(), *, builtin=True, x=2, category="storage"):
    return RoomObject(object_id=oid, category=category, position=(x, height/2, 1.5),
                      bbox_m=BBox(w=1.2, h=height, d=.6),
                      plan_builtin=PlanBuiltinMetadata(source_id="shape-one", door_count=3,
                          estimated_fields=list(estimated), evidence=list(evidence)) if builtin else None)


def combine(objects, height=2.3, scan_objects=(), **kwargs):
    return planfit.plan_structure(walls(height), [], walls(), [], (0, 1, 0, 0),
                                 keep_size=True, height_m=height, plan_objects=objects,
                                 scan_objects=scan_objects, **kwargs)[-1]


@pytest.mark.parametrize("height", [2.3, 2.7])
def test_estimated_full_height_matches_scan_ceiling_without_changing_source(height):
    original = cabinet()
    before = copy.deepcopy(original)
    [result] = combine([original], height)
    assert result.bbox_m.h == pytest.approx(height)
    assert result.position[1] == pytest.approx(height/2)
    assert result.plan_builtin == original.plan_builtin
    assert original == before


@pytest.mark.parametrize("estimated,evidence", [((), ("height_dimension",)), (("height",), ("low_cabinet_text",))])
def test_low_cabinet_height_is_not_stretched_to_ceiling(estimated, evidence):
    [result] = combine([cabinet(height=.9, estimated=estimated, evidence=evidence)])
    assert result.bbox_m.h == .9
    assert result.position[1] == .45


def test_explicit_height_above_scan_ceiling_is_held_for_review_without_shrinking():
    original = cabinet(height=2.5, estimated=(), evidence=("height_dimension",))
    reviews = []
    assert combine([original], builtin_reviews=reviews) == []
    assert original.bbox_m.h == 2.5
    assert len(reviews) == 1
    assert reviews[0].source_id == "shape-one"
    assert "높이" in reviews[0].message


def test_confirmed_builtin_survives_an_overlapping_generic_scan_storage():
    original, scanned = cabinet(), cabinet("scan1", height=2.3, builtin=False)
    before = copy.deepcopy((original, scanned))
    [result] = combine([original], scan_objects=[scanned])
    assert result.object_id == "fcl1"
    assert result.plan_builtin.source_id == "shape-one"
    assert (original, scanned) == before


def test_ordinary_plan_storage_still_gives_way_to_scanned_storage():
    assert combine([cabinet(builtin=False)], scan_objects=[cabinet("scan1", builtin=False)]) == []


def test_ambiguous_scan_storage_overlap_defers_builtin_without_touching_scan():
    scanned = cabinet("scan1", height=2.3, builtin=False, x=2.8)
    before, reviews = copy.deepcopy(scanned), []
    assert combine([cabinet()], scan_objects=[scanned], builtin_reviews=reviews) == []
    assert scanned == before
    assert len(reviews) == 1
    assert "겹" in reviews[0].message


def test_low_scan_storage_is_not_replaced_by_a_tall_builtin():
    reviews = []
    assert combine([cabinet()], scan_objects=[cabinet("low", height=.9, builtin=False)], builtin_reviews=reviews) == []
    assert len(reviews) == 1


def test_duplicate_helper_only_returns_matching_generic_scan_storage_and_keeps_inputs():
    built = cabinet("fcl1", height=2.3)
    scans = [cabinet("scan1", height=2.3, builtin=False, category="cabinet"),
             cabinet("nearby", height=2.3, builtin=False, x=2.8),
             cabinet("low", height=.9, builtin=False),
             cabinet("table", height=2.3, builtin=False, category="table"),
             cabinet("another-builtin", height=2.3)]
    before = copy.deepcopy((scans, built))
    assert planfit.plan_builtin_scan_duplicates(scans, [built]) == {"fcl1": ["scan1"]}
    assert (scans, built) == before


def test_duplicate_helper_never_replaces_scan_storage_for_ordinary_plan_object():
    assert planfit.plan_builtin_scan_duplicates([cabinet("scan", builtin=False)], [cabinet(builtin=False)]) == {}


def test_submillimetre_scan_height_never_rounds_builtin_above_ceiling():
    [result] = combine([cabinet()], height=2.3006)
    assert result.position[1] + result.bbox_m.h/2 <= 2.3006 + 1e-9


def test_explicit_height_at_scan_ceiling_is_kept():
    reviews = []
    original = cabinet(height=2.3, estimated=(), evidence=("height_dimension",))
    [result] = combine([original], builtin_reviews=reviews)
    assert result.bbox_m == original.bbox_m
    assert reviews == []


def test_two_builtin_candidates_do_not_claim_the_same_scan_storage():
    scans = [cabinet("scan1", height=2.3, builtin=False)]
    builtins = [cabinet("first", height=2.3), cabinet("second", height=2.3)]
    assert planfit.plan_builtin_scan_duplicates(scans, builtins) == {}
    reviews = []
    assert combine(builtins, scan_objects=scans, builtin_reviews=reviews) == []
    assert len(reviews) == 2


def test_duplicate_helper_accepts_opposite_fronts_but_defers_angled_scan():
    built = cabinet("fcl1", height=2.3)
    scanned = cabinet("scan1", height=2.3, builtin=False)
    import math
    opposite = scanned.model_copy(update={"yaw_rad": math.pi})
    assert planfit.plan_builtin_scan_duplicates([opposite], [built]) == {"fcl1": ["scan1"]}
    angled = scanned.model_copy(update={"yaw_rad": math.radians(15)})
    assert planfit.plan_builtin_scan_duplicates([angled], [built]) == {}
