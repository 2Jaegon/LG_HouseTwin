"""이중 커튼 GLB 검수 (glTF JSON만 읽는다. Blender 없이도 돈다).

    uv run python tools/furniture/curtain_ref/bl_verify.py --out <OUT> [--glb 경로]

웹(curtain3d.js)이 기대하는 것을 본다: 노드 이름·칸 수·칸 메쉬 공유, 모양 키 [stack, drop], 칸 원점(왼쪽 끝, 폭 = 닫힘 간격),
층 노드 깊이 = 레일 깊이, 재질 3개(속 BLEND·양면, 겉 텍스처), 기준 상태 경계(바닥 = floor_gap, 위 = 2,300 mm), 크기 < 4 MB.
결과는 <OUT>/qa-glb.json. 하나라도 어기면 exit 1.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from curtain_ref import designs  # noqa: E402

TOL_M = 0.002


def read_glb(path: Path) -> dict:
    b = path.read_bytes()
    clen, ctype = struct.unpack("<II", b[12:20])
    assert ctype == 0x4E4F534A, "첫 덩어리가 JSON이 아니에요"
    return json.loads(b[20:20 + clen])


def _mat(node):
    if "matrix" in node:
        m = node["matrix"]
        return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
    t = node.get("translation", [0, 0, 0])
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    s = node.get("scale", [1, 1, 1])
    R = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    return [[R[r][0] * s[0], R[r][1] * s[1], R[r][2] * s[2], t[r]] for r in range(3)] + [[0, 0, 0, 1]]


def _mul(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(4)) for c in range(4)] for r in range(4)]


def world_mats(j) -> dict[int, list]:
    out = {}
    parent = {c: i for i, n in enumerate(j["nodes"]) for c in n.get("children", [])}

    def get(i):
        if i not in out:
            out[i] = _mul(get(parent[i]), _mat(j["nodes"][i])) if i in parent else _mat(j["nodes"][i])
        return out[i]
    for i in range(len(j["nodes"])):
        get(i)
    return out


def bbox(j) -> tuple[list, list]:
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    W = world_mats(j)
    for i, n in enumerate(j["nodes"]):
        if "mesh" not in n:
            continue
        for prim in j["meshes"][n["mesh"]]["primitives"]:
            acc = j["accessors"][prim["attributes"]["POSITION"]]
            for cx in (acc["min"][0], acc["max"][0]):
                for cy in (acc["min"][1], acc["max"][1]):
                    for cz in (acc["min"][2], acc["max"][2]):
                        p = [sum(W[i][r][k] * v for k, v in enumerate((cx, cy, cz, 1))) for r in range(3)]
                        lo = [min(a, b) for a, b in zip(lo, p)]
                        hi = [max(a, b) for a, b in zip(hi, p)]
    return lo, hi


def verify(glb: Path, spec: dict) -> dict:
    checks = []

    def check(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    j = read_glb(glb)
    nodes = j["nodes"]
    by = {n.get("name"): (i, n) for i, n in enumerate(nodes)}
    fixed = ["CurtainSet", "Rail", "Rail_Body", "Rail_Cap_L", "Rail_Cap_R", "Inner_L", "Inner_R", "Outer_L", "Outer_R"]
    fixed += [f"Rail_Bracket_{i:02d}" for i in range(1, spec["rail"]["brackets_max"] + 1)]
    missing = [n for n in fixed if n not in by]
    check("고정 노드", not missing, f"없음: {missing}" if missing else f"{len(fixed)}개")
    parent = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
    for key, L in spec["layers"].items():
        for side in "LR":
            pat = re.compile(rf"^{L['prefix']}_{side}_M(\d\d)$")
            mods = sorted((n["name"], i) for i, n in enumerate(nodes) if pat.match(n.get("name", "")))
            names = [m[0] for m in mods]
            want = [f"{L['prefix']}_{side}_M{k:02d}" for k in range(L["modules_max"])]
            check(f"{key} {side} 칸 수", names == want, f"{len(names)} / {L['modules_max']}")
            meshes = {nodes[i].get("mesh") for _, i in mods}
            check(f"{key} {side} 칸 메쉬 공유", len(meshes) == 1 and None not in meshes, str(meshes))
            host = f"{L['prefix']}_{side}"
            check(f"{key} {side} 칸 부모", all(nodes[parent.get(i, -1)].get("name") == host for _, i in mods) if mods else False, host)
            if host in by:
                z = by[host][1].get("translation", [0, 0, 0])[2]
                check(f"{key} {side} 층 깊이", abs(z - spec["rail"][f"{key}_z_mm"] / 1000) <= 0.0005, f"z {z:.4f} m")
            if len(meshes) == 1 and None not in meshes:
                mesh = j["meshes"][meshes.pop()]
                tn = (mesh.get("extras") or {}).get("targetNames")
                check(f"{key} 모양 키", tn == ["stack", "drop"] and all(len(p.get("targets", [])) == 2 for p in mesh["primitives"]), str(tn))
                node_w = [w for _, i in mods for w in nodes[i].get("weights", [])]
                check(f"{key} {side} 기본 가중치 0", all(w == 0 for w in mesh.get("weights", []) + node_w),
                      f"mesh {mesh.get('weights')}, node {sorted(set(node_w))}")  # 기준 상태 = 닫힘·기준 길이
                acc = j["accessors"][mesh["primitives"][0]["attributes"]["POSITION"]]
                pc = L["pitch_closed_mm"] / 1000
                check(f"{key} 칸 폭", abs(acc["min"][0]) <= 0.001 and abs(acc["max"][0] - pc) <= 0.001,
                      f"x {acc['min'][0]:.4f}~{acc['max'][0]:.4f} m (닫힘 간격 {pc} m)")
    mats = {m.get("name"): m for m in j.get("materials", [])}
    check("재질 3개", {"Rail_Metal", "Inner_Sheer", "Outer_Fabric"} <= set(mats), str(sorted(mats)))
    sheer = mats.get("Inner_Sheer", {})
    check("속 BLEND·양면", sheer.get("alphaMode") == "BLEND" and sheer.get("doubleSided") is True,
          f"{sheer.get('alphaMode')} / {sheer.get('doubleSided')}")
    outer = mats.get("Outer_Fabric", {})
    pbr = outer.get("pbrMetallicRoughness", {})
    check("겉 텍스처·불투명", "baseColorTexture" in pbr and outer.get("alphaMode", "OPAQUE") == "OPAQUE",
          f"texture {'baseColorTexture' in pbr}, {outer.get('alphaMode', 'OPAQUE')}")
    lo, hi = bbox(j)
    check("바닥 = 밑단", abs(lo[1] - spec["floor_gap_mm"] / 1000) <= TOL_M, f"{lo[1] * 1000:.1f} mm")
    check("위 = 레일 윗면", abs(hi[1] - spec["ref"]["rail_top_mm"] / 1000) <= TOL_M, f"{hi[1] * 1000:.1f} mm")
    size = glb.stat().st_size
    check("크기 < 4 MB", size < 4 * 1024 * 1024, f"{size / 1024 / 1024:.2f} MB")
    return {"glb": str(glb), "ok": all(c["ok"] for c in checks), "bbox_mm": [[round(v * 1000, 1) for v in lo], [round(v * 1000, 1) for v in hi]],
            "checks": checks}


def main(argv=None) -> int:
    argv = argv if argv is not None else (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--glb")
    args = ap.parse_args(argv)
    out = Path(args.out)
    glb = Path(args.glb) if args.glb else out / "double_wave.glb"
    if not glb.exists():
        print(f"GLB 없음: {glb}")
        return 1
    res = verify(glb, designs.spec())
    out.mkdir(parents=True, exist_ok=True)
    (out / "qa-glb.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for c in res["checks"]:
        print(("OK  " if c["ok"] else "NO  ") + c["name"] + "  " + c["detail"])
    print("ok" if res["ok"] else "실패")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
