"""제품 3D 모델(apps/web/models/products/*.glb)이 카탈로그 치수와 맞는지 확인한다.

지금 화면은 판매 확인된 전달본 474 SKU를 쓴다. 기존 묶음과 2026-12-07 첨부 80개를 정규 SKU로 연결한다.
치수는 카탈로그(LGE.COM) 값이고, 세부 모양과 색은 사진을 보고 맞춘 화면용 표현이다.
"""
import json
import struct
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "apps/web/models/products"
CATALOG = json.loads((ROOT / "data/catalog/products.json").read_text(encoding="utf-8"))["products"]
TOL_MM = 3


def read_glb(path: Path) -> dict:
    data = path.read_bytes()
    magic, _version, _length = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF"
    chunk_len, chunk_type = struct.unpack_from("<I4s", data, 12)
    assert chunk_type == b"JSON"
    return json.loads(data[20:20 + chunk_len])


def _mat(node: dict) -> list[list[float]]:
    """노드 변형(TRS 또는 matrix) → 4x4 행렬"""
    if "matrix" in node:
        m = node["matrix"]
        return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    sx, sy, sz = node.get("scale", [1, 1, 1])
    tx, ty, tz = node.get("translation", [0, 0, 0])
    r = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    return [[r[0][0] * sx, r[0][1] * sy, r[0][2] * sz, tx], [r[1][0] * sx, r[1][1] * sy, r[1][2] * sz, ty],
            [r[2][0] * sx, r[2][1] * sy, r[2][2] * sz, tz], [0, 0, 0, 1]]


def _mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def bbox_mm(gltf: dict) -> dict:
    """닫힌 모습(문이 열리는 모델은 경첩 0°) 그대로의 외형. 부모 노드 변형까지 곱한다"""
    lo, hi = [1e9] * 3, [-1e9] * 3
    eye = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    roots = gltf["scenes"][gltf.get("scene", 0)]["nodes"]
    stack = [(i, eye) for i in roots]
    while stack:
        i, parent = stack.pop()
        node = gltf["nodes"][i]
        m = _mul(parent, _mat(node))
        stack += [(c, m) for c in node.get("children", [])]
        if "mesh" not in node:
            continue
        for prim in gltf["meshes"][node["mesh"]]["primitives"]:
            acc = gltf["accessors"][prim["attributes"]["POSITION"]]
            for cx in (acc["min"][0], acc["max"][0]):
                for cy in (acc["min"][1], acc["max"][1]):
                    for cz in (acc["min"][2], acc["max"][2]):
                        v = [sum(m[r][k] * q for k, q in enumerate((cx, cy, cz, 1))) for r in range(3)]
                        lo = [min(a, b) for a, b in zip(lo, v)]
                        hi = [max(a, b) for a, b in zip(hi, v)]
    # glTF Y-up: x = 폭, y = 높이, z = 깊이
    return {"w": (hi[0] - lo[0]) * 1000, "h": (hi[1] - lo[1]) * 1000, "d": (hi[2] - lo[2]) * 1000,
            "y0": lo[1] * 1000, "cx": (hi[0] + lo[0]) * 500, "cz": (hi[2] + lo[2]) * 500}


_LINEUP_FILE = json.loads((ROOT / "data/catalog/lineup.json").read_text(encoding="utf-8"))
LINEUP = {**_LINEUP_FILE["models"], **_LINEUP_FILE["withdrawn"]}  # 새로 고르는 목록에서 뺀 모델도 저장된 집에서 쓰니 3D 자산은 같이 검사한다
SHOWN = [p for p in CATALOG if p["sku"] in LINEUP]  # 화면에 내놓는 모델과 감사에서 뺀 모델. 직접 만든 모델은 archive/own-models-2026-11-24에 따로 둔다
MAX_TOTAL_MB = 210  # 묶음 원본은 1.5 GB다. 저장소에는 줄인 것만 둔다. 문 열리는 냉장고 27개(약 55 MB)·식기세척기 21개(약 22 MB)·김치냉장고 20개(약 33 MB)·광파오븐 14개(약 27 MB)는 부품을 합치지 않아 크다
MAX_UPLOADED_MB = 10  # 첨부 80 SKU/50 GLB를 형상·색상·재질 축소 없이 추가한 별도 예산
MAX_LAUNDRY_MB = 55  # R6의 실제 56모델·두 문 구조를 유지한 추가 스트리밍 자산
OWNED_ONLY = {'RG20GN'}  # LGE.COM 정보전용, 보유품 모델은 쓰되 구매 라인업에는 넣지 않는다


