"""시연용 가상 세탁기 (data/catalog/demo_showcase.json) — 테스트 먼저.

배포 서버는 가상 제품(demo_fixture.json)을 꺼 두지만, 이 파일의 제품은 늘 나온다.
시연: 벽에 붙인 상자 둘 사이 틈에 가상 세탁기를 놓아 보고, 판정대로 실제 상자가 들어가는지 본다.
"""
import json
import math
import struct
from pathlib import Path

import pytest

from core import config
from core.models import BBox, Product, Room, RoomObject, ScannedDims, Wall
from core.service import Catalog
from recommender.fit import FitConfig, Verdict
from recommender.pose import check_pose, snap_to_wall, Pose

ROOT = Path(__file__).resolve().parents[2]
SHOWCASE = ROOT / "data/catalog/demo_showcase.json"
MODELS = ROOT / "apps/web/models/demo"
SKU = "DEMO-WM-01"
W, H, D = 284, 487, 329  # 실제 시연 상자 (mm)
CFG = FitConfig(margin_scanned_mm=30, margin_measured_mm=5)
UP = math.pi / 2
codes = lambda r: {x["code"] for x in r.reasons}  # noqa: E731


def washer() -> Product:
    items = json.loads(SHOWCASE.read_text(encoding="utf-8"))["products"]
    return Product.model_validate(next(x for x in items if x["sku"] == SKU))


def test_showcase_products_are_offered_even_when_the_demo_fixture_is_off(monkeypatch):
    monkeypatch.setenv("CATALOG_INCLUDE_DEMO", "0")
    paths = config.catalog_paths()
    assert SHOWCASE in paths and ROOT / "data/catalog/demo_fixture.json" not in paths
    p = Catalog(paths, ROOT / "data/catalog/lineup.json").get(SKU)
    assert p.demo_only and p.listed and p.on_sale and not p.withdrawn
    assert (p.category, p.install_type) == ("washer", "freestanding")
    assert p.product_dims_mm.model_dump() == {"w": W, "h": H, "d": D}


def test_showcase_products_are_marked_virtual_and_claim_no_lge_source():
    data = json.loads(SHOWCASE.read_text(encoding="utf-8"))
    assert "가상" in data["_note"]
    for x in data["products"]:
        assert x["demo_only"] is True and x["name"].startswith("[가상]")
        assert x["source_url"] is None and x["source_checked_at"] is None and x.get("price_krw") is None


def room(gap_mm: float) -> Room:
    """4 x 3 m 방. 벽 w1(y=0, 안쪽 면 0.05)에 상자 둘을 붙이고 x=2를 가운데로 gap만큼 띄운다."""
    walls = [Wall(wall_id=i, start=a, end=b, thickness_m=0.1, scanned=ScannedDims(length_m=n, height_m=2.4))
             for i, a, b, n in (("w1", (0, 0), (4, 0), 4.0), ("w2", (4, 0), (4, 3), 3.0),
                                ("w3", (4, 3), (0, 3), 4.0), ("w4", (0, 3), (0, 0), 3.0))]
    half, bw, bd, bh = gap_mm / 2000, 0.5, 0.4, 0.6
    boxes = [RoomObject(object_id=f"box{i}", category="storage", bbox_m=BBox(w=bw, h=bh, d=bd),
                        position=(2 + s * (half + bw / 2), bh / 2, 0.05 + bd / 2)) for i, s in enumerate((-1, 1))]
    return Room(walls=walls, objects=boxes)


def at_wall(r: Room) -> Pose:
    """화면에서 틈 가운데 벽 쪽으로 끌어다 놓은 자리: 벽 붙이기가 등을 벽에서 스캔 여유(30 mm)만큼 띄운다."""
    pose = snap_to_wall(r, washer(), Pose((2.0, 0.4), UP), CFG)
    assert pose.wall_id == "w1" and pose.center_xz == pytest.approx((2.0, 0.05 + 0.03 + D / 2000))
    return pose


@pytest.mark.parametrize("gap_mm,verdict", [(W + 62, Verdict.FIT), (W + 58, Verdict.CONDITIONAL),
                                            (W + 2, Verdict.CONDITIONAL), (W - 2, Verdict.NO_FIT)])
def test_gap_between_two_boxes_decides_the_verdict(gap_mm, verdict):
    """스캔값 여유는 옆마다 30 mm: 틈이 344 mm 넘으면 적합, 284~344면 조건부, 284보다 좁으면 불가."""
    r = room(gap_mm)
    got = check_pose(r, washer(), at_wall(r), CFG)
    assert got.verdict == verdict, got.reasons


