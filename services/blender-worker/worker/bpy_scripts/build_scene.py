"""Blender 헤드리스 렌더 — `blender -b -P build_scene.py -- --job job.json`

job.json (runner.build_scene이 만든다)
    boxes:         glb.py의 상자 목록 (지금 집 모습: 옮긴 가구 자리, 치운 가구 빠짐). 좌표는 glTF Y-up
    state:         scene_state.json (놓은 제품 sku·색·자리)
    models_dir:    제품 모델 폴더 (build_products.py 결과, <sku>.glb)
    furniture_dir: 스캔 가구 모델 폴더 (build_furniture.py 결과, index.json + <종류>.glb)
    out_png, out_blend, engine(CYCLES 기본 | EEVEE, .env BLENDER_ENGINE)
    camera:        (선택) 웹에서 보던 시점 {pos, target, fov}. 없으면 방 전체가 들어오는 자리에서 내려다본다

웹 3D 파일(scene.glb)은 여기서 만들지 않는다. 웹이 쓰는 노드 규칙은 glb.py 하나만 지킨다.

만드는 것
1) 벽(창·문 자리는 구멍), 걸레받이, 마루 바닥, 유리창·창틀, 나무 문
2) 스캔 가구 → 종류별 모델을 스캔 크기에 맞춰 부품별로 늘림 (웹 room3d.js fitFurniture와 같은 규칙)
3) 놓은 제품 → 제품 모델 + 고른 색
4) 카메라 쪽 벽은 낮게 잘라 방 안이 보이게 (웹 컷어웨이와 같은 방향)
5) 해 + 하늘 + 넓은 면광, AgX 색 관리 → PNG, .blend
"""
import json
import math
import os
import sys

import bpy  # noqa: E402  (Blender 내부에서만 사용 가능)
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_device import use_device  # noqa: E402  (.env BLENDER_DEVICE=GPU면 그래픽카드로)

VIEW_DIR = Vector((-0.45, -0.7, 0.85)).normalized()  # 카메라가 방을 내려다보는 방향 (Blender Z-up)
BASEBOARD_H, FRAME_W, CUT_WALL_H = 0.08, 0.05, 0.14
BACKDROP = "#E7DFD3"  # 웹 3D 바탕과 같은 따뜻한 베이지


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    return json.load(open(argv[argv.index("--job") + 1], encoding="utf-8"))


def lin(hex_):
    h = hex_.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return (*[v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c], 1.0)


def gl_to_bl(p):
    """glTF (x, y 높이, z) → Blender (x, -z, y)"""
    return Vector((p[0], -p[2], p[1]))


# ---------- 재질 ----------
_MATS = {}


def principled(name, color, rough=0.5, metal=0.0, **extra):
    key = (name, tuple(round(c, 4) for c in color))
    if key in _MATS:
        return _MATS[key]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = color
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    for k, v in extra.items():
        if k in b.inputs:
            b.inputs[k].default_value = v
    _MATS[key] = m
    return m


def paint(hex_):
    """벽 페인트: 아주 거친 무광, 미세한 요철"""
    m = principled("paint", lin(hex_), rough=0.92)
    nt = m.node_tree
    if "Noise Texture" not in nt.nodes:
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 400
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.04
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    return m


def wall_top(hex_):
    """벽 윗면: 그늘과 상관없이 벽 색으로 보인다"""
    key = ("wall_top", hex_)
    if key not in _MATS:
        m = bpy.data.materials.new("wall_top")
        m.use_nodes = True
        nt = m.node_tree
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = lin(hex_)
        em.inputs["Strength"].default_value = 0.75
        nt.links.new(em.outputs["Emission"], nt.nodes["Material Output"].inputs["Surface"])
        _MATS[key] = m
    return _MATS[key]