@pytest.fixture(scope="module")
def index():
    return json.loads((MODELS / "index.json").read_text(encoding="utf-8"))


def handoff() -> dict:
    """전달받은 모델 묶음에서 가져온 제품. 색이 모델에 들어 있고 원점은 전달본 기준이다."""
    return json.loads((MODELS / "handoff.json").read_text(encoding="utf-8"))["models"]


def companions() -> dict:
    return json.loads((MODELS / "companions.json").read_text(encoding="utf-8"))["models"]


def test_index_lists_exactly_the_lineup(index):
    r7=json.loads((ROOT/'data/models/laundry-r7-2026-12-09.json').read_text(encoding='utf-8'))
    assert set(index["models"]) == set(LINEUP) | OWNED_ONLY | set(r7['retired_from_new_selection'])
    assert set(LINEUP) == {p["sku"] for p in SHOWN}
    assert all(p['options'].get('purchase_eligible') == 'false' for p in CATALOG if p['sku'] in OWNED_ONLY)
    used = {e["file"] for e in index["models"].values()} | {c["file"] for c in companions().values()}
    assert {f.name for f in MODELS.glob("*.glb")} == used
    assert all(e["layout"] == "handoff" for e in index["models"].values())
    manifest = json.loads((ROOT / "data/models/uploaded-appliances-2026-12-07.json").read_text(encoding="utf-8"))
    added = {f["output_file"] for f in manifest["files"]}
    total = sum(f.stat().st_size for f in MODELS.glob("*.glb"))
    incoming = sum((MODELS / f).stat().st_size for f in added)
    laundry = json.loads((ROOT / 'data/models/laundry-r6-2026-12-08.json').read_text(encoding='utf-8'))
    def r6_file(name):return MODELS/name if (MODELS/name).exists() else ROOT/r7['archive']/name
    new_laundry = sum(r6_file(x['file']).stat().st_size for x in laundry['added_files'])
    archived = sum((ROOT / laundry['archive'] / x['file']).stat().st_size for x in laundry['archived_files'])
    replaced=sum(x['bytes'] for x in r7['archived_files'])
    r7_ids={s for s,old in r7['previous_metadata']['index'].items() if old['file']!=index['models'][s]['file']}
    new_r7=sum((MODELS/index['models'][s]['file']).stat().st_size for s in r7_ids)
    r6_total=total-new_r7+replaced
    assert r6_total - incoming - new_laundry < MAX_TOTAL_MB * 1e6
    assert incoming < MAX_UPLOADED_MB * 1e6
    assert new_laundry < MAX_LAUNDRY_MB * 1e6
    assert total < (MAX_TOTAL_MB + MAX_UPLOADED_MB + MAX_LAUNDRY_MB) * 1e6
    assert incoming == manifest["budget"]["new_files_bytes"]
    assert r6_total + archived - new_laundry - incoming == manifest["budget"]["retained_bytes"]
    assert r6_total + archived - new_laundry == manifest["budget"]["active_bytes"]
    assert r6_total == laundry['budget']['active_bytes']
    assert total == r7['budget']['active_bytes']


