"""냉장고 27개(LG-fridges-all-handoff-20261202)와 인덕션 10개 모델(HouseTwin-LG-Induction v01) 전달본으로 바꾼 것을 확인한다.

- 냉장고: 문 열리는 모델(-interactive)을 노드·경첩 그대로 두고 눌러 담는다. 모델마다 전달받은 컨트롤러를 붙인다
- 인덕션: 모델 하나를 여러 SKU가 같이 쓰고 variant(전체 SKU 코드)로 유리 색을 고른다
- 우리가 만든 모델로 대신하지 않는다. 카탈로그 값은 LGE.COM 제품 페이지에서 다시 확인한 것만 넣는다
"""
import json
import re

import pytest

from tests.integration.test_product_models import MODELS, ROOT, TOL_MM, bbox_mm, read_glb

FRIDGES = {
    "G646GBB341": "G646GBB341.AKOR", "M876GBB582": "M876GBB582.AKOR", "P606GBB092": "P606GBB092.CKOR",
    "A202S": "A202S.AKOR", "A202W": "A202W.AKOR", "B053S14": "B053S14.AKOR", "B053W14": "B053W14.AKOR",
    "B103S14": "B103S14.AKOR", "T876MEE1H1": "T876MEE1H1.CKOR", "D646GBB041": "D646GBB041.CKOR",
    "G646GBB031": "G646GBB031.AKOR", "G646GBB021": "G646GBB021.AKOR", "G646MEE021": "G646MEE021.AKOR",
    "D646MEE021": "D646MEE021.CKOR", "H876GBB111": "H876GBB111.CKOR", "Q405MEE131": "Q405MEE131.AKOR",
    "S836MDS002": "S836MDS002.CKOR", "T876MEE012": "T876MEE012.CKOR", "T876MQQ1H1": "T876MQQ1H1.CKOR",
    "H876GBB011": "H876GBB011.CKOR", "Q405MEE133": "Q405MEE133.AKOR", "D646SLL041": "D646SLL041.CKOR",
    "S834MEE111": "S834MEE111.CKOR", "M876GBB231": "M876GBB231.AKOR", "S836MEE022": "S836MEE022.CKOR",
    "M616GBB0M1": "M616GBB0M1.AKOR", "T873MEE111": "T873MEE111.CKOR",
}
FRIDGE_PACKAGE = "LG-fridges-all-handoff-20261202"
# 전달 안내서(HANDOFF-v01.md) 2·3번 표: 모델 파일 → SKU, 외형 w×d
INDUCTIONS = {
    "BEI3AN-E": (["BEI3ANHLE", "BEI3ANBLE", "BEI3ANPLE"], (580, 520)),
    "BEI3HK-E": (["BEI3HKHLE", "BEI3HKBLE", "BEI3HKSLE"], (580, 520)),
    "BEI3QK-OE": (["BEI3QKBLOE", "BEI3QKHLOE"], (580, 520)),
    "BEF3ANHL-E": (["BEF3ANHLE", "BEF3ANHLOE"], (580, 520)),
    "BEI3QH-E": (["BEI3QEBLOE", "BEI3QMBLOE", "BEI3HRBLE", "BEI3HSBLE"], (575, 515)),
    "BEI3AMBL-OE": (["BEI3AMBLOE"], (575, 515)),
    "BEI3ASML-OE": (["BEI3ASMLOE"], (575, 515)),
    "BEF3ASML-E": (["BEF3ASMLE", "BEF3ASMLOE"], (575, 515)),
    "BEI3AMB4-E": (["BEI3AMB4E"], (575, 515)),
    "BEF3AMB4-E": (["BEF3AMB4E"], (575, 515)),
}
INDUCTION_PACKAGE = "HouseTwin-LG-Induction-v01"
CATALOG = {p["sku"]: p for p in json.loads((ROOT / "data/catalog/products.json").read_text(encoding="utf-8"))["products"]}
_LINEUP_FILE = json.loads((ROOT / "data/catalog/lineup.json").read_text(encoding="utf-8"))
LINEUP = {**_LINEUP_FILE["models"], **_LINEUP_FILE["withdrawn"]}  # 새로 고르는 목록에서 뺀 모델도 저장된 집에서 쓰니 3D 자산은 같이 검사한다
ADAPTER = ROOT / "apps/web/js/rigs/handoff.js"


@pytest.fixture(scope="module")
def index():
    return json.loads((MODELS / "index.json").read_text(encoding="utf-8"))["models"]


@pytest.fixture(scope="module")
def handoff():
    return json.loads((MODELS / "handoff.json").read_text(encoding="utf-8"))["models"]


