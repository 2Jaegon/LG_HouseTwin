"""상세 가구(furniture2) 특징표 만들기 (docs/hauni-furniture-style/PLAN.md).

    uv run python tools/furniture/style_traits.py           # data/furniture_style/furniture2_traits.json 쓰기
    uv run python tools/furniture/style_traits.py --check   # 지금 파일이 카탈로그·GLB와 같은지 (다르면 1)

모델마다 GLB를 열어 재질별 겉넓이·평균색과 부품 이름을 재고, recommender/furniture_traits.py 규칙으로
재질·색 계열·톤·형태·스타일 태그를 적는다. 사진 분위기는 쓰지 않는다.
GLB가 없거나 열리지 않거나 서버가 놓지 못하는 모델은 후보에서 빼고 이유를 적는다.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "services" / "recommender"), str(ROOT / "services" / "core")]
from recommender import furniture_traits as ft  # noqa: E402

F2 = ROOT / "apps" / "web" / "models" / "furniture2"
OUT = ROOT / "data" / "furniture_style" / "furniture2_traits.json"
ADDED_COMMIT = "33cdc351"  # v2 묶음과 거실 참고 48개를 저장소에 넣은 커밋 (docs/furniture-v2.md)

_CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
_NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def _glb(path: Path) -> tuple[dict, bytes]:
    b = path.read_bytes()
    if b[:4] != b"glTF":
        raise ValueError("GLB가 아님")
    clen, _ = struct.unpack_from("<II", b, 12)
    j = json.loads(b[20:20 + clen])
    off = 20 + clen
    blen, _ = struct.unpack_from("<II", b, off)
    return j, b[off + 8:off + 8 + blen]


def _acc(j: dict, bin_: bytes, i: int) -> np.ndarray:
    a = j["accessors"][i]
    bv = j["bufferViews"][a["bufferView"]]
    n = a["count"] * _NC[a["type"]]
    arr = np.frombuffer(bin_, dtype=_CT[a["componentType"]], count=n, offset=bv.get("byteOffset", 0) + a.get("byteOffset", 0))
    return arr.reshape(a["count"], _NC[a["type"]]) if _NC[a["type"]] > 1 else arr


def _trs(n: dict) -> np.ndarray:
    if "matrix" in n:
        return np.array(n["matrix"], dtype=float).reshape(4, 4).T
    t, (x, y, z, w), s = n.get("translation", [0, 0, 0]), n.get("rotation", [0, 0, 0, 1]), n.get("scale", [1, 1, 1])
    r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    m = np.eye(4)
    m[:3, :3] = r * np.array(s)
    m[:3, 3] = t
    return m


def measure(path: Path) -> dict:
    """GLB → {재질 이름: (겉넓이 m², 평균색 #RRGGBB)}, 부품 이름들. 노드 변환까지 반영한 실제 겉넓이다."""
    j, bin_ = _glb(path)
    area: dict[int, float] = {}

    def walk(ni: int, m: np.ndarray) -> None:
        n = j["nodes"][ni]
        m = m @ _trs(n)
        if "mesh" in n:
            for pr in j["meshes"][n["mesh"]]["primitives"]:
                p = _acc(j, bin_, pr["attributes"]["POSITION"]).astype(float)
                p = (np.c_[p, np.ones(len(p))] @ m.T)[:, :3]
                idx = (_acc(j, bin_, pr["indices"]).astype(int).reshape(-1, 3) if "indices" in pr
                       else np.arange(len(p)).reshape(-1, 3))
                a = .5 * np.linalg.norm(np.cross(p[idx[:, 1]] - p[idx[:, 0]], p[idx[:, 2]] - p[idx[:, 0]]), axis=1).sum()
                area[pr.get("material", -1)] = area.get(pr.get("material", -1), 0.) + float(a)
        for c in n.get("children", []):
            walk(c, m)

    for r in j["scenes"][j.get("scene", 0)]["nodes"]:
        walk(r, np.eye(4))
    mats: dict[str, list] = {}
    for i, mat in enumerate(j.get("materials", [])):
        pbr = mat.get("pbrMetallicRoughness", {})
        if "baseColorTexture" in pbr:
            img = j["images"][j["textures"][pbr["baseColorTexture"]["index"]]["source"]]
            bv = j["bufferViews"][img["bufferView"]]
            o = bv.get("byteOffset", 0)
            px = np.asarray(Image.open(io.BytesIO(bin_[o:o + bv["byteLength"]])).convert("RGB").resize((64, 64)), dtype=float)
            rgb = px.reshape(-1, 3).mean(axis=0)
        else:  # 기본색은 선형값이라 화면 밝기(sRGB)로 바꿔 텍스처 평균과 같은 기준으로 맞춘다
            rgb = np.array([255 * (c ** (1 / 2.2)) for c in pbr.get("baseColorFactor", [1, 1, 1, 1])[:3]])
        name = mat.get("name") or f"material_{i}"
        prev = mats.get(name)
        a = area.get(i, 0.)
        if prev:  # 같은 이름 재질이 둘이면 겉넓이로 합친다
            tot = prev[0] + a
            rgb = (np.array(prev[2]) * prev[0] + rgb * a) / tot if tot else rgb
            a = tot
        mats[name] = [a, "#%02X%02X%02X" % tuple(int(round(v)) for v in rgb), list(map(float, rgb))]
    nodes = sorted({re.sub(r"\.\d+$", "", n.get("name", "")) for n in j.get("nodes", [])} - {"", "FurnitureRoot"})
    return {"materials": {k: (v[0], v[1]) for k, v in mats.items()}, "nodes": nodes}


def _hex_avg(parts: list[tuple[float, str]]) -> str:
    tot = sum(a for a, _ in parts) or 1.
    rgb = [sum(a * int(h[i:i + 2], 16) for a, h in parts) / tot for i in (1, 3, 5)]
    return "#%02X%02X%02X" % tuple(int(round(v)) for v in rgb)


def variant_traits(asset: dict, m: dict) -> dict:
    """같은 모양(variant)의 대표 GLB 하나에서 잰 값 → 특징 (S·M·L은 같은 모양이라 같다)."""
    body: dict[str, list] = {}
    for slot, (a, hex_) in m["materials"].items():
        mat = ft.slot_material(slot, ft.luminance(hex_))
        if mat and a > 0:
            body.setdefault(mat, []).append((a, hex_))
    tot = sum(a for parts in body.values() for a, _ in parts) or 1.
    share = {k: round(sum(a for a, _ in v) / tot, 3) for k, v in body.items()}
    order = sorted(share, key=lambda k: (-share[k], k))
    main = order[0] if order else None
    main_hex = _hex_avg(body[main]) if main else "#808080"
    body_hex = _hex_avg([p for v in body.values() for p in v]) if body else main_hex
    v = {
        "materials": order, "material_share": {k: share[k] for k in order},
        "color": {"hex": main_hex, "family": ft.color_family(main_hex, main), "body_hex": body_hex,
                  "lum": round(ft.luminance(body_hex), 3), "tone": ft.tone(ft.luminance(body_hex))},
        "forms": sorted(ft.forms(asset["category"], m["nodes"], asset["label"])),
    }
    v["style_scores"] = ft.style_scores(v)
    v["style_tags"] = ft.style_tags(v)
    biggest = ", ".join(f"{k} {share[k]:.0%}" for k in order[:3])
    v["evidence"] = {
        "materials": f"materialSlots {', '.join(asset.get('materialSlots') or [])} / GLB 겉넓이 {biggest}",
        "color": f"GLB {main} 재질 평균색 {main_hex}, 겉모습 전체 평균 {body_hex} (밝기 {v['color']['lum']})",
        "forms": f"부품 {', '.join(m['nodes'][:12])}{' …' if len(m['nodes']) > 12 else ''} / 카탈로그 이름 '{asset['label']}'",
    }
    return v


def build(catalog_path: Path = F2 / "catalog.json") -> dict:
    from core.furniture2 import load_entries  # 서버가 실제로 놓을 수 있는 모델 (벽걸이는 아직 못 놓음)

    cat = json.loads(catalog_path.read_text(encoding="utf-8"))
    placeable = load_entries(catalog_path)
    groups: dict[str, list[dict]] = {}
    for a in cat["assets"]:
        groups.setdefault(a["variant"], []).append(a)
    variants, excluded = {}, []
    for variant, assets in sorted(groups.items()):
        a0 = assets[0]
        sizes = []
        for a in sorted(assets, key=lambda x: "sml".index(x["size"]) if x["size"] in "sml" else 9):
            glb = F2 / a["glb"]
            why = None if glb.is_file() else "GLB 파일 없음"
            if not why and a["id"] not in placeable:
                why = ("벽걸이(mounting=wall): 서버가 아직 놓지 못함 (core/furniture2.py)" if a.get("mounting") != "floor"
                       else "서버 가구 목록(DECOR)에 없음")
            mm = a["dimensionsMm"]
            if why:
                excluded.append({"id": a["id"], "variant": variant, "reason": why})
                continue
            sizes.append({"id": a["id"], "sku": f"decor:{a['id']}", "size": a["size"],
                          "glb": f"apps/web/models/furniture2/{a['glb']}",
                          "mm": {"w": mm["width"], "d": mm["depth"], "h": mm["height"]}, "seats": a.get("seatingCapacity")})
        if not sizes:
            continue
        try:
            m = measure(F2 / a0["glb"])
        except Exception as e:  # 로더가 못 여는 GLB: 후보에서 뺀다
            excluded += [{"id": row["id"], "variant": variant, "reason": f"GLB를 열지 못함: {e}"} for row in sizes]
            continue
        variants[variant] = {
            "category": a0["category"], "label": a0["label"], "sizes": sizes,
            "material_slots": a0.get("materialSlots") or [], "dimension_source": a0.get("dimensionSource"),
            **variant_traits(a0, m),
        }
    return {
        "_note": "tools/furniture/style_traits.py가 만든다. 손으로 고치지 않는다. 규칙은 recommender/furniture_traits.py.",
        "source": {"catalog": "apps/web/models/furniture2/catalog.json", "collections": cat.get("collections"),
                   "added_commit": ADDED_COMMIT, "units": {"catalog": cat.get("units"), "glb": cat.get("assetUnits")},
                   "up_axis": cat.get("upAxis"), "front_axis": cat.get("frontAxis"), "origin": cat.get("origin"),
                   "dimensions_verified": cat.get("dimensionsVerifiedAgainstManufacturer")},
        "not_candidates": [
            {"what": "apps/web/models/furniture/*.glb (decor:sofa, decor:table …)", "reason": "스캔 크기에 맞춰 늘이는 단순 모델"},
            {"what": "스캔 가구 대체 상자", "reason": "상세 모델이 아님"},
        ],
        "variants": variants,
        "excluded": excluded,
    }


def dump(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    text = dump(build())
    if args.check:
        same = OUT.is_file() and OUT.read_text(encoding="utf-8") == text
        print("최신" if same else f"다름: {OUT.relative_to(ROOT)}를 다시 만드세요")
        return 0 if same else 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    d = json.loads(text)
    print(f"{OUT.relative_to(ROOT)}: 모양 {len(d['variants'])}개, 후보 크기 {sum(len(v['sizes']) for v in d['variants'].values())}개, "
          f"제외 {len(d['excluded'])}개")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