def wood_floor(hex_):
    """마루: 판 무늬(벽돌 텍스처) × 나뭇결(웨이브) × 바닥 색. 판 이음은 살짝 패이게."""
    m = bpy.data.materials.new("floor_wood")
    m.use_nodes = True
    nt, L = m.node_tree, m.node_tree.links
    b = nt.nodes["Principled BSDF"]
    co = nt.nodes.new("ShaderNodeTexCoord")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset, brick.offset_frequency = 0.42, 1
    brick.squash, brick.squash_frequency = 1.0, 1
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Brick Width"].default_value = 1.2
    brick.inputs["Row Height"].default_value = 0.16
    brick.inputs["Mortar Size"].default_value = 0.0025
    brick.inputs["Mortar Smooth"].default_value = 0.3
    brick.inputs["Bias"].default_value = 0.0
    base = lin(hex_)
    brick.inputs["Color1"].default_value = base
    brick.inputs["Color2"].default_value = tuple(c * 0.78 for c in base[:3]) + (1.0,)
    brick.inputs["Mortar"].default_value = tuple(c * 0.35 for c in base[:3]) + (1.0,)
    L.new(co.outputs["Object"], brick.inputs["Vector"])
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type, wave.bands_direction = "BANDS", "X"
    wave.inputs["Scale"].default_value = 14.0
    wave.inputs["Distortion"].default_value = 2.5
    wave.inputs["Detail"].default_value = 3.0
    L.new(co.outputs["Object"], wave.inputs["Vector"])
    grain = nt.nodes.new("ShaderNodeMix")
    grain.data_type, grain.blend_type = "RGBA", "MULTIPLY"
    grain.inputs["Factor"].default_value = 0.12
    sock = lambda socks, ident: next(s for s in socks if s.identifier == ident)  # noqa: E731  (A/B는 종류별로 여럿)
    L.new(brick.outputs["Color"], sock(grain.inputs, "A_Color"))
    L.new(wave.outputs["Color"], sock(grain.inputs, "B_Color"))
    L.new(sock(grain.outputs, "Result_Color"), b.inputs["Base Color"])
    rough = nt.nodes.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value, rough.inputs["To Max"].default_value = 0.38, 0.55
    L.new(wave.outputs["Fac"], rough.inputs["Value"])
    L.new(rough.outputs["Result"], b.inputs["Roughness"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    L.new(brick.outputs["Fac"], bump.inputs["Height"])
    L.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def mats(colors):
    return {
        "trim": principled("trim", lin("#F3F2EE"), rough=0.35),
        "glass": principled("glass", (0.92, 0.96, 0.98, 1), rough=0.02,
                            **{"Transmission Weight": 1.0, "IOR": 1.45, "Alpha": 1.0}),
        "door": principled("door", lin(colors.get("door", "#9C7652")), rough=0.55),
        "object": principled("object", lin("#B9BEC4"), rough=0.6),
        "product": principled("product", lin("#F4F4F2"), rough=0.4),
    }


# ---------- 상자 ----------
def box(name, center_bl, size_gl, yaw, mat, coll):
    """단위 상자를 (폭, 높이, 깊이)로 늘린 메시. center_bl은 Blender 좌표의 가운데."""
    me = bpy.data.meshes.new(name)
    w, h, d = size_gl
    v = [(x * w / 2, y * d / 2, z * h / 2) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me.from_pydata(v, [], f)
    me.update()
    if mat:
        me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    ob.location = center_bl
    ob.rotation_euler = (0, 0, -yaw)  # glTF Y축 -yaw = Blender Z축 -yaw
    coll.objects.link(ob)
    return ob


def bevel(ob, width=0.004):
    mod = ob.modifiers.new("bevel", "BEVEL")
    mod.width, mod.segments, mod.limit_method = width, 2, "ANGLE"
    return ob


# ---------- 모델 불러오기 ----------
def dress(slot, look):
    """카탈로그 재질(메탈·스테인리스·글라스)대로 문짝·앞판을 빛나게. 금속이면 몸통까지 (core/surface.py가 정한 값)"""
    mat = slot.material
    if not look or not mat or not mat.node_tree:
        return
    name = mat.name
    door = "__door_finish" in name or "__trim_finish" in name or "__panel_" in name
    if not (door or (look.get("case") and "__case_finish" in name)):
        return
    b = mat.node_tree.nodes.get("Principled BSDF")
    if b is None:
        return
    for key, val in (("Metallic", look["metallic"]), ("Roughness", look["roughness"]),
                     ("Coat Weight", look["coat"]), ("Coat Roughness", look["coat_roughness"])):
        if key in b.inputs:
            for link in list(b.inputs[key].links):
                mat.node_tree.links.remove(link)
            b.inputs[key].default_value = val


def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


def furniture_templates(fdir):
    if not fdir or not os.path.exists(os.path.join(fdir, "index.json")):
        return {}
    idx = json.load(open(os.path.join(fdir, "index.json"), encoding="utf-8")).get("models", {})
    lib = bpy.data.collections.new("_furniture_lib")  # 장면에 넣지 않는 원본
    out = {}
    for cat, e in idx.items():
        p = os.path.join(fdir, e["file"])
        if not os.path.exists(p):
            continue
        objs = import_glb(p)
        for o in objs:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            lib.objects.link(o)
        r = e["ref_m"]
        out[cat] = ([o for o in objs if o.type == "MESH"], (r["w"], r["h"], r["d"]))
    return out


def fit_furniture(parts, ref, size, root, coll):
    """room3d.js fitFurniture와 같은 rig 규칙. glTF 축 i(폭·높이·깊이) → Blender 축 (x, z, y)."""
    R, T, BL = ref, size, (0, 2, 1)
    for src in parts:
        o = src.copy()  # 메시는 공유
        coll.objects.link(o)
        rig = str(src.get("rig", "sss"))
        c = src.location.copy()
        loc, sc = c.copy(), Vector((1, 1, 1))
        for i in range(3):
            a, k = BL[i], T[i] / R[i]
            if rig[i] == "s":
                loc[a], sc[a] = c[a] * k, k
            elif rig[i] == "p":
                loc[a] = c[a] * k
            elif i == 1:
                loc[a] = c[a] if c[a] < R[1] / 2 else T[1] - (R[1] - c[a])
            else:
                loc[a] = (math.copysign(1, c[a]) if c[a] else 1) * (T[i] / 2 - (R[i] / 2 - abs(c[a])))
        o.location, o.scale = loc, sc
        o.parent = root


# ---------- 장면 ----------
def build(job):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    coll = sc.collection
    state = json.load(open(job["state"], encoding="utf-8")) if job.get("state") else {}
    colors = state.get("materials") or {}
    M = mats(colors)
    boxes = job["boxes"]
    walls = {b["name"]: b for b in boxes if b["kind"] == "wall"}

    floor = next((b for b in boxes if b["kind"] == "floor"), None)
    center = gl_to_bl(floor["center"]) if floor else Vector()
    center.z = 0

    ceiling_h = ceiling_height([b["size"][1] for b in walls.values()])
    view, inside = VIEW_DIR, False
    if job.get("camera") and floor:  # 웹에서 보던 자리: 집 안이면 벽을 자르지 않고 천장도 보인다
        eye = gl_to_bl(job["camera"]["pos"])
        w, _, d = floor["size"]
        inside = abs(eye.x - center.x) < w / 2 and abs(eye.y - center.y) < d / 2 and eye.z < ceiling_h
        view = eye - center

    def faces_camera(b):
        off = gl_to_bl(b["center"]) - center
        off.z = 0
        cam = Vector((view.x, view.y, 0))
        return off.length > 1e-6 and cam.length > 1e-6 and off.normalized().dot(cam.normalized()) > 0.35

    front = set() if inside else {n for n, b in walls.items() if faces_camera(b)}

    if floor and floor.get("outline"):  # 꺾인 집·스캔 바닥 모양: 그 모양대로 깐다 (방마다 따로면 여러 장)
        pts, faces = [], []
        for ring in floor.get("outlines") or [floor["outline"]]:
            ring = [(x, -z, 0.0) for x, z in ring]
            if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1])) < 0:
                ring.reverse()  # 면이 위를 보게
            faces.append(list(range(len(pts), len(pts) + len(ring))))
            pts += ring
        me = bpy.data.meshes.new("floor")
        me.from_pydata(pts, [], faces)
        me.update()
        fl = bpy.data.objects.new("floor", me)
        coll.objects.link(fl)
        fl.data.materials.append(wood_floor(floor["color"]))
    elif floor:
        w, _, d = floor["size"]
        bpy.ops.mesh.primitive_plane_add(size=1, location=(center.x, center.y, 0))
        fl = bpy.context.active_object
        fl.name = "floor"
        fl.scale = (w, d, 1)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)  # 무늬 좌표 = m
        fl.data.materials.append(wood_floor(floor["color"]))

    # 벽과 개구부: 개구부가 속한 벽을 위치로 찾는다 (가장 가깝고 같은 방향)
    wall_obs = {}
    for n, b in walls.items():
        w_, h_, t_ = b["size"]
        if n in front:  # 카메라 쪽 벽은 낮게 보이고, 그림자는 원래 높이로 (창으로만 볕이 든다)
            c = gl_to_bl(b["center"])
            c.z = CUT_WALL_H / 2
            box(f"{n}_low", c, (w_, CUT_WALL_H, t_), b["yaw"], paint(b["color"]), coll)
            # 그림자만 내는 나머지 높이 (낮은 벽과 겹치면 낮은 벽이 까맣게 그늘진다)
            c2 = gl_to_bl(b["center"])
            c2.z = CUT_WALL_H + (h_ - CUT_WALL_H) / 2 + 0.002
            ob = box(n, c2, (w_, h_ - CUT_WALL_H - 0.004, t_ * 0.6), b["yaw"], None, coll)
            ob.visible_camera = ob.visible_diffuse = ob.visible_glossy = ob.visible_transmission = False
            cap_c = gl_to_bl(b["center"])
            cap_c.z = CUT_WALL_H + 0.0006
            box(f"{n}_top", cap_c, (w_, 0.001, t_), b["yaw"], wall_top(b["color"]), coll)
        else:
            ob = box(n, gl_to_bl(b["center"]), (w_, h_, t_), b["yaw"], paint(b["color"]), coll)
            bb_c = gl_to_bl(b["center"])
            bb_c.z = BASEBOARD_H / 2
            box(f"{n}_baseboard", bb_c, (w_, BASEBOARD_H, t_ + 0.024), b["yaw"], M["trim"], coll)
            if not inside:  # 위에서 보면 천장 그늘로 벽 윗면이 까맣게 나온다: 벽 색으로 덮는다
                top_c = gl_to_bl(b["center"])
                top_c.z = h_ + 0.002
                box(f"{n}_top", top_c, (w_, 0.004, t_), b["yaw"], wall_top(b["color"]), coll)
        wall_obs[n] = ob

    for b in (b for b in boxes if b["kind"] == "beam"):  # 보: 천장 밑에 뜬 상자 (밑은 통로)
        box(b["name"], gl_to_bl(b["center"]), b["size"], b["yaw"], paint(b["color"]), coll)

    def host_wall(o):
        oc = gl_to_bl(o["center"])
        best, bd = None, 1e9
        for n, b in walls.items():
            if abs(math.sin(b["yaw"] - o["yaw"])) > 0.1:
                continue
            dvec = oc.xy - gl_to_bl(b["center"]).xy
            along = Vector((math.cos(-b["yaw"]), math.sin(-b["yaw"])))
            dist = abs(dvec.x * along.y - dvec.y * along.x)
            if abs(dvec.dot(along)) <= b["size"][0] / 2 + 0.05 and dist < bd:
                best, bd = n, dist
        return best

    for o in (b for b in boxes if b["kind"] in ("window", "door", "opening", "cut")):  # cut: 달아 둔 문·창 자리, 그 문으로 바뀐 원래 문·창 (구멍만)
        n = host_wall(o)
        if not n:
            continue
        w_, h_, t_ = o["size"]
        cut = box(f"{o['name']}_cut", gl_to_bl(o["center"]), (w_, h_, t_ + 0.3), o["yaw"], None, coll)
        cut.hide_render, cut.display_type = True, "WIRE"
        mod = wall_obs[n].modifiers.new(f"cut_{o['name']}", "BOOLEAN")
        mod.operation, mod.object = "DIFFERENCE", cut
        try:
            mod.solver = "EXACT"
        except TypeError:
            pass
        virtual_closet = o["kind"] == "opening" and o.get("extras", {}).get("closet")
        if n in front or o["kind"] == "cut" or virtual_closet:  # 가상 장 전면도 웹과 같이 벽 구멍만 유지한다. 틀은 장 부재에 속한다.
            continue
        local = lambda dx, dy: Vector((dx, 0, dy))  # noqa: E731  (벽 방향 기준 오프셋)
        rot = wall_obs[n].rotation_euler.to_matrix()

        def piece(name, size, dx, dy, mat):
            c = gl_to_bl(o["center"]) + rot @ local(dx, dy)
            return bevel(box(name, c, size, o["yaw"], mat, coll), 0.003)

        # 틀은 구멍 안쪽 테두리에 벽 두께만큼 넣는다: 구멍 속 벽 단면(어두운 틈)이 안 보이게
        depth, F = t_ + 0.03, FRAME_W
        if o["kind"] == "window":
            glass = box(f"{o['name']}_glass", gl_to_bl(o["center"]), (w_ - 2 * F, h_ - 2 * F, 0.012), o["yaw"], M["glass"], coll)
            glass.visible_shadow = False  # Cycles 유리는 굴절이라 해를 막는다: 그림자에서 빼야 창으로 볕이 든다
            piece(f"{o['name']}_sill", (w_ + F, 0.035, depth + 0.05), 0, -h_ / 2 + 0.0175, M["trim"])
            piece(f"{o['name']}_mullion", (F * 0.6, h_ - 2 * F, 0.05), 0, 0, M["trim"])
        elif o["kind"] == "door":
            box(f"{o['name']}_leaf", gl_to_bl(o["center"]) + rot @ local(0, -F / 2), (w_ - 2 * F, h_ - F, 0.04),
                o["yaw"], M["door"], coll)
        piece(f"{o['name']}_top", (w_ - 2 * F, F, depth), 0, h_ / 2 - F / 2, M["trim"])  # 옆 틀과 겹치면 모서리가 까맣게 나온다
        piece(f"{o['name']}_l", (F, h_, depth), -w_ / 2 + F / 2, 0, M["trim"])
        piece(f"{o['name']}_r", (F, h_, depth), w_ / 2 - F / 2, 0, M["trim"])

    # 스캔 가구
    furn = furniture_templates(job.get("furniture_dir"))
    for o in (b for b in boxes if b["kind"] == "object"):
        w_, h_, d_ = o["size"]
        parts = o.get("extras", {}).get("builtin_parts")
        if parts:
            root = bpy.data.objects.new(o["name"], None)
            coll.objects.link(root)
            base = gl_to_bl(o["center"])
            base.z -= h_ / 2
            root.location, root.rotation_euler = base, (0, 0, -o["yaw"])
            body_color = (state.get("object_colors") or {}).get(o["name"])
            part_colors = (state.get("object_part_colors") or {}).get(o["name"]) or {}
            design = o["extras"].get("builtin_design") or {}
            front, metal = design.get("front") or {}, design.get("metal") or {}
            looks = {  # 재질 이름 → (색, 거칠기, 금속). 웹 planbuiltins.js와 같은 부재를 쓴다
                "white": (front.get("hex") or body_color or "#eeeae2", .2 if front.get("kind") == "gloss" else .65, 0),
                "niche": (part_colors.get("niche") or "#ded9cd", .65, 0),
                "gap": ("#2b2a28", .9, 0), "shade": (front.get("hex") or body_color or "#eeeae2", .9, 0), "metal": (metal.get("hex") or "#b9bbbc", .35, .9),
                "mirror": ("#e9eeee", .03, 1), "glass": ("#8c6a4a", .08, 0)}
            for part in parts:
                color, rough, shine = looks[part["material"]]
                more = {"Alpha": .35} if part["material"] == "glass" else {}  # 투과로 두면 속이 까맣게 잠긴다. 웹처럼 비쳐 보이게
                mat = principled(f"{o['name']}_{part['material']}", lin(color), rough=rough, metal=shine, **more)
                n, (pw, ph, pd) = part.get("ribs") or 1, part["size"]
                for i in range(n):  # 세로 살은 살마다 상자 하나 (사이 홈은 폭의 1/5)
                    cx = part["center"][0] + (i + .5 - n / 2) * pw / n
                    member = box(f"{o['name']}:{part['key']}" + (f":{i}" if n > 1 else ""), gl_to_bl([cx, *part["center"][1:]]),
                                 (pw / n * (.8 if n > 1 else 1), ph, pd), 0, mat, coll)
                    member.parent = root
            continue
        t = furn.get(o.get("category"))
        if t:
            root = bpy.data.objects.new(o["name"], None)
            coll.objects.link(root)
            base = gl_to_bl(o["center"])
            base.z -= h_ / 2
            root.location, root.rotation_euler = base, (0, 0, -o["yaw"])
            fit_furniture(t[0], t[1], (w_, h_, d_), root, coll)
        else:
            bevel(box(o["name"], gl_to_bl(o["center"]), o["size"], o["yaw"], M["object"], coll), 0.01)

    # 놓은 제품
    mdir = job.get("models_dir")
    cabinet_fallbacks = {b.get("extras",{}).get("placement_id") for b in boxes
                         if b.get("extras",{}).get("cabinet_fallback")}
    for pl in state.get("placements") or []:
        # 일반 맞춤장은 web/GLB 공통 부재로 그린다. 속을 막는 제품 상자는 만들지 않는다.
        if pl.get("cab") and pl.get("placement_id") not in cabinet_fallbacks:
            continue
        w_, h_, d_ = pl["size_m"]
        x, z = pl["center_xz"]
        base = pl.get("base_m") or 0.0  # 가구 위에 올려 둔 높이
        yaw = pl["yaw_rad"] - math.pi / 2  # glb.py와 같은 90° 보정
        path = os.path.join(mdir, f"{pl['sku']}.glb") if mdir else None
        if path and os.path.exists(path):
            root = bpy.data.objects.new(f"product_{pl['sku']}", None)
            coll.objects.link(root)
            for ob in import_glb(path):
                if ob.parent is None:
                    ob.parent = root
                for slot in getattr(ob, "material_slots", []):
                    if slot.material and slot.material.name.startswith("finish") and pl.get("hex"):
                        slot.material = slot.material.copy()
                        slot.material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = lin(pl["hex"])
                    elif slot.material and slot.material.name.split(".")[0] == "stone" and pl.get("top_hex"):  # 고른 상판 색
                        slot.material = slot.material.copy()
                        slot.material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = lin(pl["top_hex"])
                    dress(slot, pl.get("surface"))
            root.location, root.rotation_euler = (x, -z, base), (0, 0, -yaw)
        else:
            mat = principled(f"p_{pl['sku']}", lin(pl.get("hex") or "#F4F4F2"), rough=0.35)
            bevel(box(f"product_{pl['sku']}", Vector((x, -z, base + h_ / 2)), (w_, h_, d_), yaw, mat, coll), 0.01)

    # 장 칸에 끼운 빌트인 위로 이어지는 상판과 뒤 막음판 (glb.cover_boxes)
    for o in (b for b in boxes if b["name"].startswith(("cover:", "ceiling:", "worktop:", "rear:", "cabinet:", "assembly:"))):
        top = o.get("part") == "top"
        props = o.get("material") or {}
        color = (*lin(o["color"])[:3],props.get("opacity",1))
        glass = props.get("glass",False)
        mat = principled(f"cabinet_{o['color']}_{o.get('part')}_{props.get('roughness')}", color,
                         rough=props.get("roughness",0.35 if top else 0.5), metal=props.get("metallic",0),
                         **({"Transmission Weight":1-color[3],"Alpha":color[3],"IOR":1.45} if glass else {}))
        if props.get("emissive"):
            shader=mat.node_tree.nodes.get("Principled BSDF")
            shader.inputs["Emission Color"].default_value=lin(props["emissive"])
            shader.inputs["Emission Strength"].default_value=.65
        obj = box(o["name"], gl_to_bl(o["center"]), o["size"], o["yaw"], mat, coll)
        if glass:
            obj.visible_shadow = False
            if hasattr(mat,"surface_render_method"):
                mat.surface_render_method = "DITHERED"
        bevel(obj,0.0005 if glass else 0.003)

    # 사진 마감은 웹/GLB와 같은 서버 부재 좌표를 쓴다. 조명은 설치 미확인 시안이다.
    for part in (b for b in boxes if b.get("extras",{}).get("reference_part")):
        props=part.get("material") or {}
        material=principled(part["name"]+"_material",lin(part["color"]),rough=props.get("roughness",.7))
        if props.get("emissive"):
            shader=material.node_tree.nodes.get("Principled BSDF")
            shader.inputs["Emission Color"].default_value=lin(props["emissive"])
            shader.inputs["Emission Strength"].default_value=.65
        surface=part.get("extras",{}).get("reference_surface")
        if surface:
            mesh=bpy.data.meshes.new(part["name"])
            vertices=[(x,-z,surface["height_m"]) for x,z in surface["polygon_m"]]
            mesh.from_pydata(vertices,[],[list(reversed(t)) for t in surface["triangles"]])
            mesh.update()
            obj=bpy.data.objects.new(part["name"],mesh)
            coll.objects.link(obj)
            obj.data.materials.append(material)
        else:
            box(part["name"],gl_to_bl(part["center"]),part["size"],part["yaw"],material,coll)

    # 천장: 카메라에는 안 보이고 그림자만 낸다. 해는 창으로만 들어온다
    if floor:
        w, _, d = floor["size"]
        ceil = box("ceiling", Vector((center.x, center.y, ceiling_h + 0.05)), (w + 0.4, 0.1, d + 0.4), 0.0,
                   paint("#F4F3EF") if inside else None, coll)
        if not inside:
            ceil.visible_camera = ceil.visible_glossy = ceil.visible_transmission = False
        sf = next((b.get("extras", {}).get("ceiling_surface") for b in boxes if b["kind"] == "ceiling"), None)
        if sf:
            # 전체 천장에서 선택 영역만 뺀 뒤 해당 영역의 확인/스캔 높이에 같은 삼각형 면을 둔다.
            ring = sf["polygon_m"]
            n = len(ring)
            vertices = [(x,-z,ceiling_h-.2) for x,z in ring] + [(x,-z,ceiling_h+.3) for x,z in ring]
            order = list(range(n))
            if sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(ring,ring[1:]+ring[:1])) > 0:
                order.reverse()  # Blender xy 평면에서 위를 보는 순서
            sides = [[a,b,b+n,a+n] for a,b in zip(order,order[1:]+order[:1])]
            mesh = bpy.data.meshes.new("kitchen_ceiling_cut")
            mesh.from_pydata(vertices, [], [list(reversed(order)), [i+n for i in order]]+sides)
            mesh.update()
            cutter = bpy.data.objects.new("kitchen_ceiling_cut",mesh)
            coll.objects.link(cutter)
            cutter.hide_render = True
            cutter.display_type = "WIRE"
            mod = ceil.modifiers.new("selected_kitchen_ceiling", "BOOLEAN")
            mod.operation, mod.object, mod.solver = "DIFFERENCE", cutter, "EXACT"
            local = bpy.data.meshes.new("kitchen_ceiling")
            local.from_pydata([(x,-z,sf["height_m"]) for x,z in ring], [], sf["triangles"])
            local.update()
            patch = bpy.data.objects.new("kitchen_ceiling",local)
            coll.objects.link(patch)
            patch.data.materials.append(paint("#F6F6F3"))
            if not inside:
                patch.visible_camera = patch.visible_glossy = patch.visible_transmission = False

    return center, floor, ceiling_h, inside