def test_all_bundle_fridges_are_on_sale_and_registered():
    """묶음의 27개 모두 2026-12-03 LGE.COM에서 판매 중이다. 감사에서 뺀 모델은 lineup.json의 withdrawn에 있다. 카탈로그에 없던 3개는 제품 페이지 값으로 넣었다."""
    for sku, full in FRIDGES.items():
        p = CATALOG[sku]
        assert p["sale_status"] == "ACTIVE" and p["price_krw"], sku
        assert p["source_url"].startswith("https://www.lge.co.kr/"), sku
        assert LINEUP[sku]["handoff_sku"] == full and LINEUP[sku]["family_id"].startswith(FRIDGE_PACKAGE), sku
    for sku in ("P606GBB092", "A202W", "T876MQQ1H1"):
        p = CATALOG[sku]
        assert p["source_checked_at"] == p["sale_checked_at"] == p["price_checked_at"] == "2026-12-03", sku
        assert p["product_dims_mm"] == {"P606GBB092": {"w": 914, "h": 1863, "d": 709}, "A202W": {"w": 600, "h": 1383, "d": 629},
                                        "T876MQQ1H1": {"w": 914, "h": 1787, "d": 918}}[sku]
        # 공식 자료에서 확인하지 않은 설치 값은 비워 둔다
        assert set(p["required_space_mm"].values()) == {None}, sku


@pytest.mark.parametrize("sku", sorted(FRIDGES))
def test_fridge_uses_the_handed_over_door_model(sku, index, handoff):
    e = index[sku]
    assert re.fullmatch(rf"{sku}-interactive-[0-9a-f]{{6}}\.glb", e["file"]), e["file"]
    assert e["rig"] == f"rigs/{sku}.json" and "variant" not in e
    gltf = read_glb(MODELS / e["file"])
    assert "EXT_meshopt_compression" in gltf["extensionsUsed"] and not gltf.get("animations")
    spec = json.loads((MODELS / e["rig"]).read_text(encoding="utf-8"))
    assert spec["sku"] == FRIDGES[sku]
    names = {n.get("name") for n in gltf["nodes"]}
    need = [*spec["hinges"], *spec.get("drawers", {}), *spec.get("auxiliaries", {})]
    assert not [n for n in need if n not in names], sku
    for h in spec["hinges"].values():
        assert 0 < h["max_deg"] <= 160
    b, dims = bbox_mm(gltf), CATALOG[sku]["product_dims_mm"]
    for k in ("w", "h", "d"):
        assert abs(b[k] - dims[k]) <= TOL_MM and abs(b[k] - e["bbox_mm"][k]) <= 1, f"{sku} {k}: {b[k]:.1f} / {dims[k]}"
    assert abs(b["y0"]) <= 1
    info = handoff[sku]
    assert info["package_id"] == FRIDGE_PACKAGE and info["handoff_sku"] == FRIDGES[sku] and info["y0_mm"] == 0
    assert (ROOT / "apps/web/img/products" / f"{sku}.webp").exists()


def test_every_fridge_rig_has_its_handed_over_controller():
    src = ADAPTER.read_text(encoding="utf-8")
    for sku in FRIDGES:
        assert re.search(rf"\b{sku}\b", src), f"{sku}: 컨트롤러 연결 없음"
    viewer = (ROOT / "apps/web/js/viewer.js").read_text(encoding="utf-8")
    assert 'from "./rigs/handoff.js"' in viewer


@pytest.mark.parametrize("model", sorted(INDUCTIONS))
def test_induction_uses_the_handed_over_model(model, index, handoff):
    skus, (w, d) = INDUCTIONS[model]
    files = {index[s]["file"] for s in skus}
    assert len(files) == 1, files
    file = files.pop()
    assert re.fullmatch(rf"{model}-[0-9a-f]{{6}}\.glb", file), file
    gltf = read_glb(MODELS / file)
    names = [v["name"] for v in gltf["extensions"]["KHR_materials_variants"]["variants"]]
    for s in skus:
        assert index[s]["variant"] == f"{s}.AKOR" and index[s]["variant"] in names, s
        assert index[s]["bbox_mm"] == {"w": w, "h": 59, "d": d}
        assert handoff[s]["package_id"] == INDUCTION_PACKAGE and handoff[s]["y0_mm"] == -55, s
        assert LINEUP[s]["handoff_sku"] == f"{s}.AKOR", s
    b = bbox_mm(gltf)
    assert abs(b["w"] - w) <= 1 and abs(b["d"] - d) <= 1 and abs(b["h"] - 59) <= 1 and abs(b["y0"] + 55) <= 1


