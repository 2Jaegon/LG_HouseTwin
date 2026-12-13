"""그룹 12 AERO-FURNITURE (퓨리케어 오브제컬렉션 에어로퍼니처 테이블형: AS065PWHA) 설정 생성.

사용: python tools/modeling/air-purifier/families/aero_furniture.py
공식값: 사양표 410 x 561 x 410 mm(상판 지름 410 = 폭·깊이), 설명서 제품 규격 '외형치수 (a x b x c) 265 mm x 265 mm x 561 mm'
        (AS065PWHA OWM p36: 그림의 a·b 치수선은 바닥 받침 지름, c 는 바닥~상판 윗면), 설치 장소 '벽면에서 1m 이상'(p18).
→ GLB 는 테이블(상판)을 조립한 모습(설명서 p16 '본체와 테이블을 조립', 기본 구성). 상판 410·받침 265·높이 561 은 공식, 나머지 단 높이·지름은 정면 사진 추정.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_common import PACKAGE, RENDER, RUBRIC, RUBRIC_MEANING, TEST_BASE, rev, sku_rows, tg, weights, write  # noqa: E402

FAM = "AERO-FURNITURE"
OID = "AERO-FURNITURE-floor"
H = 561.0           # 바닥 ~ 상판 윗면 (공식)
TOP_R = 205.0       # 상판 지름 410 (사양표 폭·깊이)
BASE_R = 132.5      # 바닥 받침 지름 265 (설명서 규격 그림 a·b)
# 사진 추정(mm): m01 정면(상판 높이에서 0.547 mm/px, 고도 약 6.4°, 아래쪽은 원근으로 최대 2.8 % 작게 보여 보정)
BASE_H = 24.0       # 받침 윗면
SLAT_BOT_R, SLAT_BOT_Y = 128.0, 40.0   # 세로 살 몸체 가장 넓은 곳(아래)
SLAT_IN = 118.0     # 살 몸체 밑 안쪽(받침 위 그늘 홈)
BOUND = 351.0       # 살 / 흰 위 몸체 경계
R_BOUND = 110.2
UP_TOP, R_UP_TOP = 486.0, 102.5        # 흰 위 몸체 윗 끝
GR_TOP, GR_TOP_R = 514.0, 60.0         # 방사형 그릴(배출구) 원뿔 윗 끝 = 상판 아랫면 목
UNDER = [(196.0, 546.0)]               # 상판 아랫면 원뿔(목 → 가장자리)
RIM_Y0, RIM_Y1 = 553.0, 559.0          # 상판 가장자리 세로 면
TOP_IN = H - 0.1                       # 상판 윗면(인쇄 데칼이 H 를 넘지 않게 0.1 낮춤, 가장자리 테가 H)
LOGO_Y = 420.0
N_SLAT, N_GR = 110, 48
CH = (119.0, 29.0, 96.6)               # 무선 충전부 원: x, z, 지름 (m05 위 사진)


def r_up(y):
    return R_BOUND + (R_UP_TOP - R_BOUND) * (y - BOUND) / (UP_TOP - BOUND)


parts = [
    rev("Base", [(0, 0), (BASE_R - 6, 0, 2), (BASE_R, 6, 3), (BASE_R, BASE_H - 6, 3), (BASE_R - 8, BASE_H, 2), (0, BASE_H)]),
    rev("Body", [(0, BASE_H), (SLAT_IN, BASE_H), (SLAT_BOT_R, SLAT_BOT_Y, 8), (R_BOUND, BOUND), (0, BOUND)]),
    rev("Upper", [(0, BOUND), (R_BOUND, BOUND), (R_UP_TOP, UP_TOP, 2.5), (0, UP_TOP)]),
    rev("Grille", [(0, UP_TOP - 1), (R_UP_TOP - 1.5, UP_TOP - 1), (GR_TOP_R, GR_TOP + 1), (0, GR_TOP + 1)]),
    rev("Table", [(0, GR_TOP), (GR_TOP_R, GR_TOP), (UNDER[0][0], UNDER[0][1]), (TOP_R, RIM_Y0, 2.5), (TOP_R, RIM_Y1, 1.5), (TOP_R - 1.5, H, 0.6),
                  (TOP_R - 3.0, H), (TOP_R - 3.1, TOP_IN), (0, TOP_IN)]),
]
MANUAL_URL = [m["url"] for m in tg(FAM)["skus"][0]["manuals"] if m["code"] == "OWM"][0]
R_LOW = (SLAT_BOT_R + R_BOUND) / 2
SLAT_TILE = round(2 * math.pi * R_LOW / N_SLAT * 4, 4)
R_GR = (R_UP_TOP + GR_TOP_R) / 2
GR_TILE = round(2 * math.pi * R_GR / N_GR * 4, 4)

estimates = [
    {"item": f"바닥 받침 높이 {BASE_H:g}(지름 265 는 공식), 살 몸체 밑 안쪽 반지름 {SLAT_IN:g}(받침 위 그늘 홈)", "basis": "m01 받침 가장 넓은 줄 1269~1281 px, 홈 1245 px", "estimated": True},
    {"item": f"세로 살 몸체: 아래 반지름 {SLAT_BOT_R:g}(y {SLAT_BOT_Y:g}) → 위 {R_BOUND:g}(y {BOUND:g}) 곧은 원뿔대", "basis": "m01 줄별 폭 455 px(1221)·398 px(681), 경계 앞끝 688 px, 원근 보정 최대 2.8 %(받침 258 px → 공식 265)", "estimated": True},
    {"item": f"흰 위 몸체: {R_BOUND:g} → {R_UP_TOP:g}(y {UP_TOP:g}), 방사형 그릴 원뿔 {R_UP_TOP:g} → {GR_TOP_R:g}(y {GR_TOP:g})", "basis": "m01 줄별 폭 373 px(429)·372 px(417)·218 px(369)", "estimated": True},
    {"item": f"상판: 아랫면 원뿔(목 반지름 {GR_TOP_R:g} → {UNDER[0][0]:g} at y {UNDER[0][1]:g}), 가장자리 세로 면 y {RIM_Y0:g}~{RIM_Y1:g}, 윗면 평평", "basis": "m01 줄 309~369 px 폭 718→218, 가장 넓은 줄 285~297 px", "estimated": True},
    {"item": f"세로 살 둘레 {N_SLAT} 개(어두운 틈 60 %, 렌더 밝기 맞춤), 그릴 방사형 살 {N_GR} 개", "basis": "m01 줄 900·1100 자기상관 12~12.7 px, 어두운 비율 0.43~0.45. 그릴 살 수는 m01 확대로 센 근사", "estimated": True},
    {"item": f"LG 로고 y {LOGO_Y:g}, 무선 충전부 원 지름 {CH[2]:g}(x {CH[0]:g}, z {CH[1]:g}), 상태표시 점 5 개(왼쪽 뒤)", "basis": "m01 로고 560 px, m05 위 사진(0.374 mm/px, 고도 약 26°) 충전부 원 258 px·점 줄. 설명서 p16 'LG 로고 기준 왼쪽 상태표시부, 오른쪽 무선 충전부'", "estimated": True},
]

spec = {"family_id": FAM, "note": "좌표 = 최종 GLB mm (x 오른쪽, y 위·바닥 0, z 앞+), 원점 = bbox 바닥 가운데(원통 축)",
        "outputs": {OID: {
            "install": "floor", "bbox_mm": {"w": 2 * TOP_R, "h": H, "d": 2 * TOP_R}, "mesh_surface_deviation_mm": 0.02,
            "bbox_basis": "사양표 410 x 561 x 410 (폭·깊이 = 상판 지름), 설명서 규격 265 x 265 x 561 (265 = 바닥 받침 지름)",
            "official": {"body_mm": {"w": 410, "h": 561, "d": 410, "source": "제품 페이지 사양표 '제품 크기 (WxHxD, mm)' 410 x 561 x 410 (2026-12-07)"},
                         "manual_dims": "설명서 제품 규격 '외형치수 (a x b x c) 265 mm x 265 mm x 561 mm' (AS065PWHA_OWM_20250307.pdf p36, 그림의 a·b 는 바닥 받침, c 는 상판 윗면까지)",
                         "base_dia_mm": {"value": 265, "source": "설명서 p36 규격 그림 a·b"},
                         "table_load_note": "설명서 p9 '제품 위에 무거운 물건을 올려놓지 마세요 (권장무게 : 2kg 이하)'",
                         "booster_on_h_mm": None, "weight_kg": weights(FAM),
                         "install": {"kind": "floor", "wall_min_mm": 1000, "text": "벽면에서 1m 이상 간격을 유지하여 설치하세요",
                                     "source": {"manual": "AS065PWHA_OWM_20250307.pdf p18", "url": MANUAL_URL}}},
            "user_parameters": [["table_dia", 410, "사양표 폭·깊이(상판)"], ["base_dia", 265, "설명서 규격 a·b(받침)"], ["height", 561, "사양표·설명서 높이"]],
            "estimates": estimates, "parts": parts}}}

views = {"AS065PWHA": {"front": "m01"}}
SK = [s["sku"] for s in tg(FAM)["skus"]]
white = {"rgb": [233, 233, 232], "rough": 0.42}
cfg = {
    "family_id": FAM, "note": "공기청정기 공용 스크립트가 읽는 설정. 생성: tools/modeling/air-purifier/families/aero_furniture.py",
    "outputs": [{"id": OID, "install": "floor", "skus": SK}],
    "skus": sku_rows(FAM, views),
    "materials": {
        "base": {},
        "roles": {"body": {s: dict(white) for s in SK}, "body_slat": {s: dict(white, tex="slats") for s in SK},
                  "grille": {s: dict(white, tex="grille") for s in SK}, "table": {s: {"rgb": [214, 214, 213], "rough": 0.65} for s in SK}},
        "parts": {"Base": "@body", "Body": "@body_slat", "Upper": "@body", "Grille": "@grille", "Table": "@table"},
        "uv": {"Body": {"map": "cyl", "tile_mm": [SLAT_TILE, 20], "r": R_LOW, "y0": 0.0},
               "Grille": {"map": "cyl", "tile_mm": [GR_TILE, 30], "r": R_GR, "y0": 0.0}},
        "color_basis": "사양표 색상 '에센스 화이트'. 사진 흰 몸체·상판 밝기 약 235~237, 살 밝은 부분 228·몸체 평균 140, 그릴 평균 180 에 렌더 밝기를 맞춘 값이며 공식 색상값이 아님"},
    "decal_kinds": {
        "slats": {"size_mm": [SLAT_TILE, 20], "px_per_mm": 20, "bg": [255, 255, 255],
                  "basis": f"m01 세로 살: 둘레 {N_SLAT} 개, 어두운 틈 60 %(렌더 평균 밝기를 사진 143 에 맞춤, 사진 틈 비율 0.43~0.45)",
                  "elements": [{"t": "stripes", "x0": 0, "y0": 0, "x1": SLAT_TILE, "y1": 20, "pitch": SLAT_TILE / 4, "w": SLAT_TILE / 4 * 0.6, "dir": "v", "rgb": [30, 30, 32]}]},
        "grille": {"size_mm": [GR_TILE, 30], "px_per_mm": 20, "bg": [255, 255, 255],
                   "basis": f"m01 배출구 방사형 흰 살 {N_GR} 개, 살 사이 그늘(사진 평균 180)",
                   "elements": [{"t": "stripes", "x0": 0, "y0": 0, "x1": GR_TILE, "y1": 30, "pitch": GR_TILE / 4, "w": GR_TILE / 4 * 0.25, "dir": "v", "rgb": [115, 115, 118]}]},
        "lg_logo": {"size_mm": [26, 9], "px_per_mm": 20, "elements": [{"t": "lg", "x": 13, "y": 4.5, "h": 7.5, "rgb": [150, 150, 152]}]},
        "table_top": {"size_mm": [300, 300], "px_per_mm": 4, "basis": "m05 위 사진: 오른쪽 무선 충전부 원(가는 회색 테), 왼쪽 뒤 상태표시 점 5 개. 상판 테라조 반점은 생략",
                      "elements": [{"t": "ellipse", "x0": 150 + CH[0] - CH[2] / 2, "y0": 150 - CH[1] - CH[2] / 2, "x1": 150 + CH[0] + CH[2] / 2, "y1": 150 - CH[1] + CH[2] / 2, "rgb": [150, 150, 152], "width": 0.9},
                                   {"t": "text", "text": "• • ▬ • •", "x": 150 - 128, "y": 150 - 128, "h": 3.5, "rgb": [120, 120, 124]}]}},
    "decals": [{"name": "Logo", "kind": "lg_logo", "facing": "cyl", "c": [0, 0], "r": round(r_up(LOGO_Y) + 0.45, 3), "center": [0, LOGO_Y, round(r_up(LOGO_Y) + 0.45, 3)], "size": [26, 9]},
               {"name": "TablePrint", "kind": "table_top", "facing": "+y", "center": [0, TOP_IN + 0.05, 0], "size": [300, 300]}],
    "photos": {"init": {"front": [0, 6]}, "el_range": {"front": [2, 14]}, "az_range": {"front": [-0.5, 0.5]}, "mask_threshold": 246,
               "note": "정면 m01 한 장(다른 사진은 위·아래·확대). 상판 윗면이 보여 고도 2° 이상, 좌우 대칭이라 방위 0 으로 묶음"},
    "render": RENDER,
    "qa": {"dims": [{"output": OID, "item": "상판 지름 W", "official": 410, "parts": ["Table"], "axis": "x", "source": "사양표 410 x 561 x 410"},
                    {"output": OID, "item": "높이 H", "official": 561, "parts": "all", "axis": "y", "source": "사양표·설명서 제품 규격"},
                    {"output": OID, "item": "상판 지름 D", "official": 410, "parts": ["Table"], "axis": "z", "source": "사양표 410 x 561 x 410"},
                    {"output": OID, "item": "바닥 받침 지름", "official": 265, "parts": ["Base"], "axis": "x", "source": "설명서 p36 규격 a·b"}],
           "floor_parts": ["Base"]},
    "installation": {"test_base": TEST_BASE},
    "appearance": {"rubric": RUBRIC, "rubric_meaning": RUBRIC_MEANING, "common": {
        "silhouette": [23, "XOR 정면 2.6 %. 받침·원뿔대 살 몸체·흰 위 몸체·배출구 원뿔·상판(아랫면 원뿔) 비례 맞음. 정면 사진 한 장만 비교"],
        "parts": [18, "받침·세로 살 몸체·흰 위 몸체·방사형 배출구·상판 있음. 상판 아랫면 무드조명 링·조작부 버튼은 없음(정면에서 안 보임)"],
        "color": [18, "흰 몸체·상판 밝기 사진과 차이 1~3, 살 몸체 평균 사진에 맞춤. 상판 테라조 반점 없음"],
        "print": [13, "세로 살(둘레 110 개)·방사형 살(48 개), LG 로고, 상판 무선 충전부 원·상태표시 점(단순화)"],
        "details": [9, "받침 위 그늘 홈·상판 가장자리 둥근 테·살 몸체 아래 말림 있음"],
        "shading": [9, "흰 배경 스튜디오 조명과 비슷"]},
        "by_sku": {}, "per_sku_note": {}},
    "package": PACKAGE,
    "index_entry": {},
    "texts": {
        "shared_geometry": "바닥 받침(265) 위 세로 살 원뿔대 몸체, 흰 위 몸체(LG 로고), 방사형 살 배출구 원뿔, 그 위 지름 410 상판(아랫면 원뿔, 윗면 평평, 무선 충전부 원). 살 무늬는 텍스처",
        "grouping_evidence": "SKU 1개 그룹. 사양표 410 x 561 x 410·7.5 kg",
        "origin": "원점 = bbox 바닥 가운데 = 원통 축 바닥(받침 밑면 y=0)",
        "coord_note_md": "- GLB 는 테이블(상판)을 조립한 모습입니다(기본 구성). 폭·깊이 410 은 상판, 바닥에 닿는 받침은 지름 265 입니다.\n- 무선 충전부는 상판 오른쪽(+X), 상태표시부는 왼쪽(-X)입니다(설명서 p16).\n",
        "color_note": "variant 재질 `AS065PWHA.AKOR__body`(받침·흰 위 몸체), `__body_slat`(세로 살), `__grille`(배출구), `__table`(상판)",
        "install_note": "바닥형: 벽면에서 1 m 이상(설명서 p18, 미만이면 '확인 필요'). 놓을 자리 410 × 410(상판 기준, 바닥 접지는 받침 265), 위 공간 561(미만 부적합). 상판 권장 하중 2 kg 이하(p9)",
        "decide_md": "- 지금 웹에 이 SKU 키가 없습니다(새 키).\n- 놓을 자리를 상판 410 으로 볼지, 바닥 받침 265 로 볼지(상판 아래 공간에 다른 물건이 들어갈 수 있음).\n- 벽 1 m 간격을 배치 경고로 쓸지(설명서 문구는 성능 권장).\n",
        "test_md": "1. 샘플 집 바닥에 AS065PWHA 를 놓고 크기 0.410×0.561×0.410 m, 받침만 바닥에 닿는지, LG 로고가 방 쪽(+Z)·무선 충전부가 오른쪽(+X)인지 봅니다.\n2. 벽에서 1 m 안쪽으로 옮겨 경고(확인 필요)가 나오는지 봅니다(앱이 규칙을 쓰는 경우).\n",
        "not_verified_md": "- 앱 편집기 배치·새로고침 유지 (편집기 배치는 추가 설치가 필요해 하지 않음)\n- 웹 조명에서의 흰색 밝기 (Blender 렌더로만 비교)\n- 상판 아랫면 무드조명 링·조작부 버튼·ThinQ 인쇄, 상판 테라조 반점, 뒷면\n"},
}
write(FAM, spec, cfg)
print("SLAT_TILE", SLAT_TILE, "GR_TILE", GR_TILE, "logo r", round(r_up(LOGO_Y), 2))
