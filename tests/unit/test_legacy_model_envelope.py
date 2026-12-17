"""기존 전달본의 본체보다 큰 외곽도 추천 시점부터 영역 안에 들어와야 한다."""
import hashlib
import json
import math
from pathlib import Path

import pytest

from core import model_datum as md
from core.kitchen_area import foot, polygon_inside
from core.models import MeasuredDims, Room, ScannedDims, Wall, Zone
from core.service import Catalog, Service
from recommender.fit import FitConfig, Verdict
from recommender.finder import Conditions


SKUS = (
    "X321GB3S", "X321MB3S", "X321SG3S", "Y321GB3S",
    "Y321MW3S", "Y321SS3S", "Z321GC3CS", "Z321SG3CS",
)
ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "apps/web/models/products"
INDEX = json.loads((MODELS / "index.json").read_text(encoding="utf-8"))["models"]


@pytest.fixture(scope="module")
def service(tmp_path_factory):
    return Service(
        storage=tmp_path_factory.mktemp("legacy-envelope"),
        catalog=Catalog([ROOT / "data/catalog/products.json"], lineup=ROOT / "data/catalog/lineup.json"),
        fit_cfg=FitConfig(margin_scanned_mm=0, margin_measured_mm=0, scanned_max_conditional=False),
    )


def room_and_zone(depth, angle):
    def turn(point):
        x, y = point
        return 3 + x * math.cos(angle) - y * math.sin(angle), 3 + x * math.sin(angle) + y * math.cos(angle)

    corners = [(0, 0), (4, 0), (4, 4), (0, 4)]
    room = Room(
        floor=[turn(point) for point in corners],
        walls=[Wall(wall_id=f"w{i + 1}", start=turn(point), end=turn(corners[(i + 1) % 4]),
                    scanned=ScannedDims(length_m=4, height_m=3),
                    measured=MeasuredDims(length_m=4, height_m=3, depth_m=1))
               for i, point in enumerate(corners)],
    )
    zone = Zone(zone_id="selected", purpose="kitchen", wall_ids=["w1"],
                polygon_m=[turn(point) for point in [(0, 0), (1, 0), (1, depth), (0, depth)]])
    return room, zone


@pytest.mark.parametrize("sku", SKUS)
@pytest.mark.parametrize("angle", [0, .37])
@pytest.mark.parametrize("depth,expected", [(.680, Verdict.NO_FIT), (.706, Verdict.NO_FIT),
                                           (.707, Verdict.CONDITIONAL), (.750, Verdict.CONDITIONAL)])
def test_recommendation_keeps_full_rendered_envelope_inside_selected_zone(service, sku, angle, depth, expected):
    room, zone = room_and_zone(depth, angle)
    product = service.catalog.get(sku)
    before = product.model_dump()
    result = service._model_fit(room, zone, product)
    assert result.verdict == expected
    assert result.dims["depth"].required_mm == 707
    assert product.model_dump() == before, "공식 본체 깊이 670 mm를 707 mm로 바꾸면 안 된다"
    if expected == Verdict.NO_FIT:
        assert result.placement is None
    else:
        placement = dict(result.placement)
        assert placement["size_m"] == [.595, 1.86, .670]
        placement["env_m"] = md.env_m(sku, placement["size_m"])
        assert placement["env_m"] == {"front": .037}
        assert polygon_inside(foot(placement), zone.polygon_m, tol=1e-4, interior_tol=1e-4)
        assert any("clearance_unknown" in note for note in result.notes), "공식 이격 미확인은 그대로 남긴다"


@pytest.mark.parametrize("sku", SKUS)
def test_existing_asset_is_linked_without_scaling_or_rotating_it(service, sku):
    product = service.catalog.get(sku)
    review = md.review_for(sku)
    assert review is not None
    assert review["state"] == "check"
    assert review["official_dims_mm"] == product.product_dims_mm.model_dump()
    assert review["model_bbox_mm"] == INDEX[sku]["bbox_mm"]
    assert review["delta_mm"] == {"w": 0, "h": 0, "d": 37}
    assert review["source_url"] == product.source_url
    assert review["sha256_scope"] == "deployed_glb_bytes"
    assert review["raw_sha256"] == hashlib.sha256((MODELS / INDEX[sku]["file"]).read_bytes()).hexdigest()
    visual, shift = md.review_product(product)
    assert visual.product_dims_mm.d == 707 and shift == pytest.approx(.0185)
    assert product.product_dims_mm.d == 670


@pytest.mark.parametrize("sku", SKUS)
def test_unknown_official_size_is_not_filled_from_the_rendered_model(service, sku):
    product = service.catalog.get(sku)
    unknown = product.model_copy(update={"product_dims_mm": product.product_dims_mm.model_copy(update={"d": None})})
    visual, shift = md.review_product(unknown)
    assert visual.product_dims_mm.d is None and shift == 0
    room, zone = room_and_zone(.75, 0)
    assert service._model_fit(room, zone, unknown).verdict == Verdict.UNKNOWN


def test_typed_catalog_size_filter_also_checks_the_larger_existing_model(service):
    narrow = service.find(Conditions(category="refrigerator", space_w=650, space_h=2000, space_d=680))
    wide = service.find(Conditions(category="refrigerator", space_w=650, space_h=2000, space_d=750))
    # find는 색상 SKU마다 중복 카드가 아니라 같은 family의 대표 SKU 한 개를 반환한다.
    narrow_row = next(row for row in narrow["items"] if row["product"]["sku"] in SKUS[:3])
    wide_row = next(row for row in wide["items"] if row["product"]["sku"] in SKUS[:3])
    assert narrow_row["fit"]["verdict"] == "no_fit"
    assert wide_row["fit"]["verdict"] == "conditional"
    assert wide_row["product"]["product_dims_mm"]["d"] == 670


def test_axis_review_does_not_rotate_the_aerocat_model(service):
    product = service.catalog.get("AS065CWHA")
    review = md.review_for(product.sku)
    assert review["axis_basis_review_required"] is True
    assert review["axis_basis"]["front_axis"] == "+Z"
    visual, shift = md.review_product(product)
    assert visual.product_dims_mm.model_dump() == {"w": 710, "h": 800, "d": 710}
    assert shift == pytest.approx(.144)
    assert INDEX[product.sku]["bbox_mm"] == {"w": 422, "h": 800, "d": 710}
