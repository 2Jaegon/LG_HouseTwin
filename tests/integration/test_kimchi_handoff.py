"""김치냉장고 20개(LG-fridges-and-kimchi-47-handoff-20261203)를 전달본 모델로 바꾼 것을 확인한다.

- 문·뚜껑·서랍이 움직이는 모델(-interactive)을 노드·클립 그대로 두고 눌러 담는다. 김치냉장고 컨트롤러는 GLB 클립(<노드>_open)으로 움직인다
- 같은 묶음의 냉장고 27개는 지난번 전달본 그대로 둔다 (이번 요청은 김치냉장고만)
- 목록에 없던 6개는 2026-12-03 LGE.COM에서 판매 중을 확인하고 올린다
"""
import json
import re

import pytest

from tests.integration.test_product_models import MODELS, ROOT, bbox_mm, read_glb

PACKAGE = "LG-fridges-and-kimchi-47-handoff-20261203"
KIMCHI = ["K135LW123", "K220S111", "K225MB131", "Z135MEE123", "Z225MEE151", "Z330MEEF11", "Z386GBB221", "Z386GBB281", "Z386GQQ261",
          "Z386MEE241", "Z386MQQ221", "Z386SLL261", "Z386SLL281", "Z386SVV261", "Z386SVV281", "Z484GBB172", "Z484GBB173", "Z490MPSF11",
          "Z495GBB261", "Z495GBB271"]
RELISTED = ["K135LW123", "K220S111", "K225MB131", "Z135MEE123", "Z225MEE151", "Z490MPSF11"]
CATALOG = {p["sku"]: p for p in json.loads((ROOT / "data/catalog/products.json").read_text(encoding="utf-8"))["products"]}
_LINEUP_FILE = json.loads((ROOT / "data/catalog/lineup.json").read_text(encoding="utf-8"))
LINEUP = {**_LINEUP_FILE["models"], **_LINEUP_FILE["withdrawn"]}  # 새로 고르는 목록에서 뺀 모델도 저장된 집에서 쓰니 3D 자산은 같이 검사한다
ADAPTER = ROOT / "apps/web/js/rigs/handoff.js"


@pytest.fixture(scope="module")
def index():
    return json.loads((MODELS / "index.json").read_text(encoding="utf-8"))["models"]


@pytest.mark.parametrize("sku", KIMCHI)
def test_kimchi_uses_the_handed_over_moving_model(sku, index):
    e = index[sku]
    assert re.fullmatch(rf"{sku}-interactive-[0-9a-f]{{6}}\.glb", e["file"]), e["file"]
    assert e["rig"] == f"rigs/{sku}.json" and "variant" not in e
    gltf = read_glb(MODELS / e["file"])
    assert "EXT_meshopt_compression" in gltf["extensionsUsed"]
    spec = json.loads((MODELS / e["rig"]).read_text(encoding="utf-8"))
    assert spec["sku"] == f"{sku}.AKOR"
    clips = {a["name"] for a in gltf["animations"]}
    names = {n.get("name") for n in gltf["nodes"]}
    for node in spec["nodes"]:
        assert node in names and f"{node}_open" in clips, f"{sku}: {node}"
    # 화면이 읽는 문 목록: 회전하는 것만 hinges, 상한은 전달본 값
    rot = {n for n, v in spec["nodes"].items() if v["kind"] == "rotation"}
    assert set(spec["hinges"]) == rot and all(0 < h["max_deg"] <= 160 for h in spec["hinges"].values())
    b, dims = bbox_mm(gltf), CATALOG[sku]["product_dims_mm"]
    for k in ("w", "h", "d"):
        assert abs(b[k] - dims[k]) <= 2, f"{sku} {k}: {b[k]:.1f} / {dims[k]}"
    assert abs(b["y0"]) <= 1
    handoff = json.loads((MODELS / "handoff.json").read_text(encoding="utf-8"))["models"][sku]
    assert handoff["package_id"] == PACKAGE and handoff["handoff_sku"] == f"{sku}.AKOR"
    assert LINEUP[sku]["family_id"].startswith(PACKAGE) and LINEUP[sku]["handoff_sku"] == f"{sku}.AKOR"
    assert (ROOT / "apps/web/img/products" / f"{sku}.webp").exists()


def test_relisted_kimchi_are_on_sale():
    for sku in RELISTED:
        p = CATALOG[sku]
        assert p["sale_status"] == "ACTIVE" and p["price_krw"] and p["sale_checked_at"] == "2026-12-03", sku


def test_every_kimchi_has_the_clip_controller():
    src = ADAPTER.read_text(encoding="utf-8")
    assert 'from "./kimchi.js"' in src
    for sku in KIMCHI:
        assert re.search(rf"\b{sku}\b", src), sku
    viewer = (ROOT / "apps/web/js/viewer.js").read_text(encoding="utf-8")
    assert "clips:" in viewer  # 컨트롤러가 GLB 클립을 받는다


def test_old_kimchi_glbs_kept_only_when_still_used(index):
    used = {e["file"] for e in index.values()}
    # 목록의 다른 김치냉장고(Z386MEE221 등)가 쓰는 옛 모델은 남긴다
    assert index["Z386MEE221"]["file"] in used and (MODELS / index["Z386MEE221"]["file"]).exists()
    # 이 20개만 쓰던 옛 모델은 지웠다
    assert not (MODELS / "Z386-b35-52ce76.glb").exists() and "Z386-b35-52ce76.glb" not in used
    assert index["Z495GBB212"]["file"] == "Z495-b37-31bc04.glb"  # 다른 색 Z495가 계속 쓴다
