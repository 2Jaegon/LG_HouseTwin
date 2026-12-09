"""이중 커튼 1세트 GLB를 Blender에서 만든다 (사양 파일 숫자만 쓴다).

    blender -b --factory-startup --python tools/furniture/curtain_ref/bl_build.py -- --out <OUT> [--no-copy]

입력: <OUT>/textures/{inner_weave,outer_weave,outer_normal}.png (make_textures.py)
출력: <OUT>/double_wave.blend, <OUT>/double_wave.glb, apps/web/models/curtains/double_wave.glb(복사)

좌표(Blender): X = 실내에서 본 오른쪽, -Y = 실내 쪽, Z 위. glTF로 내보내면 +Z = 실내, Y 위.
기준 상태: 레일 윗면 2,300 mm, 레일 3,000 mm, 닫힘. 편집기는 노드 위치·모양 키 가중치만 바꾼다.
주름 칸 하나 = 물결 한 주기 (x 0 ~ 닫힘 간격, 원점 왼쪽 끝, 깊이 0 = 레일 선). 모양 키:
  stack  닫힘(넓은 간격·얕은 물결) → 모임(좁은 간격·깊은 물결). 원단 길이는 같다 (designs.amp_for_arc).
  drop   헤딩 아래 ~ 밑단 위를 비율로 늘려 밑단을 1,000 mm 내린다. 헤딩·밑단 두께는 그대로.
"""
from __future__ import annotations

import math
import shutil
import sys
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "living_ref"))

import bl_common as B  # noqa: E402
from curtain_ref import designs  # noqa: E402

COLS = 24                 # 칸 가로 칸 수
BODY_ROWS = 30            # 밑단 위 ~ 헤딩 아래 세로 칸 수 (밑단 1 + 몸통 30 + 헤딩 1 = 32)
HEM_MM, HEADING_MM = 60, 80
HEM_BACK_MM, HEADING_BACK_MM = 4, 3   # 접은 밑단·헤딩 테이프 두께
FLARE = 0.05              # 닫혔을 때 아래로 갈수록 물결이 5% 깊어짐 (사진 2의 자연스러운 늘어짐). 모인 상태엔 없음
TILES = {"inner": 2, "outer": 3}      # 칸 하나(원단 한 주기)에 텍스처 반복 수 → 칸 이음매에서 직조가 이어진다


def mm(v):
    return v / 1000.0


def module_mesh(spec: dict, key: str):
    """칸 메쉬 데이터 (꼭짓점 기준·stack·drop 좌표, 면, UV)."""
    L = spec["layers"][key]
    pc, ps = mm(L["pitch_closed_mm"]), mm(L["pitch_stack_mm"])
    ac, a_s = mm(L["amp_closed_mm"]), mm(L["amp_stack_mm"])
    bottom = mm(spec["floor_gap_mm"])
    top = mm(spec["ref"]["rail_top_mm"] - spec["rail"]["panel_top_below_rail_mm"])
    hem_top, head_bot = bottom + mm(HEM_MM), top - mm(HEADING_MM)
    rows = [bottom] + [hem_top + (head_bot - hem_top) * i / BODY_ROWS for i in range(BODY_ROWS + 1)] + [top]
    arc = L["fullness"] * L["pitch_closed_mm"]
    tile = mm(arc) / TILES[key]

    def drop(z):
        if z <= hem_top + 1e-9:
            return -1.0
        if z >= head_bot - 1e-9:
            return 0.0
        return -1.0 * (head_bot - z) / (head_bot - hem_top)

    # 닫힘 물결: 마루가 둥근 S자 (designs.wave_point). 모인 물결은 좁은 사인 (주름이 접힌 모양)
    beta = L["closed_beta"]
    closed = [designs.wave_point(pc, ac, 2 * math.pi * k / COLS, beta) for k in range(COLS + 1)]
    # 닫힘 물결의 누적 길이 → u (칸 끝에서 정확히 TILES 반복)
    pts = closed
    s = [0.0]
    for a, b in zip(pts, pts[1:]):
        s.append(s[-1] + math.dist(a, b))
    us = [TILES[key] * v / s[-1] for v in s]

    base, stack, dropk, uv = [], [], [], []

    def add(r, k, back):
        z = rows[r]
        t = 2 * math.pi * k / COLS
        flare = 1 + FLARE * (top - z) / (top - bottom)
        cx, cz = closed[k]
        base.append((cx, -cz * flare + back, z))
        stack.append((ps * k / COLS, -a_s * math.sin(t) + back, z))
        dropk.append((cx, -cz * flare + back, z + drop(z)))
        uv.append((us[k], z / tile))

    nr = len(rows)
    for r in range(nr):
        for k in range(COLS + 1):
            add(r, k, 0.0)
    f = lambda r, k: r * (COLS + 1) + k  # noqa: E731
    faces = [(f(r, k), f(r, k + 1), f(r + 1, k + 1), f(r + 1, k)) for r in range(nr - 1) for k in range(COLS)]
    for (r0, r1, back) in ((0, 1, mm(HEM_BACK_MM)), (nr - 2, nr - 1, mm(HEADING_BACK_MM))):  # 뒤판(벽 쪽 +Y)
        start = len(base)
        for r in (r0, r1):
            for k in range(COLS + 1):
                add(r, k, back)
        b = lambda i, k, start=start: start + i * (COLS + 1) + k  # noqa: E731
        faces += [(b(0, k), b(1, k), b(1, k + 1), b(0, k + 1)) for k in range(COLS)]
        edge_r, edge_i = (r0, 0) if r0 == 0 else (r1, 1)  # 밑단은 아래, 헤딩은 위를 닫는다
        faces += [(f(edge_r, k), b(edge_i, k), b(edge_i, k + 1), f(edge_r, k + 1)) for k in range(COLS)]
    return {"base": base, "stack": stack, "drop": dropk, "faces": faces, "uv": uv}


