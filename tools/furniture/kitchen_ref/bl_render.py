"""Blender: 내보낸 GLB를 다시 열어 중립 스튜디오에서 렌더한다 (검수용. 조명은 GLB에 넣지 않는다).

- 색 관리 Khronos PBR Neutral, 노출 −0.7 (재질 색이 바래지 않게). 스튜디오 HDRI는 채도를 빼 회색광으로 + 고른 회색
- 배경 투명 (비교 시트가 단색을 깐다). 바닥은 렌더 전용 회색 판 (벽부착 장은 바닥 없음)
- 모듈마다: <out>/thumbs/<id>.png (512, 사선) · <out>/renders/<id>_front.png · _oblique.png · _photo.png
  사진 각도는 모듈 기록의 photo_view {az, el, lens}가 있으면 그 값, 없으면 눈높이 사선(계획 추정)

- --lineup: <out>/build/lineups.json(modules.py)의 주방별 줄 세우기를 같은 스튜디오에서 한 장씩 → <out>/lineups/<ref_id>.png
  갤러리 썸네일용. 모듈 기록 그대로 상자를 만든다 (GLB를 다시 열지 않음). 가전 칸은 비워 둔다 (가전을 지어내지 않음)
  뒷벽·바닥은 렌더 전용 중간 회색 (사진 색이 아님)
- --review: 같은 줄 세우기 기록(그 주방 마감 조합을 입힌 모듈)을 모듈 하나씩 사진 각도·정면으로
  → <out>/review/renders/<ref_id>/<module_id>_photo.png · _front.png (비교 시트 review.py가 쓴다)

실행: blender -b --factory-startup --python tools/furniture/kitchen_ref/bl_render.py -- --out <폴더> [--only km_...] [--lineup] [--review]
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

VIEW, EXPOSURE, AMBIENT = "Khronos PBR Neutral", -0.7, 0.3
PHOTO_DEFAULT = {"az": -22, "el": 10, "lens": 32}
VIEWS = {
    "thumb": {"az": 30, "el": 18, "lens": 50, "res": (512, 512), "margin": 0.86},
    "front": {"az": 0, "el": 4, "lens": 70, "res": (1000, 760), "margin": 0.84},
    "oblique": {"az": -35, "el": 24, "lens": 50, "res": (1000, 760), "margin": 0.84},
}


def _args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--lineup", action="store_true", help="주방별 줄 세우기 렌더 (갤러리 썸네일)")
    ap.add_argument("--review", action="store_true", help="주방 마감 조합을 입힌 모듈별 사진 각도·정면 렌더 (비교 시트)")
    return ap.parse_args(argv)


def studio(floor: bool):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 48
    sc.eevee.use_raytracing = True
    sc.view_settings.view_transform = VIEW
    sc.view_settings.exposure = EXPOSURE
    w = bpy.data.worlds.new("Studio")
    sc.world = w
    nt = w.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
    for n in list(nt.nodes):
        if n.name != out.name:
            nt.nodes.remove(n)
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(Path(bpy.utils.system_resource("DATAFILES", path="studiolights/world")) / "studio.exr"))
    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Saturation"].default_value = 0.0
    amb = nt.nodes.new("ShaderNodeVectorMath")
    amb.operation = "ADD"
    amb.inputs[1].default_value = (AMBIENT, AMBIENT, AMBIENT)
    bg = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(env.outputs["Color"], hsv.inputs["Color"])
    nt.links.new(hsv.outputs["Color"], amb.inputs[0])
    nt.links.new(amb.outputs[0], bg.inputs["Color"])
    nt.links.new(bg.outputs[0], out.inputs[0])
    if floor:
        bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, 0))
        f = bpy.context.active_object
        f.name = "_studio_floor"
        fm = bpy.data.materials.new("_studio_floor")
        b = fm.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (0.62, 0.615, 0.60, 1)
        b.inputs["Roughness"].default_value = 0.95
        f.data.materials.append(fm)
    sun = bpy.data.objects.new("_sun", bpy.data.lights.new("_sun", "SUN"))
    sun.data.energy = 2.6
    sun.data.angle = math.radians(14)
    sc.collection.objects.link(sun)
    sun.rotation_euler = Vector((0.55, 0.75, -1.0)).to_track_quat("-Z", "Y").to_euler()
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


def frame(cam, objs, az, el, lens, margin):
    """az 0 = 정면(다시 연 Blender −Y 쪽), + = 정면에서 볼 때 오른쪽. el = 내려다보는 각."""
    sc = bpy.context.scene
    cam.data.lens, cam.data.sensor_width = lens, 36
    pts = [o.matrix_world @ Vector(c) for o in objs if o.type == "MESH" for c in o.bound_box]
    lo, hi = Vector(map(min, *pts)), Vector(map(max, *pts))
    d = Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)),
                -math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))))
    dist, target = max((hi - lo).length * 1.6, 1.0), (lo + hi) / 2
    aspect = sc.render.resolution_x / sc.render.resolution_y
    for _ in range(40):
        cam.location = target + d * dist
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        ndc = [world_to_camera_view(sc, cam, p) for p in pts]
        xs, ys = [p.x for p in ndc], [p.y for p in ndc]
        dist *= (max(max(xs) - min(xs), max(ys) - min(ys)) / margin) ** 0.8
        cx, cy = (max(xs) + min(xs)) / 2 - 0.5, (max(ys) + min(ys)) / 2 - 0.5
        right = cam.matrix_world.to_3x3() @ Vector((1, 0, 0))
        up = cam.matrix_world.to_3x3() @ Vector((0, 1, 0))
        half_w = dist * 18 / lens
        target += right * cx * 2 * half_w * 0.8 + up * cy * 2 * half_w / aspect * 0.8


def render(rec: dict, out: Path) -> list:
    cam = studio(floor=rec["anchor"] != "wall_bottom_back")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(out / "glb" / f"{rec['module_id']}.glb"))
    objs = [o for o in bpy.data.objects if o not in before]     # 화각은 모듈만으로 (바닥 판 제외)
    sc = bpy.context.scene
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    photo = {**PHOTO_DEFAULT, **rec.get("photo_view", {}), "res": (1000, 760), "margin": 0.84}
    done = []
    for name, v in {**VIEWS, "photo": photo}.items():
        sc.render.resolution_x, sc.render.resolution_y = v["res"]
        frame(cam, objs, v["az"], v["el"], v["lens"], v["margin"])
        path = out / "thumbs" / f"{rec['module_id']}.png" if name == "thumb" else out / "renders" / f"{rec['module_id']}_{name}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        sc.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        done.append(path)
    return done


LINEUP_VIEW = {"az": -24, "el": 15, "lens": 35, "res": (960, 720), "margin": 0.9}


def _record_boxes(r: dict, t: tuple, fins: dict, out: Path, coll) -> list:
    """모듈 기록의 부재 상자를 t(mm)만큼 옮겨 만든다. 재질은 기록의 부재별 마감 id (GLB와 같은 bl_modules 함수)."""
    sys.path.insert(0, str(Path(__file__).parent))
    import bl_modules
    objs = []
    for part in r["parts"]:
        b = part["box"]
        box = [b[0] + t[0], b[1] + t[1], b[2] + t[2], b[3] + t[0], b[4] + t[1], b[5] + t[2]]
        fid, group = r["part_material"][part["name"]], r["part_group"][part["name"]]
        f = fins[group].get(fid) or {"id": fid, "hex": "#808080", "kind": "matte"}
        objs.append(bl_modules.box(f"{r['module_id']}__{part['name']}", box, bl_modules.material(fid, f, out / "textures"), coll, None))
    return objs


def review(lu: dict, out: Path, fins: dict) -> list:
    """주방 하나: 마감 조합을 입힌 모듈마다 사진 각도(photo_view)·정면(중립 컷) 렌더."""
    done = []
    for r in lu["modules"]:
        cam = studio(floor=r["anchor"] != "wall_bottom_back")
        objs = _record_boxes(r, (0.0, 0.0, 0.0), fins, out, bpy.context.scene.collection)
        sc = bpy.context.scene
        sc.render.film_transparent = True
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGBA"
        views = {"photo": {**PHOTO_DEFAULT, **r.get("photo_view", {}), "res": (800, 600), "margin": 0.84},
                 "front": {**VIEWS["front"], "res": (800, 600)}}
        for name, v in views.items():
            sc.render.resolution_x, sc.render.resolution_y = v["res"]
            frame(cam, objs, v["az"], v["el"], v["lens"], v["margin"])
            path = out / "review" / "renders" / lu["reference_id"] / f"{r['module_id']}_{name}.png"
            path.parent.mkdir(parents=True, exist_ok=True)
            sc.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            done.append(path)
    return done


def lineup(lu: dict, out: Path, fins: dict) -> Path:
    """주방 하나의 줄 세우기. place_mm(왼쪽 끝 x · 바닥 y · 뒷면 z)를 기록 상자 좌표 이동으로 바꾼다."""
    sys.path.insert(0, str(Path(__file__).parent))
    import bl_modules  # 같은 상자·재질 함수 (GLB와 같은 모양·마감)
    cam = studio(floor=True)
    coll = bpy.context.scene.collection
    objs = []
    for r in lu["modules"]:
        p, o = r["place_mm"], r["outer_mm"]
        t = (p["x"] + o["w"] / 2, p["y"], p["z"] + (o["d"] / 2 if r["anchor"] == "floor_center" else 0.0))
        objs += _record_boxes(r, t, fins, out, coll)
    # 렌더 전용 배경: 중간 회색 뒷벽·바닥 (흰 장이 바닥에 묻히지 않게). 화각은 모듈만으로 잡는다
    xs = [b for r in lu["modules"] for b in (r["place_mm"]["x"], r["place_mm"]["x"] + r["outer_mm"]["w"])]
    back = bpy.data.materials.new("_studio_wall")
    back.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.36, 0.35, 0.335, 1)
    back.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
    bl_modules.box("_studio_wall", [min(xs) - 400, 0, -30, max(xs) + 400, 2700, 0], back, coll, None)
    floor = bpy.data.objects.get("_studio_floor")
    if floor:
        floor.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.30, 0.295, 0.285, 1)
    sc = bpy.context.scene
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    v = LINEUP_VIEW
    sc.render.resolution_x, sc.render.resolution_y = v["res"]
    frame(cam, objs, v["az"], v["el"], v["lens"], v["margin"])
    path = out / "lineups" / f"{lu['reference_id']}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    return path


def main():
    a = _args()
    out = Path(a.out)
    if a.lineup or a.review:
        sys.path.insert(0, str(Path(__file__).parent))
        import bl_modules
        data = json.loads(bl_modules.FINISHES.read_text(encoding="utf-8"))
        fins = {g: {f["id"]: f for f in v} for g, v in data.items() if not g.startswith("_")}
        lus = [lu for lu in json.loads((out / "build" / "lineups.json").read_text(encoding="utf-8")) if not a.only or lu["reference_id"] in a.only]
        if a.lineup:  # 둘 다 주면 둘 다 만든다 (한쪽만 돌면 웹 카드 그림이 옛 마감으로 남는다)
            print(f"줄 세우기 {len([lineup(lu, out, fins) for lu in lus])}장")
        if a.review:
            print(f"비교 렌더 {sum(len(review(lu, out, fins)) for lu in lus)}장")
        return
    recs = json.loads((out / "build" / "modules.json").read_text(encoding="utf-8"))
    n = sum(len(render(r, out)) for r in recs if not a.only or r["module_id"] in a.only)
    print(f"렌더 {n}장")


if __name__ == "__main__":
    main()