FULL_M = 0.3  # 웹 walk.js ceilingHeight와 같은 규칙


def ceiling_height(tops: list[float]) -> float:
    """천장까지 닿는 벽(가장 높은 벽에서 FULL_M 안) 중 가장 낮은 높이. 스캔 벽 높이가 몇 cm씩 달라도 낮은 벽 위로 틈이 안 생긴다"""
    if not tops:
        return 2.4
    top = max(tops)
    return min(h for h in tops if h >= top - FULL_M)


def light_and_camera(center, floor, ceiling_h=2.4, sun_job=None, view=None, inside=False):
    sc = bpy.context.scene
    w, _, d = floor["size"] if floor else (6, 0, 6)
    extent = math.hypot(w, d)

    # 하늘: 위는 맑은 하늘색, 지평선은 밝게 (반사·간접광용)
    world = bpy.data.worlds.new("sky")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    grad = nt.nodes.new("ShaderNodeTexGradient")
    co = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(co.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.5, (0.95, 0.93, 0.9, 1)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 1.0, (0.55, 0.7, 0.95, 1)
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.55
    nt.nodes.remove(grad)
    if view and not inside:  # 밖에서 내려다볼 때 집 둘레는 웹 화면과 같은 바탕색으로 (빛은 하늘 그대로)
        back = nt.nodes.new("ShaderNodeBackground")
        back.inputs["Color"].default_value = lin(BACKDROP)
        path = nt.nodes.new("ShaderNodeLightPath")
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(path.outputs["Is Camera Ray"], mix.inputs["Fac"])
        nt.links.new(bg.outputs["Background"], mix.inputs[1])
        nt.links.new(back.outputs["Background"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], nt.nodes["World Output"].inputs["Surface"])

    # 해: 채광과 같은 해(날짜·시각·위치·북쪽)가 오면 그 방향·색·세기, 없으면 보기 좋은 기본 해
    sun = bpy.data.objects.new("LGT-sun", bpy.data.lights.new("LGT-sun", "SUN"))
    sun.data.angle = math.radians(0.53)  # 실제 해 크기: 그림자 가장자리가 또렷하다
    if sun_job:
        dx, dy, dz = sun_job["direction"]  # 웹 3D 좌표, 해 쪽
        to_sun = Vector((dx, -dz, dy)).normalized()
        sun.rotation_euler = (-to_sun).to_track_quat("-Z", "Y").to_euler()
        sun.data.color = lin(sun_job["color"])[:3]
        sun.data.energy = 7.0 * sun_job["intensity"] if sun_job.get("up") else 0.0
        if not sun_job.get("up"):
            bg.inputs["Strength"].default_value = 0.06  # 밤
        elif sun_job["altitude_deg"] < 10:
            bg.inputs["Strength"].default_value = 0.3  # 해 질 녘 하늘은 어둡다
    else:
        sun.data.energy, sun.data.angle = 6.0, math.radians(2.5)
        sun.data.color = (1.0, 0.98, 0.95)
        # 방 뒤쪽 위에서 카메라 쪽으로 비춘다: 가구 그림자가 카메라에 보이는 쪽 바닥에 떨어진다
        sun.rotation_euler = Vector((0.35, -0.55, -0.76)).normalized().to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(sun)

    # 천장 면광(천장 바로 아래): 창 없는 쪽도 어둡게 묻히지 않게 넓고 약하게
    fill = bpy.data.objects.new("LGT-fill", bpy.data.lights.new("LGT-fill", "AREA"))
    fill.data.shape, fill.data.size, fill.data.size_y = "RECTANGLE", w * 0.9, d * 0.9
    fill.data.energy = (1.5 if not sun_job else 2.0) * w * d
    fill.data.color = (1.0, 1.0, 1.0)
    fill.location = (center.x, center.y, ceiling_h - 0.02)
    sc.collection.objects.link(fill)

    # 카메라: 방 바닥·벽 윗모서리가 모두 들어오게 맞춘 뒤 조금 물린다
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 30
    cam.data.sensor_fit = "HORIZONTAL"
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.rotation_euler = (-VIEW_DIR).to_track_quat("-Z", "Y").to_euler()
    pts = []
    for z in (0.0, 2.4):
        for sx in (-1, 1):
            for sy in (-1, 1):
                pts += [center.x + sx * w / 2, center.y + sy * d / 2, z]
    rw = int(os.getenv("BLENDER_WIDTH") or 1600)  # 작은 서버는 줄여서 쓴다 (.env)
    sc.render.resolution_x, sc.render.resolution_y = rw, rw * 9 // 16
    if view:  # 웹 화면(3:2)과 같은 자리·방향·화각
        sc.render.resolution_y = rw * 2 // 3
        eye, target = gl_to_bl(view["pos"]), gl_to_bl(view["target"])
        cam.location = eye
        if (target - eye).length > 1e-6:
            cam.rotation_euler = (eye - target).to_track_quat("Z", "Y").to_euler()
        cam.data.sensor_fit = "VERTICAL"
        cam.data.angle_y = math.radians(view["fov"])
        cam.data.clip_start, cam.data.clip_end = 0.05, extent * 10
        return
    bpy.context.view_layer.update()
    loc, _ = cam.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), pts)
    cam.location = Vector(loc) + VIEW_DIR * extent * 0.02
    cam.data.clip_end = extent * 10