def test_lineup_is_only_what_lge_sells_now():
    """LGE.COM에서 지금 팔지 않는 모델(단종·비매품·출시 전)은 내놓지 않는다."""
    assert len(SHOWN) >= 400
    for p in SHOWN:
        assert p["sale_status"] in ("ACTIVE", "SOLD_OUT"), p["sku"]
        assert p["source_url"] and p["sale_checked_at"], p["sku"]


def test_colours_of_one_model_share_a_file(index):
    """색만 다른 모델은 파일 하나를 같이 쓰고, 파일 안의 색 이름(묶음 SKU)으로 고른다."""
    by_file = {}
    saved_handoff=handoff()
    def code(sku):return LINEUP.get(sku,saved_handoff.get(sku,{})).get('handoff_sku',sku)
    for sku, e in index["models"].items():
        by_file.setdefault(e["file"], []).append(sku)
    assert len(by_file) < len(index["models"]) / 1.5
    for file, skus in by_file.items():
        gltf = read_glb(MODELS / file)
        names = [v["name"] for v in gltf.get("extensions", {}).get("KHR_materials_variants", {}).get("variants", [])]
        for sku in skus:
            variant = index["models"][sku].get("variant")
            if variant:
                assert variant == code(sku) and variant in names, sku
        # 새 전달본으로 옮겨 간 모델의 색은 옛 파일에 남아 있어도 된다 (그 모델은 새 파일을 쓴다)
        moved = {code(s) for s, e in index["models"].items() if e["file"] != file}
        assert set(names) <= {code(s) for s in skus} | moved, f"{file}: 내놓지 않는 색이 남아 있다"
        if len({index["models"][s].get("variant") for s in skus}) == 1:
            assert len(skus) == 1 or not names, f"{file}: 색 구분이 없다"


@pytest.mark.parametrize("prod", SHOWN, ids=[p["sku"] for p in SHOWN])
def test_model_matches_catalog_dims(prod, index):
    entry = index["models"][prod["sku"]]
    gltf = read_glb(MODELS / entry["file"])
    assert "EXT_meshopt_compression" in gltf.get("extensionsUsed", []), "눌러 담지 않은 모델"
    b = bbox_mm(gltf)
    info = handoff()[prod["sku"]]
    for k in ("w", "h", "d"):
        assert abs(b[k] - entry["bbox_mm"][k]) <= 1
    if "size_note" not in info:  # 묶음이 손잡이·받침까지 넣어 스펙 표보다 크게 만든 모델은 적어 두고 그대로 쓴다
        dims = prod["product_dims_mm"]
        for k in ("w", "h", "d"):
            assert abs(b[k] - dims[k]) <= TOL_MM, f"{prod['sku']} {k}: 모델 {b[k]:.1f} / 카탈로그 {dims[k]}"
    # 가운데가 원점: 화면에서 center_xz에 그대로 놓는다. 높이 기준은 전달본 그대로 (handoff.json y0_mm)
    assert abs(b["y0"] - info["y0_mm"]) <= 1 and abs(b["cx"]) <= TOL_MM and abs(b["cz"]) <= TOL_MM


