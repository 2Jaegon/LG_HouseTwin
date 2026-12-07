"""그룹 8 AERO-MINI (퓨리케어 에어로미니: AS076MWHC) 설정 생성.

사용: python tools/modeling/air-purifier/families/aero_mini.py
공식값: 사양표 250 x 360 x 250 mm, 설명서 제품 규격 '외형치수 250 mm x 250 mm x 360 mm' (AS076MWHC OWM p35),
        제품 페이지 갤러리 치수 그림(m02) 윗면 지름 215 mm·아래 250 mm·높이 360 mm, 설명서 설치 장소 '벽면에서 1 m 이상'(p16).
기본 구성품 테이블·스트랩·멀티 홀더는 사용자가 조립하는 액세서리(설명서 p15·p19~20)라 v01 은 본체만 만든다.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_common import PACKAGE, RENDER, RUBRIC, RUBRIC_MEANING, TEST_BASE, rev, sku_rows, tg, weights, write  # noqa: E402

FAM = "AERO-MINI"
OID = "AERO-MINI-floor"
R = 125.0          # 아래(가장 넓은 곳) 지름 250 / 2 (공식)
H = 360.0          # 공식 높이
R_TOP = 107.5      # 윗면 지름 215 / 2 (갤러리 치수 그림 m02)
# 사진 추정(mm): m01 정면 가장 넓은 줄 658 px = 250 mm, 세로 약 2.70 px/mm(바닥 줄 1271)
WIDE_Y = 35.0               # 가장 넓은 높이(아래로 둥글게 들어감)
FOOT_R = 90.0               # 바닥 받침 둘레
RIM_IN = 105.5              # 윗면 테 안쪽(테만 360, 안쪽 윗면 359.9)
TOP_IN = H - 0.1
GRILLE_R = 103.0            # 윗면 흰 살 그릴(원을 앞쪽 현으로 자름)
GRILLE_CHORD_Z = 78.0       # 그릴 앞쪽 현 위치(z), 그 앞 띠에 버튼 인쇄
PERF_TOP = 196.0            # 흡입 구멍 윗선(이음선)


def r_at(y):  # 원뿔 몸체 반지름 (WIDE_Y~H)
    return R + (R_TOP - R) * (y - WIDE_Y) / (H - WIDE_Y)


arc = [(round(FOOT_R + (R - FOOT_R) * math.cos(t), 4), round(WIDE_Y - (WIDE_Y - 3.0) * math.sin(t), 4))
       for t in [math.radians(a) for a in range(90, -1, -6)]]
body = [(0, 3.0)] + arc + [(R_TOP, H, 1.5), (RIM_IN, H, 0.3), (RIM_IN, TOP_IN), (0, TOP_IN)]
ga = [math.radians(a) for a in range(0, 361, 4)]
gpts = [(GRILLE_R * math.sin(a), -GRILLE_R * math.cos(a)) for a in ga]
gpts = [(x, min(z, GRILLE_CHORD_Z)) for x, z in gpts]  # 앞쪽(+z)을 현으로 자름
gpts = [p for i, p in enumerate(gpts) if i == 0 or abs(p[0] - gpts[i - 1][0]) > 1e-6 or abs(p[1] - gpts[i - 1][1]) > 1e-6][:-1]
gpts = [[round(x, 4), round(z, 4)] for x, z in gpts]

parts = [
    rev("Foot", [(0, 0), (FOOT_R - 6, 0, 1), (FOOT_R - 4, 3.5), (0, 3.5)]),
    rev("Body", body),
    {"name": "GrillePocket", "comp": "Body", "type": "plan", "op": "cut", "target": "Body", "pts": gpts, "y": [TOP_IN - 2.0, H + 1.0]},
    {"name": "TopGrille", "comp": "TopGrille", "type": "plan", "pts": gpts, "y": [TOP_IN - 2.0, TOP_IN - 0.05], "no_fit": True},
]
MANUAL_URL = [m["url"] for m in tg(FAM)["skus"][0]["manuals"] if m["code"] == "OWM"][0]
LOGO_Y = 281.0
LOGO_R = round(r_at(LOGO_Y) + 0.45, 3)  # 원뿔 면이라 데칼 아래 끝이 묻히지 않게 0.45 띄움
TILE_W = round(2 * math.pi * r_at(PERF_TOP / 2) / round(2 * math.pi * r_at(PERF_TOP / 2) / 27.4), 4)  # 둘레에 무늬 정수 번(가로 구멍 2개 = 27.4 mm)

estimates = [
    {"item": f"아래 둥근 부분: 가장 넓은 곳(반지름 {R:g}) 높이 {WIDE_Y:g}, 바닥 쪽으로 반지름 {FOOT_R:g} 까지 둥글게, 바닥 받침 높이 3.5", "basis": "갤러리 치수 그림 m02 옆 실루엣: 바닥에서 약 31 mm 에서 가장 넓고 18 mm 에서 반지름 121, 6 mm 에서 106(반지름 약 35 둥글기)", "estimated": True},
    {"item": f"윗면: 테(폭 {R_TOP - RIM_IN:g}) 안쪽 0.1 낮음, 흰 살 그릴 반지름 {GRILLE_R:g}(앞쪽은 z {GRILLE_CHORD_Z:g} 현으로 자름), 살 간격 약 8.8 mm", "basis": "m08 위 사진(현/그릴 비 0.754, 살 주기 40 px), m07 확대(흰 테가 가늚). 위 사진은 거리를 실루엣으로 정할 수 없어 크기 비만 씀", "estimated": True},
    {"item": f"흡입 구멍: 바닥~높이 {PERF_TOP:g}(이음선), 엇갈린 격자 줄 안 13.7·줄 사이 3.7 mm, 지름 약 2.5 mm", "basis": "m01 앞 가운데 구멍 자기상관: 줄 사이 10 px·줄 안 36 px·엇갈림 18 px(2.632 px/mm 가로, 2.70 세로), 어두운 점 넓이 31 px", "estimated": True},
    {"item": f"LG 로고 가운데 높이 y {LOGO_Y:g}, 폭 약 24 mm 회색", "basis": "m01 확대(512 px)", "estimated": True},
    {"item": "윗면 앞 띠 버튼 인쇄(전원·바람·점 3개·ThinQ)와 파란 표시등", "basis": "m07 확대·m05 사선 사진(단순화)", "estimated": True},
]

spec = {"family_id": FAM, "note": "좌표 = 최종 GLB mm (x 오른쪽, y 위·바닥 0, z 앞+), 원점 = bbox 바닥 가운데(원통 축)",
        "outputs": {OID: {
            "install": "floor", "bbox_mm": {"w": 2 * R, "h": H, "d": 2 * R}, "mesh_surface_deviation_mm": 0.02,
            "bbox_basis": "사양표·설명서 250 x 360 x 250 (가장 넓은 아래 지름 250, 윗면 215 는 갤러리 치수 그림)",
            "official": {"body_mm": {"w": 250, "h": 360, "d": 250, "source": "제품 페이지 사양표 '제품 크기 (WxHxD, mm)' 250 x 360 x 250 (2026-12-07)"},
                         "manual_dims": "설명서 제품 규격 '외형치수 250 mm x 250 mm x 360 mm' (AS076MWHC_OWM_20260709.pdf p35)",
                         "top_dia_mm": {"value": 215, "source": "제품 페이지 갤러리 치수 그림 large-m02.jpg (윗면 215mm, 아래 250mm, 높이 360mm)"},
                         "booster_on_h_mm": None, "weight_kg": weights(FAM),
                         "accessories_note": "테이블·스트랩·멀티 홀더는 기본 구성품이지만 사용자가 조립하는 액세서리(설명서 p15·p19~20). v01 GLB 는 본체만",
                         "install": {"kind": "floor", "wall_min_mm": 1000, "text": "벽면에서 1 m 이상 간격을 유지하여 설치하세요",
                                     "source": {"manual": "AS076MWHC_OWM_20260709.pdf p16", "url": MANUAL_URL}}},
            "user_parameters": [["dia", 250, "사양표 폭·깊이(아래)"], ["top_dia", 215, "갤러리 치수 그림 윗면"], ["height", 360, "사양표 높이"]],
            "estimates": estimates, "parts": parts}}}

views = {"AS076MWHC": {"front": "m01", "top": "m08"}}
SK = [s["sku"] for s in tg(FAM)["skus"]]
white = {"rgb": [229, 228, 227], "rough": 0.42}
cfg = {
    "family_id": FAM, "note": "공기청정기 공용 스크립트가 읽는 설정. 생성: tools/modeling/air-purifier/families/aero_mini.py",
    "outputs": [{"id": OID, "install": "floor", "skus": SK}],
    "skus": sku_rows(FAM, views),
    "materials": {
        "base": {},
        "roles": {"body": {s: dict(white) for s in SK}, "body_grille": {s: dict(white, tex="grille") for s in SK},
                  "top_slats": {s: dict(white, tex="topslats") for s in SK}},
        "parts": {"Foot": "@body", "Body": "@body_grille", "TopGrille": "@top_slats"},
        "uv": {"Body": {"map": "cyl", "tile_mm": [TILE_W, H], "r": r_at(PERF_TOP / 2), "y0": 0.0},
               "TopGrille": {"map": "+y", "tile_mm": [26.4, 26.4], "y0": 0.0}},
        "color_basis": "사양표 색상 '화이트'. 사진 흰 몸체 밝기 약 237 에 렌더 밝기를 맞춘 값이며 공식 색상값이 아님"},
    "decal_kinds": {
        "grille": {"size_mm": [TILE_W, H], "px_per_mm": 10, "bg": [255, 255, 255],
                   "basis": "m01 정면 구멍: 바닥~196 mm, 엇갈린 격자(줄 안 13.7·줄 사이 3.7 mm), 지름 약 2.5 mm, 윗선에 옅은 이음선. 텍스처 y = 위에서 mm",
                   "elements": [{"t": "rect", "x0": 0, "y0": H - PERF_TOP - 0.5, "x1": TILE_W, "y1": H - PERF_TOP, "rgb": [205, 205, 205]},
                                {"t": "holes", "x0": 0, "y0": H - PERF_TOP + 3, "x1": TILE_W, "y1": H - 6, "pitch": [TILE_W / 2, 3.7], "size": [2.5, 2.5], "stagger": True, "rgb": [70, 70, 75]}]},
        "topslats": {"size_mm": [26.4, 26.4], "px_per_mm": 20, "bg": [255, 255, 255],
                     "basis": "m07 확대·m08 위 사진: 좌우로 달리는 흰 살, 간격 약 8.8 mm, 살 사이 그늘",
                     "elements": [{"t": "stripes", "x0": 0, "y0": 0, "x1": 26.4, "y1": 26.4, "pitch": 8.8, "w": 3.0, "dir": "h", "rgb": [120, 120, 126]}]},
        "lg_logo": {"size_mm": [26, 9], "px_per_mm": 20, "elements": [{"t": "lg", "x": 13, "y": 4.5, "h": 6.5, "rgb": [150, 150, 154]}]},
        "buttons": {"size_mm": [80, 26], "px_per_mm": 10, "basis": "m07 윗면 앞 띠: 전원·바람 아이콘, 점 3개, 와이파이·ThinQ, 그릴 앞 가운데 파란 표시등(m05)",
                    "elements": [{"t": "rect", "x0": 30, "y0": 0.6, "x1": 50, "y1": 1.8, "rgb": [90, 165, 240], "r": 0.6},
                                 {"t": "ellipse", "x0": 15.5, "y0": 6, "x1": 20.5, "y1": 11, "rgb": [170, 172, 178], "width": 0.5},
                                 {"t": "text", "text": "✣", "x": 40, "y": 7.5, "h": 5, "rgb": [170, 172, 178]},
                                 {"t": "text", "text": "•   •   •", "x": 40, "y": 15, "h": 3, "rgb": [120, 122, 128]},
                                 {"t": "text", "text": "•  ≈  ThinQ", "x": 62, "y": 15, "h": 3, "rgb": [150, 152, 158]}]}},
    "decals": [{"name": "Logo", "kind": "lg_logo", "facing": "cyl", "c": [0, 0], "r": LOGO_R, "center": [0, LOGO_Y, LOGO_R], "size": [26, 9]},
               {"name": "ButtonPrint", "kind": "buttons", "facing": "+y", "center": [0, TOP_IN + 0.05, 91.5], "size": [80, 26]}],
    "photos": {"init": {"front": [0, 8], "top": [0, 88]}, "el_range": {"top": [70, 89.5], "front": [4, 14]}, "az_range": {"front": [-15, 15], "top": [-0.5, 0.5]}, "dist_range": {"top": [4250, 4350]}, "mask_threshold": 249,
               "note": "정면 m01(윗면이 보여 고도 4° 이상), 위 m08. 윗면 그릴(plan)은 상자 근사가 원 밖으로 나가 맞추기에서 뺌(no_fit). 위 사진은 원 실루엣이라 거리·방위가 안 정해져 방위 0, 거리 약 4.3 m(사진 그릴 끝 0.889·현 0.67 R 이 그릴 103·현 78 과 맞는 원근)로 묶음"},
    "render": RENDER,
    "qa": {"dims": [{"output": OID, "item": "폭 W", "official": 250, "parts": "all", "axis": "x", "source": "사양표 250 x 360 x 250"},
                    {"output": OID, "item": "높이 H", "official": 360, "parts": "all", "axis": "y", "source": "사양표·설명서 제품 규격"},
                    {"output": OID, "item": "깊이 D", "official": 250, "parts": "all", "axis": "z", "source": "사양표 250 x 360 x 250"}],
           "floor_parts": ["Foot"]},
    "installation": {"test_base": TEST_BASE},
    "appearance": {"rubric": RUBRIC, "rubric_meaning": RUBRIC_MEANING, "common": {
        "silhouette": [23, "XOR 정면 3.9 %·위 4.4 %. 위가 좁은 원뿔대(250→215)·아래 둥근 부분·바닥 받침 비례 맞음. 사진 아래 모서리가 조금 더 각짐"],
        "parts": [18, "바닥 받침·원뿔 몸체·윗면 테·흰 살 그릴(앞쪽 현으로 자름) 있음. 조립 액세서리(테이블·스트랩)는 범위 밖"],
        "color": [18, "흰 몸체 밝기 사진과 비슷. 사진은 앞 가운데 구멍만 어둡게 보이고 렌더는 구멍 밝기가 고름"],
        "print": [13, "흡입 구멍 격자(줄 안 13.7·줄 사이 3.7 mm)·이음선, 윗면 살 무늬, LG 로고, 버튼 인쇄·파란 표시등(단순화)"],
        "details": [9, "윗면 테·바닥 받침 틈·아래 둥근 부분 있음. 그릴 살 높낮이는 텍스처"],
        "shading": [9, "흰 배경 스튜디오 조명과 비슷"]},
        "by_sku": {}, "per_sku_note": {}},
    "package": PACKAGE,
    "index_entry": {},
    "texts": {
        "shared_geometry": "위가 좁은 원뿔대 몸체(아래 250 → 위 215, 아래 끝 둥글게 들어감), 아래 절반 흡입 구멍, 윗면 흰 살 그릴(앞쪽 현으로 자름)과 앞 띠 버튼 인쇄. 구멍·살 무늬는 회색조 텍스처 × 흰색",
        "grouping_evidence": "SKU 1개 그룹. 사양표 250 x 360 x 250·2.8 kg",
        "origin": "원점 = bbox 바닥 가운데 = 원통 축 바닥(바닥 받침 밑면 y=0)",
        "coord_note_md": "- 움직이는 부스터가 없어 높이는 360 mm 하나입니다.\n- 테이블·스트랩·멀티 홀더(조립 액세서리)는 GLB 에 없습니다.\n",
        "color_note": "variant 재질 `AS076MWHC.AKOR__body`, `__body_grille`, `__top_slats`(화이트)",
        "install_note": "바닥형: 벽면에서 1 m 이상(설명서 p16, 미만이면 '확인 필요'), 놓을 자리 250 × 250, 위 공간 360(미만 부적합)",
        "decide_md": "- 테이블 액세서리를 끼운 모습이 필요하면 따로 만들어야 합니다(지금은 본체만, 테이블 치수는 공식 자료에 없음).\n- 벽 1 m 간격을 배치 경고로 쓸지(설명서 문구는 성능 권장).\n",
        "test_md": "1. 샘플 집 바닥에 AS076MWHC 를 놓고 크기 0.250×0.360×0.250 m, 바닥 받침만 바닥에 닿는지, LG 로고·버튼 띠가 방 쪽(+Z)인지 봅니다.\n2. 벽에서 1 m 안쪽으로 옮겨 경고(확인 필요)가 나오는지 봅니다(앱이 규칙을 쓰는 경우).\n",
        "not_verified_md": "- 앱 편집기 배치·새로고침 유지 (편집기 배치는 추가 설치가 필요해 하지 않음)\n- 웹 조명에서의 흰색 밝기 (Blender 렌더로만 비교)\n- 테이블·스트랩 액세서리, 뒷면 전원 단자\n"},
}
write(FAM, spec, cfg)
print("TILE_W", TILE_W, "LOGO_R", LOGO_R, "grille pts", len(gpts))
