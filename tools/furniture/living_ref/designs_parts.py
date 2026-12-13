"""가구별 형상. 함수 하나가 (FurnitureRoot, 크기 s·m·l)을 받아 부품을 만들고 dict를 돌려준다.

반환: design_mm [폭, 깊이, 높이], motions(웹 setDoorOpen용), nodes(문 노드), params(크기 값).
크기를 바꿀 때는 폭(필요하면 깊이)만 바꾸고 다리 굵기·좌면 높이·상판 두께는 고정한다.
"""
from __future__ import annotations

import math

import bmesh
from bl_common import (_apply_face_uv, bm_box, bm_box_mm, bm_join, bm_lathe, bm_outline_slab, bm_softbox, bm_sphere,
                       bm_sweep, bm_tube, hinge_door, keep_parent, loft_faces, material, mesh_obj, round_profile)
from mathutils import Matrix, Vector

REGISTRY = {}


def design(key):
    def deco(fn):
        REGISTRY[key] = fn
        return fn
    return deco


def lathe_at(profile, x, y, z=0.0, segs=32, rot=None):
    bm = bm_lathe(profile, segs=segs)
    M = Matrix.Translation((x, y, z))
    if rot is not None:
        M = M @ rot
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    return bm


# =====================================================================
# F01 화이트 메탈 모듈 수납장 (사진 1): 크롬 관 프레임 + 볼 연결구 + 흰 패널, 칸마다 아래로 젖히는 플랩 문
# =====================================================================
@design("storage_metal_modular_white")
def metal_modular(root, size):
    bays = {"s": 2, "m": 3, "l": 4}[size]
    P, D = 0.750, 0.350                       # 관 중심 간격: 폭·깊이
    tr, br = 0.0095, 0.0125                   # 관 반지름(Ø19), 볼 반지름(Ø25)
    L = [0.030, 0.380, 0.730, 0.980]          # 관 중심 높이: 바닥 레일, 닫힌 칸 2개(350), 열린 칸(250)
    gap = 0.002                               # 이웃 유닛 사이 틈
    unit_w = P + 2 * br
    W = bays * unit_w + (bays - 1) * gap
    fin = material("finish", "#E7E6E1", rough=0.36)
    chrome = material("chrome", "#ECECEC", rough=0.12, metal=1.0)
    yf, yb = -D / 2, D / 2
    pt = 0.012                                 # 가로 패널 두께
    chrome_parts, panel_parts, motions, nodes = [], [], [], []
    door_i = 0
    for b in range(bays):
        x0 = -W / 2 + b * (unit_w + gap) + br
        x1 = x0 + P
        for x in (x0, x1):
            for y in (yf, yb):
                for z in L:
                    chrome_parts.append(bm_sphere(br, (x, y, z), u=18, v=10))
                for za, zb in zip(L, L[1:]):
                    chrome_parts.append(bm_tube((x, y, za + br * 0.6), (x, y, zb - br * 0.6), tr, segs=16))
                # 높이 조절 발
                chrome_parts.append(lathe_at(round_profile(0.0105, 0.0, L[0] - br + 0.004, 0.002, n=2), x, y, segs=20))
        for z in L:
            for y in (yf, yb):
                chrome_parts.append(bm_tube((x0 + br * 0.6, y, z), (x1 - br * 0.6, y, z), tr, segs=16))
            for x in (x0, x1):
                chrome_parts.append(bm_tube((x, yf + br * 0.6, z), (x, yb - br * 0.6, z), tr, segs=16))
        ix0, ix1, iy0, iy1 = x0 + tr, x1 - tr, yf + tr, yb - tr
        for z in L:                                                   # 가로 판 (바닥·칸막이·윗판)
            panel_parts.append(bm_box_mm(ix0, iy0, z - pt / 2, ix1, iy1, z + pt / 2, bevel=0.0015))
        for k in range(2):                                            # 닫힌 칸 두 개: 옆판·뒤판·플랩 문
            za, zb = L[k] + pt / 2, L[k + 1] - pt / 2
            for x in (x0, x1):
                panel_parts.append(bm_box_mm(x - 0.003, iy0, za, x + 0.003, iy1, zb))
            panel_parts.append(bm_box_mm(ix0, yb - 0.003, za, ix1, yb + 0.003, zb))
            dz0, dz1 = za + 0.002, zb - 0.002
            cx = (x0 + x1) / 2
            name = f"Door_{door_i:02d}"
            door, motion = hinge_door(name, root, hinge=(cx, yf - 0.005, dz0), flap=True, open_deg=90)
            panel = mesh_obj(f"{name}_panel", bm_box_mm(ix0 + 0.002, yf - 0.005, dz0, ix1 - 0.002, yf + 0.005, dz1, bevel=0.0015),
                             fin, uv={"tile": 1.0})
            knob_prof = [(0.0, 0.0), (0.0065, 0.0), (0.0065, 0.018), (0.0185, 0.0198), (0.0200, 0.0245),
                         (0.0175, 0.0292), (0.0090, 0.0318), (0.0, 0.0323)]   # 버섯 모양 손잡이 Ø40 (사진 1: 문 폭 대비)
            knob = mesh_obj(f"{name}_knob", lathe_at(knob_prof, cx, yf - 0.005, dz1 - 0.060, segs=28,
                                                     rot=Matrix.Rotation(math.radians(90), 4, "X")), chrome)
            keep_parent(panel, door)
            keep_parent(knob, door)
            motions.append(motion)
            nodes.append(door)
            door_i += 1
    mesh_obj("Frame_chrome", bm_join(chrome_parts), chrome, parent=root)
    mesh_obj("Body_panels", bm_join(panel_parts), fin, parent=root, uv={"tile": 1.0})
    return {"design_mm": [round(W * 1000), round((D + 2 * br) * 1000), round((L[-1] + br) * 1000)],
            "motions": motions, "nodes": nodes,
            "params": {"bays": bays, "bayPitchMm": 750, "closedCompartmentMm": 350, "openCompartmentMm": 250,
                       "tubeDiameterMm": 19}}


# =====================================================================
# 공통 도우미
# =====================================================================
LEG_METAL = "#8A8681"


def xform(bm, M):
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    return bm


def sbox(x0, y0, z0, x1, y1, z1, r, cuts=10, bulge=(0.0, 0.0, 0.0)):
    """두 모서리 좌표로 둥근 덩어리(쿠션)."""
    return bm_softbox((x1 - x0, y1 - y0, z1 - z0), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), r=r, cuts=cuts,
                      bulge=bulge)