def test_wide_gap_is_plain_fit_with_nothing_left_to_confirm():
    """적합일 때 '확인 필요'가 남지 않는다: 이격·문 열림을 가상 값(0)으로 다 적어 뒀다."""
    r = room(W + 80)
    got = check_pose(r, washer(), at_wall(r), CFG)
    assert got.verdict == Verdict.FIT and not got.reasons


def test_too_narrow_gap_says_which_box_is_in_the_way():
    r = room(W - 20)
    got = check_pose(r, washer(), at_wall(r), CFG)
    assert got.verdict == Verdict.NO_FIT and {x["ref"] for x in got.reasons if x["verdict"] == "no_fit"} == {"box0", "box1"}


# ---- 화면 모델 (apps/web/models/demo) ----
def read_glb(path: Path) -> dict:
    data = path.read_bytes()
    assert struct.unpack_from("<4sII", data, 0)[0] == b"glTF"
    n, kind = struct.unpack_from("<I4s", data, 12)
    assert kind == b"JSON"
    return json.loads(data[20:20 + n])


def test_showcase_model_is_listed_apart_from_the_delivered_models():
    index = json.loads((MODELS / "index.json").read_text(encoding="utf-8"))["models"]
    assert set(index) == {SKU} and index[SKU]["bbox_mm"] == {"w": W, "h": H, "d": D}
    assert {f.name for f in MODELS.glob("*.glb")} == {index[SKU]["file"]}
    delivered = json.loads((ROOT / "apps/web/models/products/index.json").read_text(encoding="utf-8"))["models"]
    assert SKU not in delivered


def test_showcase_model_is_the_box_size_with_its_origin_at_the_floor_centre():
    """다른 제품 모델과 같은 규칙: m 단위, 바닥 가운데가 원점, 정면 +Z. 위치·크기는 노드 변형 없이 정점에 들어 있다."""
    index = json.loads((MODELS / "index.json").read_text(encoding="utf-8"))["models"]
    gltf = read_glb(MODELS / index[SKU]["file"])
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    for node in gltf["nodes"]:
        assert not {"matrix", "translation", "rotation", "scale"} & set(node)
    for mesh in gltf["meshes"]:
        for prim in mesh["primitives"]:
            acc = gltf["accessors"][prim["attributes"]["POSITION"]]
            lo = [min(a, b) for a, b in zip(lo, acc["min"])]
            hi = [max(a, b) for a, b in zip(hi, acc["max"])]
    size_mm = [(b - a) * 1000 for a, b in zip(lo, hi)]
    assert size_mm == pytest.approx([W, H, D], abs=1)
    assert lo[1] == pytest.approx(0, abs=1e-3)
    assert (lo[0] + hi[0]) / 2 == pytest.approx(0, abs=1e-3) and (lo[2] + hi[2]) / 2 == pytest.approx(0, abs=1e-3)
    assert "finish" in {m["name"] for m in gltf["materials"]}  # 웹이 제품 색을 입히는 겉면


def test_showcase_product_card_gets_a_photo_rendered_from_its_model(monkeypatch):
    """다른 제품처럼 목록 카드에 우리 모델을 렌더한 사진이 나온다. 전달받은 제품 사진 폴더(img/products)와는 따로 둔다."""
    monkeypatch.setenv("CATALOG_INCLUDE_DEMO", "0")
    cat = Catalog(config.catalog_paths(), ROOT / "data/catalog/lineup.json")
    v = next(v for f in cat.families() for v in f["variants"] if v["sku"] == SKU)
    assert v["thumb"] == f"img/demo/{SKU}.webp" and (ROOT / "apps/web" / v["thumb"]).is_file()
    assert not (ROOT / "apps/web/img/products" / f"{SKU}.webp").exists()


def test_virtual_products_never_lend_their_made_up_clearances_to_real_ones(monkeypatch):
    """설치 여유 값이 없는 실제 세탁기는 같은 종류 실제 모델의 여유를 빌린다. 가상 제품의 0 mm를 빌리면 벽에 딱 붙는다."""
    from recommender.cabinet_fit import borrow_need, borrowed_clearances
    monkeypatch.setenv("CATALOG_INCLUDE_DEMO", "0")
    products = Catalog(config.catalog_paths(), ROOT / "data/catalog/lineup.json").products
    real = [p for p in products if not p.demo_only]
    assert len(real) == len(products) - 1
    assert borrowed_clearances(products) == borrowed_clearances(real)
    lacking = next(p for p in real if p.category == "washer" and p.clearance_mm.back is None)
    assert borrow_need(lacking, products) == borrow_need(lacking, real)
    assert borrowed_clearances(products)[lacking.sku]["back"] > 0
