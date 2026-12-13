"""그룹 7 AERO-BOOSTER (퓨리케어 오브제컬렉션 에어로부스터: AS155GWDL) 설정 생성.

사용: python tools/modeling/air-purifier/families/aero_booster.py
공식값: 사양표 240 x 997 x 240 mm, 설명서 제품 규격 '외형치수 (a x b x c) 240 mm x 240 mm x 997 mm' (AS155GWDL OWM p40),
        설명서 설치 장소 '벽면에서 1m 이상'(p18). 클린 부스터(위 머리)는 좌우 회전만 하고 전원을 끄면 가운데로 돌아옴(p20·p23) → 가운데 자세로 만든다.
240 은 몸체(세로 살) 지름: 설명서 p40 그림의 치수선이 몸체 아래 끝에서 시작하고, 정면 사진(m01) 몸체 299 px 를 240 으로 두면
높이 합이 997 에 맞는다(받침판 331 px 를 240 으로 두면 약 900). 받침판은 몸체보다 넓어 약 266(추정) → GLB 폭·깊이 = 받침판.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_common import PACKAGE, RENDER, RUBRIC, RUBRIC_MEANING, TEST_BASE, rev, sku_rows, tg, weights, write  # noqa: E402

FAM = "AERO-BOOSTER"
OID = "AERO-BOOSTER-floor"
R = 120.0          # 몸체 지름 240 / 2 (공식)
H = 997.0          # 공식 높이 (클린 부스터 가운데 자세)
# 사진 추정(mm): m01 정면, 몸체 299 px = 240 mm (1.2458 px/mm), 바닥 줄 약 1365
PLATE_R = 133.0             # 흰 받침판: 331 px
PLATE_TOP = 16.0
NECK = (15.0, 60.0)         # 받침판-몸체 사이 목
NECK_R = 90.0
BODY = (57.0, 710.0)        # 세로 살 몸체
COLLAR_TOP = 801.0          # 흰 목테(LG 로고) 윗면
COLLAR_IN = 113.0           # 목테 안쪽(그 안에 검은 그릴 링)
GRILLE_Y = 795.0            # 목테 안 검은 그릴 윗면 797
HEAD_C = (906.0, 0.0)       # 머리 중심 [y, z]: 정면 가장 넓은 줄(225~249 px) 높이
HEAD_R = 120.0              # 머리 반지름(축에 수직): 가장 넓은 줄 299 px = 몸체 폭
HEAD_B = 100.0              # 머리 축 방향 반지름: 정면 아래쪽 폭이 구보다 좁음(329 px 줄 214 px 등)
PHI = 46.0                  # 얼굴(자른 면) 법선이 수직에서 앞으로 기운 각: m01 가운데 세로줄 파란 띠·흰 원판 높이(위 134·원판 149~314·아래 339 px)에 맞춤
AX = [round(math.cos(math.radians(PHI)), 6), round(math.sin(math.radians(PHI)), 6)]  # 축 방향 (y, z)


def _top(d):  # 자른 면이 중심에서 축 방향 d 일 때 테 윗점 높이
    rho = HEAD_R * math.sqrt(1 - (d / HEAD_B) ** 2)
    return HEAD_C[0] + d * AX[0] + rho * AX[1]


CUT_D = 0.0                 # 테 윗점 = 공식 높이 997 이 되는 d (이분법)
lo, hi = 0.0, HEAD_B * 0.9
for _ in range(60):
    CUT_D = (lo + hi) / 2
    lo, hi = (CUT_D, hi) if _top(CUT_D) < H else (lo, CUT_D)
CUT_D = round(CUT_D, 4)
RIM_R = HEAD_R * math.sqrt(1 - (CUT_D / HEAD_B) ** 2)
LIP_IN = 113.0              # 머리 테 안쪽(파란 빛 띠 바깥)
RECESS = 5.0                # 얼굴 안쪽 깊이(테 면에서): 정면에서 위쪽 파란 줄이 가려지지 않는 얕은 깊이
FACE_R = 98.0               # 흰 얼굴 원판
FACE_UP = 2.0               # 얼굴 원판이 테 가운데보다 위쪽으로 치우침(위는 가는 파란 줄, 아래 파란 띠가 넓게 보임)
FACE_H = CUT_D - 1.5        # 얼굴 원판 윗면(축 방향)
STEM_R = 60.0               # 머리 아래 진회색 받침 기둥

th = [math.radians(a) for a in range(-90, 0, 3)] + [math.asin(CUT_D / HEAD_B)]
arc = [(round(HEAD_R * math.cos(t), 4), round(HEAD_B * math.sin(t), 4)) for t in th]
UP = (math.sin(math.radians(PHI)), -math.cos(math.radians(PHI)))  # 테 면 안에서 위쪽 방향 (y, z)
FACE_O = [round(HEAD_C[0] + FACE_UP * UP[0], 4), round(HEAD_C[1] + FACE_UP * UP[1], 4)]
tilt = {"axis_yz": AX, "o": list(HEAD_C)}
tilt_face = {"axis_yz": AX, "o": FACE_O}
parts = [
    rev("Plate", [(0, 0), (PLATE_R - 2, 0, 1), (PLATE_R, 3), (PLATE_R, PLATE_TOP - 4), (PLATE_R - 5, PLATE_TOP, 4), (0, PLATE_TOP)]),
    rev("Neck", [(0, NECK[0]), (NECK_R, NECK[0]), (NECK_R, NECK[1]), (0, NECK[1])]),
    rev("Body", [(0, BODY[0]), (R, BODY[0], 5), (R, BODY[1]), (0, BODY[1])]),
    rev("Collar", [(0, BODY[1] - 1), (R, BODY[1] - 1), (R, COLLAR_TOP, 2), (COLLAR_IN, COLLAR_TOP, 1), (COLLAR_IN, GRILLE_Y), (0, GRILLE_Y)]),
    rev("CollarGrille", [(0, GRILLE_Y), (COLLAR_IN, GRILLE_Y), (COLLAR_IN, GRILLE_Y + 2), (0, GRILLE_Y + 2)]),
    rev("Stem", [(0, GRILLE_Y + 1), (STEM_R, GRILLE_Y + 1), (STEM_R, 845.0), (0, 845.0)]),
    rev("Head", arc + [(LIP_IN, CUT_D), (LIP_IN, CUT_D - RECESS), (0, CUT_D - RECESS)], **tilt),
    rev("LedRing", [(0, CUT_D - RECESS), (LIP_IN - 0.2, CUT_D - RECESS), (LIP_IN - 0.2, CUT_D - RECESS + 0.6), (0, CUT_D - RECESS + 0.6)], **tilt),  # 얼굴 안쪽 바닥 = 파란 빛
    rev("Face", [(0, CUT_D - RECESS + 0.5), (FACE_R, CUT_D - RECESS + 0.5), (FACE_R, FACE_H, 1.2), (0, FACE_H)], **tilt_face),
]
MANUAL_URL = [m["url"] for m in tg(FAM)["skus"][0]["manuals"] if m["code"] == "OWM"][0]
LOGO_Y = 763.0
LOGO_R = R + 0.04  # 가장 넓은 곧은 면(목테) 위
FACE_C = [0, round(FACE_O[0] + (FACE_H + 0.05) * AX[0], 3), round(FACE_O[1] + (FACE_H + 0.05) * AX[1], 3)]


def slat_tile(r_mean, pitch=7.2, per_tile=4):
    """둘레에 살이 정수 개 들어가게 가로 반복 길이를 맞춘다(뒤쪽 이음매 없게)"""
    n = round(2 * math.pi * r_mean / (pitch * per_tile))
    return round(2 * math.pi * r_mean / n, 4)


estimates = [
    {"item": f"흰 받침판 반지름 {PLATE_R:g}(지름 {2 * PLATE_R:g})·높이 0~{PLATE_TOP:g}", "basis": "m01 정면 받침판 331 px / 몸체 299 px × 240", "estimated": True},
    {"item": f"목 반지름 {NECK_R:g}·y {NECK[0]:g}~{NECK[1]:g}", "basis": "m01 받침판 위 그늘진 목(211 px)", "estimated": True},
    {"item": f"세로 살 몸체 y {BODY[0]:g}~{BODY[1]:g}, 흰 목테 y {BODY[1]:g}~{COLLAR_TOP:g}(안쪽 반지름 {COLLAR_IN:g}, 안에 검은 그릴 링 y {GRILLE_Y + 2:g})", "basis": "m01 줄별 밝기(살 시작 481 px, 목테 위 367 px), m05 확대(목테 안 검은 링)", "estimated": True},
    {"item": f"클린 부스터 머리 = 축에 수직 반지름 {HEAD_R:g}·축 방향 반지름 {HEAD_B:g} 회전 타원체를 중심에서 {CUT_D:.1f} 위에서 자른 그릇(테 반지름 {RIM_R:.1f}), 중심 y {HEAD_C[0]:g}, 자른 면(얼굴) 법선이 수직에서 앞으로 {PHI:g}°, 아래 진회색 기둥 반지름 {STEM_R:g}", "basis": "m01 머리 가장 넓은 줄 299 px(225~249 px 높이), 아래쪽 줄 폭이 구보다 좁음, 테 세로/가로 0.73(카메라 고도 6.4°), 테 윗점 = 공식 높이 997", "estimated": True},
    {"item": f"얼굴 안쪽 깊이 {RECESS:g}, 흰 얼굴 원판 반지름 {FACE_R:g}(테 가운데보다 {FACE_UP:g} 위), 파란 빛 띠 바깥 {LIP_IN:g}", "basis": "m05 확대: 원판 415 px / 머리 502 px, 파란 띠 바깥 0.94. m01 가운데 세로줄 파란 띠: 위 134~149 px·아래 325~339 px(아래가 조금 넓음, 위 줄이 테 바로 밑에 보여 얕음)", "estimated": True},
    {"item": "몸체 세로 살 간격 약 7.2 mm, 어두운 틈 약 3.8 mm(렌더 평균 밝기를 사진에 맞춤)", "basis": "m01 가운데 줄 밝기 주기 9 px(1.2458 px/mm), 틈 약 4 px. 살 깊이는 텍스처로만", "estimated": True},
    {"item": f"LG 로고 가운데 y {LOGO_Y:g}, 폭 약 26 mm 회색", "basis": "m01 확대(419~430 px), 렌더 비교로 높이 맞춤", "estimated": True},
]

spec = {"family_id": FAM, "note": "좌표 = 최종 GLB mm (x 오른쪽, y 위·바닥 0, z 앞+), 원점 = bbox 바닥 가운데(원통 축)",
        "outputs": {OID: {
            "install": "floor", "bbox_mm": {"w": 2 * PLATE_R, "h": H, "d": 2 * PLATE_R}, "mesh_surface_deviation_mm": 0.02,
            "bbox_basis": f"높이 997 = 사양표·설명서. 폭·깊이 {2 * PLATE_R:g} = 받침판(사진 추정). 공식 240 은 몸체 지름(설명서 p40 치수선이 몸체에서 시작)",
            "bbox_wd_estimated": f"받침판 지름 {2 * PLATE_R:g} 은 m01 정면 사진 비(331/299 × 240) 추정. 공식 240 은 몸체 지름",
            "official": {"body_mm": {"w": 240, "h": 997, "d": 240, "source": "제품 페이지 사양표 '제품 크기 (WxHxD, mm)' 240 x 997 x 240 (2026-12-07)"},
                         "manual_dims": "설명서 제품 규격 '외형치수 (a x b x c) 240 mm x 240 mm x 997 mm' (AS155GWDL_OWM_20250319.pdf p40)",
                         "booster_on_h_mm": None, "weight_kg": weights(FAM),
                         "booster_note": "클린 부스터는 좌우 회전만 하고 높이는 바뀌지 않음, 전원을 끄면 가운데로 돌아옴(설명서 p20·p23)",
                         "install": {"kind": "floor", "wall_min_mm": 1000, "text": "벽면에서 1m 이상 간격을 유지하여 설치하세요 (공기 흡입 공간이 충분히 확보되지 않으면 청정 능력이 떨어질 수 있음)",
                                     "source": {"manual": "AS155GWDL_OWM_20250319.pdf p18", "url": MANUAL_URL}}},
            "user_parameters": [["dia", 240, "사양표 폭·깊이(몸체)"], ["height", 997, "사양표 높이"]],
            "estimates": estimates, "parts": parts}}}

views = {"AS155GWDL": {"front": "m01"}}
SK = [s["sku"] for s in tg(FAM)["skus"]]
white = {"rgb": [229, 228, 227], "rough": 0.42}
cfg = {
    "family_id": FAM, "note": "공기청정기 공용 스크립트가 읽는 설정. 생성: tools/modeling/air-purifier/families/aero_booster.py",
    "outputs": [{"id": OID, "install": "floor", "skus": SK}],
    "skus": sku_rows(FAM, views),
    "materials": {
        "base": {"ap_grille_top": {"rgb": [40, 40, 44], "rough": 0.6}, "ap_led": {"rgb": [120, 150, 235], "rough": 0.3},
                 "ap_face": {"rgb": [236, 236, 236], "rough": 0.25}},
        "roles": {"body": {s: dict(white) for s in SK}, "body_slat": {s: dict(white, tex="slats") for s in SK}},
        "parts": {"Plate": "@body", "Neck": "@body", "Body": "@body_slat", "Collar": "@body", "CollarGrille": "ap_grille_top",
                  "Stem": "ap_grille_top", "Head": "@body", "LedRing": "ap_led", "Face": "ap_face"},
        "uv": {"Body": {"map": "cyl", "tile_mm": [slat_tile(R), 20], "r": R, "y0": BODY[0]}},
        "color_basis": "사양표 색상 '에센스 화이트'. 사진 흰 목테 밝기 약 237, 세로 살 몸체 평균 약 140(살 흰색 × 틈 진회색)에 렌더 밝기를 맞춘 값이며 공식 색상값이 아님. 파란 띠 = 사진 빛 띠 색"},
    "decal_kinds": {
        "slats": {"size_mm": [28.8, 20], "px_per_mm": 20, "bg": [255, 255, 255],
                  "basis": "m01 정면 세로 살: 흰 살·진회색 틈(약 25~50), 간격 7.2 mm·틈 약 3.8 mm(렌더 평균 밝기를 사진에 맞춤). 실제 간격은 UV 가로 반복(둘레에 살 정수 개)으로 조금 달라짐",
                  "elements": [{"t": "stripes", "x0": 0, "y0": 0, "x1": 28.8, "y1": 20, "pitch": 7.2, "w": 3.8, "dir": "v", "rgb": [36, 36, 40]}]},
        "lg_logo": {"size_mm": [32, 12], "px_per_mm": 20, "elements": [{"t": "lg", "x": 16, "y": 6, "h": 8.5, "rgb": [138, 138, 142]}]},
        "display": {"size_mm": [190, 190], "px_per_mm": 5, "basis": "m05 확대 얼굴 원판: 위 와이파이·UV·초록 점, 가운데 파란 나무·구름 아이콘, 버튼 아이콘 3개와 글자, 아래 전원(단순화)",
                    "elements": [{"t": "text", "text": "UV", "x": 106, "y": 69, "h": 4, "rgb": [170, 175, 185]},
                                 {"t": "ellipse", "x0": 114, "y0": 67, "x1": 118, "y1": 71, "rgb": [60, 200, 90]},
                                 {"t": "ellipse", "x0": 89, "y0": 66, "x1": 95, "y1": 72, "rgb": [170, 175, 185], "width": 0.6},
                                 {"t": "text", "text": "▲", "x": 94, "y": 84, "h": 11, "rgb": [70, 130, 230]},
                                 {"t": "ellipse", "x0": 99, "y0": 82, "x1": 105, "y1": 88, "rgb": [70, 130, 230], "width": 0.8},
                                 {"t": "text", "text": "미세먼지", "x": 72, "y": 84, "h": 3.5, "rgb": [175, 180, 190]},
                                 {"t": "text", "text": "자동  ●", "x": 92, "y": 106, "h": 3.5, "rgb": [175, 180, 190]},
                                 {"t": "rect", "x0": 70, "y0": 112, "x1": 76, "y1": 118, "rgb": [185, 188, 195], "r": 1},
                                 {"t": "ellipse", "x0": 92, "y0": 112, "x1": 99, "y1": 119, "rgb": [185, 188, 195], "width": 0.6},
                                 {"t": "text", "text": "⇔", "x": 117, "y": 115, "h": 5, "rgb": [185, 188, 195]},
                                 {"t": "text", "text": "모드     청정세기     회전", "x": 95, "y": 124, "h": 2.6, "rgb": [190, 192, 198]},
                                 {"t": "ellipse", "x0": 92, "y0": 139, "x1": 99, "y1": 146, "rgb": [185, 188, 195], "width": 0.6}]}},
    "decals": [{"name": "Logo", "kind": "lg_logo", "facing": "cyl", "c": [0, 0], "r": LOGO_R, "center": [0, LOGO_Y, LOGO_R], "size": [32, 12]},
               {"name": "FacePrint", "kind": "display", "facing": "+y", "tilt_deg": round(PHI, 3), "center": FACE_C, "size": [190, 190]}],
    "photos": {"init": {"front": [0, 8]}, "el_range": {"front": [2, 14]}, "az_range": {"front": [-10, 10]}, "mask_threshold": 248,
               "note": "정면 m01 만 씀: 다른 갤러리 사진(m02~m04)은 클린 부스터가 옆으로 돈 자세, m05 는 아래가 잘린 확대"},
    "render": RENDER,
    "qa": {"dims": [{"output": OID, "item": "몸체 지름 W", "official": 240, "parts": ["Body"], "axis": "x", "source": "사양표 240 x 997 x 240 (설명서 p40 그림: 몸체 지름)"},
                    {"output": OID, "item": "높이 H", "official": 997, "parts": "all", "axis": "y", "source": "사양표·설명서 제품 규격"},
                    {"output": OID, "item": "몸체 지름 D", "official": 240, "parts": ["Body"], "axis": "z", "source": "사양표 240 x 997 x 240 (설명서 p40 그림: 몸체 지름)"}],
           "floor_parts": ["Plate"]},
    "installation": {"test_base": TEST_BASE},
    "appearance": {"rubric": RUBRIC, "rubric_meaning": RUBRIC_MEANING, "common": {
        "silhouette": [23, "XOR 정면 2.6 %. 받침판·목·세로 살 몸체·목테·기울어진 그릇 머리 비례 맞음. 머리 아래쪽 곡면은 회전 타원체 근사(사진보다 조금 둥긂), 정면 사진 한 장만 비교(다른 사진은 머리가 옆으로 돈 자세)"],
        "parts": [18, "흰 받침판·목·세로 살 몸체·흰 목테·목테 안 검은 그릴 링·진회색 기둥·흰 그릇 머리·파란 빛 띠·흰 얼굴 원판 있음. 얼굴 아래 받침 고리는 없음"],
        "color": [18, "흰색·세로 살 평균 밝기 사진과 비슷. 파란 띠가 옆쪽에서 사진보다 조금 두꺼움"],
        "print": [13, "세로 살 줄무늬(텍스처), LG 로고, 얼굴 원판 아이콘·글자(단순화)"],
        "details": [9, "목테 위 테·받침판 모서리·몸체 아래 말림·얼굴 원판 모서리 있음"],
        "shading": [9, "흰 배경 스튜디오 조명과 비슷"]},
        "by_sku": {}, "per_sku_note": {}},
    "package": PACKAGE,
    "index_entry": {},
    "texts": {
        "shared_geometry": "흰 받침판·목·세로 살 원통 몸체·흰 목테(LG 로고)·목테 안 검은 그릴 링·위에 기울어진 반구 머리(클린 부스터, 흰 얼굴 원판·파란 빛 띠). 세로 살은 회색조 텍스처 × 흰색",
        "grouping_evidence": "SKU 1개 그룹. 사양표 240 x 997 x 240·9.3 kg",
        "origin": "원점 = bbox 바닥 가운데 = 원통 축 바닥(흰 받침판 밑면 y=0)",
        "coord_note_md": f"- 클린 부스터는 좌우로만 돌고 높이는 997 그대로입니다(설명서 p20·p23). GLB 는 가운데(얼굴이 +Z) 자세입니다.\n- GLB 폭·깊이 {2 * PLATE_R:g} 은 받침판(사진 추정)입니다. 사양표 240 은 몸체 지름입니다.\n",
        "color_note": "variant 재질 `AS155GWDL.AKOR__body`, `__body_slat`(에센스 화이트). 공통: ap_grille_top(목테 안 그릴), ap_led(파란 빛 띠), ap_face(얼굴 원판)",
        "install_note": f"바닥형: 벽면에서 1 m 이상(설명서 p18, 미만이면 '확인 필요' — 청정 능력 저하 가능 문구), 놓을 자리 {2 * PLATE_R:g} × {2 * PLATE_R:g}(받침판, 추정), 위 공간 997(미만 부적합)",
        "decide_md": f"- 지금 웹 bbox 는 240 x 997 x 240 입니다. 새 GLB 는 받침판 때문에 {2 * PLATE_R:g} x 997 x {2 * PLATE_R:g} 입니다(몸체는 240). 놓을 자리 계산에 받침판 폭을 쓸지 정해 주세요.\n- 벽 1 m 간격을 배치 경고로 쓸지(설명서 문구는 성능 권장).\n",
        "test_md": f"1. 샘플 집 바닥에 AS155GWDL 을 놓고 크기 {2 * PLATE_R / 1000:.3f}×0.997×{2 * PLATE_R / 1000:.3f} m, 흰 받침판만 바닥에 닿는지, 얼굴·LG 로고가 방 쪽(+Z)인지 봅니다.\n2. 벽에서 1 m 안쪽으로 옮겨 경고(확인 필요)가 나오는지 봅니다(앱이 규칙을 쓰는 경우).\n",
        "not_verified_md": "- 앱 편집기 배치·새로고침 유지 (편집기 배치는 추가 설치가 필요해 하지 않음)\n- 웹 조명에서의 흰색 밝기 (Blender 렌더로만 비교)\n- 클린 부스터 회전 자세(가운데 자세만 만듦), 얼굴 아래 받침 고리, 뒷면 손잡이·어댑터 단자\n"},
}
write(FAM, spec, cfg)
print("PHI", PHI, "CUT_D", CUT_D, "RIM_R", round(RIM_R, 2), "top", round(_top(CUT_D), 3), "FACE_C", FACE_C)
