"""세탁기·건조기 4개 전달본(HouseTwin-LG-laundry R2 + R3 변경분, 2026-12-03)으로 바꾼 것을 확인한다.

- 문 열리는 모델(web/<모델>-interactive.glb)을 노드·경첩 그대로 두고 클립만 빼서 눌러 담는다
- 문은 왼쪽 경첩(DoorHinge)에서 Y축으로 돈다. 각도는 전달본이 "시각화 추정"이라 밝힌 값이라 설치 판정에 쓰지 않는다
- 전달본의 세트 구매·직렬 키트·현장 입력 화면은 넣지 않는다 (지예 결정). RG20GN은 LGE.COM이 정보만 제공해서 뺀다
"""
import json
import re

import pytest

from tests.integration.test_product_models import MODELS, ROOT, bbox_mm, read_glb

PACKAGE = "HouseTwin-LG-laundry-web-20261203"
# SKU: (전체 판매 코드, 형상 그룹, 문 각도)
LAUNDRY = {
    "FX25GAR": ("FX25GAR.AKOR2", "LW-FX25", 115),
    "FX25EAR": ("FX25EAR.AKOR2", "LW-FX25", 115),
    "RD20ENER": ("RD20ENER.AKOR", "LD-RD20ENER-824", 120),
    "FG24EN": ("FG24EN.AKOR2", "LW-FG24EN", 140),
}
CATALOG = {p["sku"]: p for p in json.loads((ROOT / "data/catalog/products.json").read_text(encoding="utf-8"))["products"]}
LINEUP = json.loads((ROOT / "data/catalog/lineup.json").read_text(encoding="utf-8"))["models"]
ADAPTER = ROOT / "apps/web/js/rigs/handoff.js"


@pytest.fixture(scope="module")
def index():
    return json.loads((MODELS / "index.json").read_text(encoding="utf-8"))["models"]


@pytest.fixture(scope="module")
def handoff():
    return json.loads((MODELS / "handoff.json").read_text(encoding="utf-8"))["models"]


@pytest.mark.parametrize("sku", sorted(LAUNDRY))
def test_laundry_uses_the_handed_over_door_model(sku, index, handoff):
    full, group, deg = LAUNDRY[sku]
    e = index[sku]
    assert re.fullmatch(rf"{sku}-interactive-[0-9a-f]{{6}}\.glb", e["file"]), e["file"]
    assert e["rig"] == f"rigs/{sku}.json" and "variant" not in e
    gltf = read_glb(MODELS / e["file"])
    assert "EXT_meshopt_compression" in gltf["extensionsUsed"] and not gltf.get("animations")
    assert "finish" not in {m.get("name") for m in gltf["materials"]}  # 전달본 색을 화면이 덮어쓰지 않게
    spec = json.loads((MODELS / e["rig"]).read_text(encoding="utf-8"))
    assert spec["sku"] == full and spec["geometry_group"] == group
    assert spec["hinges"] == {"DoorHinge": {"min_deg": 0, "max_deg": deg}} and spec["axis"] == "-Y"
    assert "DoorHinge" in {n.get("name") for n in gltf["nodes"]}
    b, dims = bbox_mm(gltf), CATALOG[sku]["product_dims_mm"]
    for k in ("w", "h", "d"):
        assert abs(b[k] - dims[k]) <= 1 and abs(b[k] - e["bbox_mm"][k]) <= 1, f"{sku} {k}: {b[k]:.1f} / {dims[k]}"
    assert abs(b["y0"]) <= 1
    info = handoff[sku]
    assert info["package_id"] == PACKAGE and info["handoff_sku"] == full and info["y0_mm"] == 0
    assert LINEUP[sku]["family_id"] == f"{PACKAGE}:{group}" and LINEUP[sku]["handoff_sku"] == full
    assert CATALOG[sku]["sale_status"] == "ACTIVE" and (ROOT / "apps/web/img/products" / f"{sku}.webp").exists()


def test_fg24en_is_newly_listed_with_todays_lgecom_values():
    """FG24EN은 카탈로그에만 있고 3D 모델이 없어 목록에 없었다. 2026-12-03 제품 페이지(FG24EN.AKOR2) 값으로 올린다."""
    p = CATALOG["FG24EN"]
    assert p["source_url"] == "https://www.lge.co.kr/product/washing-machines/fg24en-akor2"
    assert p["sale_checked_at"] == p["price_checked_at"] == "2026-12-03" and p["price_krw"] == 1900000
    assert p["product_dims_mm"] == {"w": 700, "h": 990, "d": 830}


def test_info_only_dryer_is_not_listed(index):
    """RG20GN.AKOR는 LGE.COM에서 제품 정보만 보여 준다. 단품으로 살 수 없어 목록·모델에 넣지 않는다."""
    assert "RG20GN" not in LINEUP and "RG20GN" not in index


def test_every_laundry_model_has_the_door_controller():
    src = ADAPTER.read_text(encoding="utf-8")
    assert 'from "./laundry.js"' in src
    for sku in LAUNDRY:
        assert re.search(rf"\b{sku}\b", src), sku
    sw = (ROOT / "apps/web/sw.js").read_text(encoding="utf-8")
    assert '"./js/rigs/laundry.js"' in sw


def test_old_laundry_glbs_kept_for_other_colors(index):
    """같은 옛 모델을 쓰던 다른 색(FX25ENR·FX25GNR·FX25WSQR, RD20GNGR·RD20WNR)은 그대로 둔다."""
    for sku in ("FX25ENR", "FX25GNR", "FX25WSQR"):
        assert index[sku]["file"] == "FX25-b27-43ecbf.glb"
    for sku in ("RD20GNGR", "RD20WNR"):
        assert index[sku]["file"] == "RD20-b26-fc524b.glb"
    assert (MODELS / "FX25-b27-43ecbf.glb").exists() and (MODELS / "RD20-b26-fc524b.glb").exists()
