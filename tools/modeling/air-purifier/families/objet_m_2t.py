"""그룹 3 OBJET-M-2T (AI 오브제컬렉션 360˚ 2단: AS356NSMA(M7)·AS356NSLL(M5)) 설정 생성.

사용: python tools/modeling/air-purifier/families/objet_m_2t.py
공식값: 사양표 377 x 1,100 x 377 mm (두 SKU 같음), 설명서 제품 규격 '2단 모델 클린 부스터 정지 시 377 x 377 x 1,100 / 작동 시 1,391' (OWM p53),
        설명서 설치 장소 '벽면에서 1m 이상'(p19). 띠 높이·반지름은 정면 사진(MA m02·LL m03) 줄별 폭, 위 사진(m06) 비례 추정.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_common import DATE, PACKAGE, RENDER, RUBRIC, RUBRIC_MEANING, TEST_BASE, rev, sku_rows, tg, weights, write  # noqa: E402

FAM = "OBJET-M-2T"
OID = "OBJET-M-2T-floor"
R = 188.5          # 377 / 2 (공식)
H = 1100.0         # 부스터 정지 시 높이 (공식)
# 사진 추정(mm): 가장 넓은 곳 = 아래 단 아랫부분(352 px = 377 mm). 각 단 위가 좁은 원뿔대(그룹 1 과 같은 계열)
BASE_TOP = 20.0
T1 = (BASE_TOP, 466.0)      # 아래 단(세로 살 몸체)
T1_R = (R, 182.0)
BAND = (466.0, 519.0)       # 두 단 사이 검은 링
BAND_R = 181.0
T2 = (519.0, 1019.0)        # 위 단(아래 끝은 안으로 말림)
T2_R = (178.0, 168.0)
SEAM = (1019.0, 1035.0)     # 몸체-부스터 사이 검은 이음
SEAM_R = 160.5
BOOST_R = 163.3             # 클린부스터(크림색)
GRILLE_R = 157.0            # 윗면 토출 그릴 바깥 = 0.965 x 부스터 (m06)
GRILLE_Y = 1090.0
DISPLAY_R = 121.0           # 윗면 검은 유리 표시부 = 0.74 x 부스터 (m06)

parts = [
    rev("Base", [(0, 0), (178, 0, 3), (180, BASE_TOP), (0, BASE_TOP)]),
    rev("LowerBody", [(0, T1[0]), (T1_R[0] - 4, T1[0], 3), (T1_R[0], T1[0] + 16, 0), (T1_R[0], T1[0] + 30), (T1_R[1], T1[1], 3), (0, T1[1])]),
    rev("Band", [(0, BAND[0]), (BAND_R, BAND[0]), (BAND_R, BAND[1] - 6), (0, BAND[1] - 6)]),
    rev("UpperBody", [(0, T2[0] - 6), (166.0, T2[0] - 6, 3), (T2_R[0], T2[0] + 26, 0), (T2_R[1], T2[1], 3), (0, T2[1])]),
    rev("Seam", [(0, SEAM[0]), (SEAM_R, SEAM[0]), (SEAM_R, SEAM[1]), (0, SEAM[1])]),
    rev("Booster", [(0, SEAM[1]), (BOOST_R, SEAM[1], 2), (BOOST_R, H, 3), (GRILLE_R, H), (GRILLE_R, GRILLE_Y), (0, GRILLE_Y)]),
    rev("BoosterGrille", [(0, GRILLE_Y), (GRILLE_R, GRILLE_Y), (GRILLE_R, H - 0.6), (0, H - 0.6)]),
    rev("Display", [(0, GRILLE_Y), (DISPLAY_R, GRILLE_Y), (DISPLAY_R, H - 0.1, 2), (0, H - 0.1)]),
]

def slat_tile(r_mean, pitch=7.2, per_tile=4):
    """둘레에 살이 정수 개 들어가게 가로 반복 길이를 맞춘다(뒤쪽 이음매 없게)"""
    n = round(2 * math.pi * r_mean / (pitch * per_tile))
    return round(2 * math.pi * r_mean / n, 4)

estimates = [
    {"item": f"받침(검정) 반지름 180·높이 0~{BASE_TOP:g}", "basis": "MA m02 정면 아래 끝 검은 띠", "estimated": True},
    {"item": f"각 단 위가 좁은 원뿔대: 아래 단 {T1_R[0]:g}→{T1_R[1]:g}(y {T1[0]:g}~{T1[1]:g}), 위 단 {T2_R[0]:g}→{T2_R[1]:g}(y {T2[0]:g}~{T2[1]:g}, 아래 끝 안으로 말림 r 166)", "basis": "MA m02·LL m03 줄별 폭(아래 352 px → 위 314 px)을 가장 넓은 곳 377 mm 에 맞춰 환산", "estimated": True},
    {"item": f"두 단 사이 검은 링 반지름 {BAND_R:g}·y {BAND[0]:g}~{BAND[1] - 6:g}, 이음 y {SEAM[0]:g}~{SEAM[1]:g}, 클린부스터 반지름 {BOOST_R:g}", "basis": "m02 검은 띠·이음선", "estimated": True},
    {"item": f"윗면 토출 그릴 반지름 {GRILLE_R:g}, 검은 유리 표시부 반지름 {DISPLAY_R:g}", "basis": "m06 위 사진(크림 테 0.965·표시부 0.74)", "estimated": True},
    {"item": "몸체 세로 살 간격 약 7.2 mm(밝은 살·어두운 틈)", "basis": "m02 정면 가운데 줄 밝기 주기 6.7 px(0.934 px/mm). 살 깊이는 텍스처로만 표현", "estimated": True},
]

spec = {"family_id": FAM, "note": "좌표 = 최종 GLB mm (x 오른쪽, y 위·바닥 0, z 앞+), 원점 = bbox 바닥 가운데(원통 축)",
        "outputs": {OID: {
            "install": "floor", "bbox_mm": {"w": 2 * R, "h": H, "d": 2 * R}, "mesh_surface_deviation_mm": 0.02,
            "bbox_basis": "사양표·설명서 377 x 1,100 x 377 (클린 부스터 정지 시). 작동 시 높이 1,391 은 만들지 않음(정지 상태 하나)",
            "official": {"body_mm": {"w": 377, "h": 1100, "d": 377, "source": "제품 페이지 사양표 '제품 크기 (WxHxD, mm)' 377 x 1,100 x 377 (두 SKU 같음, 2026-12-07)"},
                         "manual_dims": "설명서 제품 규격 '2단 모델 외형치수 클린 부스터 정지 시 377 x 377 x 1,100 mm / 작동 시 377 x 377 x 1,391 mm' (AS356NSMA OWM p53, AS356NSLL 같은 파일)",
                         "booster_on_h_mm": 1391, "weight_kg": weights(FAM),
                         "install": {"kind": "floor", "wall_min_mm": 1000, "text": "벽면에서 1m 이상 간격을 유지하여 설치하세요 (공기 흡입 공간이 충분히 확보되지 않으면 청정 능력이 떨어질 수 있음)",
                                     "source": {"manual": "AS356NSMA_OWM_20260107.pdf p19 (AS356NSLL 같은 파일)",
                                                "url": "https://gscs-b2c.lge.com/open/downloadFile?fileId=iGe2Q77ibhW33EypotYog"}}},
            "user_parameters": [["dia", 377, "사양표 폭·깊이"], ["height", 1100, "부스터 정지 시 높이"], ["height_booster_on", 1391, "설명서 작동 시 높이(모델 안 함)"]],
            "estimates": estimates, "parts": parts}}}

views = {"AS356NSMA": {"front": "m02", "top": "m06"}, "AS356NSLL": {"front": "m03", "top": "m07"}}
SK = [s["sku"] for s in tg(FAM)["skus"]]
cream = {"rgb": [226, 222, 214], "rough": 0.45}
slat = {"rgb": [144, 137, 128], "rough": 0.6, "tex": "slats"}
cfg = {
    "family_id": FAM, "note": "공기청정기 공용 스크립트가 읽는 설정. 생성: tools/modeling/air-purifier/families/plus_2t.py",
    "outputs": [{"id": OID, "install": "floor", "skus": SK}],
    "skus": sku_rows(FAM, views),
    "materials": {
        "base": {"ap_black": {"rgb": [20, 21, 24], "rough": 0.35}, "ap_base": {"rgb": [44, 41, 41], "rough": 0.55},
                 "ap_grille_top": {"rgb": [20, 20, 22], "rough": 0.6}, "ap_display_dark": {"rgb": [30, 32, 38], "rough": 0.32}},
        "roles": {"booster": {s: dict(cream) for s in SK}, "body_slat": {s: dict(slat) for s in SK}},
        "parts": {"Base": "ap_base", "LowerBody": "@body_slat", "Band": "ap_black", "UpperBody": "@body_slat", "Seam": "ap_black",
                  "Booster": "@booster", "BoosterGrille": "ap_grille_top", "Display": "ap_display_dark"},
        "uv": {"LowerBody": {"map": "cyl", "tile_mm": [slat_tile(sum(T1_R) / 2), 20], "r": sum(T1_R) / 2, "y0": T1[0]},
               "UpperBody": {"map": "cyl", "tile_mm": [slat_tile(sum(T2_R) / 2), 20], "r": sum(T2_R) / 2, "y0": T2[0]}},
        "color_basis": "두 SKU 모두 사양표 색상 '카밍 베이지'. 몸체 세로 살 = 밝은 살 색(사진 약 155) × 살 텍스처(틈 0.4), 부스터 크림 = 사진 230/226/221 에 렌더 밝기를 맞춘 값. 공식 색상값이 아님"},
    "decal_kinds": {
        "slats": {"size_mm": [28.8, 20], "px_per_mm": 20, "bg": [255, 255, 255],
                  "basis": "m02 정면 세로 살: 밝은 살 약 155, 틈 약 65 (틈/살 약 0.4, 렌더 평균 밝기를 사진 112 에 맞춰 틈 0.27·폭 3.0), 간격 7.2 mm. 실제 간격은 UV 가로 반복 길이(둘레에 살 정수 개)로 조금 달라짐",
                  "elements": [{"t": "stripes", "x0": 0, "y0": 0, "x1": 28.8, "y1": 20, "pitch": 7.2, "w": 3.0, "dir": "v", "rgb": [70, 70, 70]}]},
        "led": {"size_mm": [7, 3], "px_per_mm": 20, "basis": "m02 정면 두 단 사이 검은 링 가운데 파란 점(표시등)", "elements": [{"t": "ellipse", "x0": 0.5, "y0": 0.3, "x1": 6.5, "y1": 2.7, "rgb": [40, 110, 230]}]},
        "display": {"size_mm": [240, 240], "px_per_mm": 5, "basis": "m06 위 사진 검은 유리 표시부: 위 LG 로고, 가운데 작은 글자·숫자 줄, 아래 버튼 동그라미(단순화)",
                    "elements": [{"t": "ellipse", "x0": 6, "y0": 6, "x1": 234, "y1": 234, "rgb": [60, 120, 190], "width": 1.0},
                                 {"t": "lg", "x": 120, "y": 46, "h": 12, "rgb": [200, 200, 205]},
                                 {"t": "text", "text": "PM1.0   PM2.5   PM10   ThinQ", "x": 120, "y": 96, "h": 6, "rgb": [150, 200, 205]},
                                 {"t": "digits", "text": "08  12  15", "x": 120, "y": 112, "h": 9, "rgb": [140, 210, 215]},
                                 {"t": "text", "text": "●     ●     ●     ●", "x": 120, "y": 134, "h": 7, "rgb": [170, 175, 180]},
                                 {"t": "ellipse", "x0": 116, "y0": 166, "x1": 124, "y1": 174, "rgb": [150, 150, 155], "width": 0.8}]}},
    "decals": [{"name": "BandLed", "kind": "led", "facing": "cyl", "c": [0, 0], "r": BAND_R + 0.15, "center": [0, 497.0, BAND_R + 0.15], "size": [7, 3]},
               {"name": "DisplayPrint", "kind": "display", "facing": "+y", "center": [0, H - 0.05, 0], "size": [2 * DISPLAY_R - 4, 2 * DISPLAY_R - 4]}],
    "photos": {"init": {"front": [0, 8], "top": [0, 88]}, "el_range": {"top": [70, 89.5], "front": [5, 14]}, "az_range": {"front": [-15, 15]}, "mask_threshold": 240,
               "note": "정면 MA m02·LL m03(부스터 닫힘), 위 MA m06·LL m07. LL m02 는 치수선 그림, 나머지는 클린부스터가 올라온 자세라 맞추기에 쓰지 않음"},
    "render": RENDER,
    "qa": {"dims": [{"output": OID, "item": "폭 W", "official": 377, "parts": "all", "axis": "x", "source": "사양표 377 x 1,100 x 377"},
                    {"output": OID, "item": "높이 H (부스터 정지)", "official": 1100, "parts": "all", "axis": "y", "source": "사양표·설명서 제품 규격(정지 시)"},
                    {"output": OID, "item": "깊이 D", "official": 377, "parts": "all", "axis": "z", "source": "사양표 377 x 1,100 x 377"}],
           "floor_parts": ["Base"]},
    "installation": {"test_base": TEST_BASE},
    "appearance": {"rubric": RUBRIC, "rubric_meaning": RUBRIC_MEANING, "common": {
        "silhouette": [24, "XOR 정면 1.3~1.7 %·위 1.2~1.3 %. 위가 좁은 두 단·검은 링·부스터 비례가 사진과 맞음"],
        "parts": [18, "받침·아래 단·검은 링·위 단(아래 끝 말림)·이음·크림 부스터·윗면 그릴·검은 유리 표시부 있음. 세로 살은 텍스처라 옆 윤곽에 살 요철이 없음"],
        "color": [18, "몸체 평균 밝기 사진 112 에 맞춤, 살 대비는 사진보다 조금 약함. 크림 부스터·검은 링 맞음"],
        "print": [13, "세로 살 무늬, 윗면 표시부(LG 로고·글자 줄·버튼 단순화), 링 가운데 파란 표시등. 윗면 토출 그릴 방사형 살은 없음"],
        "details": [9, "이음선·위 단 아래 말림·받침 모서리 있음"],
        "shading": [9, "흰 배경 스튜디오 조명과 비슷. 위 단 옆 밝기 변화가 사진보다 적음"]},
        "by_sku": {}, "per_sku_note": {"AS356NSLL": "정면 사진 m03(m02 는 치수선 그림), 위 m07"}},
    "package": PACKAGE,
    "index_entry": {"keep_existing": {"AS356NGMA": "이번 범위 밖 SKU 가 기존 AS356NSMA-reuse-r1-ef1795.glb 를 같이 씀 → 그 파일과 키는 지우지 말 것(이 GLB 의 variant 에 없음)"}},
    "texts": {
        "shared_geometry": "두 SKU 같은 원통 2단 몸체(받침·아래 단·검은 링·위 단·이음·크림색 클린부스터 닫힌 자세·윗면 토출 그릴·검은 유리 표시부). 세로 살 무늬는 회색조 텍스처 × 살 색",
        "grouping_evidence": "사양표 377 x 1,100 x 377·무게 20.6 kg 두 SKU 같음, 색상 둘 다 '카밍 베이지'. 갤러리 정면(MA m02·LL m03)·위(m06)·사선 사진 외형이 같음(M7/M5 차이는 필터·UV 살균 등 안쪽)",
        "origin": "원점 = bbox 바닥 가운데 = 원통 축 바닥(받침 밑면 y=0)",
        "coord_note_md": "- 클린부스터는 **닫힌(정지) 자세**입니다. 작동 시 부스터가 올라와 높이 1,391 mm(설명서)가 됩니다. 설치 규칙 `clearances.top_operating` 에 넣었습니다.\n",
        "color_note": "두 SKU 모두 '카밍 베이지'라 variant 재질 색이 같습니다(`<전체 SKU>__booster`, `__body_slat`). 공통: ap_black(링·이음), ap_base(받침), ap_grille_top(부스터 윗면 그릴), ap_display_dark(검은 유리 표시부)",
        "install_note": "바닥형: 벽면에서 1 m 이상(설명서, 미만이면 '확인 필요' — 청정 능력 저하 가능 문구), 놓을 자리 377 × 377, 위 공간 1100(미만 부적합)·부스터 작동 1391(미만 확인 필요)",
        "decide_md": "- 클린부스터 작동 높이 1,391 mm 를 배치 높이로 쓸지(GLB 는 정지 1,100).\n- AS356NGMA(범위 밖, 기존 AS356NSMA 파일을 같이 씀)를 이 GLB 로 바꿀지 — 지금은 기존 파일 유지.\n- 벽 1 m 간격을 배치 경고로 쓸지(설명서 문구는 성능 권장).\n",
        "test_md": "1. 샘플 집 바닥에 AS356NSMA 를 놓고 크기 0.377×1.100×0.377 m, 받침만 바닥에 닿는지 봅니다.\n2. SKU 를 AS356NSLL 로 바꿔 variant 가 바뀌는지(같은 색) 확인합니다.\n3. 벽에서 1 m 안쪽으로 옮겨 경고(확인 필요)가 나오는지 봅니다(앱이 규칙을 쓰는 경우).\n",
        "not_verified_md": "- 앱 편집기 배치·새로고침 유지 (편집기 배치는 추가 설치가 필요해 하지 않음)\n- 웹 조명에서의 살 무늬·크림색 밝기 (Blender 렌더로만 비교)\n- 클린부스터 작동 자세·부스터 회전(만들지 않음)\n- 세로 살의 실제 깊이(텍스처로만), 뒷면 라벨·전원선\n"},
}
write(FAM, spec, cfg)
