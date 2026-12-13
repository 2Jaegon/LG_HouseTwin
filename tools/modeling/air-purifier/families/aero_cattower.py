"""그룹 13 AERO-CATTOWER (퓨리케어 에어로캣타워: AS065CWHA) 설정 생성.

사용: python tools/modeling/air-purifier/families/aero_cattower.py
공식값: 사양표 '제품 크기 (WxHxD)' 710 x 800 x 422 mm, 설명서 제품 규격 '외형치수 (a x b x c) 710 mm x 422 mm x 800 mm'
        (AS065CWHA_OWM_20250312.pdf p40: 그림의 ① 은 디딤판 긴 방향, ② 는 캣 돔 지름 방향, ③ 은 바닥 ~ 캣 돔 위 끝), 설치 '벽면에서 1m 이상'(p19).
축: LG 로고·캣 돔 상태표시부·디딤판 원반(스툴)이 모두 같은 쪽(m01 정면, 설명서 p18 '6')이라 그 쪽을 앞(+Z)으로 둔다.
→ GLB x = 422(캣 돔 지름), z = 710(캣 돔 뒤 끝 ~ 스툴 앞 끝), y = 800. 사양표 'W 710' 은 GLB 깊이(z) 방향이다.
710 을 전체 깊이로 본 근거: m04 옆 사진(정측면, 캣 돔 테두리 면이 선으로 보임)에서 높이 800 과 같은 배율(1.47~1.48 px/mm)로 잰
캣 돔 뒤 끝 ~ 스툴 앞 끝이 714 mm, 디딤판 베이스 자체는 659 mm. 나머지 단 높이·지름·위치는 m04·m01 사진 추정.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_common import PACKAGE, RENDER, RUBRIC, RUBRIC_MEANING, TEST_BASE, rev, sku_rows, tg, weights, write  # noqa: E402

FAM = "AERO-CATTOWER"
OID = "AERO-CATTOWER-floor"
H, W, D = 800.0, 422.0, 710.0          # 공식: 높이, 캣 돔 지름(사양표 D), 전체 깊이(사양표 W)
R = W / 2                              # 캣 돔 바깥 구 반지름
# --- 사진 추정 (m04 옆: 가로 1.479 px/mm(전체 깊이 1050 px = 710), 세로 1.47 px/mm(바닥 py 1316 ~ 위 끝 140 = 800)) ---
DZ, DY = -144.0, 700.0                 # 캣 돔 구 중심 (뒤 끝 = -355 = 깊이 -D/2)
LIP_Y = 616.0                          # 캣 돔 앞 입구 끝 높이 (m04 앞 끝 z 49.6, y 616)
R_IN = 201.0                           # 캣 돔 안쪽(껍질 두께 10)
FLOOR_Y = 562.0                        # 캣 돔 안 바닥(방석 아래)
CUSH_Y = 574.0                         # 방석 윗면 (m01 평평한 자리 폭 약 290 → 안쪽 펠트 구 지름)
FELT_IN = 195.0                        # 펠트 안쪽 면
SEAM_DEPTH = 72.0                      # 테두리 면에서 바깥 이음선까지 (m04 이음선이 테두리 선과 나란히 약 72 mm 아래)
BOT = [(162.2, 565.0), (155.0, 559.5), (143.6, 555.0), (128.0, 551.0), (113.0, 548.0), (97.0, 544.5), (80.0, 541.0), (62.0, 538.8), (45.0, 538.0), (0.0, 538.0)]
CZ = -152.0                            # 몸체(원통) 축 z
COL_TOP, R_COL_TOP = 503.0, 102.5      # 몸체 윗 끝
COL_BOT_Y, R_COL_BOT = 30.0, 127.2     # 몸체 밑 (곧은 원뿔대, m04 반지름 102.6(y 501)·109.4(y 351)·126(y 52))
BOUND = 392.0                          # 세로 살 / 흰 윗부분 경계
GR_TOP, GR_TOP_R = 539.0, 57.0         # 방사형 그릴(배출구) 원뿔 윗 끝 = 캣 돔 아래 목
BASE_T = 25.0                          # 디딤판 베이스 두께
BASE_Z0, BASE_Z1, BASE_HW = -319.0, 340.0, 163.0   # 베이스 앞뒤 끝·반폭(트랙 모양)
SEAT_R, SEAT_T = 132.0, 6.0            # 몸체 자리 둥근 판
SZ = 217.2                             # 스툴(디딤판 원반) 축 z
STOOL_R, STOOL_Y0, STOOL_Y1 = 137.8, 318.0, 342.0  # 스툴 방석 지름 275.5, 아래·윗면
POLE_R = 27.0
LOGO_Y = 448.0
N_SLAT, N_GR = 110, 48


def r_col(y):
    return R_COL_BOT + (R_COL_TOP - R_COL_BOT) * (y - COL_BOT_Y) / (COL_TOP - COL_BOT_Y)


def r_sph(rr, y):
    return math.sqrt(rr * rr - (y - DY) ** 2)


# 테두리 면: 앞 입구 끝(구 위 y 616)과 뒤 위 끝(구 위 y 800) 을 지나는 기울어진 평면
U_F = r_sph(R, LIP_Y)
U_R = -math.sqrt(R * R - (H - DY) ** 2)
TILT = math.atan((H - DY - (LIP_Y - DY)) / (U_F - U_R))
AY, AZ = math.cos(TILT), math.sin(TILT)           # 평면 법선 (위·앞)
H_P = (LIP_Y - DY) * AY + U_F * AZ                # 구 중심에서 평면까지(법선 방향)


def arc(rr, h0, h1, extra=()):
    """구(반지름 rr) 단면 [r, h], h0 → h1, 2° 간격 + 꼭 지나야 할 h(극값)"""
    a0, a1 = math.asin(max(-1, h0 / rr)), math.asin(min(1, h1 / rr))
    n = max(2, int(abs(a1 - a0) / math.radians(2)))
    hs = sorted({round(rr * math.sin(a0 + (a1 - a0) * k / n), 4) for k in range(n + 1)} | {round(e, 4) for e in extra if min(h0, h1) < e < max(h0, h1)})
    if h0 > h1:
        hs = hs[::-1]
    return [(round(math.sqrt(max(0.0, rr * rr - h * h)), 4), h) for h in hs]


def tilted(name, pts, **kw):
    p = {"name": name, "comp": kw.pop("comp", name), "type": "rev", "o": [DY, DZ], "axis_yz": [round(AY, 6), round(AZ, 6)], "pts": [[round(r, 4), round(h, 4)] for r, h in pts]}
    p.update(kw)
    return p


H_REAR = -R * AZ                     # 뒤 끝(z 최소) 점의 h
dome_pts = [(0.0, -R)] + arc(R, -R, H_P, extra=(0.0, H_REAR)) + [(0.0, H_P)]
R_P = math.sqrt(R * R - H_P * H_P)
fi_top = H_P - 1.0
felt_pts = [(0.0, -(R_IN - 0.2))] + arc(R_IN - 0.2, -(R_IN - 0.2), fi_top) + arc(FELT_IN, fi_top, -FELT_IN) + [(0.0, -FELT_IN)]
H_S = H_P - SEAM_DEPTH
R_S = math.sqrt(R * R - H_S * H_S)
cav = [(0.0, FLOOR_Y)] + [(r_sph(R_IN, y), y) for y in [FLOOR_Y + k * (DY + R_IN - FLOOR_Y) / 60 for k in range(60)]] + [(0.0, DY + R_IN)]

parts = [
    {"name": "Base", "type": "box", "x": [-BASE_HW, BASE_HW], "y": [0, BASE_T], "z": [BASE_Z0, BASE_Z1], "r_v": BASE_HW, "fillet_top": 7, "fillet_bottom": 5},
    rev("SeatRing", [(0, BASE_T - 1), (SEAT_R, BASE_T - 1), (SEAT_R, BASE_T + SEAT_T, 2), (0, BASE_T + SEAT_T)], c=[0, CZ]),
    rev("Body", [(0, COL_BOT_Y), (R_COL_BOT, COL_BOT_Y, 1.5), (r_col(BOUND), BOUND), (0, BOUND)], c=[0, CZ]),
    rev("Upper", [(0, BOUND), (r_col(BOUND), BOUND), (R_COL_TOP, COL_TOP, 3), (0, COL_TOP)], c=[0, CZ]),
    rev("Grille", [(0, COL_TOP - 3), (R_COL_TOP - 2.5, COL_TOP - 3), (GR_TOP_R, GR_TOP), (0, GR_TOP)], c=[0, CZ]),
    tilted("Dome", dome_pts),
    rev("DomeBottom", [(0, 470), (300, 470), (300, BOT[0][1])] + list(BOT), comp="Dome", c=[0, DZ], op="cut", target="Dome"),
    {"name": "DomeCavity", "comp": "Dome", "type": "rev", "c": [0, DZ], "op": "cut", "target": "Dome", "pts": [[round(r, 4), round(y, 4)] for r, y in cav]},
    tilted("DomeSeam", [(R_S - 0.8, H_S - 0.6), (R_S + 3, H_S - 0.6), (R_S + 3, H_S + 0.6), (R_S - 0.8, H_S + 0.6)], comp="Dome", op="cut", target="Dome"),
    tilted("Felt", felt_pts, no_fit=True),
    {"name": "FeltCut", "comp": "Felt", "type": "box", "x": [-250, 250], "y": [450, CUSH_Y], "z": [-400, 120], "op": "cut", "target": "Felt"},
    rev("Cushion", [(0, FLOOR_Y), (r_sph(R_IN, FLOOR_Y) - 0.2, FLOOR_Y), (r_sph(FELT_IN, CUSH_Y + 0.3) - 0.1, CUSH_Y + 0.3, 4), (0, CUSH_Y + 0.3)], c=[0, DZ], no_fit=True),
    rev("StoolPole", [(0, BASE_T - 1), (62, BASE_T - 1), (62, BASE_T + 2, 1), (36, BASE_T + 11, 12), (POLE_R, 62, 8), (POLE_R, 262, 10), (33, 290, 10),
                      (58, STOOL_Y0 - 3, 3), (58, STOOL_Y0 + 1), (0, STOOL_Y0 + 1)], c=[0, SZ]),
    rev("StoolTop", [(0, STOOL_Y0), (STOOL_R, STOOL_Y0, 6), (STOOL_R, STOOL_Y1, 9), (0, STOOL_Y1)], c=[0, SZ]),
]
MANUAL_URL = [m["url"] for m in tg(FAM)["skus"][0]["manuals"] if m["code"] == "OWM"][0]
R_LOW = (R_COL_BOT + r_col(BOUND)) / 2
SLAT_TILE = round(2 * math.pi * R_LOW / N_SLAT * 4, 4)
R_GR = (R_COL_TOP + GR_TOP_R) / 2
GR_TILE = round(2 * math.pi * R_GR / N_GR * 4, 4)
LED_Y, ICON_Y = 588.0, 581.0
R_LED, R_ICON = round(r_sph(R, LED_Y + 0.8) + 0.15, 3), round(r_sph(R, ICON_Y + 1.5) + 0.15, 3)
R_LOGO = round(r_col(LOGO_Y) + 0.45, 3)

estimates = [
    {"item": f"캣 돔: 바깥 구 반지름 {R:g}(지름 422 는 공식) 중심 y {DY:g}·z {DZ:g}, 테두리 면 기울기 {math.degrees(TILT):.1f}°(앞 입구 끝 y {LIP_Y:g}, 뒤 위 끝 y {H:g}), 껍질 두께 {R - R_IN:g}, 아랫면 둥근 목 y 538",
     "basis": "m04 옆 사진 줄별 앞뒤 끝(y 616 에서 -338.4~49.5 → 구 반지름 193.6 과 일치), 테두리 선 기울기, 아래 끝 줄 541~562", "estimated": True},
    {"item": f"캣 돔 안: 바닥 y {FLOOR_Y:g}, 방석 윗면 y {CUSH_Y:g}, 펠트 두께 {R_IN - FELT_IN:g}, 바깥 이음선(테두리 면에서 {SEAM_DEPTH:g} 아래)",
     "basis": "m01 안쪽 평평한 자리 폭 약 290 mm, m04 이음선 위치. 안쪽 깊이는 사진으로 직접 안 보여 근사", "estimated": True},
    {"item": f"몸체 축 z {CZ:g}: 반지름 {R_COL_BOT:g}(y {COL_BOT_Y:g}) → {R_COL_TOP:g}(y {COL_TOP:g}) 곧은 원뿔대, 세로 살 / 흰 윗부분 경계 y {BOUND:g}, 방사형 그릴 원뿔 → 반지름 {GR_TOP_R:g}(y {GR_TOP:g})",
     "basis": "m04 줄별 폭(1.479 px/mm), m01 폭 비(캣 돔 557 px 기준)", "estimated": True},
    {"item": f"디딤판 베이스: 트랙 모양 z {BASE_Z0:g}~{BASE_Z1:g}(길이 {BASE_Z1 - BASE_Z0:g}), 폭 {2 * BASE_HW:g}, 두께 {BASE_T:g}, 몸체 자리 둥근 판 지름 {2 * SEAT_R:g}",
     "basis": "m04 베이스 앞뒤 끝, 가까운 쪽 옆면 높이 39 px, m01 베이스 폭 / 스툴 지름 비 468/395", "estimated": True},
    {"item": f"스툴(디딤판 원반): 축 z {SZ:g}, 방석 지름 {2 * STOOL_R:g}·윗면 y {STOOL_Y1:g}·두께 {STOOL_Y1 - STOOL_Y0:g}, 기둥 지름 {2 * POLE_R:g}, 아래 퍼짐",
     "basis": "m04 방석 가장 넓은 줄 275.5 mm, 방석 윗면·옆면 색 경계(py 798~864, 원근 고도 약 4.4°)", "estimated": True},
    {"item": f"세로 살 둘레 {N_SLAT} 개(어두운 틈 63 %), 그릴 방사형 살 {N_GR} 개, LG 로고 y {LOGO_Y:g}, 상태표시 점 줄 y {LED_Y:g}·아이콘 줄 y {ICON_Y:g}",
     "basis": "m01 살 주기 8.3 px(6.3 mm), 어두운 비율 0.48·평균 143(그룹 12 와 같은 몸체), 로고는 흰 윗부분 가운데(m01·m02·m03·실내 사진 0.47~0.63), 상태표시는 m01 확대", "estimated": True},
]

spec = {"family_id": FAM, "note": "좌표 = 최종 GLB mm (x 오른쪽, y 위·바닥 0, z 앞+), 원점 = bbox 바닥 가운데",
        "outputs": {OID: {
            "install": "floor", "bbox_mm": {"w": W, "h": H, "d": D}, "mesh_surface_deviation_mm": 0.02,
            "bbox_basis": "사양표 710 x 800 x 422 (W x H x D). GLB x 422 = 캣 돔 지름(설명서 그림 ②), z 710 = 전체 깊이(그림 ① 방향, 앞 = LG 로고·스툴 쪽), y 800 = 그림 ③",
            "official": {"body_mm": {"w": 710, "h": 800, "d": 422, "source": "제품 페이지 사양표 '제품 크기 (WxHxD, mm)' 710 x 800 x 422 (2026-12-07)"},
                         "manual_dims": "설명서 제품 규격 '외형치수 (a x b x c) 710 mm x 422 mm x 800 mm' (AS065CWHA_OWM_20250312.pdf p40, 그림 ① 디딤판 긴 방향, ② 캣 돔 지름 방향, ③ 높이)",
                         "axis_note": "사양표 W 710 은 앞뒤(GLB z) 방향, D 422 는 좌우(GLB x) 방향. 앞 = LG 로고·상태표시부·스툴 쪽(설명서 p18 '6 LG 로고가 있는 방향이 제품 앞면', m01)",
                         "depth_note": "그림 ① 치수선은 디딤판 베이스 양 끝에 그려져 있으나, m04 정측면 사진에서 높이 800 과 같은 배율로 잰 길이는 베이스 659·전체(캣 돔 뒤 ~ 스툴 앞) 714 라 710 을 전체 깊이로 봄",
                         "cat_weight_note": "설명서 p24·p25 '캣 돔에 0.4 kg 이상 무게가 감지' 시 고양이 감지·몸무게 측정(하중 한계 값은 설명서에 없음)",
                         "booster_on_h_mm": None, "weight_kg": weights(FAM),
                         "install": {"kind": "floor", "wall_min_mm": 1000, "text": "벽면에서 1m 이상 간격을 유지하여 설치하세요",
                                     "source": {"manual": "AS065CWHA_OWM_20250312.pdf p19", "url": MANUAL_URL}}},
            "user_parameters": [["width_dome", 422, "사양표 D(캣 돔 지름)"], ["depth_total", 710, "사양표 W(전체 깊이)"], ["height", 800, "사양표·설명서 높이"]],
            "estimates": estimates, "parts": parts}}}

views = {"AS065CWHA": {"front": "m01", "side": "m04"}}
SK = [s["sku"] for s in tg(FAM)["skus"]]
white = {"rgb": [242, 242, 241], "rough": 0.42}
felt = {"rgb": [220, 211, 204], "rough": 0.95}
cfg = {
    "family_id": FAM, "note": "공기청정기 공용 스크립트가 읽는 설정. 생성: tools/modeling/air-purifier/families/aero_cattower.py",
    "outputs": [{"id": OID, "install": "floor", "skus": SK}],
    "skus": sku_rows(FAM, views),
    "materials": {
        "base": {},
        "roles": {"body": {s: dict(white) for s in SK}, "body_slat": {s: dict(white, tex="slats") for s in SK},
                  "grille": {s: dict(white, tex="grille") for s in SK}, "felt": {s: dict(felt) for s in SK},
                  "cushion": {s: {"rgb": [234, 228, 222], "rough": 0.95} for s in SK}, "pole": {s: {"rgb": [240, 240, 240], "rough": 0.45} for s in SK}},
        "parts": {"Base": "@body", "SeatRing": "@body", "Body": "@body_slat", "Upper": "@body", "Grille": "@grille", "Dome": "@body",
                  "Felt": "@felt", "Cushion": "@cushion", "StoolPole": "@pole", "StoolTop": "@felt"},
        "uv": {"Body": {"map": "cyl", "tile_mm": [SLAT_TILE, 20], "r": R_LOW, "c": [0, CZ], "y0": 0.0},
               "Grille": {"map": "cyl", "tile_mm": [GR_TILE, 30], "r": R_GR, "c": [0, CZ], "y0": 0.0}},
        "color_basis": "사양표 색상 '에센스 화이트'. 사진 흰 몸체 236~242, 베이스 232, 펠트 218/207/199, 스툴 윗면 229/226/224, 살 몸체 평균 143, 그릴 평균 163 에 렌더 밝기를 맞춘 값이며 공식 색상값이 아님"},
    "decal_kinds": {
        "slats": {"size_mm": [SLAT_TILE, 20], "px_per_mm": 20, "bg": [255, 255, 255],
                  "basis": f"m01 세로 살: 둘레 {N_SLAT} 개(주기 6.3 mm), 어두운 틈 63 %(그룹 12 와 같은 몸체, 사진 평균 143)",
                  "elements": [{"t": "stripes", "x0": 0, "y0": 0, "x1": SLAT_TILE, "y1": 20, "pitch": SLAT_TILE / 4, "w": SLAT_TILE / 4 * 0.63, "dir": "v", "rgb": [30, 30, 32]}]},
        "grille": {"size_mm": [GR_TILE, 30], "px_per_mm": 20, "bg": [255, 255, 255],
                   "basis": f"m01·m05 배출구 방사형 흰 살 {N_GR} 개, 살 사이 그늘(사진 평균 163)",
                   "elements": [{"t": "stripes", "x0": 0, "y0": 0, "x1": GR_TILE, "y1": 30, "pitch": GR_TILE / 4, "w": GR_TILE / 4 * 0.3, "dir": "v", "rgb": [105, 105, 108]}]},
        "lg_logo": {"size_mm": [22, 7.5], "px_per_mm": 24, "elements": [{"t": "lg", "x": 11, "y": 3.75, "h": 6.2, "rgb": [166, 166, 169]}]},
        "dome_leds": {"size_mm": [56, 1.6], "px_per_mm": 40, "basis": "m01 확대: 검은 점, 흰 점, 파란 막대, 흰 점 3 개, 빨간 점 (켜진 상태)",
                      "elements": [{"t": "ellipse", "x0": 28 + c - 0.55, "y0": 0.25, "x1": 28 + c + 0.55, "y1": 1.35, "rgb": rgb} for c, rgb in
                                   ((-22.6, [45, 45, 48]), (-14.7, [200, 200, 206]), (1.1, [200, 200, 206]), (7.4, [200, 200, 206]), (12.7, [200, 200, 206]), (22.1, [222, 52, 48]))]
                      + [{"t": "rect", "x0": 28 - 6.4 - 2.6, "y0": 0.4, "x1": 28 - 6.4 + 2.6, "y1": 1.2, "rgb": [70, 130, 225], "r": 0.3}]},
        "dome_icons": {"size_mm": [90, 3.0], "px_per_mm": 30, "basis": "m01·m05: 전원·청정세기·온열 아이콘, ThinQ 글자 (연한 회색)",
                       "elements": [{"t": "ellipse", "x0": 45 - 27.7 - 1.2, "y0": 0.3, "x1": 45 - 27.7 + 1.2, "y1": 2.7, "rgb": [196, 196, 200], "width": 0.25},
                                    {"t": "text", "text": "※", "x": 45 - 3.3, "y": 1.5, "h": 2.6, "rgb": [196, 196, 200]},
                                    {"t": "text", "text": "|||", "x": 45 + 20.6, "y": 1.5, "h": 2.4, "rgb": [196, 196, 200]},
                                    {"t": "text", "text": "ThinQ", "x": 45 + 47, "y": 1.5, "h": 2.6, "rgb": [190, 190, 194]}]},
        "base_top": {"size_mm": [170, 170], "px_per_mm": 6, "basis": "m04·m01: 스툴 발 둘레 둥근 홈 선(지름 약 155)",
                     "elements": [{"t": "ellipse", "x0": 7.5, "y0": 7.5, "x1": 162.5, "y1": 162.5, "rgb": [196, 196, 198], "width": 0.8}]}},
    "decals": [{"name": "Logo", "kind": "lg_logo", "facing": "cyl", "c": [0, CZ], "r": R_LOGO, "center": [0, LOGO_Y, round(CZ + R_LOGO, 3)], "size": [22, 7.5]},
               {"name": "Leds", "kind": "dome_leds", "facing": "cyl", "c": [0, DZ], "r": R_LED, "center": [0, LED_Y, round(DZ + R_LED, 3)], "size": [56, 1.6]},
               {"name": "Icons", "kind": "dome_icons", "facing": "cyl", "c": [0, DZ], "r": R_ICON, "center": [0, ICON_Y, round(DZ + R_ICON, 3)], "size": [90, 3.0]},
               {"name": "BaseRing", "kind": "base_top", "facing": "+y", "center": [0, BASE_T + 0.05, SZ], "size": [170, 170]}],
    "photos": {"init": {"front": [0, 18], "side": [-90, 4]}, "el_range": {"front": [6, 32], "side": [0, 10]}, "az_range": {"front": [-1, 1], "side": [-92, -88]}, "dist_range": {"front": [3500, 6500]},
               "mask_threshold": 246, "fill_holes": True,
               "note": "정면 m01(캣 돔 안이 보이는 위 사진)·정측면 m04(스툴이 오른쪽 = 카메라가 -X 쪽). 좌우 대칭이라 정면 방위 0, 옆 -90 근처로 묶음"},
    "render": RENDER,
    "qa": {"dims": [{"output": OID, "item": "폭 x = 캣 돔 지름 (사양표 D)", "official": 422, "parts": ["Dome"], "axis": "x", "source": "사양표 710 x 800 x 422 의 D·설명서 그림 ②"},
                    {"output": OID, "item": "높이 H", "official": 800, "parts": "all", "axis": "y", "source": "사양표·설명서 제품 규격 ③"},
                    {"output": OID, "item": "깊이 z = 전체 (사양표 W)", "official": 710, "parts": "all", "axis": "z", "source": "사양표 710 x 800 x 422 의 W·설명서 그림 ①(전체 깊이로 해석)"}],
           "floor_parts": ["Base"]},
    "installation": {"test_base": TEST_BASE},
    "appearance": {"rubric": RUBRIC, "rubric_meaning": RUBRIC_MEANING, "common": {
        "silhouette": [23, "XOR 정면 5.5 %·옆 10.7 %. 옆 XOR 중 약 7.5 %p 는 캣 돔 테두리 위 흰 면(사진 밝기 250 이상)이 사진 실루엣에서 빠진 것이고 이를 빼면 3.2 %. 베이스·몸체·목·캣 돔(기울어진 테두리)·스툴 비례 맞음"],
        "parts": [18, "디딤판 베이스·몸체 자리·세로 살 몸체·흰 윗부분·방사형 배출구·캣 돔(펠트 안감·방석·이음선)·스툴 있음. 캣 돔 아랫면 회색 판·조작 버튼 3 개, 베이스 잠금 표시는 없음, 몸체 윗 끝 안쪽으로 들어간 그릴 모양은 원뿔로 단순화"],
        "color": [18, "흰 몸체·베이스·펠트·스툴 방석 밝기 사진과 차이 1~10, 살 몸체 평균 맞춤. 펠트 결(털) 무늬와 캣 돔 안 그늘이 사진보다 약함"],
        "print": [13, "세로 살(둘레 110 개)·방사형 살(48 개), LG 로고, 상태표시 점·파란 막대·빨간 점, 아이콘·ThinQ(단순화), 스툴 발 둘레 선"],
        "details": [9, "캣 돔 테두리 면·바깥 이음선·아랫면 둥근 목, 베이스 위·아래 둥근 모서리, 스툴 기둥 아래·위 퍼짐 있음"],
        "shading": [9, "흰 배경 스튜디오 조명과 비슷. 캣 돔 안쪽 그늘은 사진보다 평평"]},
        "by_sku": {}, "per_sku_note": {}},
    "package": PACKAGE,
    "index_entry": {},
    "texts": {
        "shared_geometry": "트랙 모양 디딤판 베이스(두께 25) 뒤쪽에 세로 살 원뿔대 몸체·흰 윗부분(LG 로고)·방사형 배출구, 그 위 구를 비스듬히 자른 캣 돔(안쪽 펠트·방석, 앞 아래 상태표시), 베이스 앞쪽에 스툴(디딤판 원반: 기둥 + 펠트 방석)",
        "grouping_evidence": "SKU 1개 그룹. 사양표 710 x 800 x 422·11.6 kg",
        "origin": "원점 = bbox 바닥 가운데(캣 돔 뒤 끝 ~ 스툴 앞 끝의 가운데, 몸체 축은 z -152, 스툴 축은 z 217.2)",
        "coord_note_md": "- 앞(+Z) = LG 로고·캣 돔 상태표시부·스툴 쪽입니다(설명서 p18). 그래서 사양표 W 710 은 GLB 깊이(z), D 422 는 폭(x)입니다.\n- 바닥에 닿는 것은 디딤판 베이스(폭 326 × 길이 659, 추정)뿐이고, 캣 돔이 베이스 뒤로 약 36 mm, 스툴 방석이 앞으로 약 15 mm 나와 있습니다.\n",
        "color_note": "variant 재질 `AS065CWHA.AKOR__body`(베이스·흰 몸체·캣 돔), `__body_slat`(세로 살), `__grille`(배출구), `__felt`(캣 돔 안·스툴 방석), `__cushion`(캣 돔 방석), `__pole`(스툴 기둥)",
        "install_note": "바닥형: 벽면에서 1 m 이상(설명서 p19, 미만이면 '확인 필요'). 놓을 자리 422 × 710(GLB x × z), 위 공간 800(미만 부적합). 캣 돔에 고양이가 올라가는 제품(0.4 kg 이상 감지, p24)",
        "decide_md": "- 지금 웹에 이 SKU 키가 없습니다(새 키).\n- 사양표 'W 710 × D 422' 를 웹 배치의 폭·깊이로 쓰는 경우, GLB 는 앞(LG 로고·스툴)이 +Z 라 폭 422·깊이 710 으로 놓입니다(90° 돌리면 사양표와 같은 방향).\n- 놓을 자리를 bbox 422 × 710 으로 볼지, 바닥에 닿는 베이스(326 × 659, 추정)로 볼지.\n- 벽 1 m 간격을 배치 경고로 쓸지(설명서 문구는 성능 권장).\n",
        "test_md": "1. 샘플 집 바닥에 AS065CWHA 를 놓고 크기 0.422×0.800×0.710 m, 베이스만 바닥에 닿는지, LG 로고·스툴이 방 쪽(+Z)인지 봅니다.\n2. 벽에서 1 m 안쪽으로 옮겨 경고(확인 필요)가 나오는지 봅니다(앱이 규칙을 쓰는 경우).\n",
        "not_verified_md": "- 앱 편집기 배치·새로고침 유지 (편집기 배치는 추가 설치가 필요해 하지 않음)\n- 웹 조명에서의 흰색·펠트 밝기 (Blender 렌더로만 비교)\n- 캣 돔 아랫면 조작 버튼·회색 판, 베이스 잠금 표시, 캣 돔 안쪽 깊이(사진으로 직접 안 보임), 뒷면\n"},
}
write(FAM, spec, cfg)
print("tilt", round(math.degrees(TILT), 3), "H_P", round(H_P, 3), "R_P", round(R_P, 3), "top", round(DY + H_P * AY + R_P * AZ, 3),
      "SLAT_TILE", SLAT_TILE, "GR_TILE", GR_TILE, "R_LED", R_LED, "R_ICON", R_ICON, "R_LOGO", R_LOGO)
