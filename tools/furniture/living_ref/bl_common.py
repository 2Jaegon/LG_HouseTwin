"""Blender 공통 도구: 형상(bmesh)·UV·재질·문 경첩·GLB 내보내기.

좌표 약속 (Blender 안): X 폭, Y 깊이(가구 정면 = -Y), Z 높이(바닥 0).
glTF로 내보내면 Y-up, 정면 +Z, 바닥 외곽 중심 원점이 된다 (export_yup).
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector


class Ctx:
    coll: bpy.types.Collection | None = None
    tex_dir: Path | None = None


# ---------------- 장면 ----------------

def reset() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.render.fps = 30


def new_collection(name: str) -> bpy.types.Collection:
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    Ctx.coll = c
    return c


def link(ob):
    Ctx.coll.objects.link(ob)
    return ob


def empty(name, loc=(0, 0, 0), rot=(0, 0, 0), parent=None):
    """빈 노드. parent가 있으면 loc·rot은 부모 기준 값."""
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.06
    link(e)
    if parent is not None:
        e.parent = parent
    e.location = loc
    e.rotation_euler = rot
    return e


def keep_parent(ob, parent) -> None:
    """지금 자리를 그대로 두고 부모를 붙인다."""
    bpy.context.view_layer.update()
    ob.parent = parent
    ob.matrix_parent_inverse = parent.matrix_world.inverted()


# ---------------- 재질 ----------------

def srgb_to_lin(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_lin(h: str):
    h = h.lstrip("#")
    return tuple(srgb_to_lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)) + (1.0,)


def _image(name: str, colorspace: str):
    path = Ctx.tex_dir / name
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = colorspace
    return img


def material(name, color="#FFFFFF", rough=0.5, metal=0.0, tex=None, normal_strength=0.0, emission=None, sheen=None):
    """glTF로 그대로 나가는 Principled 재질. tex='walnut_mid' → walnut_mid_color.jpg(+ _normal.png).
    sheen=(세기, 거칠기): 벨벳 결광 (glTF KHR_materials_sheen, three.js MeshPhysicalMaterial.sheen)."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:  # Blender 5: 항상 노드
        pass
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if tex:
        ti = nt.nodes.new("ShaderNodeTexImage")
        ti.image = _image(f"{tex}_color.jpg", "sRGB")
        ti.location = (-500, 250)
        nt.links.new(ti.outputs["Color"], bsdf.inputs["Base Color"])
        if normal_strength > 0:
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = _image(f"{tex}_normal.png", "Non-Color")
            tn.location = (-700, -200)
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nm.inputs["Strength"].default_value = normal_strength
            nm.location = (-300, -200)
            nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    else:
        bsdf.inputs["Base Color"].default_value = hex_lin(color)
    if sheen:
        bsdf.inputs["Sheen Weight"].default_value = 1.0               # glTF 내보내기는 세기를 sheenColor(=Tint)로만 쓴다
        bsdf.inputs["Sheen Roughness"].default_value = sheen[1]
        bsdf.inputs["Sheen Tint"].default_value = (sheen[0], sheen[0], sheen[0], 1.0)
    if emission:
        bsdf.inputs["Emission Color"].default_value = hex_lin(emission[0])
        bsdf.inputs["Emission Strength"].default_value = emission[1]
    m.diffuse_color = hex_lin(color)
    return m


# ---------------- 형상 (bmesh) ----------------

def bm_join(parts):
    out = bmesh.new()
    for b in parts:
        me = bpy.data.meshes.new("_tmp")
        b.to_mesh(me)
        b.free()
        out.from_mesh(me)
        bpy.data.meshes.remove(me)
    return out


