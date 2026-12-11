"""이중 커튼 비교 렌더 (review.py jobs가 만든 jobs.json 대로).

    blender -b --factory-startup --python bl_render.py -- --out <출력>

조명·색 관리는 거실 검수 렌더와 같다(living_ref/bl_render.py studio: Khronos PBR Neutral, 노출 −0.7, 회색 스튜디오 HDRI).
장면에는 흰 무광 벽·창 구멍·바닥·천장 띠만 두고, 창 뒤에 밝은 면을 두어 속커튼 비침을 본다 (렌더 전용, GLB에는 없음).
커튼은 웹 편집기와 같은 값(레일 길이·칸 위치·모양 키 가중치)을 노드에 넣어 움직인다. 원단을 숨기거나 납작하게 줄이지 않는다.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
_s = importlib.util.spec_from_file_location("living_bl_render", HERE.parent / "living_ref" / "bl_render.py")
living = importlib.util.module_from_spec(_s)
_s.loader.exec_module(living)

WALL_RGB, BACKLIGHT = (0.82, 0.815, 0.80), 3.0   # 흰 무광 벽(선형), 창 뒤 밝은 면 세기
HELPERS = "_ct_"


def mat(name, rgb, rough=0.92, emit=None):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    if emit is not None:
        for n in list(nt.nodes):
            if n.type != "OUTPUT_MATERIAL":
                nt.nodes.remove(n)
        e = nt.nodes.new("ShaderNodeEmission")
        e.inputs["Color"].default_value = (*rgb, 1)
        e.inputs["Strength"].default_value = emit
        nt.links.new(e.outputs[0], next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])
        return m
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    return m


def box(name, x0, y0, z0, x1, y1, z1, m):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    o = bpy.context.active_object
    o.name, o.scale = HELPERS + name, (x1 - x0, y1 - y0, z1 - z0)
    o.data.materials.append(m)
    return o


def room(job):
    """벽 안쪽 면 = y 0 (레일 원점 깊이), 실내 = −y. 창 구멍은 레일 원점 기준 x_m에."""
    w, c = job["window"], job["ceiling_m"]
    wall = mat(HELPERS + "wall", WALL_RGB)
    xl, xr, z0, z1, half, t = w["x_m"] - w["width_m"] / 2, w["x_m"] + w["width_m"] / 2, w["sill_m"], w["sill_m"] + w["height_m"], 2.6, 0.2
    objs = [box("wall_l", -half, 0, 0, xl, t, c, wall), box("wall_r", xr, 0, 0, half, t, c, wall),
            box("wall_b", xl, 0, 0, xr, t, z0, wall), box("wall_t", xl, 0, z1, xr, t, c, wall),
            box("ceiling", -half, -2.6, c, half, t, c + 0.02, wall)]
    objs[-1].visible_shadow = False                 # 천장 띠가 해를 가려 커튼이 어두워지지 않게 (보이기만)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(w["x_m"], 0.9, (z0 + z1) / 2), rotation=(1.5708, 0, 0))
    sky = bpy.context.active_object
    sky.name, sky.scale = HELPERS + "backlight", (w["width_m"] + 2, w["height_m"] + 2, 1)
    sky.data.materials.append(mat(HELPERS + "sky", (1, 1, 1), emit=BACKLIGHT))
    sky.visible_shadow = False
    return objs + [sky]


def apply_pose(objs, pose):
    by = {o.name: o for o in objs}
    by["CurtainSet"].location.z = pose["set_z"]
    hosts = {}
    for name, v in pose["nodes"].items():
        o = by.get(name)
        if o is None:
            raise SystemExit(f"노드 없음: {name}")
        if "scale_x" in v:
            o.scale.x = v["scale_x"]
        if "visible" in v:
            o.hide_render = o.hide_viewport = not v["visible"]
        if v.get("visible", True) and "x" in v:
            o.location.x = v["x"]
        if "stack" in v and v["visible"]:
            hosts.setdefault(o.parent.name, []).append((o, v))
    # 모양 키는 메쉬에 붙어 칸끼리 공유된다: 패널(호스트)마다 메쉬를 하나씩 복제해 그 패널 가중치를 넣는다
    for host, items in hosts.items():
        me = items[0][0].data.copy()
        me.name = f"{host}_pose"
        kb = me.shape_keys.key_blocks
        stack, drop = (kb["stack"], kb["drop"]) if "stack" in kb else (kb[1], kb[2])
        stack.slider_min, drop.slider_min = -1.0, -1.0
        stack.value, drop.value = items[0][1]["stack"], items[0][1]["drop"]
        assert all(abs(v["stack"] - stack.value) < 1e-6 for _, v in items), host
        for o, _ in items:
            o.data = me
    bpy.context.view_layer.update()


def main(argv):
    out = Path(argv[argv.index("--out") + 1])
    job = json.loads((out / "jobs.json").read_text(encoding="utf-8"))
    for r in job["renders"]:
        cam = living.studio()
        objs = living.import_glb(job["glb"])
        for o in objs:                              # 웹과 같게: 커튼은 그림자를 드리우지 않는다 (curtain3d.js castShadow=false)
            o.visible_shadow = False
        helpers = room(job) + [o for o in bpy.data.objects if o.name.startswith("_studio_floor")]
        apply_pose(objs, r["pose"])
        sc = bpy.context.scene
        sc.render.resolution_x, sc.render.resolution_y = r["res"]
        if r.get("thumb"):                          # 썸네일: 커튼만, 배경 투명
            for h in helpers:
                h.hide_render = True
        shown = [o for o in objs if o.type == "MESH" and not o.hide_render]
        v = r["view"]
        living.frame_camera(cam, shown, v["az"], v["el"], v["lens"], v["margin"])
        sc.render.film_transparent = True
        sc.render.filepath = r["out"]
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGBA"
        bpy.ops.render.render(write_still=True)
        print("RENDERED", r["out"])


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