def test_handoff_models_keep_their_datum_and_colour():
    """전달본 모델: 빌트인 인덕션은 상판에 닿는 면이 0이라 몸통이 상판 아래로 들어간다. 나머지는 바닥(놓는 면)이 0이다."""
    models = handoff()
    retired = json.loads((ROOT / "data/models/laundry-r7-2026-12-09.json").read_text(encoding="utf-8"))["retired_from_new_selection"]
    assert set(models) == set(LINEUP) | OWNED_ONLY | set(retired)
    by_sku = {p["sku"]: p for p in CATALOG}
    reviewed = {s: info for s, info in models.items() if info.get("model_review")}
    index = json.loads((MODELS / "index.json").read_text(encoding="utf-8"))["models"]
    differing = {sku for sku, entry in index.items()
                 if any(abs(entry["bbox_mm"][axis] - by_sku[sku]["product_dims_mm"][axis]) > TOL_MM
                        for axis in ("w", "h", "d") if by_sku[sku]["product_dims_mm"][axis] is not None)}
    assert set(reviewed) == differing, "크기 메모만 있고 실제 판정에는 연결되지 않은 모델이 없어야 한다"
    for sku, info in reviewed.items():
        review = info["model_review"]
        assert info["size_note"] and review["state"] == "check"
        assert review["source_url"] == by_sku[sku]["source_url"]
        assert review["official_dims_mm"] == by_sku[sku]["product_dims_mm"]
        assert len(review["raw_sha256"]) == 64
        for axis in ("w", "h", "d"):
            assert review["delta_mm"][axis] == pytest.approx(review["model_bbox_mm"][axis] - review["official_dims_mm"][axis], abs=.01)
        assert max(abs(v) for v in review["delta_mm"].values()) > 10
    for sku, info in models.items():
        names = {m["name"] for m in read_glb(MODELS / json.loads((MODELS / "index.json").read_text(encoding="utf-8"))["models"][sku]["file"])["materials"]}
        assert not names & {"finish", "glass"}, f"{sku}: 화면이 덧칠하는 재질 이름과 겹친다"
        if "counter" in (info["datum"] or ""):
            assert -60 <= info["y0_mm"] <= -50 and by_sku[sku]["category"] == "cooktop", sku
        else:
            assert info["y0_mm"] == 0, sku
        assert (ROOT / "apps/web/img/products" / f"{sku}.webp").exists()


def test_water_purifier_tap_comes_with_the_body(index):
    """빌트인 정수기는 하부장 본체와 상판 출수구가 같이 놓인다."""
    comps = companions()
    assert comps and all(by["category"] == "water_purifier" for by in CATALOG if by["sku"] in comps)
    for sku, c in comps.items():
        assert sku in index["models"] and (MODELS / c["file"]).exists() and len(c["offset_m"]) == 3


def test_own_models_are_kept_aside_not_deleted():
    """직접 만든 모델과 사진은 지우지 않고 따로 둔다. 되돌리는 방법은 그 폴더의 README."""
    kept = ROOT / "archive/own-models-2026-11-24"
    assert (kept / "README.md").exists()
    assert len(list((kept / "models/products").glob("*.glb"))) == 294
    assert len(list((kept / "img/products").glob("*.webp"))) == 1119
    old = json.loads((kept / "models/products/index.json").read_text(encoding="utf-8"))["models"]
    assert len(old) == 1150


def test_rigged_models_keep_their_moving_parts(index):
    """문이 열리는 모델(index.json의 rig): 경첩·서랍·노크온 부품 이름이 GLB에 그대로 있고, 닫힌 모습이 카탈로그 치수다.
    문 각도 상한은 전달본 값 그대로다 (공식 110°·135°, 공식 값이 없는 문은 임시 상한). 자세한 확인은 test_fridge_induction_handoff.py"""
    rigged = {sku: e for sku, e in index["models"].items() if e.get("rig")}
    assert "G646GBB341" in rigged and "DUE6BGE" in rigged and "FX25GAR" in rigged and len(rigged) == 138  # 기존 가전82 + 세탁R6 실제56모델
    for sku, e in rigged.items():
        spec = json.loads((MODELS / e["rig"]).read_text(encoding="utf-8"))
        names = {n.get("name") for n in read_glb(MODELS / e["file"])["nodes"]}
        need = [*spec["hinges"], *spec.get("drawers", {})]
        if "knockon" in spec and "pane" in spec["knockon"]:
            need += [spec["knockon"]["pane"], spec["knockon"]["light_mesh"]]
        if "node" in spec.get("mullion", {}):
            need.append(spec["mullion"]["node"])
        assert not [n for n in need if n not in names], sku
        for h in spec["hinges"].values():
            assert h.get("min_deg", 0) == 0 < h["max_deg"] <= 160, sku