def bm_box(size, center=(0, 0, 0), bevel=0.0, seg=2):
    """size (x,y,z) m, center 중심. bevel: 모서리 둥글림 m."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0] + center[0], v.co.y * size[1] + center[1], v.co.z * size[2] + center[2]))
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, offset_type="OFFSET", segments=seg,
                        profile=0.5, affect="EDGES", clamp_overlap=True)
    return bm


def bm_box_mm(x0, y0, z0, x1, y1, z1, bevel=0.0, seg=2):
    """두 모서리 좌표(m)로 상자."""
    return bm_box((x1 - x0, y1 - y0, z1 - z0), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), bevel, seg)


def bm_tube(p0, p1, r, segs=20):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r, depth=d.length)
    rot = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation((p0 + p1) / 2) @ rot, verts=bm.verts)
    return bm


def bm_sphere(r, center, u=20, v=12):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    bmesh.ops.translate(bm, vec=Vector(center), verts=bm.verts)
    return bm


def bm_lathe(profile, segs=64, center=(0.0, 0.0), uv_tile=None, uv_swap=False):
    """profile: [(반지름, z), ...] 아래 중심 → 바깥 → 위 중심 순. Z축으로 돌려 닫힌 입체를 만든다.
    uv_tile을 주면 둘레(u)·단면 길이(v)로 UV를 펴서 쓴다 (상자 투영의 늘어남 없음). uv_swap: u·v 바꿈 (나뭇결을 세로로)."""
    bm = bmesh.new()
    rings = []
    face_uv = []
    for r, z in profile:
        if r < 1e-7:
            rings.append([bm.verts.new((center[0], center[1], z))])
        else:
            rings.append([bm.verts.new((center[0] + r * math.cos(2 * math.pi * k / segs),
                                        center[1] + r * math.sin(2 * math.pi * k / segs), z)) for k in range(segs)])
    vcum = [0.0]
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        vcum.append(vcum[-1] + math.hypot(r1 - r0, z1 - z0))
    circ = 2 * math.pi * max(r for r, _ in profile)
    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        if len(a) == 1 and len(b) == 1:
            continue
        for k in range(segs):
            ua, ub = circ * k / segs, circ * (k + 1) / segs
            if len(a) == 1:
                f = bm.faces.new((a[0], b[k], b[(k + 1) % segs]))
                uvs = {a[0]: ((ua + ub) / 2, vcum[i]), b[k]: (ua, vcum[i + 1]), b[(k + 1) % segs]: (ub, vcum[i + 1])}
            elif len(b) == 1:
                f = bm.faces.new((a[k], a[(k + 1) % segs], b[0]))
                uvs = {a[k]: (ua, vcum[i]), a[(k + 1) % segs]: (ub, vcum[i]), b[0]: ((ua + ub) / 2, vcum[i + 1])}
            else:
                f = bm.faces.new((a[k], a[(k + 1) % segs], b[(k + 1) % segs], b[k]))
                uvs = {a[k]: (ua, vcum[i]), a[(k + 1) % segs]: (ub, vcum[i]), b[(k + 1) % segs]: (ub, vcum[i + 1]),
                       b[k]: (ua, vcum[i + 1])}
            face_uv.append((f, uvs))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if uv_tile:
        _apply_face_uv(bm, face_uv, uv_tile, uv_swap)
    return bm


def _apply_face_uv(bm, face_uv, tile, swap=False, rest_box=None):
    """면마다 꼭짓점 → (u, v) m 값으로 UV를 쓴다. 나머지 면(뚜껑 등)은 상자 투영."""
    uvl = bm.loops.layers.uv.verify()
    for f, uvs in face_uv:
        for lp in f.loops:
            u, v = uvs[lp.vert]
            lp[uvl].uv = (v / tile, u / tile) if swap else (u / tile, v / tile)
    have = {fu[0] for fu in face_uv}
    rest = [f for f in bm.faces if f not in have]
    for f in rest:
        nrm = f.normal
        a = max(range(3), key=lambda i: abs(nrm[i]))
        u_ax, v_ax = [i for i in range(3) if i != a]
        for lp in f.loops:
            lp[uvl].uv = (lp.vert.co[u_ax] / tile, lp.vert.co[v_ax] / tile)


def round_profile(r_out, z0, z1, edge_r, r_in=0.0, n=6, top_edge=None, bottom_edge=None):
    """원판(또는 원통) 단면: 위·아래 모서리를 반지름 edge_r로 둥글린 lathe용 단면."""
    te = edge_r if top_edge is None else top_edge
    be = edge_r if bottom_edge is None else bottom_edge
    pts = [(r_in, z0)]
    for k in range(n + 1):
        a = -math.pi / 2 + (math.pi / 2) * k / n
        pts.append((r_out - be + be * math.cos(a), z0 + be + be * math.sin(a)))
    for k in range(n + 1):
        a = (math.pi / 2) * k / n
        pts.append((r_out - te + te * math.cos(a), z1 - te + te * math.sin(a)))
    pts.append((r_in, z1))
    return pts


def _remap(t, half, r, frac=0.28):
    """균일 격자 좌표 t(-0.5~0.5) → 둥근 모서리 구간에 점이 몰리게 옮긴 좌표(-half~half)."""
    u = t + 0.5
    inner = max(half - r, 0.0)
    if r <= 1e-6:
        return (u - 0.5) * 2 * half
    if u < frac:
        return -half + (u / frac) * r
    if u > 1 - frac:
        return half - ((1 - u) / frac) * r
    return -inner + (u - frac) / (1 - 2 * frac) * 2 * inner


def bm_softbox(size, center=(0, 0, 0), r=(0.03, 0.03, 0.03), cuts=14, bulge=(0.0, 0.0, 0.0)):
    """모서리가 축마다 다른 반지름으로 둥근 상자 (쿠션·덩어리). bulge: 면 가운데가 부푼 정도 (축별 m, Z는 윗면만)."""
    hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
    rx, ry, rz = (min(r[0], hx), min(r[1], hy), min(r[2], hz))
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    ix, iy, iz = hx - rx, hy - ry, hz - rz
    for v in bm.verts:
        p = Vector((_remap(v.co.x, hx, rx), _remap(v.co.y, hy, ry), _remap(v.co.z, hz, rz)))
        q = Vector((max(-ix, min(ix, p.x)), max(-iy, min(iy, p.y)), max(-iz, min(iz, p.z))))
        d = p - q
        e = Vector((d.x / rx if rx else 0, d.y / ry if ry else 0, d.z / rz if rz else 0))
        if e.length > 1e-9:
            e.normalize()
            p = q + Vector((e.x * rx, e.y * ry, e.z * rz))
        # 면 가운데 부풂: 그 축의 바깥 면에서 가장자리로 갈수록 0
        wx = (1 - min(1, (p.y / hy) ** 2)) * (1 - min(1, (p.z / hz) ** 2))
        wy = (1 - min(1, (p.x / hx) ** 2)) * (1 - min(1, (p.z / hz) ** 2))
        wz = (1 - min(1, (p.x / hx) ** 2)) * (1 - min(1, (p.y / hy) ** 2))
        p.x += math.copysign(bulge[0] * wx * min(1, abs(p.x) / hx) ** 4, p.x)
        p.y += math.copysign(bulge[1] * wy * min(1, abs(p.y) / hy) ** 4, p.y)
        if p.z > 0:                                  # 위만 부풀린다 (바닥·받침에 닿는 아랫면은 평평)
            p.z += bulge[2] * wz * min(1, p.z / hz) ** 4
        v.co = p + Vector(center)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    return bm


def bm_sweep(path, profile_at, closed_path=False, caps=True, uv_tile=None):
    """path: [(x,y,z)] 점들, profile_at(i, s) → [(u, w)] (u: 진행 방향 왼쪽 수평, w: 위). 단면은 닫힌 고리.
    uv_tile을 주면 길이 방향(u)·단면 둘레(v)로 UV를 편다."""
    bm = bmesh.new()
    P = [Vector(p) for p in path]
    n = len(P)
    rings = []
    for i, p in enumerate(P):
        a = P[(i - 1) % n] if (closed_path or i > 0) else P[i]
        b = P[(i + 1) % n] if (closed_path or i < n - 1) else P[i]
        t = (b - a)
        t.z = 0
        t.normalize()
        left = Vector((-t.y, t.x, 0))
        prof = profile_at(i, i / (n - 1 if not closed_path else n))
        rings.append([bm.verts.new(p + left * u + Vector((0, 0, w))) for u, w in prof])
    face_uv = loft_faces(bm, rings, closed_path)
    if caps and not closed_path:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if uv_tile:
        _apply_face_uv(bm, face_uv, uv_tile)
    return bm


def loft_faces(bm, rings, closed_path=False):
    """고리(같은 점 개수, 각 고리는 닫힘)들을 사각 면으로 잇고, 면별 UV 값(m)을 돌려준다."""
    m = len(rings[0])
    ucum = [0.0]
    for ra, rb in zip(rings, rings[1:]):
        ca = sum((v.co for v in ra), Vector()) / m
        cb = sum((v.co for v in rb), Vector()) / m
        ucum.append(ucum[-1] + (cb - ca).length)
    vc = []
    for ring in rings:
        acc = [0.0]
        for k in range(m):
            acc.append(acc[-1] + (ring[(k + 1) % m].co - ring[k].co).length)
        vc.append(acc)
    out = []
    n = len(rings)
    idx = list(range(n - 1)) + ([n - 1] if closed_path else [])
    for i in idx:
        ra, rb = rings[i], rings[(i + 1) % n]
        ub = ucum[i + 1] if i + 1 < n else ucum[-1] + (ucum[1] - ucum[0])
        for k in range(m):
            f = bm.faces.new((ra[k], ra[(k + 1) % m], rb[(k + 1) % m], rb[k]))
            va0, va1 = vc[i][k], vc[i][k + 1]
            vb0, vb1 = vc[(i + 1) % n][k], vc[(i + 1) % n][k + 1]
            out.append((f, {ra[k]: (ucum[i], va0), ra[(k + 1) % m]: (ucum[i], va1),
                            rb[(k + 1) % m]: (ub, vb1), rb[k]: (ub, vb0)}))
    return out


def bm_outline_slab(outline, z0, z1, edge_r=0.0, n=4):
    """닫힌 평면 윤곽(반시계, (x,y))을 z0~z1로 세운 판. 위·아래 모서리를 edge_r로 둥글린다."""
    pts = [Vector((x, y, 0)) for x, y in outline]
    m = len(pts)
    normals = []
    for i in range(m):
        a, b = pts[i - 1], pts[(i + 1) % m]
        t = (b - a).normalized()
        normals.append(Vector((t.y, -t.x, 0)))  # 반시계 윤곽의 바깥쪽
    levels = []
    if edge_r > 0:
        for k in range(n + 1):
            a = -math.pi / 2 + (math.pi / 2) * k / n
            levels.append((edge_r * (math.cos(a) - 1), z0 + edge_r + edge_r * math.sin(a)))
        for k in range(n + 1):
            a = (math.pi / 2) * k / n
            levels.append((edge_r * (math.cos(a) - 1), z1 - edge_r + edge_r * math.sin(a)))
    else:
        levels = [(0.0, z0), (0.0, z1)]
    bm = bmesh.new()
    rings = [[bm.verts.new(pts[i] + normals[i] * off + Vector((0, 0, z))) for i in range(m)] for off, z in levels]
    for ra, rb in zip(rings, rings[1:]):
        for k in range(m):
            bm.faces.new((ra[k], ra[(k + 1) % m], rb[(k + 1) % m], rb[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


# ---------------- UV ----------------

def box_uv(bm, tile=1.0, grain="x", offset=(0.0, 0.0)):
    """면 방향별 상자 투영 UV. tile: 텍스처 한 장이 덮는 길이(m). grain: 결이 흐를 축 (x·y·z)."""
    bm.normal_update()
    uvl = bm.loops.layers.uv.verify()
    gi = "xyz".index(grain)
    for f in bm.faces:
        nrm = f.normal
        a = max(range(3), key=lambda i: abs(nrm[i]))
        axes = [i for i in range(3) if i != a]
        if gi in axes:
            u_ax, v_ax = gi, axes[0] if axes[1] == gi else axes[1]
        else:
            u_ax, v_ax = axes
        for lp in f.loops:
            co = lp.vert.co
            lp[uvl].uv = (co[u_ax] / tile + offset[0], co[v_ax] / tile + offset[1])


def mesh_obj(name, bm, mat, parent=None, smooth=True, sharp_deg=50.0, uv=None):
    """bmesh → 객체. 매끈 셰이딩 + sharp_deg보다 꺾인 모서리는 날카롭게. uv=dict(tile, grain), "keep"이면 이미 쓴 UV 유지."""
    if uv != "keep":
        box_uv(bm, **(uv or {}))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if isinstance(mat, (list, tuple)):
        for m in mat:
            me.materials.append(m)
    else:
        me.materials.append(mat)
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        if sharp_deg:
            me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    ob = bpy.data.objects.new(name, me)
    link(ob)
    if parent is not None:
        keep_parent(ob, parent)
    return ob


# ---------------- 문·서랍 ----------------

def hinge_door(name, root, hinge, side="left", flap=False, open_deg=90.0):
    """경첩 문 노드를 만든다 (패널은 나중에 keep_parent로 붙인다).
    side='left': 정면에서 볼 때 왼쪽 경첩 (setDoorOpen 기준 open<0), 'right': open>0.
    flap=True: 아래 경첩으로 앞으로 젖히는 문. 노드 로컬 Y가 가구 X축과 같도록 부모(<name>_axis)를 돌려 둔다
    → 기존 setDoorOpen(rotation.y)으로 그대로 열린다. 반환 (문 노드, motion dict)."""
    if flap:
        axis = empty(f"{name}_axis", loc=hinge, rot=(0, math.pi / 2, 0), parent=root)
        door = empty(name, parent=axis)
        open_rad = math.radians(open_deg)
        motion = {"node": name, "type": "hinge", "axis": "Y", "closed": 0, "open": round(open_rad, 6),
                  "worldAxis": "X", "pivot": "bottom_flap"}
    else:
        door = empty(name, loc=hinge, parent=root)
        open_rad = -math.radians(open_deg) if side == "left" else math.radians(open_deg)
        motion = {"node": name, "type": "hinge", "axis": "Y", "closed": 0, "open": round(open_rad, 6)}
    door["_open"] = open_rad
    return door, motion


def slide_node(name, root, axis, distance):
    """미닫이·서랍. axis: glTF 축 'X'(폭) 또는 'Z'(앞으로). distance m."""
    node = empty(name, parent=root)
    node["_slide"] = (axis, distance)
    return node, {"node": name, "type": "slide", "axis": axis, "closed": 0, "open": round(distance, 6)}


def animate_motions(nodes, frames=30):
    """각 문 노드에 '<이름>_open' 동작(액션)을 만든다. 크기별로 이름이 겹치니 내보내기 직전에 이름을 맞춘다."""
    for node in nodes:
        node.animation_data_create()
        if "_open" in node:
            node.rotation_euler = (0, 0, 0)
            node.keyframe_insert("rotation_euler", index=2, frame=1)
            node.rotation_euler = (0, 0, node["_open"])
            node.keyframe_insert("rotation_euler", index=2, frame=frames)
            node.rotation_euler = (0, 0, 0)
        else:
            axis, dist = node["_slide"]
            idx, sign = (0, 1) if axis == "X" else (1, -1)   # glTF +Z(앞) = Blender -Y
            node.keyframe_insert("location", index=idx, frame=1)
            loc = list(node.location)
            loc[idx] += sign * dist
            node.location = loc
            node.keyframe_insert("location", index=idx, frame=frames)
            loc[idx] -= sign * dist
            node.location = loc
        act = node.animation_data.action
        act.name = f"{node.name}__open"
        node["_action"] = act.name


def name_actions_for_export(nodes):
    """이 크기 문 노드의 액션 이름을 '<노드>_open'으로, 나머지는 잠시 다른 이름으로."""
    mine = {n.animation_data.action for n in nodes if n.animation_data and n.animation_data.action}
    for a in bpy.data.actions:
        if a not in mine and not a.name.startswith("_park_"):
            a.name = "_park_" + a.name
    for n in nodes:
        n.animation_data.action.name = f"{n.name}_open"


def park_actions(nodes):
    for n in nodes:
        if n.animation_data and n.animation_data.action:
            n.animation_data.action.name = f"_park_{n.name}_{id(n) % 997}"


# ---------------- 내보내기 ----------------

def layer_collection(coll, lc=None):
    lc = lc or bpy.context.view_layer.layer_collection
    if lc.collection == coll:
        return lc
    for ch in lc.children:
        f = layer_collection(coll, ch)
        if f:
            return f
    return None


def export_glb(path: Path, coll) -> None:
    bpy.context.view_layer.active_layer_collection = layer_collection(coll)
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(path), export_format="GLB", use_active_collection=True,
        use_active_collection_with_nested=True, export_yup=True, export_apply=True, export_extras=False,
        export_animations=True, export_animation_mode="ACTIONS", export_image_format="AUTO",
        export_cameras=False, export_lights=False, export_texcoords=True, export_normals=True,
        export_tangents=False, export_materials="EXPORT", export_def_bones=False,
    )


def patch_glb(path: Path, root_extras: dict, asset_extras: dict | None = None) -> dict:
    """내보낸 GLB의 JSON에 FurnitureRoot extras(None 포함)를 쓴다. 바이너리는 그대로 둔다."""
    b = path.read_bytes()
    clen, _ = struct.unpack("<II", b[12:20])
    j = json.loads(b[20:20 + clen])
    rest = b[20 + clen:]
    for nd in j["nodes"]:
        if nd.get("name") == "FurnitureRoot":
            nd["extras"] = root_extras
    if asset_extras:
        j["asset"]["extras"] = asset_extras
    js = json.dumps(j, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    js += b" " * ((4 - len(js) % 4) % 4)
    total = 12 + 8 + len(js) + len(rest)
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js + rest)
    return j


def world_bbox(objs):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    lo = Vector((1e9, 1e9, 1e9))
    hi = -lo
    for ob in objs:
        if ob.type != "MESH":
            continue
        ev = ob.evaluated_get(dg)
        for c in ev.bound_box:
            w = ev.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))
    return lo, hi