def test_old_glbs_still_used_by_other_skus_are_kept(index):
    """안내서 4번 표: BEF3AN-b23은 BEF3ANBLE·ANSLE가, BEI3A-framed-b19는 BEI3ASB4E가 계속 쓴다."""
    assert index["BEF3ANBLE"]["file"] == "BEF3AN-b23-c113df.glb"
    assert index["BEI3ASB4E"]["file"] == "BEI3A-framed-b19-5720fd.glb"
    assert index["G646SVV031"]["file"] == "G646-team-r1-54b4c2.glb"  # 묶음에 없는 다른 색이 쓴다
    for gone in ("BEI3HK-batch07-5989a1.glb", "BEI3QK-team-r1-335922.glb", "BEF3A-team-r1-5f524b.glb", "D646-team-r1-527dff.glb",
                 "BEI3QE-QM-b25-5d7e14.glb", "G646GBB341-interactive-a6510a.glb"):
        assert not (MODELS / gone).exists(), gone


# 식기세척기 21개(LG-dishwashers-21-web-20261203): 문·래크가 움직이는 모델(-interactive)과 문 내리기·래크 빼기만 옮긴다.
# 전달본의 설치 판정·현장 입력 화면은 넣지 않는다 (지예 결정, 판정은 우리 fit-rules 그대로)
DISHWASHERS = ["DEE6BGE", "DEE6EWE", "DUB61TBE", "DUE1BGL1E", "DUE1BGLE", "DUE4BGE", "DUE4BGL1E", "DUE5BGE", "DUE5BGHE", "DUE5BGL1E",
               "DUE5BGL2E", "DUE5MBL2E", "DUE6BGE", "DUE6BGL1E", "DUE6BGL2E", "DUE6BGL3E", "DUE6BGLE", "DUE6EWL2E", "DUE6GLE", "DUE6GLHE",
               "DUE6PFL3E"]
DISH_PACKAGE = "LG-dishwashers-21-web-20261203"


@pytest.mark.parametrize("sku", DISHWASHERS)
def test_dishwasher_uses_the_handed_over_door_model(sku, index, handoff):
    e = index[sku]
    assert re.fullmatch(rf"{sku}-interactive-[0-9a-f]{{6}}\.glb", e["file"]), e["file"]
    assert e["rig"] == f"rigs/{sku}.json" and "variant" not in e
    gltf = read_glb(MODELS / e["file"])
    assert "EXT_meshopt_compression" in gltf["extensionsUsed"] and not gltf.get("animations")
    assert "finish" not in {m.get("name") for m in gltf["materials"]}  # 전달본 색을 화면이 덮어쓰지 않게
    spec = json.loads((MODELS / e["rig"]).read_text(encoding="utf-8"))
    assert spec["sku"] == f"{sku}.AKOR" and spec["hinges"] == {"DoorHinge": {"min_deg": 0, "max_deg": 90}}
    assert spec["rack_unlock_deg"] == 85 and {"Rack_lower", "Rack_upper"} <= set(spec["drawers"])
    names = {n.get("name") for n in gltf["nodes"]}
    assert not [n for n in [*spec["hinges"], *spec["drawers"]] if n not in names], sku
    b = bbox_mm(gltf)
    assert {k: round(b[k]) for k in ("w", "h", "d")} == CATALOG[sku]["product_dims_mm"] == {"w": 598, "h": 815, "d": 567}
    assert abs(b["y0"]) <= 1
    assert handoff[sku]["package_id"] == DISH_PACKAGE and handoff[sku]["handoff_sku"] == f"{sku}.AKOR"
    assert LINEUP[sku]["family_id"] == f"{DISH_PACKAGE}:{spec['geometry_group']}" and CATALOG[sku]["sale_status"] == "ACTIVE"


def test_every_dishwasher_has_the_door_controller():
    src = ADAPTER.read_text(encoding="utf-8")
    assert 'from "./dishwasher.js"' in src
    for sku in DISHWASHERS:
        assert re.search(rf"\b{sku}\b", src), sku


def test_old_dishwasher_glbs_only_kept_when_still_used(index):
    """목록에 남은 다른 식기세척기(DUE6BG·DFE 등)가 쓰는 옛 모델은 둔다."""
    used = {e["file"] for e in index.values()}
    for gone in ("DUE6-150-407298.glb", "DUB61-b33-578ec2.glb", "DUE5-14-b31-2305b4.glb", "DUE6-L3-b25-596f86.glb"):
        assert gone not in used and not (MODELS / gone).exists(), gone
    assert index["DUE6BG"]["file"] == "DUE6Legacy-batch12-439c3b.glb" and (MODELS / index["DUE6BG"]["file"]).exists()