def render_settings(engine):
    sc = bpy.context.scene
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    if (engine or "CYCLES").upper() == "CYCLES":  # 기본: CPU 경로 추적 + 노이즈 제거 (i7 기준 30초 안팎)
        sc.render.engine = "CYCLES"
        print("render device:", use_device(sc))
        sc.cycles.samples = int(os.getenv("BLENDER_SAMPLES", 64))
        sc.cycles.use_denoising = True
        sc.cycles.max_bounces = 6
    else:
        sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
        ee = sc.eevee
        for attr, val in (("use_raytracing", True), ("use_shadows", True), ("taa_render_samples", 64),
                          ("use_gtao", True), ("fast_gi_method", "GLOBAL_ILLUMINATION")):
            if hasattr(ee, attr):
                try:
                    setattr(ee, attr, val)
                except (TypeError, ValueError):
                    pass
    vs = sc.view_settings
    for vt, look in (("AgX", "AgX - Medium High Contrast"), ("Filmic", "Medium High Contrast")):
        try:
            vs.view_transform = vt
            try:
                vs.look = look
            except TypeError:
                pass
            break
        except TypeError:
            continue
    vs.exposure = -0.3
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"


LAMP_W = {"pendant": 30.0, "ceiling_recessed": 25.0, "floor": 25.0, "wall": 15.0, "surface": 15.0, "under_cabinet": 8.0}  # 화면 연출 밝기, 제품 광량 아님