def bm_cone(p0, p1, r0, r1, segs=16):
    """p0(반지름 r0) → p1(반지름 r1) 원뿔대."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=d.length)
    rot = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
    return xform(bm, Matrix.Translation((p0 + p1) / 2) @ rot)


def slim_leg(x, y, z_top, out=(0.0, 0.0), r_top=0.012, r_bot=0.008):
    """가는 금속 다리. out: 바닥 끝이 바깥으로 벌어지는 양(m)."""
    return bm_cone((x + out[0], y + out[1], 0.0), (x, y, z_top), r_bot, r_top, segs=14)


def rounded_poly(pts, radii, n=6):
    """닫힌 2D 다각형 모서리를 반지름으로 둥글린 점 목록 (오목·볼록 모두). 점 개수는 늘 같다."""
    out = []
    m = len(pts)
    for i in range(m):
        P, A, B = Vector(pts[i]), Vector(pts[i - 1]), Vector(pts[(i + 1) % m])
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        d1, d2 = (A - P).normalized(), (B - P).normalized()
        ang = math.acos(max(-1.0, min(1.0, d1.dot(d2))))
        t = min(r / math.tan(ang / 2), (A - P).length * 0.49, (B - P).length * 0.49)
        re = t * math.tan(ang / 2)
        C = P + (d1 + d2).normalized() * (re / math.sin(ang / 2))
        p1, p2 = P + d1 * t, P + d2 * t
        a1 = math.atan2(p1.y - C.y, p1.x - C.x)
        da = math.atan2(p2.y - C.y, p2.x - C.x) - a1
        da = (da + math.pi) % (2 * math.pi) - math.pi
        for k in range(n + 1):
            a = a1 + da * k / n
            out.append((C.x + re * math.cos(a), C.y + re * math.sin(a)))
    return out


def bm_loft(rings_pts, caps=True, uv_tile=None):
    """같은 점 개수의 3D 고리들을 이어 붙인 입체. uv_tile을 주면 길이·둘레 방향으로 UV를 편다."""
    bm = bmesh.new()
    rings = [[bm.verts.new(p) for p in ring] for ring in rings_pts]
    face_uv = loft_faces(bm, rings)
    if caps:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if uv_tile:
        _apply_face_uv(bm, face_uv, uv_tile)
    return bm


def bm_extrude_xz(poly, y0, y1, bevel=0.0):
    """XZ 평면의 닫힌 단면(poly [(x,z)])을 y0~y1로 밀어 낸 판 (휜 합판 같은 형상)."""
    bm = bmesh.new()
    A = [bm.verts.new((x, y0, z)) for x, z in poly]
    B = [bm.verts.new((x, y1, z)) for x, z in poly]
    m = len(poly)
    for k in range(m):
        bm.faces.new((A[k], A[(k + 1) % m], B[(k + 1) % m], B[k]))
    fa = bm.faces.new(list(reversed(A)))
    fb = bm.faces.new(B)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0:
        edges = list({e for f in (fa, fb) for e in f.edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, offset_type="OFFSET", segments=2, profile=0.5, affect="EDGES",
                        clamp_overlap=True)
    return bm


def u_path(xs, y_front, y_back, corner, n_side=8, n_corner=8, n_back=12):
    """앞 왼쪽 → 뒤 → 앞 오른쪽으로 도는 U자 길 (등받이·팔걸이 관). 진행 방향 왼쪽(u+)이 늘 바깥."""
    pts = []
    for k in range(n_side):
        pts.append((-xs, y_front + (y_back - corner - y_front) * k / n_side, 0.0))
    for k in range(n_corner + 1):
        a = math.pi - (math.pi / 2) * k / n_corner
        pts.append((-xs + corner + corner * math.cos(a), y_back - corner + corner * math.sin(a), 0.0))
    for k in range(1, n_back):
        pts.append((-xs + corner + (2 * xs - 2 * corner) * k / n_back, y_back, 0.0))
    for k in range(n_corner + 1):
        a = math.pi / 2 - (math.pi / 2) * k / n_corner
        pts.append((xs - corner + corner * math.cos(a), y_back - corner + corner * math.sin(a), 0.0))
    for k in range(1, n_side + 1):
        pts.append((xs, y_back - corner + (y_front - (y_back - corner)) * k / n_side, 0.0))
    return pts


def end_round(s, e=0.07, lo=0.12):
    """관 끝을 둥글게 닫기 위한 단면 배율."""
    d = min(s, 1 - s)
    if d >= e:
        return 1.0
    return max(lo, math.sqrt(max(0.0, 1 - ((e - d) / e) ** 2)))


def ellipse(cu, cw, a, b, n=20):
    return [(cu + a * math.cos(2 * math.pi * k / n), cw + b * math.sin(2 * math.pi * k / n)) for k in range(n)]


def door_panel(name, root, x0, x1, z0, z1, y_front, thick, side, mat, uv, extra=None):
    """경첩 문 하나: 노드(바깥 앞 모서리 경첩) + 판. side='left'면 왼쪽 경첩."""
    hx = x0 if side == "left" else x1
    door, motion = hinge_door(name, root, hinge=(hx, y_front, z0), side=side)
    parts = [bm_box_mm(x0, y_front, z0, x1, y_front + thick, z1, bevel=0.0015)]
    if extra:
        parts += extra
    panel = mesh_obj(f"{name}_panel", bm_join(parts), mat, uv=uv)
    keep_parent(panel, door)
    return door, motion


def hinge_sides(n):
    """문 n짝의 경첩 방향: 왼쪽부터 짝을 지어 왼·오, 홀수면 마지막은 오른쪽."""
    sides = ["left" if i % 2 == 0 else "right" for i in range(n)]
    if n % 2 == 1:
        sides[-1] = "right"
    return sides


# =====================================================================
# F02 코냑 가죽 소파 (사진 2): 낮은 왼쪽 팔걸이 + 오른쪽 높은 얇은 옆판, 왼쪽 자리 헤드레스트, 가는 금속 다리
# =====================================================================
@design("sofa_cognac_headrest")
def sofa_cognac(root, size):
    n = {"s": 2, "m": 3, "l": 4}[size]
    mod, arm_l, arm_r, D = 0.76, 0.30, 0.13, 0.98
    W = arm_l + n * mod + arm_r
    zl, zb, zs, zback, back_d = 0.11, 0.27, 0.44, 0.78, 0.24
    lea = material("leather_cognac", "#8A5435", rough=0.38, tex="leather_cognac", normal_strength=0.8)
    leg_m = material("leg_metal", LEG_METAL, rough=0.32, metal=0.9)
    x0, x1, yf, yb = -W / 2, W / 2, -D / 2, D / 2
    xs0 = x0 + arm_l
    body = [sbox(x0 + 0.01, yf + 0.01, zl, x1 - 0.01, yb - 0.01, zb, r=(0.025, 0.03, 0.03), cuts=8)]   # 받침
    for i in range(n):
        a = xs0 + i * mod
        body.append(sbox(a + 0.003, yf, zl + 0.01, a + mod - 0.003, yb - back_d + 0.02, zs, r=(0.045, 0.06, 0.05),
                         cuts=10, bulge=(0.0, 0.008, 0.01)))                                        # 좌방석 (앞면 한 덩어리)
        body.append(sbox(a + 0.004, yb - back_d, zb - 0.01, a + mod - 0.004, yb, zback, r=(0.06, 0.08, 0.09),
                         cuts=10, bulge=(0.0, 0.015, 0.0)))                                         # 등쿠션
    body.append(sbox(x0, yf, zl, xs0 + 0.01, yb, 0.56, r=(0.08, 0.08, 0.09), cuts=10, bulge=(0.01, 0.0, 0.008)))
    body.append(sbox(x1 - arm_r - 0.005, yf, zl, x1, yb, zback, r=(0.045, 0.05, 0.05), cuts=10))
    hc = xs0 + mod / 2                                                                              # 헤드레스트
    body.append(sbox(hc - 0.29, yb - back_d + 0.03, zback - 0.04, hc + 0.29, yb - back_d + 0.19, zback + 0.12,
                     r=(0.07, 0.079, 0.079), cuts=10))                                              # 둥근 베개형
    legs = []
    for x in [x0 + 0.07] + [xs0 + k * mod for k in range(1, n)] + [x1 - 0.06]:
        ox = -0.02 if x < x0 + 0.1 else (0.02 if x > x1 - 0.1 else 0.0)
        for y, oy in ((yf + 0.08, -0.02), (yb - 0.08, 0.02)):
            legs.append(slim_leg(x, y, zl + 0.005, out=(ox, oy)))
    mesh_obj("Body_leather", bm_join(body), lea, parent=root, uv={"tile": 0.3})
    mesh_obj("Legs", bm_join(legs), leg_m, parent=root, sharp_deg=40)
    return {"design_mm": [round(W * 1000), round(D * 1000), round((zback + 0.12) * 1000)],
            "params": {"seatModules": n, "seatModuleMm": 760, "seatHeightMm": 440, "backHeightMm": 780,
                       "headrestTopMm": 900, "legHeightMm": 110}}


# =====================================================================
# F03 코냑 가죽 라운지 모듈 (사진 2): 등판 + 오른쪽(정면에서 볼 때) 높은 옆판, 깊은 좌방석
# =====================================================================
@design("armchair_cognac_lounge_module")
def lounge_module(root, size):
    W = {"s": 0.80, "m": 0.90, "l": 1.00}[size]
    D = {"s": 1.00, "m": 1.05, "l": 1.10}[size]
    zl, zb, zs, zt, t = 0.11, 0.27, 0.44, 0.72, 0.12
    lea = material("leather_cognac", "#8A5435", rough=0.38, tex="leather_cognac", normal_strength=0.8)
    leg_m = material("leg_metal", LEG_METAL, rough=0.32, metal=0.9)
    x0, x1, yf, yb = -W / 2, W / 2, -D / 2, D / 2
    body = [sbox(x0 + 0.01, yf + 0.01, zl, x1 - 0.01, yb - 0.01, zb, r=(0.025, 0.03, 0.03), cuts=8),
            sbox(x0, yf, zl + 0.01, x1 - t + 0.01, yb - t + 0.01, zs, r=(0.045, 0.06, 0.05), cuts=10,
                 bulge=(0.006, 0.008, 0.01)),
            sbox(x0, yb - t, zl, x1, yb, zt, r=(0.045, 0.05, 0.05), cuts=10),
            sbox(x1 - t, yf, zl, x1, yb, zt, r=(0.045, 0.05, 0.05), cuts=10)]
    legs = [slim_leg(x, y, zl + 0.005, out=(ox, oy))
            for x, ox in ((x0 + 0.07, -0.025), (x1 - 0.07, 0.025)) for y, oy in ((yf + 0.08, -0.025), (yb - 0.08, 0.025))]
    mesh_obj("Body_leather", bm_join(body), lea, parent=root, uv={"tile": 0.3})
    mesh_obj("Legs", bm_join(legs), leg_m, parent=root, sharp_deg=40)
    return {"design_mm": [round(W * 1000), round(D * 1000), round(zt * 1000)],
            "params": {"seatHeightMm": 440, "panelHeightMm": 720, "sidePanel": "right (front view)", "legHeightMm": 110}}


# =====================================================================
# F04 슬림 원형 사이드 테이블 (사진 3·5): 얇은 상판 + Ø40 기둥 + 원판 받침
# =====================================================================
@design("coffee_table_slim_round_side")
def slim_side(root, size):
    Dt = {"s": 0.35, "m": 0.40, "l": 0.48}[size]
    Db = {"s": 0.27, "m": 0.30, "l": 0.34}[size]
    H = 0.56
    fin = material("powder_beige", "#C8BFB1", rough=0.55)
    top = bm_lathe(round_profile(Dt / 2, H - 0.018, H, 0.006, n=4), segs=64)
    base = bm_lathe(round_profile(Db / 2, 0.0, 0.012, 0.004, n=3), segs=64)
    col = bm_tube((0, 0, 0.010), (0, 0, H - 0.016), 0.020, segs=24)
    mesh_obj("Table", bm_join([top, base, col]), fin, parent=root)
    return {"design_mm": [round(Dt * 1000), round(Dt * 1000), round(H * 1000)],
            "params": {"topDiameterMm": round(Dt * 1000), "topThicknessMm": 18, "columnDiameterMm": 40,
                       "baseDiameterMm": round(Db * 1000)}}


# =====================================================================
# F05 크림 드럼 원형 테이블 (사진 3): 두꺼운 원판 상판 + 굵은 원통 받침, 미장(마이크로시멘트) 느낌
# =====================================================================
@design("coffee_table_drum_round_cream")
def drum_table(root, size):
    Dt = {"s": 0.80, "m": 0.95, "l": 1.10}[size]
    Dp = {"s": 0.48, "m": 0.57, "l": 0.66}[size]
    H, tt = 0.38, 0.05
    mat = material("microcement_cream", "#BFB7A8", rough=0.8, tex="plaster_cream", normal_strength=0.5)
    top = bm_lathe(round_profile(Dt / 2, H - tt, H, 0.008, n=4), segs=96)
    ped = bm_lathe(round_profile(Dp / 2, 0.0, H - tt + 0.002, 0.006, n=3), segs=96, uv_tile=0.9)  # 둘레 UV: 상자 투영 이음선 없음
    mesh_obj("Table", top, mat, parent=root, uv={"tile": 0.9}, sharp_deg=60)
    mesh_obj("Pedestal", ped, mat, parent=root, uv="keep", sharp_deg=60)
    return {"design_mm": [round(Dt * 1000), round(Dt * 1000), round(H * 1000)],
            "params": {"topDiameterMm": round(Dt * 1000), "topThicknessMm": 50, "pedestalDiameterMm": round(Dp * 1000)}}


# =====================================================================
# F06 회색 주름 로우 체어 (사진 4): 바닥에 붙은 두툼한 좌판 + 앞 롤 + 뒤로 기운 U자 롤 3단 (다리 없음)
# =====================================================================
def resample_closed(pts, n):
    """닫힌 2D 점 목록을 둘레 길이로 고르게 n개 다시 뽑는다. (점, 누적 길이) 반환."""
    P = [Vector(p) for p in pts] + [Vector(pts[0])]
    cum = [0.0]
    for a, b in zip(P, P[1:]):
        cum.append(cum[-1] + (b - a).length)
    L = cum[-1]
    out, ss, j = [], [], 0
    for k in range(n):
        t = L * k / n
        while cum[j + 1] < t:
            j += 1
        f = (t - cum[j]) / max(cum[j + 1] - cum[j], 1e-9)
        out.append(P[j].lerp(P[j + 1], f))
        ss.append(t)
    return out, ss, L


@design("armchair_pleated_low_grey")
def pleated_low(root, size):
    """한 덩어리 패드: 옆 단면(앞 굴림 → 낮은 좌면 → 뒤로 기운 높은 등)을 너비로 밀고, 가로 주름을 눌러 넣는다.
    등 위 양끝은 귀처럼 살짝 솟고, 등 옆은 앞으로 조금 감싼다. 다리 없음 (바닥에 바로 앉음)."""
    W = {"s": 0.80, "m": 0.87, "l": 0.95}[size]
    D, H = 0.95, 0.72
    fab = material("fabric_grey", "#7D766E", rough=0.9, tex="fabric_grey", normal_strength=0.7)
    yf, yb = -D / 2, D / 2
    # 볼록 모서리는 모두 반지름 0.10 이상: 옆 끝 둥글림(er 0.09)이 안쪽으로 접히지 않게
    side = [(yf + 0.03, 0.0), (yf - 0.01, 0.24), (yf + 0.10, 0.38), (yb - 0.42, 0.35), (yb - 0.28, 0.42),
            (yb - 0.15, H - 0.01), (yb - 0.01, H - 0.04), (yb + 0.01, 0.30), (yb - 0.03, 0.0)]
    radii = [0.10, 0.12, 0.10, 0.10, 0.12, 0.10, 0.10, 0.12, 0.10]
    prof, arc, L = resample_closed(rounded_poly(side, radii, n=10), 200)
    # 앞·위·등 앞면에만 주름 (밑면·등 뒷면은 매끈). 앞 아래(호 길이 ~0.22)부터 등 꼭대기(~1.45)까지
    s0, s1, period, depth = 0.20, 1.44, 0.105, 0.026
    m = len(prof)
    nrm = []
    for k in range(m):
        t = prof[(k + 1) % m] - prof[k - 1]
        nrm.append(Vector((-t.y, t.x)).normalized())            # 점 순서가 (y, z) 평면에서 시계 방향(앞 아래→앞 위→등→뒤) → 바깥 법선

    def smooth(e0, e1, v):
        t = min(1.0, max(0.0, (v - e0) / (e1 - e0)))
        return t * t * (3 - 2 * t)

    rings = []
    nx, er = 48, 0.09                                           # er: 옆 모서리 둥글림 반지름 (베개 가장자리처럼)
    for i in range(nx + 1):
        x = -W / 2 + W * i / nx
        dx = W / 2 - abs(x)
        inset = er * (1 - math.sqrt(max(0.0, 1 - ((er - dx) / er) ** 2))) if dx < er else 0.0
        ax = abs(x) / (W / 2)
        fade = smooth(0.0, 0.12, dx)                            # 옆 끝에서는 주름이 잦아든다
        ring = []
        for k in range(m):
            y, z = prof[k].x, prof[k].y
            sk = arc[k]
            off = -inset
            if s0 < sk < s1:
                ph = (sk - s0) / period
                off += fade * depth * (abs(math.sin(math.pi * ph)) ** 0.5 - 0.6)   # 주름 사이는 부풀고 골은 깊게
                if z > 0.45:                                                       # 등 가운데 세로 솔기
                    off -= 0.014 * math.exp(-(x / 0.03) ** 2)
            y += nrm[k].x * off
            z += nrm[k].y * off
            w = smooth(0.40, 0.62, z) * smooth(yb - 0.60, yb - 0.30, y)           # 등 윗부분만 (끊김 없이)
            y -= 0.08 * ax ** 3 * w                                                # 등 옆은 앞으로 감싼다
            z += 0.05 * ax ** 6 * w * smooth(0.55, H, z)                           # 위 양끝은 귀처럼 살짝 솟는다
            ring.append((x, y, max(0.0, z)))
        rings.append(ring)
    body = bm_loft(rings, caps=True, uv_tile=0.3)
    mesh_obj("Body_fabric", body, fab, parent=root, uv="keep")
    return {"design_mm": [round(W * 1000), round(D * 1000), round(H * 1000)],
            "params": {"seatHeightMm": 370, "pleatPitchMm": 105, "legs": "none"}}


# =====================================================================
# F07 원형 오크 테이블 (사진 4): 두께 40 상판 + 방사형 판 다리 4개
# =====================================================================
@design("coffee_table_round_oak_fin")
def oak_fin(root, size):
    Dt = {"s": 0.70, "m": 0.80, "l": 0.95}[size]
    H, tt = 0.40, 0.04
    oak = material("oak_natural", "#7A5E45", rough=0.55, tex="oak_natural", normal_strength=0.5)
    top = bm_lathe(round_profile(Dt / 2, H - tt, H, 0.008, n=4), segs=96)
    legs = []
    rc, L, T = 0.344 * Dt, 0.13, 0.06
    for ang in (0, 90, 180, 270):
        b = bm_box((L, T, H - tt + 0.002), (rc, 0, (H - tt + 0.002) / 2), bevel=0.003)
        legs.append(xform(b, Matrix.Rotation(math.radians(ang), 4, "Z")))
    mesh_obj("Top", top, oak, parent=root, uv={"tile": 0.8, "grain": "x"})
    mesh_obj("Legs", bm_join(legs), oak, parent=root, uv={"tile": 0.8, "grain": "z"})
    return {"design_mm": [round(Dt * 1000), round(Dt * 1000), round(H * 1000)],
            "params": {"topDiameterMm": round(Dt * 1000), "topThicknessMm": 40, "legSlabMm": [130, 60]}}


# =====================================================================
# F08 크림 초승달 곡선 소파 (사진 4): 앞이 오목한 호, 이어진 등받이·좌방석, 양 끝 둥근 팔걸이
# =====================================================================
@design("sofa_crescent_cream")
def crescent(root, size):
    """앞이 오목한 곡선 소파 한 덩어리: 등 단면을 호를 따라 밀고, 양끝에서는 좌면이 올라와 등과 이어진 둥근 팔걸이가 된다.
    끝은 베개 가장자리처럼 둥글게 닫는다. 좌석 앞 둥근 볼 쿠션은 소품이라 뺐다."""
    chord = {"s": 2.1, "m": 2.7, "l": 3.3}[size]
    Rb, depth = 3.0, 0.92
    half = math.asin(chord / 2 / Rb)
    yc = -Rb                                       # 호 중심 (앞쪽)
    arc = 2 * half * Rb
    fab = material("velvet_sand", "#937E62", rough=0.8, tex="velvet_sand", normal_strength=0.6, sheen=(0.6, 0.35))

    def smooth(e0, e1, v):
        t = min(1.0, max(0.0, (v - e0) / (e1 - e0)))
        return t * t * (3 - 2 * t)

    def profile(hb, hs, hf):
        pts = [(0.0, 0.0), (0.0, hb), (0.26, hb), (0.32, hs), (depth, hf), (depth, 0.0)]
        return rounded_poly(pts, [0.10, 0.12, 0.11, 0.06, 0.13, 0.10], n=6)

    N = 140
    rings = []
    for i in range(N + 1):
        s = 0.5 - 0.5 * math.cos(math.pi * i / N)  # 끝으로 갈수록 고리를 촘촘히 (끝 둥글림을 매끈하게)
        phi = -half + 2 * half * s
        edge = min(s, 1 - s) * arc                 # 끝에서 잰 호 길이 (m)
        f = smooth(0.62, 0.22, edge)               # 1 = 팔걸이 구간 (길게 이어 붙여 등→팔걸이 사이 턱이 없게)
        hb = 0.74 - 0.05 * f                       # 등은 끝으로 가며 조금 낮아져 팔걸이로 이어진다
        hs = 0.44 + (0.65 - 0.44) * f              # 좌면이 올라와 팔걸이 윗면이 된다
        hf = 0.44 + (0.60 - 0.44) * f              # 팔걸이 앞쪽은 조금 낮다
        prof = profile(hb, hs, hf)
        # 끝 둥글림: 단면을 한 점(가운데, 높이 0.12)으로 고르게 줄여 베개 끝처럼 닫는다 (모서리가 같은 비율로 줄어 접힘이 없다)
        Rp = 0.30
        k = max(0.02, math.sqrt(max(0.0, 1 - ((Rp - edge) / Rp) ** 2))) if edge < Rp else 1.0
        er3 = Vector((math.sin(phi), math.cos(phi), 0.0))
        back = Vector((0.0, yc, 0.0)) + er3 * Rb
        ring = []
        for dd, zz in prof:
            d = depth / 2 + (dd - depth / 2) * k
            ring.append(back - er3 * d + Vector((0, 0, 0.12 + (zz - 0.12) * k)))
        rings.append(ring)
    mesh_obj("Body_fabric", bm_loft(rings, uv_tile=0.6), fab, parent=root, uv="keep")
    seats = {"s": 2, "m": 3, "l": 4}[size]
    return {"design_mm": None,
            "params": {"backChordMm": round(chord * 1000), "backRadiusMm": round(Rb * 1000), "seatDepthMm": 920,
                       "seatHeightMm": 440, "backHeightMm": 740, "armHeightMm": 650, "frontArcSeats": seats}}


# =====================================================================
# F09 월넛 받침 원형 테이블 2개 세트 (사진 5): 테두리 턱이 있는 쟁반형 상판 + 아래로 넓어지는 원뿔 받침
# =====================================================================
def tray_table(R, H, segs=96, t=0.035, lip_w=0.022, lip_h=0.008, e=0.006):
    zb, zf = H - t, H - lip_h
    top = bm_lathe([(0.0, zb), (R - e, zb), (R, zb + e), (R, H - e), (R - e, H), (R - lip_w + 0.005, H),
                    (R - lip_w, H - 0.004), (R - lip_w - 0.004, zf), (0.0, zf)], segs=segs)
    rb, rt = 0.5 * R, 0.33 * R
    ped = bm_lathe([(0.0, 0.0), (rb - 0.004, 0.0), (rb, 0.004), (rt, zb + 0.001), (0.0, zb + 0.001)], segs=segs,
                   uv_tile=0.8, uv_swap=True)
    return top, ped


@design("coffee_table_walnut_pedestal_pair")
def pedestal_pair(root, size):
    Da = {"s": 0.55, "m": 0.75, "l": 0.85}[size]
    Dbb = {"s": 0.50, "m": 0.65, "l": 0.75}[size]
    Ha, Hb = 0.34, 0.44
    wal = material("walnut_espresso", "#331F16", rough=0.45, tex="walnut_espresso", normal_strength=0.5)
    ta, pa = tray_table(Da / 2, Ha)
    tb, pb = tray_table(Dbb / 2, Hb)
    dist = Da / 2 + 0.33 * Dbb / 2 + 0.035          # B 받침이 A 상판에 닿지 않는 거리
    ang = math.radians(-22)
    off = Matrix.Translation((dist * math.cos(ang), dist * math.sin(ang), 0.0))
    xform(tb, off)
    xform(pb, off)
    mesh_obj("TableA_top", ta, wal, parent=root, uv={"tile": 0.8, "grain": "x"})
    mesh_obj("TableA_base", pa, wal, parent=root, uv="keep")
    mesh_obj("TableB_top", tb, wal, parent=root, uv={"tile": 0.8, "grain": "x"})
    mesh_obj("TableB_base", pb, wal, parent=root, uv="keep")
    return {"design_mm": None,
            "params": {"tableA": {"diameterMm": round(Da * 1000), "heightMm": 340},
                       "tableB": {"diameterMm": round(Dbb * 1000), "heightMm": 440}, "topThicknessMm": 35}}


# =====================================================================
# F10 흰 부클레 조약돌 체어 (사진 5·6): 둥근 덩어리 좌판 + 뒤가 높고 앞으로 낮아지는 U자 등·팔걸이
# =====================================================================
@design("armchair_pebble_boucle_white")
def pebble_chair(root, size):
    W = {"s": 0.80, "m": 0.90, "l": 1.00}[size]
    D, H = 0.82, 0.64
    fab = material("boucle_white", "#E6E3DD", rough=0.95, tex="boucle_white", normal_strength=1.0)
    bx = 0.03                                                       # 부풀림만큼 안쪽에서 시작해 겉 치수가 W·D가 되게
    seat = sbox(-W / 2 + bx, -D / 2 + bx, 0.0, W / 2 - bx, D / 2 - bx, 0.42, r=(0.20, 0.20, 0.17), cuts=14,
                bulge=(bx, bx, 0.04))
    a, zb = 0.15, 0.10                                             # 등·팔 관 반폭, 관 바닥: 바깥 벽이 좌석 옆면과 한 면으로 내려온다
    path = u_path(W / 2 - a - 0.01, -D / 2 + 0.20, D / 2 - a, corner=0.30, n_side=12, n_corner=10, n_back=12)  # 앞끝은 좌석 둥근 모서리 뒤

    def prof(i, s):
        top = 0.50 + (H - 0.50) * math.sin(math.pi * s) ** 0.5      # 팔 앞끝은 좌면보다 조금 높고 등 가운데가 가장 높다
        zc, b = (top + zb) / 2, (top - zb) / 2
        k = end_round(s, e=0.05, lo=0.6)                             # 앞끝은 둥근 뭉툭한 마감 (공 모양 X)
        return [(u * k, zc + (w - zc) * k) for u, w in ellipse(0.0, zc, a, b)]

    back = bm_sweep(path, prof, uv_tile=0.35)
    mesh_obj("Seat_fabric", seat, fab, parent=root, uv={"tile": 0.35})
    mesh_obj("Back_fabric", back, fab, parent=root, uv="keep")
    return {"design_mm": [round(W * 1000), round(D * 1000), round(H * 1000)],
            "params": {"seatHeightMm": 420, "backHeightMm": 640, "armFrontHeightMm": 500, "legs": "none"}}


# =====================================================================
# F11 월넛 블록 다리 사이드보드 (사진 6): 문 2·3·4짝(손잡이 없음), 둥근 블록 다리 2개
# =====================================================================
@design("storage_walnut_block_sideboard")
def block_sideboard(root, size):
    nd = {"s": 2, "m": 3, "l": 4}[size]
    dw, th, D, z0, z1 = 0.40, 0.018, 0.42, 0.12, 0.80
    W = nd * dw + 2 * th
    wal = material("walnut_mid", "#5A3B29", rough=0.5, tex="walnut_mid", normal_strength=0.5)
    x0, x1, yf, yb = -W / 2, W / 2, -D / 2, D / 2
    zm = (z0 + z1) / 2
    vert = [bm_box_mm(x0, yf, z0, x0 + th, yb, z1, bevel=0.0015), bm_box_mm(x1 - th, yf, z0, x1, yb, z1, bevel=0.0015),
            bm_box_mm(x0 + th, yb - 0.008, z0 + th, x1 - th, yb, z1 - th)]
    horiz = [bm_box_mm(x0 + th, yf, z1 - th, x1 - th, yb, z1, bevel=0.0015),
             bm_box_mm(x0 + th, yf, z0, x1 - th, yb, z0 + th + 0.008, bevel=0.0015),
             bm_box_mm(x0 + th, yf + 0.03, zm - 0.009, x1 - th, yb - 0.008, zm + 0.009)]
    legs = [sbox(xc - 0.08, yf + 0.04, 0.0, xc + 0.08, yb - 0.06, z0 + 0.001, r=(0.02, 0.02, 0.0), cuts=4)   # 사진 6: 모서리만 살짝 굴린 네모 블록
            for xc in (x0 + 0.11, x1 - 0.11)]
    mesh_obj("Body_vertical", bm_join(vert), wal, parent=root, uv={"tile": 0.8, "grain": "z"})
    mesh_obj("Body_horizontal", bm_join(horiz), wal, parent=root, uv={"tile": 0.8, "grain": "x"})
    mesh_obj("Legs_block", bm_join(legs), wal, parent=root, uv={"tile": 0.8, "grain": "z"})
    motions, nodes = [], []
    dz0, dz1 = z0 + th + 0.008 + 0.002, z1 - th - 0.002
    for i, side in enumerate(hinge_sides(nd)):
        a = x0 + th + i * dw + 0.0015
        door, mo = door_panel(f"Door_{i:02d}", root, a, a + dw - 0.003, dz0, dz1, yf, th, side, wal,
                              {"tile": 0.8, "grain": "z", "offset": (0.37 * i, 0.0)})
        motions.append(mo)
        nodes.append(door)
    return {"design_mm": [round(W * 1000), round(D * 1000), round(z1 * 1000)], "motions": motions, "nodes": nodes,
            "params": {"doors": nd, "doorWidthMm": 400, "legHeightMm": 120, "handles": "none (push-open)"}}


# =====================================================================
# F12 월넛 세로홈(플루팅) TV 장 (사진 7·8): 양쪽 세로홈 경첩 문 + 가운데 열린 칸·선반, 검은 금속 썰매 받침
# =====================================================================
@design("tv_console_fluted_walnut")
def fluted_tv(root, size):
    W = {"s": 1.4, "m": 1.8, "l": 2.2}[size]
    cw = {"s": 0.50, "m": 0.60, "l": 0.70}[size]
    D, H, zb, tt, th = 0.42, 0.48, 0.06, 0.03, 0.018
    wal = material("walnut_warm", "#6A4128", rough=0.48, tex="walnut_warm", normal_strength=0.5)
    blk = material("metal_black", "#1F1E1D", rough=0.45, metal=0.7)
    ov = 0.012
    x0, x1, yf, yb = -W / 2 + ov, W / 2 - ov, -D / 2 + ov, D / 2
    zt = H - tt
    vert = [bm_box_mm(x0, yf, zb, x0 + th, yb, zt), bm_box_mm(x1 - th, yf, zb, x1, yb, zt),
            bm_box_mm(-cw / 2 - th, yf, zb + th, -cw / 2, yb, zt), bm_box_mm(cw / 2, yf, zb + th, cw / 2 + th, yb, zt),
            bm_box_mm(x0 + th, yb - 0.008, zb + th, x1 - th, yb, zt)]
    horiz = [bm_box_mm(-W / 2, -D / 2, zt, W / 2, yb, H, bevel=0.003),
             bm_box_mm(x0 + th, yf, zb, x1 - th, yb, zb + th, bevel=0.0015),
             bm_box_mm(-cw / 2, yf + 0.02, (zb + zt) / 2 - 0.009, cw / 2, yb - 0.008, (zb + zt) / 2 + 0.009)]
    base = []
    bx0, bx1, by0, by1 = x0 + 0.04, x1 - 0.04, yf + 0.04, yb - 0.04
    tr = 0.010
    for y in (by0, by1):
        base.append(bm_box_mm(bx0, y - tr, 0.0, bx1, y + tr, 0.02))           # 바닥 썰매
        base.append(bm_box_mm(bx0, y - tr, zb - 0.02, bx1, y + tr, zb))        # 위 받침
    for x in (bx0, bx1):
        base.append(bm_box_mm(x - tr, by0 - tr, zb - 0.02, x + tr, by1 + tr, zb))
        for y in (by0, by1):
            base.append(bm_box_mm(x - tr, y - tr, 0.02, x + tr, y + tr, zb - 0.02))
    mesh_obj("Body_vertical", bm_join(vert), wal, parent=root, uv={"tile": 0.8, "grain": "z"})
    mesh_obj("Body_horizontal", bm_join(horiz), wal, parent=root, uv={"tile": 0.8, "grain": "x"})
    mesh_obj("Base_metal", bm_join(base), blk, parent=root, sharp_deg=30)
    motions, nodes = [], []
    dz0, dz1 = zb + th + 0.002, zt - 0.002
    spans = [("left", x0 + th + 0.002, -cw / 2 - th - 0.002), ("right", cw / 2 + th + 0.002, x1 - th - 0.002)]
    for i, (side, a, b) in enumerate(spans):
        slats = []
        pitch, sw = 0.028, 0.018
        k = int((b - a - 0.006) // pitch)
        start = (a + b) / 2 - (k * pitch - (pitch - sw)) / 2
        for j in range(k):
            sx = start + j * pitch
            slats.append(bm_box_mm(sx, yf - 0.010, dz0 + 0.004, sx + sw, yf + 0.001, dz1 - 0.004, bevel=0.002))
        door, mo = door_panel(f"Door_{i:02d}", root, a, b, dz0, dz1, yf, 0.016, side, wal,
                              {"tile": 0.8, "grain": "z"}, extra=slats)
        motions.append(mo)
        nodes.append(door)
    return {"design_mm": [round(W * 1000), round(D * 1000), round(H * 1000)], "motions": motions, "nodes": nodes,
            "params": {"centerOpenMm": round(cw * 1000), "flutePitchMm": 28, "fluteWidthMm": 18, "baseHeightMm": 60}}


# =====================================================================
# F13 트래버틴 유기형 상판 + 월넛 원통 다리 테이블 (사진 9): 콩팥 모양 상판, 다리 3개(보이는 것 기준)
# =====================================================================
@design("coffee_table_marble_organic_walnut")
def organic_table(root, size):
    A, B = {"s": (0.90, 0.50), "m": (1.05, 0.60), "l": (1.25, 0.70)}[size]
    H, tt = 0.40, 0.035
    a, b = A / 2, B / 2
    stone = material("travertine_grey", "#7C766F", rough=0.4, tex="travertine_grey", normal_strength=0.5)
    wal = material("walnut_mid", "#5A3B29", rough=0.5, tex="walnut_mid", normal_strength=0.5)
    outline = []
    N = 120
    for k in range(N):
        t = 2 * math.pi * k / N
        x = a * math.cos(t)
        y = b * math.sin(t) * (1 + 0.14 * (-math.cos(t)))              # 왼쪽 덩이가 조금 더 넓다
        if math.sin(t) < 0:                                            # 앞쪽 허리 들어감
            y += 0.30 * b * math.exp(-((x - 0.12 * a) / (0.32 * a)) ** 2) * (-math.sin(t)) ** 0.6
        else:
            y -= 0.10 * b * math.exp(-((x - 0.05 * a) / (0.40 * a)) ** 2) * math.sin(t) ** 0.6
        outline.append((x, y))
    top = bm_outline_slab(outline, H - tt, H, edge_r=0.006, n=3)
    legs = []
    for fx, fy in ((-0.55, -0.22), (0.05, 0.42), (0.60, -0.02)):
        legs.append(bm_lathe(round_profile(0.07, 0.0, H - tt + 0.002, 0.004, n=2), segs=48,
                             center=(fx * a, fy * b)))
    mesh_obj("Top_stone", top, stone, parent=root, uv={"tile": 0.6, "grain": "x"}, sharp_deg=60)
    mesh_obj("Legs_walnut", bm_join(legs), wal, parent=root, uv={"tile": 0.8, "grain": "z"})
    return {"design_mm": None,
            "params": {"topMm": [round(A * 1000), round(B * 1000)], "topThicknessMm": 35, "legDiameterMm": 140,
                       "legs": 3}}


# =====================================================================
# F14 갈색 링 푸프 (사진 9): 가로 띠 4단을 쌓은 원통 스툴
# =====================================================================
@design("armchair_ring_pouf_brown")
def ring_pouf(root, size):
    R = {"s": 0.36, "m": 0.42, "l": 0.50}[size] / 2
    H, bands, g = 0.45, 4, 0.022
    fab = material("boucle_brown", "#4D3D36", rough=0.92, tex="boucle_brown", normal_strength=1.0)
    h = H / bands
    prof = [(0.0, 0.0)]
    for k in range(bands):
        z0 = k * h
        steps = 10
        for j in range(steps + 1):
            u = j / steps
            if k == bands - 1 and u > 0.5:
                break
            if k > 0 and j == 0:
                continue
            prof.append((R - g + g * math.sin(math.pi * u) ** 0.55, z0 + h * u))
    rt = R
    zc = (bands - 1) * h + h * 0.5
    for j in range(1, 9):                                         # 맨 위 띠: 둥근 어깨 → 살짝 볼록한 윗면
        a = (math.pi / 2) * j / 8
        prof.append((rt - h * 0.45 * (1 - math.cos(a)), zc + (H - zc) * math.sin(a)))
    prof += [(rt * 0.45, H + 0.004), (0.0, H + 0.006)]
    body = bm_lathe(prof, segs=64, uv_tile=0.35)                  # 옆면: 둘레·높이 UV (이음선 없음)
    uvl = body.loops.layers.uv.verify()
    for f in body.faces:                                          # 윗면: 위에서 내려다본 평면 투영 (방사 무늬 없음)
        if f.normal.z > 0.55:
            for lp in f.loops:
                lp[uvl].uv = (lp.vert.co.x / 0.35, lp.vert.co.y / 0.35)
    mesh_obj("Body_fabric", body, fab, parent=root, uv="keep")
    return {"design_mm": [round(2 * R * 1000), round(2 * R * 1000), round(H * 1000)],
            "params": {"diameterMm": round(2 * R * 1000), "bands": 4, "seatHeightMm": 450}}


# =====================================================================
# F15 물결 리본 사이드 테이블 (사진 9): 휜 판 하나가 좌우로 번갈아 접히며 5단을 이룬다
# =====================================================================
@design("coffee_table_wave_side_brown")
def wave_side(root, size):
    W = {"s": 0.35, "m": 0.42, "l": 0.50}[size]
    D, t, levels, rc = 0.30, 0.015, 5, 0.0625
    fin = material("lacquer_brown", "#5E4C41", rough=0.22)        # 사진 9: 반사가 또렷한 유광 래커
    Ls = W - 2 * (rc + t / 2)
    center = []
    nb = 14
    for k in range(levels):
        z = t / 2 + 2 * rc * k
        xa, xb = (Ls / 2, -Ls / 2) if k % 2 == 0 else (-Ls / 2, Ls / 2)
        for j in range(6):
            center.append((xa + (xb - xa) * j / 6, z))
        if k == levels - 1:
            center.append((xb, z))
            break
        cx, cz = xb, z + rc
        for j in range(nb + 1):
            if k % 2 == 0:
                ang = 1.5 * math.pi - math.pi * j / nb          # 왼쪽으로 돌아 올라감
            else:
                ang = -0.5 * math.pi + math.pi * j / nb         # 오른쪽으로 돌아 올라감
            center.append((cx + rc * math.cos(ang), cz + rc * math.sin(ang)))
    clean = [center[0]]
    for p in center[1:]:
        if (Vector(p) - Vector(clean[-1])).length > 1e-5:
            clean.append(p)
    outer, inner = [], []
    for i, p in enumerate(clean):
        a = Vector(clean[max(i - 1, 0)])
        b = Vector(clean[min(i + 1, len(clean) - 1)])
        tg = (b - a).normalized()
        nrm = Vector((-tg.y, tg.x))
        outer.append((p[0] + nrm.x * t / 2, p[1] + nrm.y * t / 2))
        inner.append((p[0] - nrm.x * t / 2, p[1] - nrm.y * t / 2))
    poly = outer + list(reversed(inner))
    mesh_obj("Ribbon", bm_extrude_xz(poly, -D / 2, D / 2, bevel=0.003), fin, parent=root, sharp_deg=40)
    H = t + 2 * rc * (levels - 1)
    return {"design_mm": [round(W * 1000), round(D * 1000), round(H * 1000)],
            "params": {"levels": levels, "bendRadiusMm": round(rc * 1000), "boardThicknessMm": 15}}


# =====================================================================
# F16 월넛 프레임 2도어 장 (사진 9): 25 mm 테두리 안에 들어간 문 2·2·4짝, 안으로 들인 받침
# =====================================================================
@design("storage_walnut_frame_2door")
def frame_cabinet(root, size):
    W = {"s": 0.90, "m": 1.20, "l": 1.60}[size]
    nd = {"s": 2, "m": 2, "l": 4}[size]
    H, D, fr, pl = 0.65, 0.40, 0.025, 0.04
    wal = material("walnut_mid", "#5A3B29", rough=0.5, tex="walnut_mid", normal_strength=0.5)
    x0, x1, yf, yb = -W / 2, W / 2, -D / 2, D / 2
    vert = [bm_box_mm(x0, yf, pl, x0 + fr, yb, H, bevel=0.0015), bm_box_mm(x1 - fr, yf, pl, x1, yb, H, bevel=0.0015),
            bm_box_mm(x0 + fr, yb - 0.008, pl + fr, x1 - fr, yb, H - fr)]
    horiz = [bm_box_mm(x0 + fr, yf, H - fr, x1 - fr, yb, H, bevel=0.0015),
             bm_box_mm(x0 + fr, yf, pl, x1 - fr, yb, pl + fr, bevel=0.0015),
             bm_box_mm(x0 + fr, yf + 0.03, (pl + H) / 2 - 0.009, x1 - fr, yb - 0.008, (pl + H) / 2 + 0.009),
             bm_box_mm(x0 + 0.03, yf + 0.03, 0.0, x1 - 0.03, yb - 0.03, pl + 0.001)]
    mesh_obj("Body_vertical", bm_join(vert), wal, parent=root, uv={"tile": 0.8, "grain": "z"})
    mesh_obj("Body_horizontal", bm_join(horiz), wal, parent=root, uv={"tile": 0.8, "grain": "x"})
    motions, nodes = [], []
    iw = W - 2 * fr
    dw = iw / nd
    dz0, dz1 = pl + fr + 0.002, H - fr - 0.002
    for i, side in enumerate(hinge_sides(nd)):
        a = x0 + fr + i * dw + 0.0015
        door, mo = door_panel(f"Door_{i:02d}", root, a, a + dw - 0.003, dz0, dz1, yf + 0.002, 0.018, side, wal,
                              {"tile": 0.8, "grain": "z", "offset": (0.41 * i, 0.0)})
        motions.append(mo)
        nodes.append(door)
    return {"design_mm": [round(W * 1000), round(D * 1000), round(H * 1000)], "motions": motions, "nodes": nodes,
            "params": {"doors": nd, "frameMm": 25, "plinthMm": 40, "mounting": "floor (wall-hung not confirmed)"}}
