"""그룹 2 PLUS-1T (AI 360˚ 공기청정기 플러스 1단: AS195DWWA) 설정 생성.

사용: python tools/modeling/air-purifier/families/plus_1t.py
공식값: 사양표 343 x 587 x 343 mm, 설명서 제품 규격 '클린부스터 정지 시 343 x 343 x 587 / 작동 시 824' (OWM p35),
        설명서 설치 장소 '벽면에서 1 m 이상'(p15). 몸체 띠 높이·반지름은 정면 사진(m02) 줄별 폭·위 사진(m06) 비례 추정.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_common import DATE, PACKAGE, RENDER, RUBRIC, RUBRIC_MEANING, TEST_BASE, rev, sku_rows, tg, weights, write  # noqa: E402

FAM = "PLUS-1T"
OID = "PLUS-1T-floor"
R = 171.5          # 343 / 2 (공식)
H = 587.0          # 부스터 정지 시 높이 (공식)
# 높이 띠·반지름 (사진 추정, mm). m02 정면 줄별 폭: 받침 원판·몸체 아래가 가장 넓고(448 px = 343 mm), 몸체는 위로 좁아짐
BASE_TOP = 24.0             # 받침 원판(진회색 금속) 윗면
BASE_R = (170.0, R, 160.0)  # 바닥·가장 넓은 곳(y 7)·윗면 반지름
NECK = (BASE_TOP, 40.0)     # 받침-몸체 사이 오목한 목
NECK_R = 146.0
T1 = (40.0, 506.0)          # 흰 몸체(아래 둥근 끝 포함)
T1_R = (171.0, 160.5)       # 몸체 아래(y 70 부근)·위 반지름
SEAM = (506.0, 514.0)       # 몸체-부스터 사이 검은 이음
SEAM_R = 156.0
BOOST_R = (160.0, 158.0)    # 클린부스터 아래·위 반지름
GRILLE_R = 153.0            # 윗면 토출 그릴 바깥 = 0.97 x 부스터 (m06)
GRILLE_Y = 580.0
DISPLAY_R = 83.0            # 표시부 = 0.52 x 부스터 (m06)

parts = [
    rev("Base", [(0, 0), (BASE_R[0], 0, 2), (BASE_R[1], 7), (BASE_R[2], BASE_TOP, 3), (0, BASE_TOP)]),
    rev("Neck", [(0, NECK[0]), (NECK_R, NECK[0]), (NECK_R, NECK[1] + 2), (0, NECK[1] + 2)]),
    rev("Body", [(0, T1[0]), (NECK_R + 2, T1[0], 6), (T1_R[0], 72.0, 0), (T1_R[1], T1[1], 3), (0, T1[1])]),
    rev("Seam", [(0, SEAM[0]), (SEAM_R, SEAM[0]), (SEAM_R, SEAM[1]), (0, SEAM[1])]),
    rev("Booster", [(0, SEAM[1]), (BOOST_R[0], SEAM[1], 2), (BOOST_R[1], H, 3), (GRILLE_R, H), (GRILLE_R, GRILLE_Y), (0, GRILLE_Y)]),
    rev("BoosterGrille", [(0, GRILLE_Y), (GRILLE_R, GRILLE_Y), (GRILLE_R, H - 0.6), (0, H - 0.6)]),
    rev("Display", [(0, GRILLE_Y), (DISPLAY_R, GRILLE_Y), (DISPLAY_R, H - 0.1, 2), (0, H - 0.1)]),
]
# 몸체 아래 둥근 끝: (148, 40) → (171, 72) 사이를 곧은 사선 + 둥글기 6 으로 근사 (사진: y 38 r146 → y 61 r170)
LOGO_Y = 455.0
LOGO_R = T1_R[0] + (T1_R[1] - T1_R[0]) * (LOGO_Y - 72.0) / (T1[1] - 72.0) + 0.15

estimates = [
    {"item": f"받침 원판(진회색 금속) 반지름 {BASE_R[1]:g}·높이 0~{BASE_TOP:g}, 위가 {BASE_R[2]:g} 로 좁아짐", "basis": "m02 정면 맨 아래 원판(가장 넓은 448 px = 343 mm), m01·m03 사선 사진", "estimated": True},
    {"item": f"받침-몸체 사이 목 반지름 {NECK_R:g}·y {NECK[0]:g}~{NECK[1]:g}", "basis": "m02 줄별 폭 최솟값(381 px)", "estimated": True},
    {"item": f"흰 몸체 y {T1[0]:g}~{T1[1]:g}, 위가 좁은 원뿔대 반지름 {T1_R[0]:g}(y 72)→{T1_R[1]:g}, 아래 끝 둥금", "basis": "m02 줄별 폭 446 px → 419 px", "estimated": True},
    {"item": f"이음 y {SEAM[0]:g}~{SEAM[1]:g}, 클린부스터 반지름 {BOOST_R[0]:g}→{BOOST_R[1]:g}, 윗면 그릴 {GRILLE_R:g}·표시부 {DISPLAY_R:g}", "basis": "m02 이음선, m06 위 사진(흰 테 0.97·표시부 0.52)", "estimated": True},
    {"item": "흡입 구멍 무늬: 몸체 위 30 % 민무늬, 아래로 갈수록 촘촘(4단 띠)", "basis": "m02 점 무늬 범위(그룹 1 과 같은 무늬). 구멍 하나 크기는 그림", "estimated": True},
]

spec = {"family_id": FAM, "note": "좌표 = 최종 GLB mm (x 오른쪽, y 위·바닥 0, z 앞+), 원점 = bbox 바닥 가운데(원통 축)",
        "outputs": {OID: {
            "install": "floor", "bbox_mm": {"w": 2 * R, "h": H, "d": 2 * R}, "mesh_surface_deviation_mm": 0.02,
            "bbox_basis": "사양표·설명서 343 x 587 x 343 (클린부스터 정지 시). 작동 시 높이 824 는 만들지 않음(정지 상태 하나)",
            "official": {"body_mm": {"w": 343, "h": 587, "d": 343, "source": "제품 페이지 사양표 '제품 크기 (WxHxD, mm)' 343 x 587 x 343 (2026-12-07)"},
                         "manual_dims": "설명서 제품 규격 '외형치수 클린부스터 정지 시 343 x 343 x 587 mm / 작동 시 343 x 343 x 824 mm' (AS195DWWA OWM p35)",
                         "booster_on_h_mm": 824, "weight_kg": weights(FAM),
                         "install": {"kind": "floor", "wall_min_mm": 1000, "text": "벽면에서 1 m 이상 간격을 유지하여 설치하세요 (공기 흡입 공간이 충분하지 않으면 청정 능력이 떨어질 수 있음)",
                                     "source": {"manual": "AS195DWWA_OWM_20250207.pdf p15",
                                                "url": "https://gscs-b2c.lge.com/open/downloadFile?fileId=EXXtea6ZceH6JOR3ORkA"}}},
            "user_parameters": [["dia", 343, "사양표 폭·깊이"], ["height", 587, "부스터 정지 시 높이"], ["height_booster_on", 824, "설명서 작동 시 높이(모델 안 함)"]],
            "estimates": estimates, "parts": parts}}}

views = {"AS195DWWA": {"front": "m02", "top": "m06"}}
SK = [s["sku"] for s in tg(FAM)["skus"]]
white = {"rgb": [228, 228, 226], "rough": 0.42}
cfg = {
    "family_id": FAM, "note": "공기청정기 공용 스크립트가 읽는 설정. 생성: tools/modeling/air-purifier/families/plus_2t.py",
    "outputs": [{"id": OID, "install": "floor", "skus": SK}],
    "skus": sku_rows(FAM, views),
    "materials": {
        "base": {"ap_black": {"rgb": [24, 24, 26], "rough": 0.35}, "ap_base_metal": {"rgb": [96, 96, 100], "rough": 0.3, "metal": 0.7}, "ap_neck": {"rgb": [40, 40, 42], "rough": 0.5},
                 "ap_grille_top": {"rgb": [20, 20, 22], "rough": 0.6}, "ap_display": {"rgb": [196, 199, 203], "rough": 0.18, "coat": 0.6}},
        "roles": {"body": {s: dict(white) for s in SK}, "body_grille": {s: dict(white, tex="grille") for s in SK}},
        "parts": {"Base": "ap_base_metal", "Neck": "ap_neck", "Body": "@body_grille", "Seam": "ap_black",
                  "Booster": "@body", "BoosterGrille": "ap_grille_top", "Display": "ap_display"},
        "uv": {"Body": {"map": "cyl", "tile_mm": [24, T1[1] - 70.0], "r": sum(T1_R) / 2, "y0": 70.0}},
        "color_basis": "사양표 색상 '크리미스노우'. 사진 흰 몸체 밝기 약 235(sRGB, m02 위 민무늬 부분)에 렌더 밝기를 맞춘 값이며 공식 색상값이 아님. 받침 원판은 사진의 진회색 금속(밝기 70~100)"},
    "decal_kinds": {
        "grille": {"size_mm": [24, 430], "px_per_mm": 10, "bg": [255, 255, 255],
                   "basis": "m02 정면 사진 점 무늬: 각 단 위 30 % 는 민무늬, 아래로 갈수록 촘촘. 구멍 크기는 그림(추정)",
                   "elements": [{"t": "holes", "x0": 0, "y0": 128, "x1": 24, "y1": 168, "pitch": [6, 6], "size": [1.2, 1.2], "stagger": True, "rgb": [100, 100, 104]},
                                {"t": "holes", "x0": 0, "y0": 168, "x1": 24, "y1": 210, "pitch": [4.8, 4.8], "size": [1.3, 1.3], "stagger": True, "rgb": [90, 90, 94]},
                                {"t": "holes", "x0": 0, "y0": 210, "x1": 24, "y1": 250, "pitch": [3.4286, 3.4286], "size": [1.5, 1.5], "stagger": True, "rgb": [64, 64, 68]},
                                {"t": "holes", "x0": 0, "y0": 250, "x1": 24, "y1": 424, "pitch": [3, 3], "size": [1.7, 1.7], "stagger": True, "rgb": [50, 50, 54]}]},
        "lg_logo": {"size_mm": [40, 12], "px_per_mm": 20, "elements": [{"t": "lg", "x": 21, "y": 6, "h": 9, "rgb": [62, 62, 64]}]},
        "display": {"size_mm": [192, 192], "px_per_mm": 6, "basis": "m06 위 사진 표시부: 파란 테 링, 가운데 숫자, 아래 버튼 아이콘 두 줄(단순화)",
                    "elements": [{"t": "ellipse", "x0": 4, "y0": 4, "x1": 188, "y1": 188, "rgb": [70, 140, 225], "width": 1.6},
                                 {"t": "digits", "text": "18", "x": 96, "y": 62, "h": 22, "rgb": [80, 150, 230]},
                                 {"t": "text", "text": "PM1.0  PM2.5  PM10", "x": 96, "y": 90, "h": 7, "rgb": [110, 110, 115]},
                                 {"t": "ellipse", "x0": 40, "y0": 100, "x1": 50, "y1": 110, "rgb": [60, 190, 90]},
                                 {"t": "text", "text": "●   ●   ●   ●   ●", "x": 96, "y": 125, "h": 7, "rgb": [120, 120, 125]},
                                 {"t": "text", "text": "●   ●   ●   ●   ●", "x": 96, "y": 145, "h": 7, "rgb": [120, 120, 125]},
                                 {"t": "text", "text": "ThinQ", "x": 96, "y": 170, "h": 7, "rgb": [130, 130, 135], "bold": True}]}},
    "decals": [{"name": "LogoUpper", "kind": "lg_logo", "facing": "cyl", "c": [0, 0], "r": LOGO_R, "center": [0, LOGO_Y, LOGO_R], "size": [40, 12]},
               {"name": "DisplayPrint", "kind": "display", "facing": "+y", "center": [0, H - 0.05, 0], "size": [162, 162]}],
    "photos": {"init": {"front": [0, 8], "top": [0, 88]}, "el_range": {"top": [70, 89.5], "front": [5, 16]}, "az_range": {"front": [-15, 15]}, "mask_threshold": 246,
               "note": "정면 m02(부스터 닫힘), 위 m06. m01·m03~m05 는 클린부스터가 올라온 자세라 맞추기에 쓰지 않음"},
    "render": RENDER,
    "qa": {"dims": [{"output": OID, "item": "폭 W", "official": 343, "parts": "all", "axis": "x", "source": "사양표 343 x 587 x 343"},
                    {"output": OID, "item": "높이 H (부스터 정지)", "official": 587, "parts": "all", "axis": "y", "source": "사양표·설명서 제품 규격(정지 시)"},
                    {"output": OID, "item": "깊이 D", "official": 343, "parts": "all", "axis": "z", "source": "사양표 343 x 587 x 343"}],
           "floor_parts": ["Base"]},
    "installation": {"test_base": TEST_BASE},
    "appearance": {"rubric": RUBRIC, "rubric_meaning": RUBRIC_MEANING, "common": {
        "silhouette": [22, "XOR 정면 12.4 %·위 2.0 %. 정면 XOR 은 사진 흡입 구멍 점과 왼쪽 위 밝은 반사(마스크에서 빠짐)가 대부분(비교 그림 파란 점·띠). 윤곽 중앙 오차 1.2 px, 받침 원판 아래 타원은 사진이 조금 더 두꺼움(원근)"],
        "parts": [19, "금속 받침 원판·오목한 목·위가 좁은 흰 몸체(아래 둥근 끝)·이음·클린부스터·윗면 토출 그릴·표시부 모두 있음"],
        "color": [18, "흰 몸체 밝기 사진 233 / 렌더 237, 구멍 부분 197 / 204. 받침 원판은 사진의 은색 반사보다 단조로운 진회색"],
        "print": [13, "흡입 구멍 무늬(위 30 % 민무늬, 아래로 촘촘), LG 로고, 윗면 표시부(숫자·버튼 단순화). 윗면 토출 그릴의 방사형 살은 그리지 않음"],
        "details": [9, "이음선·몸체 아래 둥근 끝·받침 원판 모서리 있음"],
        "shading": [9, "흰 배경 스튜디오 조명과 비슷. 윗면이 정면에서 사진보다 밝게 보임"]},
        "by_sku": {}, "per_sku_note": {}},
    "package": PACKAGE,
    "index_entry": {"keep_existing": {"AS185DWWD": "이번 범위 밖 SKU 가 기존 AS185-195-b30-3c55af.glb 를 같이 씀 → 그 파일과 키는 지우지 말 것(이 GLB 의 variant 에 없음)"}},
    "texts": {
        "shared_geometry": "원통 1단 몸체(진회색 금속 받침 원판·오목한 목·흰 몸체·이음·클린부스터 닫힌 자세·윗면 토출 그릴·표시부). 흡입 구멍 무늬는 회색조 텍스처 × 몸체 색",
        "grouping_evidence": "SKU 1개 그룹. 사양표 343 x 587 x 343·11.1 kg",
        "origin": "원점 = bbox 바닥 가운데 = 원통 축 바닥(받침 원판 밑면 y=0)",
        "coord_note_md": "- 클린부스터는 **닫힌(정지) 자세**입니다. 작동 시 부스터가 올라와 높이 824 mm(설명서)가 됩니다. 설치 규칙 `clearances.top_operating` 에 넣었습니다.\n",
        "color_note": "variant 재질 `AS195DWWA.AKOR__body`, `__body_grille`(크리미스노우). 공통: ap_base_metal(받침 원판), ap_neck(목), ap_black(이음), ap_grille_top(부스터 윗면), ap_display(표시부)",
        "install_note": "바닥형: 벽면에서 1 m 이상(설명서, 미만이면 '확인 필요' — 청정 능력 저하 가능 문구), 놓을 자리 343 × 343, 위 공간 587(미만 부적합)·부스터 작동 824(미만 확인 필요)",
        "decide_md": "- 클린부스터 작동 높이 824 mm 를 배치 높이로 쓸지(GLB 는 정지 587).\n- AS185DWWD(범위 밖, 기존 파일을 같이 씀)를 이 GLB 로 바꿀지 — 지금은 기존 파일 유지.\n- 벽 1 m 간격을 배치 경고로 쓸지(설명서 문구는 성능 권장).\n",
        "test_md": "1. 샘플 집 바닥에 AS195DWWA 를 놓고 크기 0.343×0.587×0.343 m, 받침 원판만 바닥에 닿는지, LG 로고가 방 쪽(+Z)인지 봅니다.\n2. 벽에서 1 m 안쪽으로 옮겨 경고(확인 필요)가 나오는지 봅니다(앱이 규칙을 쓰는 경우).\n",
        "not_verified_md": "- 앱 편집기 배치·새로고침 유지 (편집기 배치는 추가 설치가 필요해 하지 않음)\n- 웹 조명에서의 흰색·금속 받침 밝기 (Blender 렌더로만 비교)\n- 클린부스터 작동 자세·부스터 회전(만들지 않음)\n- 뒷면 인쇄 라벨·전원선\n"},
}
write(FAM, spec, cfg)