def add_lights(lights):
    """웹에 단 조명(js/pendant3d.js applyLightPose와 같은 자세)과 발광부 자리의 점광원. 웹 (x, y, z) = Blender (x, -z, y)"""
    coll = bpy.context.scene.collection
    for i, it in enumerate(lights or []):
        L, m = it["light"], it["model"]
        wrap = bpy.data.objects.new(f"light_{i}", None)
        coll.objects.link(wrap)
        wrap.location, wrap.rotation_euler = (L["center_xz"][0], -L["center_xz"][1], 0), (0, 0, -(L.get("row_rad") or 0))
        objs = import_glb(it["glb"])
        for ob in objs:
            if ob.parent is None:
                ob.parent = wrap
        node = {ob.name.split(".")[0]: ob for ob in objs}.get  # 같은 모델을 또 넣으면 이름 뒤에 .001이 붙는다
        tops = [ob for ob in objs if ob.parent is wrap]
        glow = []
        if m["place"] == "pendant":
            c, s_ = math.cos(L.get("row_rad") or 0), math.sin(L.get("row_rad") or 0)
            for k, names in enumerate(m["lamp_nodes"]):
                lp = (L.get("lamps") or [])[k] if k < len(L.get("lamps") or []) else None
                lamps = [node(names["lamp"])] if names.get("lamp") else tops
                if not lp or lp.get("cord_mm") is None:
                    for ob in lamps:
                        ob.hide_render = True
                        for ch in ob.children_recursive:
                            ch.hide_render = True
                    continue
                dx, dz = lp["anchor_xz"][0] - L["center_xz"][0], lp["anchor_xz"][1] - L["center_xz"][1]
                for ob in lamps:
                    ob.location = (dx * c + dz * s_, -(-dx * s_ + dz * c), lp["anchor_y_mm"] / 1000)
                node(names["cord"]).scale[2] = lp["cord_mm"] / m["cord"]["ref_mm"]
                node(names["shade_assembly"]).location[2] = -(m["above_cord_mm"] + lp["cord_mm"]) / 1000
                glow.append(node(names["emitter"]) or node(names["bottom"]))
        else:
            for ob in tops:
                ob.location[2] = (L.get("position_y_mm") or 0) / 1000
            if m["place"] == "under_cabinet":
                length, ref, cap = L.get("length_mm") or m["stretch"]["length_ref_mm"], m["stretch"]["length_ref_mm"], m["stretch"]["cap_t_mm"]
                for name in ("Profile", "Emitter"):
                    if node(name):
                        node(name).scale[0] = (length - 2 * cap) / (ref - 2 * cap)
                for k, name in enumerate(("EndCap_1", "EndCap_2")):
                    if node(name):
                        node(name).location[0] = (1 if k else -1) * (length - cap) / 2000
            glow.append(node("Emitter") or (tops[0] if tops else None))
        if L.get("on") is False:
            continue
        bpy.context.view_layer.update()
        for k, e in enumerate(g for g in glow if g):
            p = e.matrix_world.translation.copy()
            if m["place"] == "ceiling_recessed":
                p.z = min(p.z, (L.get("position_y_mm") or 0) / 1000 - 0.03)  # 발광부는 천장 속: 천장 아래에서 비춘다
            spot = m["place"] == "ceiling_recessed"  # 매입등은 아래로만 (천장면을 밝히지 않는다). 스폿은 기본으로 -Z(아래)를 본다
            lamp = bpy.data.objects.new(f"LGT-lamp_{i}_{k}", bpy.data.lights.new(f"LGT-lamp_{i}_{k}", "SPOT" if spot else "POINT"))
            if spot:
                lamp.data.spot_size, lamp.data.spot_blend = math.radians(110), 0.5
            lamp.data.energy, lamp.data.color, lamp.data.shadow_soft_size = LAMP_W.get(m["place"], 15.0), (1.0, 0.86, 0.69), 0.03
            lamp.location = p
            coll.objects.link(lamp)


def main():
    job = args()
    center, floor, ceiling_h, inside = build(job)
    add_lights(job.get("lights"))
    light_and_camera(center, floor, ceiling_h, job.get("sun"), job.get("camera"), inside)
    render_settings(job.get("engine"))
    if job.get("camera") and not inside:
        bpy.context.scene.view_settings.exposure = 0.15  # 지붕 없이 내려다보는 그림은 조금 밝게
    if job.get("out_png"):
        bpy.context.scene.render.filepath = job["out_png"]
        bpy.ops.render.render(write_still=True)
    if job.get("out_blend"):
        bpy.ops.wm.save_as_mainfile(filepath=job["out_blend"])


main()
