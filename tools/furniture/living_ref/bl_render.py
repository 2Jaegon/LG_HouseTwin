"""내보낸 GLB를 다시 열어 검수 렌더를 만든다 (중립 조명 스튜디오, 배경·바닥은 렌더 전용).

    blender --background --factory-startup --python bl_render.py -- --jobs jobs.json

jobs.json: [{"glb": 경로, "views": [{"out": png, "az": 도, "el": 도, "lens": mm, "res": [w, h],
            "open": 0~1, "margin": 0.86}], "motions": [...]}]
az: 0 = 정면, + = 가구 오른쪽(정면에서 볼 때 오른쪽)에서 본다. el: 위에서 내려다보는 각도.
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Quaternion, Vector

VIEW = os.environ.get("LR_VIEW", "Khronos PBR Neutral")
EXPOSURE = float(os.environ.get("LR_EXPOSURE", "-0.7"))
# 스튜디오 HDRI는 위쪽 반구가 어두워 금속이 검게 비친다. 밝은 방처럼 고른 회색을 더한다 (선형 값)
AMBIENT = float(os.environ.get("LR_AMBIENT", "0.3"))



def hdri_path():
    return Path(bpy.utils.system_resource("DATAFILES", path="studiolights/world")) / "studio.exr"


def studio():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 48
    sc.eevee.use_raytracing = True
    sc.eevee.shadow_ray_count = 2
    # 재질 색을 그대로 보기 위해 Khronos PBR Neutral (AgX는 밝은 색을 바래게 한다). 노출은 회색 카드 기준으로 맞춘 값
    sc.view_settings.view_transform = VIEW
    sc.view_settings.exposure = EXPOSURE
    w = bpy.data.worlds.new("Studio")
    sc.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
    for n in list(nt.nodes):
        if n.name != out.name:
            nt.nodes.remove(n)
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(hdri_path()))
    bg_hdri = nt.nodes.new("ShaderNodeBackground")
    bg_hdri.inputs["Strength"].default_value = 1.0
    hsv = nt.nodes.new("ShaderNodeHueSaturation")          # 스튜디오 HDRI의 푸른 기를 빼 중립광으로
    hsv.inputs["Saturation"].default_value = 0.0
    nt.links.new(env.outputs["Color"], hsv.inputs["Color"])
    amb = nt.nodes.new("ShaderNodeVectorMath")             # HDRI + 고른 회색 (금속이 밝은 방을 비추도록)
    amb.operation = "ADD"
    amb.inputs[1].default_value = (AMBIENT, AMBIENT, AMBIENT)
    nt.links.new(hsv.outputs["Color"], amb.inputs[0])
    nt.links.new(amb.outputs[0], bg_hdri.inputs["Color"])
    nt.links.new(bg_hdri.outputs[0], out.inputs[0])
    # 바닥 (렌더 전용, GLB에는 없다). 배경은 투명으로 그리고 review.py가 같은 밝기 단색을 깐다
    bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.name = "_studio_floor"
    fm = bpy.data.materials.new("_studio_floor")
    bsdf = fm.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.62, 0.615, 0.60, 1)
    bsdf.inputs["Roughness"].default_value = 0.95
    floor.data.materials.append(fm)
    # 해(키 라이트): 거리 감쇠가 없어 바닥 밝기가 고르다. 앞·왼쪽 위에서 부드러운 그림자
    sun = bpy.data.objects.new("_sun", bpy.data.lights.new("_sun", "SUN"))
    sun.data.energy = 2.6
    sun.data.angle = math.radians(14)
    sc.collection.objects.link(sun)
    sun.rotation_euler = (Vector((0.55, 0.75, -1.0))).to_track_quat("-Z", "Y").to_euler()
    fill = bpy.data.objects.new("_fill", bpy.data.lights.new("_fill", "AREA"))
    fill.data.energy = 220
    fill.data.size = 3.0
    sc.collection.objects.link(fill)
    fill.location = (2.8, -3.0, 2.0)
    fill.rotation_euler = (-fill.location).to_track_quat("-Z", "Y").to_euler()
    cam = bpy.data.objects.new("_cam", bpy.data.cameras.new("_cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    return cam


def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path), import_scene_extras=True)
    objs = [o for o in bpy.data.objects if o not in before]
    for o in objs:
        o.animation_data_clear()
    return objs


def set_open(objs, motions, frac):
    by = {o.name: o for o in objs}
    for m in motions:
        o = by.get(m["node"])
        if o is None:
            continue
        v = m["closed"] + (m["open"] - m["closed"]) * frac
        if m["type"] == "hinge":
            o.rotation_mode = "QUATERNION"
            o.rotation_quaternion = Quaternion((0, 0, 1), v)
        else:
            o["_rest"] = o.get("_rest", list(o.location))
            loc = list(o["_rest"])
            if m["axis"] == "X":
                loc[0] += v
            else:
                loc[1] -= v
            o.location = loc
    bpy.context.view_layer.update()


def bbox_corners(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in objs:
        if o.type == "MESH":
            ev = o.evaluated_get(dg)
            pts += [ev.matrix_world @ Vector(c) for c in ev.bound_box]
    return pts


def frame_camera(cam, objs, az, el, lens, margin):
    sc = bpy.context.scene
    cam.data.lens = lens
    cam.data.sensor_width = 36
    pts = bbox_corners(objs)
    lo = Vector(map(min, *pts)) if len(pts) > 1 else pts[0]
    hi = Vector(map(max, *pts))
    center = (lo + hi) / 2
    d = Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)),
                -math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))))
    dist = max((hi - lo).length * 1.6, 1.0)
    target = center.copy()
    for _ in range(40):
        cam.location = target + d * dist
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        ndc = [world_to_camera_view(sc, cam, p) for p in pts]
        xs, ys = [p.x for p in ndc], [p.y for p in ndc]
        aspect = sc.render.resolution_x / sc.render.resolution_y
        ext = max(max(xs) - min(xs), max(ys) - min(ys))      # 화면 비율 기준 가로·세로 중 큰 쪽
        dist *= (ext / margin) ** 0.8
        cx, cy = (max(xs) + min(xs)) / 2 - 0.5, (max(ys) + min(ys)) / 2 - 0.5
        right = cam.matrix_world.to_3x3() @ Vector((1, 0, 0))
        up = cam.matrix_world.to_3x3() @ Vector((0, 1, 0))
        half_w = dist * 18 / lens
        target += right * cx * 2 * half_w * 0.8 + up * cy * 2 * half_w / aspect * 0.8
    return cam


def fixed_camera(cam, objs, pos, margin):
    """사진과 같은 자리(pos, m)에 카메라를 두고 화각만 맞춘다 (원근 왜곡을 사진과 비슷하게)."""
    sc = bpy.context.scene
    cam.data.sensor_width = 36
    pts = bbox_corners(objs)
    lo, hi = Vector(map(min, *pts)), Vector(map(max, *pts))
    cam.location = Vector(pos)
    target = (lo + hi) / 2
    lens = 30.0
    for _ in range(40):
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        bpy.context.view_layer.update()
        ndc = [world_to_camera_view(sc, cam, p) for p in pts]
        xs, ys = [p.x for p in ndc], [p.y for p in ndc]
        ext = max(max(xs) - min(xs), max(ys) - min(ys))
        lens = max(8.0, lens * (margin / ext) ** 0.8)
        cx, cy = (max(xs) + min(xs)) / 2 - 0.5, (max(ys) + min(ys)) / 2 - 0.5
        d = (target - cam.location).length
        right = cam.matrix_world.to_3x3() @ Vector((1, 0, 0))
        up = cam.matrix_world.to_3x3() @ Vector((0, 1, 0))
        target += (right * cx + up * cy) * d * 36 / lens * 0.7
    return cam


def main(argv):
    jobs = json.loads(Path(argv[argv.index("--jobs") + 1]).read_text(encoding="utf-8"))
    for job in jobs:
        cam = studio()
        objs = import_glb(job["glb"])
        for v in job["views"]:
            sc = bpy.context.scene
            sc.render.resolution_x, sc.render.resolution_y = v.get("res", [1000, 760])
            set_open(objs, job.get("motions", []), v.get("open", 0.0))
            if "cam" in v:
                fixed_camera(cam, objs, v["cam"], v.get("margin", 0.9))
            else:
                frame_camera(cam, objs, v.get("az", 30), v.get("el", 22), v.get("lens", 50), v.get("margin", 0.84))
            sc.render.film_transparent = True                  # 배경은 review.py가 단색으로 깐다
            sc.render.filepath = str(v["out"])
            sc.render.image_settings.file_format = "PNG"
            sc.render.image_settings.color_mode = "RGBA"
            bpy.ops.render.render(write_still=True)
            print("RENDERED", v["out"])


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
