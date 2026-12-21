"""기존 R2 네 모델의 치수·문·판매값이 R7 이관 후에도 보존되는지 확인한다.

R6는 56개 interactive 모델과 명시적 exact-pair 적층을 추가한다.
RG20GN은 신규 구매에서 제외하되 명시한 보유품 모델로는 제공한다.
문 각도는 시각화 추정으로 남으며 설치 근거로 올리지 않는다.
"""
import json
import re

import pytest

from tests.integration.test_product_models import MODELS, ROOT, bbox_mm, read_glb

PACKAGE = "LG-Laundry-R7-56-Web"
# SKU: (전체 판매 코드, 형상 그룹, 문 각도)
LAUNDRY = {
    "FX25GAR": ("FX25GAR.AKOR2", "LW-FX25", 115),
    "FX25EAR": ("FX25EAR.AKOR2", "LW-FX25", 115),
    "RD20ENER": ("RD20ENER.AKOR", "LD-RD20ENER-824", 120),
    "FG24EN": ("FG24EN.AKOR2", "LW-FG24EN", 140),
}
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
    assert spec["hinges"] == {"DoorHinge": {"min_deg": 0, "max_deg": deg, "official_max_deg": None}} and spec["axis"] == "-Y"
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
    """정보 전용 RG20GN은 새 구매에서 제외하되 명시한 기존 보유품의 모델은 제공한다."""
    assert "RG20GN" not in LINEUP and "RG20GN" in index
    assert CATALOG["RG20GN"]["options"]["purchase_eligible"] == "false"
    assert CATALOG["RG20GN"]["sale_status"] == "ACTIVE"  # 공식 상태 자체를 단종·비매품으로 바꾸지 않는다.


def test_every_laundry_model_has_the_door_controller():
    import subprocess
    src = ADAPTER.read_text(encoding="utf-8")
    assert 'from "./laundry.js"' in src
    # literal 배열/공통 SKU export 어느 쪽도 실제 factory가 연결되어야 한다.
    # 브라우저의 importmap과 동일하게 저장소에 포함된 three를 사용한다(외부 설치 없음).
    loader=f'export async function resolve(s,c,next) {{ if(s==="three") return {{url:{json.dumps((ROOT/"apps/web/vendor/three/three.module.min.js").as_uri())},shortCircuit:true}}; return next(s,c); }}'
    script = f'import {{ register }} from "node:module"; register("data:text/javascript,"+encodeURIComponent({json.dumps(loader)}),import.meta.url); const {{ RIG_MAKERS }}=await import({json.dumps(ADAPTER.as_uri())}); for (const s of {json.dumps(list(LAUNDRY))}) if (typeof RIG_MAKERS[s] !== "function") throw Error(s);'
    subprocess.run(["node", "--input-type=module", "-e", script], check=True, capture_output=True, timeout=20)
    sw = (ROOT / "apps/web/sw.js").read_text(encoding="utf-8")
    assert '"./js/rigs/laundry.js"' in sw


def test_old_laundry_glbs_kept_for_other_colors(index):
    """R6 밖 기존 FX색상은 보존하고, R6에 포함된 RD색상은 각 모델의 실제 interactive로 바꾼다."""
    for sku in ("FX25ENR", "FX25GNR", "FX25WSQR"):
        assert index[sku]["file"] == "FX25-b27-43ecbf.glb"
    for sku in ("RD20GNGR", "RD20WNR"):
        assert re.fullmatch(rf"{sku}-interactive-[0-9a-f]{{6}}\.glb",index[sku]["file"])
        spec=json.loads((MODELS/index[sku]["rig"]).read_text(encoding="utf8"))
        assert spec["sku"].split(".")[0]==sku
    assert (MODELS / "FX25-b27-43ecbf.glb").exists()
    manifest=json.loads((ROOT/'data/models/laundry-r6-2026-12-08.json').read_text(encoding='utf-8'))
    archived=next(x for x in manifest['archived_files'] if x['file']=='RD20-b26-fc524b.glb')
    previous=ROOT/manifest['archive']/archived['file']
    import hashlib
    assert hashlib.sha256(previous.read_bytes()).hexdigest()==archived['sha256']