def build_module(name: str, data: dict, mat) -> bpy.types.Mesh:
    me = bpy.data.meshes.new(name)
    me.from_pydata(data["base"], [], data["faces"])
    me.update()
    uvl = me.uv_layers.new(name="UVMap")
    for loop in me.loops:
        uvl.data[loop.index].uv = data["uv"][loop.vertex_index]
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(mat)
    return me


def add_keys(ob, data):
    ob.shape_key_add(name="Basis", from_mix=False)
    for key in ("stack", "drop"):
        kb = ob.shape_key_add(name=key, from_mix=False)
        kb.value = 0.0          # Blender 5.3은 새 키를 1.0으로 만든다 → 기준(닫힘·기준 길이)으로 되돌림
        for i, co in enumerate(data[key]):
            kb.data[i].co = co


def tex_node(nt, path: Path, colorspace: str, loc):
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(str(path), check_existing=True)
    n.image.colorspace_settings.name = colorspace
    n.location = loc
    return n


def fabric_material(name, tex_dir: Path, base_png: str, factor_hex: str, rough: float, *, alpha: bool,
                    normal_png: str | None = None, sheen=None):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    t = tex_node(nt, tex_dir / base_png, "sRGB", (-700, 250))
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs[0].default_value = 1.0
    mix.inputs[7].default_value = B.hex_lin(factor_hex)   # B 색 = 재질 색 계수 (glTF baseColorFactor)
    mix.location = (-350, 250)
    nt.links.new(t.outputs["Color"], mix.inputs[6])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = 0.0
    if alpha:
        nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
        if hasattr(m, "blend_method"):
            m.blend_method = "BLEND"
    if normal_png:
        tn = tex_node(nt, tex_dir / normal_png, "Non-Color", (-700, -200))
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 0.6
        nm.location = (-350, -200)
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    if sheen:
        bsdf.inputs["Sheen Weight"].default_value = 1.0
        bsdf.inputs["Sheen Roughness"].default_value = sheen[1]
        bsdf.inputs["Sheen Tint"].default_value = (sheen[0], sheen[0], sheen[0], 1.0)
    m.use_backface_culling = False                       # 양면 (glTF doubleSided)
    m.diffuse_color = B.hex_lin(factor_hex)
    return m


