"""그룹 10 WALLFIT-S (퓨리케어 AI 오브제컬렉션 월핏 스탠드형: AS186LSAA 타공 / AS185LGAA 세로 슬랫) 설정 생성.

사용: python tools/modeling/air-purifier/families/wallfit_s.py
공식값: 사양표 두 SKU 560 x 540 x 180 mm, 설명서 제품 규격 '1 Fan 외형치수 560 mm x 180 mm x 540 mm'(AS186LSAA OWM p45, 그림에 다리 없음),
        제품 페이지 갤러리 치수 그림 AS185LGAA large-m02.jpg: 560 / 540 / 180 + 하단 스탠드 84 mm,
        설명서 p8 '스탠드 제품은 ... 반드시 하단 스탠드를 조립', p13 '하단 스탠드', p18 '[스탠드형] 좌, 우로 1 m 이상', p19 시험 조건 벽에서 0.1 m.
→ GLB 2개(앞 커버 무늬만 다름, 형상 같음), 둘 다 하단 스탠드를 끼운 설치 모습 560 x 624 x 180.
   몸체 평면은 트랙 모양(양끝 반원 r = 깊이/2), 앞 커버는 앞면과 양끝 반원을 감싸고 뒤 절반은 민무늬 몸체(설명서 p12 그림, f03·m04 사선 사진).
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_common import PACKAGE, RENDER, RUBRIC, RUBRIC_MEANING, TEST_BASE, sku_rows, tg, weights, write  # noqa: E402

FAM = "WALLFIT-S"
O_PERF, O_SLAT = "WALLFIT-S-perf-stand", "WALLFIT-S-slat-stand"
W, D, H_BODY, LEG_H = 560.0, 180.0, 540.0, 84.0   # 공식(사양표·설명서·갤러리 치수 그림)
H = LEG_H + H_BODY                                 # 624
RE = D / 2                                         # 양끝 반원 반지름(평면 트랙 모양)
LH = W / 2 - RE                                    # 앞 직선 반길이 190
ARC = 2 * LH + math.pi * RE                        # 앞 커버 둘레(앞 직선 + 양끝 반원) 662.7
# 사진 추정(mm): f01 정면(0.775 mm/px), f02 정면 위(0.464 mm/px), m01 정면(0.619 mm/px)
BAND = 48.0          # 위 띠 높이: f01 199~262 px, m01 244~325 px
Y_BAND = H - BAND    # 576
INSET = 0.6          # 뒤 몸체가 앞 커버보다 안쪽(커버가 덮개라 이음 단차)
FIL_BOT = 8.0       # 몸체 밑 모서리 둥글기
FIL_TOP = 4.0        # 위 띠 윗 모서리 둥글기
COVER_BACK = -3.0    # 앞 커버 뒤 끝 z (양끝 반원 가운데 조금 뒤)
RIM = 11.0           # 윗면 배출구 테 두께
REC = 10.0           # 배출구 깊이
VANE_Z = -19.0       # 풍향 조절기(닫힘) 앞 끝 z: 뒤쪽 약 60 mm 를 덮음
LEG_X, LEG_Z, LEG_D, LEG_BEND = 222.0, 72.0, 17.0, 38.0
LEG_TOP = LEG_H + 8  # 다리 윗 가로대 중심(몸체 밑 안쪽)
PILL = (176.0, 9.0, 587.0)   # 상태표시부 가로 막대: 폭, 높이, 가운데 y (f01 488~715 px, 정면 비교 확대에서 높이 약 9·위에서 37)
LOGO = (-203.0, 598.0)       # LG 로고 가운데 (f01 340, 232 px)
HOLE_P, HOLE_S = (round(ARC / 92, 4), 7.1), 4.4   # 타공: f02 자기상관 15.5 px 간격, 어두운 비율 0.30 → 네모 구멍 약 3.9, 렌더 평균 밝기를 사진에 맞춰 4.4
HOLE_TOP, HOLE_BOT = 16.0, 11.0    # 타공 없는 띠: 위 띠 아래 16(f01 정면 비교), 밑 11 (f02 1476 px)
N_SLAT = 51                        # m01 가운데 간격 21 px = 13.0 mm, 정면 어두운 틈 49 개(양끝은 겹쳐 보임) → 둘레 662.7 / 13.0
SLAT_P = ARC / N_SLAT
GR_P = 7.5                         # 윗면 그릴 살 간격(f03·m04 사선 사진 추정)


def obround(x0, x1, z0, z1, n=10):
    """평면 트랙 모양 다각형 [[x, z]] (양끝 반원)"""
    r = (z1 - z0) / 2
    zc = (z0 + z1) / 2
    pts = []
    for a in [math.pi / 2 - math.pi * k / n for k in range(n + 1)]:      # 오른쪽 끝 반원 (앞 → 뒤)
        pts.append([x1 - r + r * math.cos(a), zc + r * math.sin(a)])
    for a in [-math.pi / 2 - math.pi * k / n for k in range(n + 1)]:     # 왼쪽 끝 반원 (뒤 → 앞)
        pts.append([x0 + r + r * math.cos(a), zc + r * math.sin(a)])
    return [[round(x, 4), round(z, 4)] for x, z in pts]


def rear_part(x0, x1, z0, z1, zcut, n=16):
    """트랙 모양 중 z <= zcut 인 뒤쪽 부분 다각형"""
    r = (z1 - z0) / 2
    zc = (z0 + z1) / 2
    pts = []
    a0 = math.asin(max(-1, min(1, (zcut - zc) / r)))
    for k in range(n + 1):  # 오른쪽 끝: 각 a0 → -90°
        a = a0 + (-math.pi / 2 - a0) * k / n
        pts.append([x1 - r + r * math.cos(a), zc + r * math.sin(a)])
    for k in range(n + 1):  # 왼쪽 끝: -90° → 180°-a0
        a = -math.pi / 2 - (math.pi / 2 + a0) * k / n
        pts.append([x0 + r + r * math.cos(a), zc + r * math.sin(a)])
    return [[round(x, 4), round(z, 4)] for x, z in pts]


parts = [
    {"name": "Back", "type": "box", "x": [-W / 2 + INSET, W / 2 - INSET], "y": [LEG_H, Y_BAND], "z": [-D / 2, D / 2 - INSET], "r_v": RE - INSET / 2, "fillet_bottom": FIL_BOT},  # 뒷면은 깊이 180 끝
    {"name": "Cover", "type": "box", "x": [-W / 2, W / 2], "y": [LEG_H, Y_BAND], "z": [-D / 2, D / 2], "r_v": RE, "fillet_bottom": FIL_BOT},
    {"name": "CoverCut", "comp": "Cover", "type": "box", "op": "cut", "target": "Cover", "x": [-W / 2 - 5, W / 2 + 5], "y": [LEG_H - 5, Y_BAND + 5], "z": [-D / 2 - 5, COVER_BACK]},
    {"name": "Band", "type": "box", "x": [-W / 2 + 0.1, W / 2 - 0.1], "y": [Y_BAND, H], "z": [-D / 2 + 0.1, D / 2 - 0.1], "r_v": RE - 0.1, "fillet_top": FIL_TOP},  # 0.1 안쪽: 인쇄 데칼이 bbox 밖으로 안 나가게
    {"name": "Outlet", "comp": "Band", "type": "box", "op": "cut", "target": "Band", "x": [-W / 2 + RIM, W / 2 - RIM], "y": [H - REC, H + 2], "z": [-D / 2 + RIM, D / 2 - RIM], "r_v": RE - RIM},
    {"name": "Grille", "type": "plan", "pts": obround(-W / 2 + RIM + 0.3, W / 2 - RIM - 0.3, -D / 2 + RIM + 0.3, D / 2 - RIM - 0.3), "y": [H - REC - 2, H - REC + 2], "no_fit": True},
    {"name": "Vane", "type": "plan", "pts": rear_part(-W / 2 + RIM + 0.5, W / 2 - RIM - 0.5, -D / 2 + RIM + 0.5, D / 2 - RIM - 0.5, VANE_Z), "y": [H - REC + 2, H - 1.0], "no_fit": True},
    {"name": "LegL", "type": "pipe", "x": -LEG_X, "pts": [[LEG_Z, 0], [LEG_Z, LEG_TOP], [-LEG_Z, LEG_TOP], [-LEG_Z, 0]], "bend": LEG_BEND, "d": LEG_D},
    {"name": "LegR", "type": "pipe", "x": LEG_X, "pts": [[LEG_Z, 0], [LEG_Z, LEG_TOP], [-LEG_Z, LEG_TOP], [-LEG_Z, 0]], "bend": LEG_BEND, "d": LEG_D},
]
SKS = {s["sku"]: s for s in tg(FAM)["skus"]}
MAN = {s: [m["url"] for m in SKS[s]["manuals"] if m["code"] == "OWM"][0] for s in SKS}
MANF = {"AS186LSAA": "AS186LSAA_OWM_20260307.pdf", "AS185LGAA": "AS185LGAA_OWM_20251023.pdf"}

estimates = [
    {"item": f"위 띠 높이 {BAND:g}(띠 아래 = 앞 커버·뒤 몸체), 띠 윗 모서리 둥글기 {FIL_TOP:g}, 몸체 밑 모서리 둥글기 {FIL_BOT:g}", "basis": "f01 정면 띠 199~262 px(0.775 mm/px), m01 244~325 px", "estimated": True},
    {"item": f"평면 트랙 모양(양끝 반원 r {RE:g} = 깊이/2), 앞 커버가 앞면과 양끝 반원을 감싸 z {COVER_BACK:g} 까지, 뒤 절반은 민무늬 몸체(커버보다 {INSET:g} 안쪽)",
     "basis": "설명서 p12 그림(앞면 커버 분리), p45 규격 그림, f03·m04 사선 사진(옆면 가운데 뒤는 민무늬), f05~m07 뒷면", "estimated": True},
    {"item": f"윗면 배출구: 테 {RIM:g}·깊이 {REC:g}, 앞쪽 검은 그릴(살 간격 {GR_P:g}), 뒤쪽 풍향 조절기(닫힘, z {VANE_Z:g} 뒤)",
     "basis": "설명서 p12 그림(풍향 조절기·상부 공기 배출구), f03·m04 사선(열린 모습). 정면 m01·f01 은 닫힌 모습이라 위로 튀어나오지 않음. 닫힌 상태 윗면 사진 없음", "estimated": True},
    {"item": f"하단 스탠드: 은색 둥근 관 지름 {LEG_D:g}, 좌우 x ±{LEG_X:g}, 앞뒤 기둥 z ±{LEG_Z:g}, 위 꺾임 둥글기 {LEG_BEND:g}(뒤집은 U, 앞뒤 방향)",
     "basis": "높이 84 는 공식(갤러리 치수 그림). 지름: f01 기둥 21~22 px, m01 28 px. 위치: f01 기둥 가운데 314.5·886 px, m01 389 px. 모양: 설명서 p13 그림(뒤집은 U 2개), m04·f03 사선", "estimated": True},
    {"item": f"상태표시부 가로 막대 {PILL[0]:g} x {PILL[1]:g}(가운데 y {PILL[2]:g}), LG 로고 x {LOGO[0]:g}·y {LOGO[1]:g}", "basis": "f01 488~715 px·240~245 px, f02 785~1148 px, 로고 f01 (340, 232) px. 정면 사진처럼 꺼진 상태(나무 아이콘 없음)", "estimated": True},
    {"item": f"AS186LSAA 타공: 네모 구멍 {HOLE_S:g}, 간격 {HOLE_P[0]:g} x {HOLE_P[1]:g}, 위 {HOLE_TOP:g}·아래 {HOLE_BOT:g} 는 구멍 없음", "basis": "f02 자기상관 15.5 px(0.464 mm/px), 어두운 비율 0.30, 끝 구멍 줄 1476 px, 첫 줄은 f01 정면 비교(띠 아래 약 16)", "estimated": True},
    {"item": f"AS185LGAA 세로 슬랫: 앞 커버 둘레 {N_SLAT} 개(간격 {SLAT_P:.2f}), 어두운 틈 약 47 %(렌더 평균 밝기를 사진 155 에 맞춤)", "basis": "m01 가운데 간격 21 px(0.619 mm/px) = 13.0 mm, 정면 어두운 틈 49 개, 틈 비율 0.35", "estimated": True},
]


def geo(oid, sku):
    return {"install": "stand", "bbox_mm": {"w": W, "h": H, "d": D}, "mesh_surface_deviation_mm": 0.02,
            "bbox_basis": "몸체 560 x 540 x 180 = 사양표·설명서, 높이 624 = 몸체 540 + 하단 스탠드 84(제품 페이지 갤러리 치수 그림 large-m02, 설명서 p8 스탠드 조립 필수)",
            "official": {"body_mm": {"w": W, "h": H_BODY, "d": D, "source": "제품 페이지 사양표 '제품 크기 (WxHxD, mm)' 560 x 540 x 180 (2026-12-07)"},
                         "manual_dims": f"설명서 제품 규격 '1 Fan 외형치수 560 mm x 180 mm x 540 mm' ({MANF[sku]} p{45 if sku == 'AS186LSAA' else 44}, 그림에 다리 없음)",
                         "stand_h_mm": {"value": LEG_H, "source": "제품 페이지 갤러리 치수 그림 AS185LGAA large-m02.jpg (560mm·540mm·84mm·180mm). AS186LSAA 페이지도 같은 갤러리 폴더(md10698828) 사진을 씀"},
                         "booster_on_h_mm": None, "weight_kg": weights(FAM),
                         "install": {"kind": "stand", "side_min_mm": 1000, "text": "[스탠드형] 좌, 우로 1 m 이상 간격을 두고 설치",
                                     "floor_text": "스탠드 제품은 바닥이 단단하고 수평인 장소, 턱이 없는 공간에 설치하고 반드시 하단 스탠드를 조립",
                                     "back_wall_test_mm": 100, "back_wall_test_text": "성능 시험 조건: 스탠드형 벽에서 0.1 m (설치 규정이 아니라 참고값)",
                                     "source": {"manual": f"{MANF[sku]} p8·p18·p19", "url": MAN[sku]}}},
            "user_parameters": [["width", W, "사양표 폭"], ["body_height", H_BODY, "사양표 높이(몸체)"], ["depth", D, "사양표 깊이"], ["stand_height", LEG_H, "갤러리 치수 그림 하단 스탠드"]],
            "estimates": [e for e in estimates if not (("AS186LSAA" in e["item"] and sku != "AS186LSAA") or ("AS185LGAA" in e["item"] and sku != "AS185LGAA"))],
            "parts": parts}


spec = {"family_id": FAM, "note": "좌표 = 최종 GLB mm (x 오른쪽, y 위·바닥 0, z 앞+), 원점 = bbox 바닥 가운데. 두 출력은 형상이 같고 앞 커버 무늬(텍스처)만 다름",
        "outputs": {O_PERF: geo(O_PERF, "AS186LSAA"), O_SLAT: geo(O_SLAT, "AS185LGAA")}}

views = {"AS186LSAA": {"front": "AS185LGAA_f01_2g"}, "AS185LGAA": {"front": "m01"}}
beige = {"rgb": [226, 221, 215], "rough": 0.45}
TILE_H = Y_BAND - LEG_H
cfg = {
    "family_id": FAM, "note": "공기청정기 공용 스크립트가 읽는 설정. 생성: tools/modeling/air-purifier/families/wallfit_s.py",
    "outputs": [{"id": O_PERF, "install": "stand", "skus": ["AS186LSAA"]}, {"id": O_SLAT, "install": "stand", "skus": ["AS185LGAA"]}],
    "skus": sku_rows(FAM, views),
    "materials": {
        "base": {"ap_leg": {"rgb": [196, 198, 202], "rough": 0.28, "metal": 0.85}, "ap_grille_dark": {"rgb": [40, 40, 42], "rough": 0.5}},
        "roles": {"body": {"AS186LSAA": dict(beige), "AS185LGAA": dict(beige)},
                  "cover": {"AS186LSAA": dict(beige, tex="perf"), "AS185LGAA": dict(beige, tex="slats")},
                  "vane": {"AS186LSAA": {"rgb": [222, 216, 208], "rough": 0.45}, "AS185LGAA": {"rgb": [222, 216, 208], "rough": 0.45}},
                  "grille": {"AS186LSAA": {"rgb": [235, 235, 235], "rough": 0.5, "tex": "topgrille"}, "AS185LGAA": {"rgb": [235, 235, 235], "rough": 0.5, "tex": "topgrille"}}},
        "parts": {"Back": "@body", "Band": "@body", "Cover": "@cover", "Vane": "@vane", "Grille": "@grille", "LegL": "ap_leg", "LegR": "ap_leg"},
        "uv": {"Cover": {"map": "obround", "L": LH, "r": RE, "tile_mm": [ARC, TILE_H], "y0": LEG_H, "u0": -ARC / 2},
               "Grille": {"map": "+y", "tile_mm": [4 * GR_P, 40], "y0": 0.0}},
        "color_basis": "사양표 색상 '카밍 베이지'. 사진 띠 230/226/223(f01)·237/233/230(m01), 다리 185~204 회색 금속에 렌더 밝기를 맞춘 값이며 공식 색상값이 아님"},
    "decal_kinds": {
        "perf": {"size_mm": [ARC, TILE_H], "px_per_mm": 5, "bg": [255, 255, 255],
                 "basis": f"f02 정면 타공: 네모 구멍 {HOLE_S:g}, 간격 {HOLE_P[0]:g} x {HOLE_P[1]:g}, 위 띠 아래 {HOLE_TOP:g}·밑 {HOLE_BOT:g} 은 구멍 없음. UV = 앞 커버 둘레 길이 한 장(가운데 = 앞, 양끝 반원에서 구멍이 사진처럼 좁아 보임), 둘레 92 칸. 텍스처 y = 위에서 mm",
                 "elements": [{"t": "rect", "x0": 0, "y0": 0, "x1": ARC, "y1": 0.8, "rgb": [175, 171, 166]},
                              {"t": "holes", "x0": 0, "y0": HOLE_TOP, "x1": ARC, "y1": TILE_H - HOLE_BOT, "pitch": list(HOLE_P), "size": [HOLE_S, HOLE_S], "shape": "rect", "rgb": [24, 22, 21]}]},
        "slats": {"size_mm": [ARC, TILE_H], "px_per_mm": 5, "bg": [255, 255, 255],
                  "basis": f"m01 세로 슬랫: 둘레 {N_SLAT} 개(간격 {SLAT_P:.2f}), 어두운 틈 47 %, 위 띠 바로 아래부터 밑까지",
                  "elements": [{"t": "rect", "x0": 0, "y0": 0, "x1": ARC, "y1": 0.8, "rgb": [175, 171, 166]},
                              {"t": "stripes", "x0": 0, "y0": 0, "x1": ARC, "y1": TILE_H, "pitch": SLAT_P, "w": SLAT_P * 0.47, "dir": "v", "rgb": [30, 29, 29]}]},
        "topgrille": {"size_mm": [4 * GR_P, 40], "px_per_mm": 20, "bg": [60, 60, 62],
                      "basis": "f03·m04 윗면 검은 그릴: 앞뒤로 달리는 살, 간격 약 7.5", "elements": [{"t": "stripes", "x0": 0, "y0": 0, "x1": 4 * GR_P, "y1": 40, "pitch": GR_P, "w": GR_P * 0.45, "dir": "v", "rgb": [18, 18, 20]}]},
        "lg_logo": {"size_mm": [34, 12], "px_per_mm": 20, "elements": [{"t": "lg", "x": 17, "y": 6, "h": 11, "rgb": [158, 153, 148]}]},
        "pill": {"size_mm": [PILL[0] + 2, PILL[1] + 2], "px_per_mm": 20, "basis": "f01 상태표시부: 가는 테두리 가로 막대(꺼진 상태)",
                 "elements": [{"t": "rect", "x0": 1, "y0": 1, "x1": PILL[0] + 1, "y1": PILL[1] + 1, "rgb": [196, 192, 186], "r": PILL[1] / 2},
                              {"t": "rect", "x0": 1.6, "y0": 1.6, "x1": PILL[0] + 0.4, "y1": PILL[1] + 0.4, "rgb": [236, 232, 227], "r": PILL[1] / 2 - 0.6},
                              {"t": "text", "text": "• ≈      UV  ▪   ◦", "x": PILL[0] / 2 + 1, "y": PILL[1] / 2 + 1, "h": 2.2, "rgb": [175, 172, 168]}]}},
    "decals": [{"name": "Logo", "kind": "lg_logo", "facing": "cyl", "c": [-LH, 0], "r": RE - 0.05, "center": [LOGO[0], LOGO[1], round(math.sqrt(RE ** 2 - (LOGO[0] + LH) ** 2), 3)], "size": [34, 12]},
               {"name": "PillPrint", "kind": "pill", "facing": "+z", "center": [0, PILL[2], D / 2 - 0.05], "size": [PILL[0] + 2, PILL[1] + 2]}],
    "photos": {"init": {"front": [0, 3]}, "el_range": {"front": [-3, 15]}, "az_range": {"front": [-0.5, 0.5]}, "mask_threshold": 246, "fill_holes": True,
               "note": "정면 사진 한 장씩(AS186LSAA f01, AS185LGAA m01). 좌우 대칭이라 방위 0 으로 묶음. 다리(관)는 직선 토막 원기둥 점으로 맞춤. 타공 커버 사이 면이 배경만큼 밝아(252) 실루엣 안 구멍을 메움(fill_holes)"},
    "render": RENDER,
    "qa": {"dims": [d for o in (O_PERF, O_SLAT) for d in (
        {"output": o, "item": "폭 W", "official": W, "parts": ["Cover", "Band"], "axis": "x", "source": "사양표 560 x 540 x 180"},
        {"output": o, "item": "몸체 높이 H(스탠드 제외)", "official": H_BODY, "parts": ["Back", "Cover", "Band"], "axis": "y", "source": "사양표·설명서 제품 규격"},
        {"output": o, "item": "전체 높이(스탠드 포함)", "official": H, "parts": "all", "axis": "y", "source": "갤러리 치수 그림 540 + 84"},
        {"output": o, "item": "하단 스탠드 높이(몸체 밑면 y)", "official": LEG_H, "parts": ["Back", "Cover"], "axis": "y", "measure": "min", "source": "갤러리 치수 그림 84 mm (다리 윗 가로대는 몸체 밑 안쪽으로 들어가 몸체 밑면 높이로 잼)"},
        {"output": o, "item": "깊이 D", "official": D, "parts": ["Cover", "Back", "Band"], "axis": "z", "source": "사양표 560 x 540 x 180"})],
           "floor_parts": ["LegL", "LegR"]},
    "installation": {"test_base": TEST_BASE},
    "appearance": {"rubric": RUBRIC, "rubric_meaning": RUBRIC_MEANING, "common": {
        "silhouette": [23, "XOR 정면 AS186LSAA 1.5 %·AS185LGAA 1.2 %. 트랙 모양 판형 몸체·위 띠·은색 다리 위치 맞음. 정면 사진 한 장씩만 비교(옆·뒤는 눈으로 대조)"],
        "parts": [18, "위 띠·앞 커버(양끝 감쌈)·민무늬 뒤 몸체·윗면 배출구(그릴·닫힌 풍향 조절기)·하단 스탠드 2개 있음. 뒷면 손잡이 홈·벽걸이 결합부 커버·전원선 수납함은 없음"],
        "color": [18, "베이지 띠·커버 평균 밝기 사진과 차이 1~6, 다리 금속 190(f01 190, m01 210)"],
        "print": [13, "타공(네모 구멍 92 칸 둘레)·세로 슬랫(51 개), 띠 이음선, LG 로고·상태표시부 막대(꺼진 상태, 단순화). 슬랫 안쪽 필터 틀 가로선은 없음"],
        "details": [9, "양끝 반원에서 무늬가 좁아짐, 몸체 밑 둥근 모서리, 다리 위 꺾임 있음. 슬랫·구멍 깊이는 텍스처"],
        "shading": [9, "흰 배경 스튜디오 조명과 비슷"]},
        "by_sku": {}, "per_sku_note": {"AS186LSAA": "네모 타공 커버 (사진 f01)", "AS185LGAA": "세로 슬랫 커버 (사진 m01)"}},
    "package": PACKAGE,
    "index_entry": {},
    "texts": {
        "shared_geometry": "평면 트랙 모양(양끝 반원) 얇은 판형 몸체: 위 띠(LG 로고·상태표시부) + 앞 커버(앞면과 양끝을 감쌈) + 민무늬 뒤 몸체, 윗면 배출구(검은 그릴 + 닫힌 풍향 조절기), 은색 둥근 관 하단 스탠드 2개(뒤집은 U). 두 GLB 는 형상이 같고 앞 커버 무늬만 다름(AS186LSAA 네모 타공, AS185LGAA 세로 슬랫)",
        "grouping_evidence": "사양표 두 SKU 모두 560 x 540 x 180 mm(10.1 / 10.5 kg). 갤러리 정면 사진에서 앞 커버 무늬가 달라 GLB 2개",
        "origin": "원점 = bbox 바닥 가운데 = 두 다리 바닥 사이 가운데(y=0)",
        "coord_note_md": f"- GLB 는 하단 스탠드를 끼운 설치 모습입니다(설명서 p8 '반드시 조립'). 몸체 밑면 y = {LEG_H:g} mm, 윗면 y = {H:g} mm.\n- 사양표 높이 540 은 몸체만입니다. 84 는 갤러리 치수 그림의 스탠드 높이입니다.\n- 윗면 풍향 조절기는 닫힌 모습(정면 사진과 같음)입니다. 열면 띠 위로 약 30 mm 올라옵니다(사선 사진).\n",
        "color_note": "variant 재질 `<SKU>.AKOR__body`(띠·뒤 몸체), `__cover`(앞 커버 무늬 텍스처), `__vane`(풍향 조절기), `__grille`(윗면 그릴). 공통: ap_leg(은색 다리)",
        "install_note": "스탠드형: 바닥 직접(단단하고 수평, 턱 없는 곳 — 아니면 부적합), 좌우 1 m 이상(설명서 p18, 미만이면 '확인 필요'), 벽에서 0.1 m 는 성능 시험 조건(참고값). 놓을 자리 560 × 180, 위 공간 624",
        "decide_md": "- 기존 키 AS186LSAA(WallFit-LS-b32-bdeb23.glb)·AS185LGAA(WallFit-LG-b32-9cc0a1.glb) 를 이 GLB 2개로 바꿉니다. 크기 560 × 624 × 180 은 기존과 같습니다.\n- 좌우 1 m 간격을 배치 경고로 쓸지(설명서 문구는 성능 권장), 벽 0.1 m 는 참고값으로만 둘지.\n- 벽걸이형 옵션 SKU(AS186LSAAW·AS185LGAAW)는 이번 범위 밖입니다(다리 없는 540 높이, 벽 거치 치수 필요).\n",
        "test_md": "1. 샘플 집 바닥에 AS186LSAA·AS185LGAA 를 놓고 크기 0.560×0.624×0.180 m, 다리 4 끝만 바닥에 닿는지, LG 로고·상태표시부가 방 쪽(+Z)인지 봅니다.\n2. 뒷면(-Z)을 벽에 붙이고 좌우 1 m 안쪽에 가구를 두어 경고(확인 필요)가 나오는지 봅니다(앱이 규칙을 쓰는 경우).\n",
        "not_verified_md": "- 앱 편집기 배치·새로고침 유지 (편집기 배치는 추가 설치가 필요해 하지 않음)\n- 웹 조명에서의 베이지 밝기 (Blender 렌더로만 비교)\n- 풍향 조절기 열린 모습, 뒷면 손잡이 홈·벽걸이 결합부 커버·전원선 수납함(평면으로 단순화)\n"},
}
write(FAM, spec, cfg)
print("H", H, "ARC", round(ARC, 2), "SLAT_P", round(SLAT_P, 3))
