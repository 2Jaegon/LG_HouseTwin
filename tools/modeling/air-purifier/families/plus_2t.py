"""그룹 1 PLUS-2T (AI 360˚ 공기청정기 플러스 2단: AS305DWWL·AS305DWWA·AS235DWSA) 설정 생성.

사용: python tools/modeling/air-purifier/families/plus_2t.py
공식값: 사양표 376 x 1,073 x 376 mm (세 SKU 같음), 설명서 제품 규격 '클린부스터 정지 시 376 x 376 x 1073 / 작동 시 1310',
        설명서 설치 장소 '벽면에서 1 m 이상'. 몸체 안 띠 높이(받침·두 단·검은 링·부스터)는 정면 사진(m02) 비례 추정.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_common import DATE, PACKAGE, RENDER, RUBRIC, RUBRIC_MEANING, TEST_BASE, rev, sku_rows, tg, weights, write  # noqa: E402

FAM = "PLUS-2T"
OID = "PLUS-2T-floor"
R = 188.0          # 376 / 2 (공식)
H = 1073.0         # 부스터 정지 시 높이 (공식)
# 높이 띠·반지름 (사진 추정, mm). m02 정면 사진에서 각 단이 아래로 갈수록 넓어짐(위 사진 쪽이 카메라에 더 가까운데도
# 위가 좁으므로 원근이 아니라 실제 모양). 가장 넓은 곳 = 아래 단 아랫부분 반지름 188 (사양표 폭 376)
BASE_TOP = 15.0
T1 = (BASE_TOP, 480.0)      # 아래 단 흰 몸체
T1_R = (188.0, 178.0)       # 아래 단 아래·위 반지름
BAND = (480.0, 560.0)       # 아래 단 위 검은 링(두 단 사이)
BAND_R = 177.0
T2 = (560.0, 1000.0)        # 위 단 흰 몸체
T2_R = (174.0, 164.0)
SEAM = (1000.0, 1010.0)     # 몸체-부스터 사이 검은 이음
SEAM_R = 160.0
BOOST_R = 161.0             # 클린부스터 반지름
BOOST_TOP = H               # 부스터 윗면 테두리
GRILLE_R = 156.0            # 윗면 토출 그릴(검정) 바깥 반지름 = 0.97 x 부스터 (m06)
GRILLE_Y = 1064.0
DISPLAY_R = 86.0            # 표시부 원판 = 0.53 x 부스터 (m06)

parts = [
    rev("Base", [(0, 0), (182, 0, 3), (182, BASE_TOP), (0, BASE_TOP)]),
    rev("LowerBody", [(0, T1[0]), (T1_R[0], T1[0], 4), (T1_R[0], T1[0] + 20), (T1_R[1], T1[1], 3), (0, T1[1])]),  # 아래 20 mm 는 곧은 원통(가장 넓은 폭 376)
    rev("Band", [(0, BAND[0]), (BAND_R, BAND[0]), (BAND_R, BAND[1]), (0, BAND[1])]),
    rev("UpperBody", [(0, T2[0]), (T2_R[0], T2[0], 12), (T2_R[1], T2[1], 3), (0, T2[1])]),
    rev("Seam", [(0, SEAM[0]), (SEAM_R, SEAM[0]), (SEAM_R, SEAM[1]), (0, SEAM[1])]),
    rev("Booster", [(0, SEAM[1]), (BOOST_R, SEAM[1], 2), (BOOST_R, BOOST_TOP, 3), (GRILLE_R, BOOST_TOP), (GRILLE_R, GRILLE_Y), (0, GRILLE_Y)]),
    rev("BoosterGrille", [(0, GRILLE_Y), (GRILLE_R, GRILLE_Y), (GRILLE_R, H - 0.6), (0, H - 0.6)]),  # 윗면과 거의 같은 높이(m02 에서 위 테두리가 검게 보임)
    rev("Display", [(0, GRILLE_Y), (DISPLAY_R, GRILLE_Y), (DISPLAY_R, H - 0.1, 2), (0, H - 0.1)]),
]
LOGO_Y = 905.0
LOGO_R = T2_R[0] + (T2_R[1] - T2_R[0]) * (LOGO_Y - T2[0]) / (T2[1] - T2[0]) + 0.15

estimates = [
    {"item": f"받침(검정) 반지름 182·높이 0~{BASE_TOP:g}", "basis": "m02 정면 사진 아래 끝 검은 띠", "estimated": True},
    {"item": f"각 단 위가 좁은 원뿔대: 아래 단 반지름 {T1_R[0]:g}→{T1_R[1]:g}, 위 단 {T2_R[0]:g}→{T2_R[1]:g}, 부스터 {BOOST_R:g}", "basis": "m02 정면 사진 줄별 폭(아래 359 px → 위 307 px)을 가장 넓은 곳 376 mm 에 맞춰 환산. 사양표는 가장 넓은 폭만 줌", "estimated": True},
    {"item": f"아래 단 흰 몸체 y {T1[0]:g}~{T1[1]:g}, 위 단 y {T2[0]:g}~{T2[1]:g}", "basis": "m02 정면 사진 세로 비례(전체 높이 1073 공식, 원근은 맞춘 카메라로 확인)", "estimated": True},
    {"item": f"두 단 사이 검은 링 반지름 {BAND_R:g}·y {BAND[0]:g}~{BAND[1]:g}", "basis": "m02 검은 띠", "estimated": True},
    {"item": f"몸체-부스터 이음 y {SEAM[0]:g}~{SEAM[1]:g}, 부스터 윗면 토출 그릴 반지름 {GRILLE_R:g}·표시부 원판 반지름 {DISPLAY_R:g}", "basis": "m02 이음선, m06 위 사진(검은 그릴 링·가운데 표시부)", "estimated": True},
    {"item": "흡입 구멍 무늬: 각 단 아래 약 70 %, 위로 갈수록 성기게(4단 띠)", "basis": "m02 정면 사진 점 무늬 범위. 구멍 하나는 사진 해상도(약 1 px/mm)로 안 보여 지름 1.2~1.5·간격 3~6 mm 로 그림", "estimated": True},
]

spec = {"family_id": FAM, "note": "좌표 = 최종 GLB mm (x 오른쪽, y 위·바닥 0, z 앞+), 원점 = bbox 바닥 가운데(원통 축)",
        "outputs": {OID: {
            "install": "floor", "bbox_mm": {"w": 2 * R, "h": H, "d": 2 * R}, "mesh_surface_deviation_mm": 0.02,
            "bbox_basis": "사양표·설명서 376 x 1,073 x 376 (클린부스터 정지 시). 작동 시 높이 1310 은 만들지 않음(정지 상태 하나)",
            "official": {"body_mm": {"w": 376, "h": 1073, "d": 376, "source": "제품 페이지 사양표 '제품 크기 (WxHxD, mm)' 376 x 1,073 x 376 (세 SKU 같음, 2026-12-07)"},
                         "manual_dims": "설명서 제품 규격 '외형치수 클린부스터 정지 시 376 x 376 x 1073 mm / 작동 시 376 x 376 x 1310 mm' (AS305DWWL OWM p37, AS235DWSA OWM p35)",
                         "booster_on_h_mm": 1310, "weight_kg": weights(FAM),
                         "install": {"kind": "floor", "wall_min_mm": 1000, "text": "벽면에서 1 m 이상 간격을 유지하여 설치하세요 (공기 흡입 공간이 충분하지 않으면 청정 능력이 떨어질 수 있음)",
                                     "source": {"manual": "AS305DWWL_OWM_20250207.pdf p16 (AS305DWWA 같은 파일) · AS235DWSA_OWM_20241202.pdf p15",
                                                "url": "https://gscs-b2c.lge.com/open/downloadFile?fileId=ky3CBBPfm5otPgg2TQ2g0g"}}},
            "user_parameters": [["dia", 376, "사양표 폭·깊이"], ["height", 1073, "부스터 정지 시 높이"], ["height_booster_on", 1310, "설명서 작동 시 높이(모델 안 함)"]],
            "estimates": estimates, "parts": parts}}}

views = {"AS305DWWL": {"front": "m02", "top": "m06"}, "AS305DWWA": {"front": "m02", "top": "m06"}, "AS235DWSA": {"front": "m02", "top": "m06"}}
SK = [s["sku"] for s in tg(FAM)["skus"]]
white = {"rgb": [224, 224, 222], "rough": 0.42}
cfg = {
    "family_id": FAM, "note": "공기청정기 공용 스크립트가 읽는 설정. 생성: tools/modeling/air-purifier/families/plus_2t.py",
    "outputs": [{"id": OID, "install": "floor", "skus": SK}],
    "skus": sku_rows(FAM, views),
    "materials": {
        "base": {"ap_black": {"rgb": [24, 24, 26], "rough": 0.35}, "ap_base": {"rgb": [30, 30, 32], "rough": 0.55},
                 "ap_grille_top": {"rgb": [20, 20, 22], "rough": 0.6}, "ap_display": {"rgb": [196, 199, 203], "rough": 0.18, "coat": 0.6}},
        "roles": {"body": {s: dict(white) for s in SK}, "body_grille": {s: dict(white, tex="grille") for s in SK}},
        "parts": {"Base": "ap_base", "LowerBody": "@body_grille", "Band": "ap_black", "UpperBody": "@body_grille", "Seam": "ap_black",
                  "Booster": "@body", "BoosterGrille": "ap_grille_top", "Display": "ap_display"},
        "uv": {"LowerBody": {"map": "cyl", "tile_mm": [24, T1[1] - T1[0]], "r": sum(T1_R) / 2, "y0": T1[0]},
               "UpperBody": {"map": "cyl", "tile_mm": [24, T2[1] - T2[0]], "r": sum(T2_R) / 2, "y0": T2[0]}},
        "color_basis": "세 SKU 모두 사양표 색상 '크리미스노우'. 사진 흰 몸체 밝기 약 228(sRGB, m02 위 민무늬 부분)에 렌더 밝기를 맞춘 값이며 공식 색상값이 아님"},
    "decal_kinds": {
        "grille": {"size_mm": [24, 430], "px_per_mm": 10, "bg": [255, 255, 255],
                   "basis": "m02 정면 사진 점 무늬: 각 단 위 30 % 는 민무늬, 아래로 갈수록 촘촘. 구멍 크기는 그림(추정)",
                   "elements": [{"t": "holes", "x0": 0, "y0": 128, "x1": 24, "y1": 168, "pitch": [6, 6], "size": [1.2, 1.2], "stagger": True, "rgb": [100, 100, 104]},
                                {"t": "holes", "x0": 0, "y0": 168, "x1": 24, "y1": 210, "pitch": [4.8, 4.8], "size": [1.3, 1.3], "stagger": True, "rgb": [90, 90, 94]},
                                {"t": "holes", "x0": 0, "y0": 210, "x1": 24, "y1": 250, "pitch": [3.4286, 3.4286], "size": [1.4, 1.4], "stagger": True, "rgb": [80, 80, 84]},
                                {"t": "holes", "x0": 0, "y0": 250, "x1": 24, "y1": 424, "pitch": [3, 3], "size": [1.6, 1.6], "stagger": True, "rgb": [72, 72, 76]}]},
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
               {"name": "DisplayPrint", "kind": "display", "facing": "+y", "center": [0, H - 0.05, 0], "size": [168, 168]}],
    "photos": {"init": {"front": [0, 8], "top": [0, 88]}, "el_range": {"top": [70, 89.5], "front": [6, 12]}, "az_range": {"front": [-15, 15]}, "mask_threshold": 246,
               "note": "정면 m02(부스터 닫힘), 위 m06. 다른 갤러리 사진은 클린부스터가 올라온 자세라 맞추기에 쓰지 않음"},
    "render": RENDER,
    "qa": {"dims": [{"output": OID, "item": "폭 W", "official": 376, "parts": "all", "axis": "x", "source": "사양표 376 x 1,073 x 376"},
                    {"output": OID, "item": "높이 H (부스터 정지)", "official": 1073, "parts": "all", "axis": "y", "source": "사양표·설명서 제품 규격(정지 시)"},
                    {"output": OID, "item": "깊이 D", "official": 376, "parts": "all", "axis": "z", "source": "사양표 376 x 1,073 x 376"}],
           "floor_parts": ["Base"]},
    "installation": {"test_base": TEST_BASE},
    "appearance": {"rubric": RUBRIC, "rubric_meaning": RUBRIC_MEANING, "common": {
        "silhouette": [23, "XOR 정면 7.2 %·위 1.2 %. 정면 XOR 대부분은 사진 흡입 구멍 점이 마스크에 구멍으로 남은 것(비교 그림 파란 점). 바깥 윤곽은 중앙 오차 2.2 px, 위로 갈수록 좁아지는 모양도 맞음"],
        "parts": [18, "받침·아래 단·두 단 사이 검은 링·위 단·이음·클린부스터·윗면 토출 그릴·표시부 모두 있음. 사진의 '떠 있는' 링(위 단 밑 원판과 틈)은 검은 원통 띠 하나로 단순화"],
        "color": [18, "흰 몸체 밝기 사진 228 / 렌더 약 230 대. 검은 링·받침 맞음"],
        "print": [13, "흡입 구멍 무늬(위 30 % 민무늬, 아래로 촘촘) 텍스처, LG 로고, 윗면 표시부(숫자·버튼 단순화). 윗면 토출 그릴의 방사형 살은 그리지 않음"],
        "details": [9, "이음선·받침 모서리·부스터 테두리 있음"],
        "shading": [9, "흰 배경 스튜디오 조명과 비슷. 윗면 검은 그릴이 정면에서 사진보다 덜 보임"]},
        "by_sku": {}, "per_sku_note": {"AS235DWSA": "사진 외형·색 AS305 와 같음(필터만 V)"}},
    "package": PACKAGE,
    "index_entry": {"keep_existing": {"AS285DWWA·AS285DWWC·AS285DWWD": "이번 범위 밖 SKU 가 기존 AS235-285-b31-399545.glb 를 같이 씀 → 그 파일과 세 키는 지우지 말 것(이 GLB 의 variant 에 없음)"}},
    "texts": {
        "shared_geometry": "세 SKU 같은 원통 2단 몸체(받침·아래 단·검은 링·위 단·이음·클린부스터 닫힌 자세·윗면 토출 그릴·표시부). 흡입 구멍 무늬는 회색조 텍스처 × 몸체 색",
        "grouping_evidence": "사양표 376 x 1,073 x 376·무게 18.3 kg 세 SKU 같음. 갤러리 정면(m02)·위(m06)·사선 사진 외형이 같음(필터 V2/V 차이는 안쪽 부품)",
        "origin": "원점 = bbox 바닥 가운데 = 원통 축 바닥(받침 밑면 y=0)",
        "coord_note_md": "- 클린부스터는 **닫힌(정지) 자세**입니다. 작동 시 부스터가 올라와 높이 1310 mm(설명서)가 됩니다. 설치 규칙 `clearances.top_operating` 에 넣었습니다.\n",
        "color_note": "세 SKU 모두 '크리미스노우'라 variant 재질 색이 같습니다(`<전체 SKU>__body`, `__body_grille`). 공통: ap_black(링·이음), ap_base(받침), ap_grille_top(부스터 윗면), ap_display(표시부)",
        "install_note": "바닥형: 벽면에서 1 m 이상(설명서, 미만이면 '확인 필요' — 청정 능력 저하 가능 문구), 놓을 자리 376 × 376, 위 공간 1073(미만 부적합)·부스터 작동 1310(미만 확인 필요)",
        "decide_md": "- 클린부스터 작동 높이 1310 mm 를 배치 높이로 쓸지(GLB 는 정지 1073).\n- AS285DWWA·AS285DWWC·AS285DWWD(범위 밖, 같은 크기)를 이 GLB 로 바꿀지 — 지금은 기존 파일 유지.\n- 벽 1 m 간격을 배치 경고로 쓸지(설명서 문구는 성능 권장).\n",
        "test_md": "1. 샘플 집 거실 바닥에 AS305DWWL 을 놓고 크기 0.376×1.073×0.376 m, 받침만 바닥에 닿는지, LG 로고가 방 쪽(+Z)인지 봅니다.\n2. SKU 를 AS305DWWA·AS235DWSA 로 바꿔 variant 가 바뀌는지(같은 색) 확인합니다.\n3. 벽에서 1 m 안쪽으로 옮겨 경고(확인 필요)가 나오는지 봅니다(앱이 규칙을 쓰는 경우).\n",
        "not_verified_md": "- 앱 편집기 배치·새로고침 유지 (편집기 배치는 추가 설치가 필요해 하지 않음)\n- 웹 조명에서의 흰색 밝기 (Blender 렌더로만 비교)\n- 클린부스터 작동 자세·부스터 회전(만들지 않음)\n- 뒷면 인쇄 라벨·전원선\n"},
}
write(FAM, spec, cfg)
