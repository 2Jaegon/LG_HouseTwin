"""GLB를 열어 variant·재질·노드·크기·텍스처를 JSON으로 기록한다 (의존성 없음).

사용: python tools/modeling/water-purifier/inspect_glb.py <file.glb> [<out.json>] [--expect SKU1,SKU2,...]
- 크기는 POSITION accessor의 min/max에 노드 변환(이동·배율)을 적용해 m 단위로 계산한다 (회전 있는 노드는 경고).
- --expect 를 주면 variant 이름·순서가 그대로인지, 각 variant가 실제 재질 매핑을 갖는지 검사한다.
"""
import hashlib
import json
import struct
import sys


def load(path):
    b = open(path, "rb").read()
    assert b[:4] == b"glTF", "GLB 아님"
    n = struct.unpack("<I", b[12:16])[0]
    return json.loads(b[20:20 + n]), b


def main():
    path = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else None
    expect = None
    if "--expect" in sys.argv:
        expect = sys.argv[sys.argv.index("--expect") + 1].split(",")
    j, raw = load(path)
    mats = j.get("materials", [])
    variants = [v["name"] for v in j.get("extensions", {}).get("KHR_materials_variants", {}).get("variants", [])]
    nodes = []
    lo, hi = [1e9] * 3, [-1e9] * 3
    warn = []
    for n in j.get("nodes", []):
        if "mesh" not in n:
            continue
        if "rotation" in n and any(abs(a) > 1e-9 for a in n["rotation"][:3]):
            warn.append(f"rotation on node {n.get('name')}")
        t, s = n.get("translation", [0, 0, 0]), n.get("scale", [1, 1, 1])
        mesh = j["meshes"][n["mesh"]]
        prims = []
        nlo, nhi = [1e9] * 3, [-1e9] * 3
        for p in mesh["primitives"]:
            acc = j["accessors"][p["attributes"]["POSITION"]]
            for i in range(3):
                lo[i] = min(lo[i], acc["min"][i] * s[i] + t[i])
                hi[i] = max(hi[i], acc["max"][i] * s[i] + t[i])
                nlo[i] = min(nlo[i], acc["min"][i] * s[i] + t[i])
                nhi[i] = max(nhi[i], acc["max"][i] * s[i] + t[i])
            maps = p.get("extensions", {}).get("KHR_materials_variants", {}).get("mappings", [])
            prims.append({"material": mats[p["material"]]["name"] if "material" in p else None,
                          "variant_mappings": [{"material": mats[m["material"]]["name"], "variants": [variants[v] for v in m["variants"]]} for m in maps]})
        nodes.append({"name": n.get("name"), "primitives": prims,
                      "bbox_mm": {"min": [round(v * 1000, 2) for v in nlo], "max": [round(v * 1000, 2) for v in nhi]}})
    rep = {
        "file": path.replace("\\", "/").split("/")[-1],
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "extensionsUsed": j.get("extensionsUsed", []),
        "variants": variants,
        "materials": [{"name": m["name"], "alphaMode": m.get("alphaMode", "OPAQUE"),
                       "baseColorFactor": m.get("pbrMetallicRoughness", {}).get("baseColorFactor"),
                       "textured": "baseColorTexture" in m.get("pbrMetallicRoughness", {})} for m in mats],
        "images": [{"mimeType": im.get("mimeType"), "embedded": "bufferView" in im, "uri": im.get("uri")} for im in j.get("images", [])],
        "nodes": nodes,
        "bbox_m": {"min": [round(v, 5) for v in lo], "max": [round(v, 5) for v in hi]},
        "size_mm": {"x_w": round((hi[0] - lo[0]) * 1000, 2), "y_h": round((hi[1] - lo[1]) * 1000, 2), "z_d": round((hi[2] - lo[2]) * 1000, 2)},
        "cameras": len(j.get("cameras", [])),
        "lights": len(j.get("extensions", {}).get("KHR_lights_punctual", {}).get("lights", [])),
        "warnings": warn,
    }
    if expect is not None:
        mapped = {v for nd in nodes for p in nd["primitives"] for m in p["variant_mappings"] for v in m["variants"]}
        rep["variant_check"] = {
            "expected": expect,
            "names_and_order_match": variants == expect,
            "index_of": {name: i for i, name in enumerate(variants)},
            "every_variant_has_mapping": all(v in mapped for v in expect),
            "material_per_variant": {v: sorted({m["material"] for nd in nodes for p in nd["primitives"] for m in p["variant_mappings"] if v in m["variants"]}) for v in expect},
        }
    s = json.dumps(rep, ensure_ascii=False, indent=1)
    if out:
        open(out, "w", encoding="utf-8").write(s)
    print(s)


if __name__ == "__main__":
    main()
