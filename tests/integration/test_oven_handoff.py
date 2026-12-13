"""광파오븐 전달본(LG-ovens-20-web-20261203-r2)으로 바꾼 것을 확인한다.

- 판매 중인 14개만 옮긴다. 묶음의 빌트인 6개(MZO38EBT·MZL94HBT 비매품, MZ941CLCAT·MZ385EBTA·MZ385EBT1 B2B, MZ3217BGS SKS 전용)는
  LGE.COM에서 팔지 않아 카탈로그에 넣지 않는다 (냉장고 때 정한 규칙)
- 카탈로그에 없던 MLJ32PWSO는 2026-12-03 제품 페이지 값만 넣는다
- 문(OvenDoorHinge)이 아래로 내려오고 90° 가까이 열면 트레이(OvenTray)가 앞으로 나온다. 화면 미리보기 값이라 설치 판정에 쓰지 않는다
"""
import json
import re

import pytest

from tests.integration.test_product_models import MODELS, ROOT, bbox_mm, read_glb

PACKAGE = "LG-ovens-20-web-20261203-r2"
OVENS = ["MLJ39HW", "MLJ39KR", "MLJ39PR", "MLJ39ER", "MLJ32EWSO", "MLJ32PWSO", "MLJ32HWS", "MLJ32ERS", "MLJ32HRS", "MLJ32MRS",
         "MLJ39EWO", "MLJ39WW", "MLJ39EW", "ML39BW"]
NOT_ON_SALE = ["MZO38EBT", "MZ941CLCAT", "MZ385EBTA", "MZ385EBT1", "MZL94HBT", "MZ3217BGS"]
CATALOG = {p["sku"]: p for p in json.loads((ROOT / "data/catalog/products.json").read_text(encoding="utf-8"))["products"]}
LINEUP = json.loads((ROOT / "data/catalog/lineup.json").read_text(encoding="utf-8"))["models"]


@pytest.fixture(scope="module")
def index():
    return json.loads((MODELS / "index.json").read_text(encoding="utf-8"))["models"]


@pytest.mark.parametrize("sku", OVENS)
def test_oven_uses_the_handed_over_door_model(sku, index):
    e = index[sku]
    assert re.fullmatch(rf"{sku}-[0-9a-f]{{6}}\.glb", e["file"]), e["file"]
    assert e["rig"] == f"rigs/{sku}.json" and "variant" not in e
    gltf = read_glb(MODELS / e["file"])
    assert "EXT_meshopt_compression" in gltf["extensionsUsed"] and not gltf.get("animations")
    assert not {"finish", "glass"} & {m.get("name") for m in gltf["materials"]}
    spec = json.loads((MODELS / e["rig"]).read_text(encoding="utf-8"))
    assert spec["sku"] == sku and spec["hinges"] == {"OvenDoorHinge": {"min_deg": 0, "max_deg": 90}}
    names = {n.get("name") for n in gltf["nodes"]}
    assert "OvenDoorHinge" in names and "OvenTray" in names
    b = bbox_mm(gltf)
    assert {k: round(b[k]) for k in ("w", "h", "d")} == CATALOG[sku]["product_dims_mm"]
    handoff = json.loads((MODELS / "handoff.json").read_text(encoding="utf-8"))["models"][sku]
    assert handoff["package_id"] == PACKAGE
    assert LINEUP[sku]["family_id"].startswith(PACKAGE) and CATALOG[sku]["sale_status"] == "ACTIVE"


def test_new_oven_row_comes_from_its_product_page():
    p = CATALOG["MLJ32PWSO"]
    assert p["source_url"] == "https://www.lge.co.kr/product/microwaves-and-ovens/mlj32pwso"
    assert p["source_checked_at"] == p["sale_checked_at"] == p["price_checked_at"] == "2026-12-03"
    assert p["product_dims_mm"] == {"w": 527, "h": 394, "d": 480} and p["price_krw"] == 689000
    assert set(p["required_space_mm"].values()) == {None}


def test_ovens_not_on_sale_stay_out(index):
    for sku in NOT_ON_SALE:
        assert sku not in LINEUP and sku not in index and sku not in CATALOG, sku


def test_every_oven_has_the_door_controller():
    src = (ROOT / "apps/web/js/rigs/handoff.js").read_text(encoding="utf-8")
    assert 'from "./oven.js"' in src
    for sku in OVENS:
        assert re.search(rf"\b{sku}\b", src), sku
