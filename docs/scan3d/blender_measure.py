"""Blender에서 스캔 3D(scene.glb)를 재서 스캔 원본 정답(truth_json.py)과 견준다.

  blender -b -P docs/scan3d/blender_measure.py -- <scene.glb> <truth.json>

glb의 벽·문·창·가구는 단위 상자를 늘린 노드라 Blender 물체의 크기·자리·방향을 그대로 잰다.
Blender는 Z-up이라 glTF 좌표 (x, y, z) = Blender (x, -z, y)로 되돌려 견준다. 기준 10 mm, 1°.
"""
import json
import math
import sys

import bpy
from mathutils import Vector

TOL, TOL_DEG = 0.01, 1.0
BUILT_IN = {"storage", "refrigerator", "oven", "dishwasher", "washer_dryer"}  # worker/orient.py BUILT_IN과 같다
argv = sys.argv[sys.argv.index("--") + 1:]
glb, truth_p = argv[0], argv[1]
truth = json.load(open(truth_p, encoding="utf-8"))["items"]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)


def gl(v):  # Blender → glTF 좌표
    return Vector((v.x, v.z, -v.y))


nodes = {}
for ob in bpy.data.objects:
    if ob.type != "MESH":
        continue
    m = ob.matrix_world
    nodes[ob.name] = {"c": gl(m.translation), "x": gl(m.col[0].xyz).normalized(), "z": gl(-m.col[1].xyz).normalized(),  # glTF 로컬 +z(앞) = Blender 로컬 -y
                      "size": (m.col[0].xyz.length, m.col[2].xyz.length, m.col[1].xyz.length)}  # (가로, 높이, 깊이): Blender z가 높이

fails, rows = 0, []


def check(name, ok, info):
    global fails
    fails += not ok
    rows.append(f"{'PASS' if ok else 'FAIL'}  {name}  · {info}")


def plan(v):
    return Vector((v[0], v[2]))


walls = [t for t in truth if t["kind"] == "wall"]
# 높이만은 잰 값 그대로가 아니다: 천장은 스캔 벽의 최대 높이이고, 천장까지 선 벽(최대에서 0.3 m 안)은 그 높이로 세운다 (worker/ceiling.py)
ceiling = max(t["ymax"] for t in walls)
for i, t in enumerate(walls):
    n = nodes.get(f"w{i + 1}")
    if not n:
        check(t["name"], False, "glb에 없음")
        continue
    d = (plan(n["c"]) - plan(t["center"])).length
    ang = math.degrees(math.acos(min(1.0, abs(plan(n["x"]).normalized().dot(plan(t["x_axis"]).normalized())))))
    L, H, T = n["size"]
    want_h = ceiling if t["ymax"] >= ceiling - 0.3 else t["ymax"]
    check(f"벽 {t['name']}→w{i + 1}", d < TOL and ang < TOL_DEG and abs(L - t["size"][0]) < TOL and abs(H - want_h) < TOL
          and abs(T - t["size"][2]) < TOL, f"가운데 {d * 1000:.1f}mm 각 {ang:.2f}° 길이 {L:.4f}/{t['size'][0]:.4f} "
          f"높이 {H:.4f}/{want_h:.4f} (스캔 {t['ymax']:.4f}) 두께 {T:.3f}/{t['size'][2]:.3f}")

ops = {k: v for k, v in nodes.items() if k.startswith(("d", "win", "op")) and k[-1].isdigit()}
for t in (t for t in truth if t["kind"] in ("door", "window", "opening")):
    ax = plan(t["x_axis"]).normalized()
    k, n = min(ops.items(), key=lambda kv: (plan(kv[1]["c"]) - plan(t["center"])).length)
    along = abs((plan(n["c"]) - plan(t["center"])).dot(ax))
    W, H, _ = n["size"]
    y0 = n["c"].y - H / 2
    check(f"{t['kind']} {t['name']}→{k}", along < TOL and abs(W - t["size"][0]) < TOL and abs(H - (t["ymax"] - t["ymin"])) < TOL
          and abs(y0 - t["ymin"]) < TOL, f"벽 따라 {along * 1000:.1f}mm 폭 {W:.4f}/{t['size'][0]:.4f} 높이 {H:.4f} 문턱 {y0:.4f}/{t['ymin']:.4f}")

objs = {k: v for k, v in nodes.items() if k.startswith("o") and k[1:].isdigit()}
for t in (t for t in truth if t["kind"] == "object"):
    # 짝은 앞면 가운데와 높이로 찾는다: 벽까지 깊어진 장은 가운데가 뒤로 가고, 장 안 오븐은 평면 자리가 장과 같다
    tf = Vector(t["center"]) + Vector(t["z_axis"]).normalized() * t["size"][2] / 2
    k, n = min(objs.items(), key=lambda kv: (kv[1]["c"] + kv[1]["z"] * kv[1]["size"][2] / 2 - tf).length)
    off = plan(n["c"]) - plan(t["center"])
    d = off.length
    W, H, D = n["size"]
    front = math.degrees(math.acos(max(-1.0, min(1.0, plan(n["z"]).normalized().dot(plan(t["z_axis"]).normalized())))))
    # 옆 벽에 묻힌 붙박이 줄은 옆으로 빼낸다(0.1 m 안). 스캔이 깊이를 못 잰 장은 앞면을 그대로 두고 벽까지 깊어진다: worker/orient.py
    back, side = -off.dot(plan(t["z_axis"]).normalized()), abs(off.dot(plan(t["x_axis"]).normalized()))
    grown = D - t["size"][2]
    deep = t["cat"] == "storage" and grown > TOL
    front_moved = abs(back - grown / 2)  # 깊어진 만큼의 절반만 가운데가 뒤로 가야 앞면이 제자리
    place_ok = (front_moved < TOL and side < 0.1) if (deep or t["cat"] in BUILT_IN) else d < TOL
    note = f" (앞면 {front_moved * 1000:.1f}mm 안에서 그대로, 벽까지 {grown * 1000:.0f}mm 깊어짐)" if deep else (
        f" (옆으로 {side * 1000:.0f}mm 옮김)" if d >= TOL and place_ok else "")
    # 높이: 밑면은 잰 그대로, 윗면은 천장을 넘지 않는다 (천장 위로 나온 스캔 상자는 천장에서 자른다)
    y0, y1 = t["center"][1] - t["size"][1] / 2, min(t["center"][1] + t["size"][1] / 2, ceiling)
    check(f"{t['cat']} {t['name']}→{k}", place_ok and abs(n["c"].y - H / 2 - y0) < TOL and abs(W - t["size"][0]) < TOL
          and (deep or abs(grown) < TOL) and abs(n["c"].y + H / 2 - y1) < TOL and front < TOL_DEG,
          f"가운데 {d * 1000:.1f}mm{note} 폭 {W:.3f}/{t['size'][0]:.3f} 깊이 {D:.3f}/{t['size'][2]:.3f} 높이 {H:.3f}/{y1 - y0:.3f} 앞쪽 {front:.1f}°")

print("\n".join(rows))
print(f"\n{len(rows) - fails}/{len(rows)} 통과")