def build(out: Path) -> Path:
    spec = designs.spec()
    tex = out / "textures"
    B.reset()
    coll = B.new_collection("Curtain")
    r = spec["rail"]
    ref_len, rail_top = mm(spec["ref"]["rail_len_mm"]), mm(spec["ref"]["rail_top_mm"])
    rail_bot = rail_top - mm(r["h_mm"])
    zi, zo = mm(r["inner_z_mm"]), mm(r["outer_z_mm"])
    y_front, y_back = -(zo + 0.020), -(zi - 0.020)       # 레일 윗판 깊이 범위 (Blender y)

    metal = B.material("Rail_Metal", "#F1F1EE", rough=0.45, metal=0.0)
    sheer = fabric_material("Inner_Sheer", tex, "inner_weave.png", spec["layers"]["inner"]["color_hex"], 0.7, alpha=True)
    cream = next(c["hex"] for c in spec["colors"] if c["id"] == spec["default_color"])
    fabric = fabric_material("Outer_Fabric", tex, "outer_weave.png", cream, 0.88, alpha=False,
                             normal_png="outer_normal.png", sheen=(0.35, 0.5))

    root = B.empty("CurtainSet")
    rail = B.empty("Rail", parent=root)
    track = 0.014
    body = B.bm_join([B.bm_box_mm(-0.5, y_front, rail_top - 0.005, 0.5, y_back, rail_top),
                      B.bm_box_mm(-0.5, -zi - track, rail_bot, 0.5, -zi + track, rail_top - 0.005),
                      B.bm_box_mm(-0.5, -zo - track, rail_bot, 0.5, -zo + track, rail_top - 0.005)])
    rb = B.mesh_obj("Rail_Body", body, metal, parent=rail)
    rb.scale.x = (spec["ref"]["rail_len_mm"] - 2 * r["cap_mm"]) / 1000.0  # 편집기가 (길이 − 2·캡)/1000으로 바꾼다
    cap = mm(r["cap_mm"])
    for side, sign in (("L", -1), ("R", 1)):
        ob = B.mesh_obj(f"Rail_Cap_{side}", B.bm_box_mm(-cap / 2, y_front - 0.002, rail_bot - 0.002, cap / 2, y_back + 0.002, rail_top),
                        metal, parent=rail)
        ob.location.x = sign * (ref_len / 2 - cap / 2)
    bracket = B.bm_join([B.bm_box_mm(-0.02, -0.004, rail_top - 0.090, 0.02, 0.0, rail_top - 0.005),       # 벽판
                         B.bm_box_mm(-0.015, -zi + track, rail_top - 0.011, 0.015, 0.0, rail_top - 0.005),  # 벽 ~ 속 트랙
                         B.bm_box_mm(-0.015, -zo + track, rail_top - 0.011, 0.015, -zi - track, rail_top - 0.005)])
    first = B.mesh_obj("Rail_Bracket_01", bracket, metal, parent=rail)
    nb = r["brackets_max"]
    for i in range(nb):
        ob = first if i == 0 else bpy.data.objects.new(f"Rail_Bracket_{i + 1:02d}", first.data)
        if i:
            B.link(ob)
            ob.parent = rail
        ob.location.x = -ref_len / 2 + 0.1 + (ref_len - 0.2) * i / (nb - 1)

    counts = designs.ref_counts(spec)
    for key in ("inner", "outer"):
        L = spec["layers"][key]
        data = module_mesh(spec, key)
        me = build_module(L["mesh"], data, sheer if key == "inner" else fabric)
        z = zi if key == "inner" else zo
        pc = mm(L["pitch_closed_mm"])
        fixed = ref_len / 2 - cap
        keyed = False
        for side, sign in (("L", -1), ("R", 1)):
            host = B.empty(f"{L['prefix']}_{side}", loc=(0, -z, 0), parent=root)
            lead = -sign * mm(spec["overlap_mm"]) / 2
            for i in range(L["modules_max"]):
                ob = bpy.data.objects.new(f"{L['prefix']}_{side}_M{i:02d}", me)
                B.link(ob)
                ob.parent = host
                if not keyed:
                    add_keys(ob, data)   # 모양 키는 메쉬에 붙는다 → 같은 메쉬를 쓰는 칸 전부 공유
                    keyed = True
                if i < counts[key]:
                    x = lead - (i + 1) * pc if side == "L" else lead + i * pc
                else:            # 안 쓰는 칸: 숨기지 않고 레일 끝 모임 자리에 겹쳐 둔다 (편집기가 창마다 정함)
                    x = -fixed if side == "L" else fixed - pc
                ob.location = (x, 0, 0)

    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "double_wave.blend"))
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_mainfile()
    glb = out / "double_wave.glb"
    bpy.context.view_layer.active_layer_collection = B.layer_collection(coll)
    bpy.ops.export_scene.gltf(
        filepath=str(glb), export_format="GLB", use_active_collection=True, use_active_collection_with_nested=True,
        export_yup=True, export_apply=False, export_extras=False, export_animations=False,
        export_morph=True, export_morph_normal=True, export_morph_tangent=False, export_image_format="AUTO",
        export_cameras=False, export_lights=False, export_texcoords=True, export_normals=True, export_tangents=False,
        export_materials="EXPORT")
    return glb


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = Path(argv[argv.index("--out") + 1]).resolve()
    glb = build(out)
    if "--no-copy" not in argv:
        dst = ROOT / "apps/web/models/curtains/double_wave.glb"
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(glb, dst)
        print("copied", dst)
    print("built", glb, glb.stat().st_size)


main()
