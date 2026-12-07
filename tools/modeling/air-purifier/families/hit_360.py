"""그룹 5 HIT-360 (퓨리케어 360˚ Hit: AS156HWWC·AS186HWWL·AS186HWWA·AS156HWWL) 설정 생성.

사용: python tools/modeling/air-purifier/families/hit_360.py
공식값: 사양표 315 x 511 x 315 mm (네 SKU 같음), 설명서 제품 규격 '외형치수 315 x 315 x 511 mm' (AS156HWWC OWM p36, 네 SKU 같은 설명서),
        설명서 설치 장소 '벽면에서 1m 이상'(p16). 클린부스터 없음. 띠 높이·반지름은 정면 사진(m01)·위 사진(m07) 비례 추정.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_common import DATE, PACKAGE, RENDER, RUBRIC, RUBRIC_MEANING, TEST_BASE, rev, sku_rows, tg, weights, write  # noqa: E402

FAM = "HIT-360"
OID = "HIT-360-floor"
R = 157.5          # 315 / 2 (공식)
H = 511.0          # 공식 높이 (클린부스터 없음)
# 사진 추정(mm): m01 정면 줄별 폭은 위아래 같음(곧은 원통 610 px = 315 mm). 위 사진 m07: 흰 테 0.97, 검은 그릴 → 0.69, 흰 표시 원판
PLATE_TOP = 10.0            # 흰 받침판 윗면 (사진: 판 윗면이 목 둘레로 보임)
NECK = (PLATE_TOP - 1, 44.0)  # 받침판-몸체 사이 진회색 목(위가 조금 넓음)
NECK_R = (142.0, 146.0)
BODY_Y0 = 40.0
BODY_TOP = 503.0            # 몸체 위 테(흰) 윗면
RIM_IN = 152.5              # 위 테 안쪽 = 0.97 R
GRILLE_Y = 496.0            # 윗면 토출 그릴(검정) 아랫면, 테보다 낮게 들어감
DISPLAY_R = 108.7           # 흰 표시 원판 = 0.69 R, 가장 높은 곳(511)

parts = [
    rev("Plate", [(0, 0), (R - 2, 0, 1), (R, 3), (R, PLATE_TOP - 3), (R - 3, PLATE_TOP, 2), (0, PLATE_TOP)]),
    rev("Neck", [(0, NECK[0]), (NECK_R[0], NECK[0]), (NECK_R[1], NECK[1]), (0, NECK[1])]),
    rev("Body", [(0, BODY_Y0), (NECK_R[1] - 1, BODY_Y0, 4), (R, 56.0, 0), (R, BODY_TOP, 3), (RIM_IN, BODY_TOP), (RIM_IN, GRILLE_Y), (0, GRILLE_Y)]),
    rev("TopGrille", [(0, GRILLE_Y), (RIM_IN, GRILLE_Y), (RIM_IN, GRILLE_Y + 3), (0, GRILLE_Y + 3)]),
    rev("Display", [(0, GRILLE_Y), (DISPLAY_R, GRILLE_Y), (DISPLAY_R, H - 0.1, 3), (0, H - 0.1)]),  # 윗면 인쇄 데칼(H-0.05)이 보이게 0.1 낮춤
]
MANUAL_URL = [m["url"] for m in tg(FAM)["skus"][0]["manuals"] if m["code"] == "OWM"][0]
LOGO_Y = 451.0
LOGO_R = R + 0.04  # 가장 넓은 곧은 면 위라 bbox 허용(0.06) 안으로

estimates = [
    {"item": f"흰 받침판 반지름 {R:g}·높이 0~{PLATE_TOP:g}, 진회색 목 반지름 {NECK_R[0]:g}→{NECK_R[1]:g}·y {NECK[0]:g}~{NECK[1]:g}", "basis": "m01 정면 아래 확대(흰 판 윗면이 목 둘레로 보임), 줄별 폭 최솟값 542 px", "estimated": True},
    {"item": f"흰 몸체 곧은 원통 y 56~{BODY_TOP:g}(아래 끝 둥글게 목으로), 위 테 안쪽 반지름 {RIM_IN:g}", "basis": "m01 줄별 폭 일정(610 px), m07 위 사진 흰 테 0.97", "estimated": True},
    {"item": f"윗면 검은 그릴(테보다 낮음 y {GRILLE_Y:g}), 흰 표시 원판 반지름 {DISPLAY_R:g} 가 가장 높음(공식 높이 511)", "basis": "m01 윗부분(표시 원판이 테 위로 보임), m07 비 0.69", "estimated": True},
    {"item": "흡입 구멍: 몸체 위 약 25 % 민무늬, 아래로 촘촘(구멍 지름 약 2, 간격 4 mm)", "basis": "m01 확대: 구멍 간격 약 9 px(1.94 px/mm), 구멍 부분 밝기 202 / 흰 부분 241", "estimated": True},
    {"item": f"LG 로고 가운데 높이 y {LOGO_Y:g}, 폭 약 34 mm 연회색", "basis": "m01 확대", "estimated": True},
]

spec = {"family_id": FAM, "note": "좌표 = 최종 GLB mm (x 오른쪽, y 위·바닥 0, z 앞+), 원점 = bbox 바닥 가운데(원통 축)",
        "outputs": {OID: {
            "install": "floor", "bbox_mm": {"w": 2 * R, "h": H, "d": 2 * R}, "mesh_surface_deviation_mm": 0.02,
            "bbox_basis": "사양표·설명서 315 x 511 x 315 (움직이는 부스터 없음)",
            "official": {"body_mm": {"w": 315, "h": 511, "d": 315, "source": "제품 페이지 사양표 '제품 크기 (WxHxD, mm)' 315 x 511 x 315 (네 SKU 같음, 2026-12-07)"},
                         "manual_dims": "설명서 제품 규격 '외형치수 (a x b x c) 315 mm x 315 mm x 511 mm' (AS156HWWC_OWM_20260109.pdf p36, 네 SKU 설명서 조회 결과가 같은 파일)",
                         "booster_on_h_mm": None, "weight_kg": weights(FAM),
                         "install": {"kind": "floor", "wall_min_mm": 1000, "text": "벽면에서 1m 이상 간격을 유지하여 설치하세요 (공기 흡입 공간이 충분히 확보되지 않으면 청정 능력이 떨어질 수 있음)",
                                     "source": {"manual": "AS156HWWC_OWM_20260109.pdf p16",
                                                "url": MANUAL_URL}}},
            "user_parameters": [["dia", 315, "사양표 폭·깊이"], ["height", 511, "사양표 높이"]],
            "estimates": estimates, "parts": parts}}}

views = {s: {"front": "m01", "top": "m07"} for s in ["AS156HWWC", "AS186HWWL", "AS186HWWA", "AS156HWWL"]}
SK = [s["sku"] for s in tg(FAM)["skus"]]
white = {"rgb": [235, 235, 235], "rough": 0.42}
cfg = {
    "family_id": FAM, "note": "공기청정기 공용 스크립트가 읽는 설정. 생성: tools/modeling/air-purifier/families/plus_2t.py",
    "outputs": [{"id": OID, "install": "floor", "skus": SK}],
    "skus": sku_rows(FAM, views),
    "materials": {
        "base": {"ap_black": {"rgb": [24, 24, 26], "rough": 0.35}, "ap_neck_gray": {"rgb": [104, 104, 108], "rough": 0.45},
                 "ap_grille_top": {"rgb": [20, 20, 22], "rough": 0.6}, "ap_display": {"rgb": [196, 199, 203], "rough": 0.18, "coat": 0.6}},
        "roles": {"body": {s: dict(white) for s in SK}, "body_grille": {s: dict(white, tex="grille") for s in SK}},
        "parts": {"Plate": "@body", "Neck": "ap_neck_gray", "Body": "@body_grille", "TopGrille": "ap_grille_top", "Display": "@body"},
        "uv": {"Body": {"map": "cyl", "tile_mm": [24, BODY_TOP - 52.0], "r": R, "y0": 52.0}},
        "color_basis": "네 SKU 모두 사양표 색상 '화이트 (그릴 : 다크 그레이)'. 사진 흰 몸체 밝기 약 241(m01 위 민무늬)·진회색 목 약 130 에 렌더 밝기를 맞춘 값이며 공식 색상값이 아님"},
    "decal_kinds": {
        "grille": {"size_mm": [24, 451], "px_per_mm": 10, "bg": [255, 255, 255],
                   "basis": "m01 정면 구멍 무늬: 위 약 25 % 민무늬, 아래로 갈수록 촘촘. 구멍 지름 약 2·간격 4 mm(사진 확대)",
                   "elements": [{"t": "holes", "x0": 0, "y0": 104, "x1": 24, "y1": 134, "pitch": [8, 8], "size": [1.9, 1.9], "stagger": True, "rgb": [60, 60, 64]},
                                {"t": "holes", "x0": 0, "y0": 134, "x1": 24, "y1": 170, "pitch": [6, 6], "size": [2.0, 2.0], "stagger": True, "rgb": [50, 50, 54]},
                                {"t": "holes", "x0": 0, "y0": 170, "x1": 24, "y1": 205, "pitch": [4.8, 4.8], "size": [2.1, 2.1], "stagger": True, "rgb": [42, 42, 46]},
                                {"t": "holes", "x0": 0, "y0": 205, "x1": 24, "y1": 446, "pitch": [4, 4], "size": [2.1, 2.1], "stagger": True, "rgb": [38, 38, 42]}]},
        "lg_logo": {"size_mm": [36, 12], "px_per_mm": 20, "elements": [{"t": "lg", "x": 19, "y": 6, "h": 9, "rgb": [196, 196, 198]}]},
        "display": {"size_mm": [210, 210], "px_per_mm": 5, "basis": "m07 위 사진 흰 표시 원판: 파란 구름 아이콘, 초록 점, 회색 버튼 아이콘(단순화)",
                    "elements": [{"t": "ellipse", "x0": 96, "y0": 74, "x1": 116, "y1": 92, "rgb": [70, 140, 230], "width": 1.6},
                                 {"t": "ellipse", "x0": 124, "y0": 52, "x1": 130, "y1": 58, "rgb": [60, 200, 90]},
                                 {"t": "text", "text": "●    ●    ●", "x": 105, "y": 118, "h": 5, "rgb": [170, 170, 175]},
                                 {"t": "ellipse", "x0": 102, "y0": 140, "x1": 108, "y1": 146, "rgb": [170, 170, 175], "width": 0.6}]}},
    "decals": [{"name": "Logo", "kind": "lg_logo", "facing": "cyl", "c": [0, 0], "r": LOGO_R, "center": [0, LOGO_Y, LOGO_R], "size": [36, 12]},
               {"name": "DisplayPrint", "kind": "display", "facing": "+y", "center": [0, H - 0.05, 0], "size": [2 * DISPLAY_R - 8, 2 * DISPLAY_R - 8]}],
    "photos": {"init": {"front": [0, 8], "top": [0, 88]}, "el_range": {"top": [70, 89.5], "front": [9, 22]}, "az_range": {"front": [-15, 15]}, "mask_threshold": 253,
               "note": "정면 m01, 위 m07 (네 SKU 각자 사진). m02 는 치수선 그림"},
    "render": RENDER,
    "qa": {"dims": [{"output": OID, "item": "폭 W", "official": 315, "parts": "all", "axis": "x", "source": "사양표 315 x 511 x 315"},
                    {"output": OID, "item": "높이 H", "official": 511, "parts": "all", "axis": "y", "source": "사양표·설명서 제품 규격"},
                    {"output": OID, "item": "깊이 D", "official": 315, "parts": "all", "axis": "z", "source": "사양표 315 x 511 x 315"}],
           "floor_parts": ["Plate"]},
    "installation": {"test_base": TEST_BASE},
    "appearance": {"rubric": RUBRIC, "rubric_meaning": RUBRIC_MEANING, "common": {
        "silhouette": [23, "XOR 정면 4.2~4.3 %(대부분 구멍 점)·위 0.8~1.0 %. 곧은 원통·흰 받침판·목 비례 맞음. 몸체 아래 끝 양옆이 사진보다 조금 일찍 좁아짐"],
        "parts": [18, "흰 받침판·진회색 목·흰 몸체·윗면 검은 그릴(낮게)·흰 표시 원판(가장 높게) 있음"],
        "color": [18, "흰 몸체·목 밝기 사진과 비슷. 구멍 부분이 렌더 해상도에서 사진보다 옅게 보임"],
        "print": [13, "흡입 구멍 무늬(위 25 % 민무늬, 아래로 촘촘), LG 로고, 표시 원판 아이콘(단순화). 윗면 그릴 방사형 살은 없음"],
        "details": [9, "위 테·표시 원판 모서리·몸체 아래 끝·받침판 모서리 있음"],
        "shading": [9, "흰 배경 스튜디오 조명과 비슷"]},
        "by_sku": {}, "per_sku_note": {}},
    "package": PACKAGE,
    "index_entry": {},
    "texts": {
        "shared_geometry": "네 SKU 같은 곧은 원통 몸체(흰 받침판·진회색 목·흰 몸체·윗면 검은 토출 그릴·가운데 흰 표시 원판). 흡입 구멍 무늬는 회색조 텍스처 × 몸체 색",
        "grouping_evidence": "사양표 315 x 511 x 315·무게 6.7 kg·색상 '화이트 (그릴 : 다크 그레이)' 네 SKU 같음. 갤러리 정면(m01)·위(m07)·사선 사진 외형이 같음(청정면적 50/62 ㎡, 접미 C/L/A 차이는 안쪽·서비스)",
        "origin": "원점 = bbox 바닥 가운데 = 원통 축 바닥(흰 받침판 밑면 y=0)",
        "coord_note_md": "- 움직이는 부스터가 없어 높이는 511 mm 하나입니다.\n",
        "color_note": "네 SKU 모두 같은 색이라 variant 재질 색이 같습니다(`<전체 SKU>__body`, `__body_grille`). 공통: ap_neck_gray(목), ap_grille_top(윗면 그릴)",
        "install_note": "바닥형: 벽면에서 1 m 이상(설명서, 미만이면 '확인 필요' — 청정 능력 저하 가능 문구), 놓을 자리 315 × 315, 위 공간 511(미만 부적합)",
        "decide_md": "- 벽 1 m 간격을 배치 경고로 쓸지(설명서 문구는 성능 권장).\n",
        "test_md": "1. 샘플 집 바닥에 AS186HWWA 를 놓고 크기 0.315×0.511×0.315 m, 흰 받침판만 바닥에 닿는지, LG 로고가 방 쪽(+Z)인지 봅니다.\n2. SKU 를 AS156HWWC·AS186HWWL·AS156HWWL 로 바꿔 variant 가 바뀌는지(같은 색) 확인합니다.\n3. 벽에서 1 m 안쪽으로 옮겨 경고(확인 필요)가 나오는지 봅니다(앱이 규칙을 쓰는 경우).\n",
        "not_verified_md": "- 앱 편집기 배치·새로고침 유지 (편집기 배치는 추가 설치가 필요해 하지 않음)\n- 웹 조명에서의 흰색 밝기 (Blender 렌더로만 비교)\n- 뒷면 인쇄 라벨·전원(어댑터) 단자\n"},
}
write(FAM, spec, cfg)
