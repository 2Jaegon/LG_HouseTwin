"""그룹 9 AERO-TOWER (퓨리케어 오브제컬렉션 에어로타워 Hit 온풍 겸용: FS065PSKA) 설정 생성.

사용: python tools/modeling/air-purifier/families/aero_tower.py
공식값: 사양표 265 x 1,120 x 265 mm, 설명서 제품 규격 '외형치수 (a x b x c) 265 mm x 265 mm x 1120 mm' (FS065PSKA OWM p45, 그림에 세이프 플레이트 없음),
        설명서 설치 장소 '벽면에서 1m 이상'(p17 그림·p16), '안전을 위해 세이프 플레이트(안전 받침대)를 반드시 장착하세요'(p6·p18).
→ GLB 는 세이프 플레이트를 끼운 설치 모습. 본체 265 x 1120 은 공식, 플레이트 지름·두께와 본체가 올라가는 높이는 사진 추정(공식 자료에 없음:
  제품 페이지 액세서리 '세이프 플레이트 O' 만 있음).
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_common import PACKAGE, RENDER, RUBRIC, RUBRIC_MEANING, TEST_BASE, rev, sku_rows, tg, weights, write  # noqa: E402

FAM = "AERO-TOWER"
OID = "AERO-TOWER-floor"
R = 132.5          # 본체 지름 265 / 2 (공식, 세로 살 아래 가장 넓은 곳)
H_BODY = 1120.0    # 본체 높이 (공식, 플레이트 제외)
# 사진 추정(mm): m01 정면, 본체 가장 넓은 줄 298 px = 265
RAISE = 20.0                # 플레이트 위로 본체가 올라간 높이(본체 밑면 y)
H = RAISE + H_BODY          # GLB 높이(추정 포함)
PLATE_R = 177.0             # 세이프 플레이트: 399 px / 298 px × 265
PLATE_EDGE = 3.0            # 플레이트 가장자리 두께(위가 가운데로 올라가는 낮은 원뿔)
PLATE_IN = 137.0            # 플레이트 안쪽 밝은 고리 바깥
RING_IN = 118.0
DARK = (0.0, 14.0)          # 본체 아래 진회색 고리(본체 기준 높이)
DARK_R = 121.0
WIDE_YB = 19.0              # 세로 살 아래 가장 넓은 곳(본체 기준)
SLAT_TOP = 335.0            # 세로 살 위 끝 = 베이지 위 몸체 시작(본체 기준)
R_TOP = 71.0                # 꼭대기 반지름: 정면 위/아래 폭 비 0.53, 설명서 그림 0.56
SLOT_W = 34.0               # 앞뒤로 뚫린 홈 폭
SLOT_BOT = 458.0            # 홈 아래 끝(U 바닥, 본체 기준)
PILL = (346.0, 489.0)       # 진한 베이지 조작부 타원(본체 기준 y), 반폭 28
PILL_HW = 28.0
RING_C, RING_D = 388.0, 45.0  # 파란 표시 링 가운데 높이·지름
LOGO_YB = 435.0
CAP = 2.5                   # 날개 끝 진한 베이지 테 두께


def r_at(yb):  # 본체 원뿔 반지름 (본체 기준 높이)
    return R + (R_TOP - R) * (yb - WIDE_YB) / (H_BODY - WIDE_YB)


Y = lambda yb: RAISE + yb  # noqa: E731  본체 기준 → GLB y
parts = [
    rev("Plate", [(0, 0), (PLATE_R - 2, 0, 1), (PLATE_R, 1.5), (PLATE_R - 4, PLATE_EDGE, 1), (PLATE_IN, RAISE - 6), (0, RAISE - 6)]),
    rev("PlateRing", [(RING_IN, RAISE - 7), (PLATE_IN, RAISE - 7), (PLATE_IN, RAISE - 0.5, 0.5), (RING_IN, RAISE - 0.5)]),
    rev("BaseRing", [(0, Y(DARK[0])), (DARK_R - 2, Y(DARK[0]), 1), (DARK_R, Y(DARK[1])), (0, Y(DARK[1]))]),
    rev("Lower", [(0, Y(DARK[1] - 2)), (DARK_R + 2, Y(DARK[1] - 2)), (R, Y(WIDE_YB) - 3, 3), (R, Y(WIDE_YB)), (r_at(SLAT_TOP), Y(SLAT_TOP)), (0, Y(SLAT_TOP))]),
    rev("Upper", [(0, Y(SLAT_TOP)), (r_at(SLAT_TOP), Y(SLAT_TOP)), (R_TOP + 0.15, H - CAP), (0, H - CAP)]),
    rev("TopCap", [(0, H - CAP), (R_TOP + 0.15, H - CAP), (R_TOP, H, 1.5), (0, H)]),  # 날개 끝 진한 베이지 테(m01 위 끝 가는 띠)
    {"name": "SlotCut", "comp": "Upper", "type": "box", "op": "cut", "target": "Upper",
     "x": [-SLOT_W / 2, SLOT_W / 2], "y": [Y(SLOT_BOT + SLOT_W / 2), H + 2], "z": [-200, 200]},
    {"name": "CapSlot", "comp": "TopCap", "type": "box", "op": "cut", "target": "TopCap",
     "x": [-SLOT_W / 2, SLOT_W / 2], "y": [H - CAP - 1, H + 2], "z": [-200, 200]},
    {"name": "SlotRound", "comp": "Upper", "type": "cyl", "op": "cut", "target": "Upper", "axis": "z", "c": [0, Y(SLOT_BOT + SLOT_W / 2)], "r": SLOT_W / 2, "range": [-200, 200]},
]
MANUAL_URL = [m["url"] for m in tg(FAM)["skus"][0]["manuals"] if m["code"] == "OWM"][0]
N_SLAT = 111
R_LOW = r_at((WIDE_YB + SLAT_TOP) / 2)
SLAT_TILE = round(2 * math.pi * R_LOW / N_SLAT * 4, 4)
R_UP = r_at(RING_C)                       # 위 몸체 UV 기준 반지름(조작부 높이에서 실제 길이와 같음)
UP_W = round(2 * math.pi * R_UP, 3)       # 한 바퀴 = 텍스처 한 장
UP_H = H_BODY - SLAT_TOP
CX = UP_W / 2                             # 앞(+z) = 텍스처 가운데
ty = lambda yb: round(H_BODY - yb, 3)     # noqa: E731  텍스처 y = 위에서 mm

estimates = [
    {"item": f"세이프 플레이트 지름 {2 * PLATE_R:g}, 가장자리 두께 {PLATE_EDGE:g} → 안쪽 {RAISE - 6:g} 로 올라가는 낮은 원뿔, 안쪽 밝은 고리 {RING_IN:g}~{PLATE_IN:g}", "basis": "m01 정면 플레이트 399 px / 본체 298 px, m01·m06 확대(밝은 고리·베이지 플레이트). 공식 치수 없음", "estimated": True},
    {"item": f"본체가 플레이트 위로 올라간 높이 {RAISE:g} → GLB 높이 {H:g}", "basis": "m01 가운데 세로줄: 본체 아래 진회색 고리 앞끝(1390 px)이 플레이트 윗면 높이라면 올 자리(약 1412 px)보다 약 22 px 위. 공식 설치 높이 없음", "estimated": True},
    {"item": f"본체: 아래 진회색 고리 반지름 {DARK_R:g}·높이 {DARK[1]:g}, 세로 살 아래 끝 {WIDE_YB:g} 에서 가장 넓고(265) 위로 곧게 좁아져 꼭대기 반지름 {R_TOP:g}, 세로 살 위 끝 {SLAT_TOP:g}", "basis": "m01 줄별 폭이 꼭대기 158 px → 아래 298 px 로 곧게 늘어남, 살 시작 978 px, 설명서 p45 그림 위/아래 폭 0.56", "estimated": True},
    {"item": f"앞뒤로 뚫린 홈 폭 {SLOT_W:g}, 아래 끝(U) 본체 높이 {SLOT_BOT:g}", "basis": "m01 홈 729~767 px, 아래 끝 835 px", "estimated": True},
    {"item": f"진한 베이지 조작부(반폭 {PILL_HW:g}, 높이 {PILL[0]:g}~{PILL[1]:g}), 파란 표시 링 지름 {RING_D:g}(가운데 {RING_C:g}), LG 로고 {LOGO_YB:g}", "basis": "m01 716~781 px·아래 끝 965 px, 링 892~942 px, m05 확대", "estimated": True},
    {"item": f"세로 살 둘레 {N_SLAT} 개(아래로 갈수록 간격이 넓어짐), 어두운 틈 약 45 %", "basis": "m01 줄 1050·1250 에서 간격 7.5·8.1 px, 폭 265·286 px(둘레 개수 같음)", "estimated": True},
]

spec = {"family_id": FAM, "note": "좌표 = 최종 GLB mm (x 오른쪽, y 위·바닥 0, z 앞+), 원점 = bbox 바닥 가운데(원통 축)",
        "outputs": {OID: {
            "install": "floor", "bbox_mm": {"w": 2 * PLATE_R, "h": H, "d": 2 * PLATE_R}, "mesh_surface_deviation_mm": 0.02,
            "bbox_basis": f"세이프 플레이트를 끼운 설치 모습. 본체 265 x 1120 x 265 = 사양표·설명서, 폭·깊이 {2 * PLATE_R:g} = 플레이트(추정), 높이 {H:g} = 본체 + 플레이트 위 {RAISE:g}(추정)",
            "bbox_wd_estimated": f"세이프 플레이트 지름 {2 * PLATE_R:g} 은 m01 사진 비 추정(공식 치수 없음). 공식 265 는 본체 지름",
            "bbox_h_estimated": True,
            "official": {"body_mm": {"w": 265, "h": 1120, "d": 265, "source": "제품 페이지 사양표 '제품 크기 (WxHxD, mm)' 265 x 1,120 x 265 (2026-12-07)"},
                         "manual_dims": "설명서 제품 규격 '외형치수 (a x b x c) 265 mm x 265 mm x 1120 mm' (FS065PSKA_OWM_20250110.pdf p45, 그림에 세이프 플레이트 없음)",
                         "booster_on_h_mm": None, "weight_kg": weights(FAM),
                         "plate_note": "세이프 플레이트(안전 받침대)는 기본 부속품이며 '반드시 장착'(설명서 p6·p15·p17~18). 제품 페이지 액세서리 '세이프 플레이트 O', 치수는 공식 자료에 없음",
                         "install": {"kind": "floor", "wall_min_mm": 1000, "text": "벽면에서 1m 이상 간격을 유지하여 설치하세요 (온풍 겸용: 가연성 소재는 공기 배출구에서 최소 1m 이상, p6)",
                                     "source": {"manual": "FS065PSKA_OWM_20250110.pdf p16·p17", "url": MANUAL_URL}}},
            "user_parameters": [["dia", 265, "사양표 폭·깊이(본체)"], ["height", 1120, "사양표 높이(본체)"]],
            "estimates": estimates, "parts": parts}}}

views = {"FS065PSKA": {"front": "m01"}}
SK = [s["sku"] for s in tg(FAM)["skus"]]
beige = {"rgb": [230, 222, 211], "rough": 0.45}
slat = {"rgb": [204, 191, 175], "rough": 0.5}
cfg = {
    "family_id": FAM, "note": "공기청정기 공용 스크립트가 읽는 설정. 생성: tools/modeling/air-purifier/families/aero_tower.py",
    "outputs": [{"id": OID, "install": "floor", "skus": SK}],
    "skus": sku_rows(FAM, views),
    "materials": {
        "base": {"ap_plate": {"rgb": [196, 185, 168], "rough": 0.55}, "ap_plate_ring": {"rgb": [224, 223, 219], "rough": 0.45},
                 "ap_base_dark": {"rgb": [46, 43, 41], "rough": 0.5}, "ap_trim": {"rgb": [176, 164, 148], "rough": 0.45}},
        "roles": {"upper": {s: dict(beige, tex="upper") for s in SK}, "body_slat": {s: dict(slat, tex="slats") for s in SK}},
        "parts": {"Plate": "ap_plate", "PlateRing": "ap_plate_ring", "BaseRing": "ap_base_dark", "Lower": "@body_slat", "Upper": "@upper", "TopCap": "ap_trim"},
        "uv": {"Lower": {"map": "cyl", "tile_mm": [SLAT_TILE, 20], "r": R_LOW, "y0": RAISE},
               "Upper": {"map": "cyl", "tile_mm": [UP_W, UP_H], "r": R_UP, "y0": Y(SLAT_TOP), "u0": -UP_W / 2}},
        "color_basis": "사양표 색상 '카밍 베이지'. 사진 위 몸체 235/227/216, 세로 살 밝은 부분 210/197/181·틈 약 30, 플레이트 194/183/166, 조작부 180/167/149 에 렌더 밝기를 맞춘 값이며 공식 색상값이 아님"},
    "decal_kinds": {
        "slats": {"size_mm": [SLAT_TILE, 20], "px_per_mm": 20, "bg": [255, 255, 255],
                  "basis": f"m01 세로 살: 둘레 {N_SLAT} 개, 어두운 틈 약 50 %(렌더 평균 밝기를 사진 약 135 에 맞춤, 틈 사진 약 30). UV 가 각도 기준이라 원뿔 아래로 갈수록 간격이 넓어짐(사진과 같음)",
                  "elements": [{"t": "stripes", "x0": 0, "y0": 0, "x1": SLAT_TILE, "y1": 20, "pitch": SLAT_TILE / 4, "w": SLAT_TILE / 4 * 0.5, "dir": "v", "rgb": [36, 32, 30]}]},
        "upper": {"size_mm": [UP_W, UP_H], "px_per_mm": 3, "bg": [255, 255, 255],
                  "basis": "위 몸체 한 바퀴 텍스처(가운데 = 앞): 진한 베이지 조작부(곱해서 사진 151/137/117 에 맞춤), 파란 표시 링, 숫자, 초록 점, LG 로고 (m01·m05, 단순화)",
                  "elements": [{"t": "rect", "x0": CX - PILL_HW, "y0": ty(PILL[1]), "x1": CX + PILL_HW, "y1": ty(PILL[0]), "rgb": [180, 170, 156], "r": PILL_HW - 0.5},
                               {"t": "ellipse", "x0": CX - RING_D / 2, "y0": ty(RING_C) - RING_D / 2, "x1": CX + RING_D / 2, "y1": ty(RING_C) + RING_D / 2, "rgb": [95, 160, 250], "width": 2.4},
                               {"t": "digits", "text": "13", "x": CX - 2, "y": ty(RING_C), "h": 13, "rgb": [255, 255, 255]},
                               {"t": "ellipse", "x0": CX + 19, "y0": ty(RING_C + RING_D / 2 + 6) - 2, "x1": CX + 23, "y1": ty(RING_C + RING_D / 2 + 6) + 2, "rgb": [110, 230, 110]},
                               {"t": "text", "text": "•  ≈  ◦", "x": CX - 2, "y": ty(RING_C + RING_D / 2 + 6), "h": 3.5, "rgb": [235, 235, 235]},
                               {"t": "lg", "x": CX, "y": ty(LOGO_YB), "h": 9, "rgb": [120, 112, 104]}]}},
    "decals": [],
    "photos": {"init": {"front": [0, 2]}, "el_range": {"front": [-6, 12]}, "az_range": {"front": [-0.5, 0.5]}, "mask_threshold": 246, "cols_bottom_only": True,
               "note": "정면 m01 만 씀(다른 사진은 옆·사선 자세가 정해지지 않음). 홈이 U 바닥까지 하얗게 뚫려 보이고 플레이트는 위에서 보여 카메라 높이가 홈 아래 끝 근처 → 고도 범위에 음수 허용. 홈이 똑바로 뚫려 보여 방위 0 으로 묶음(실루엣은 좌우 대칭이라 방위가 안 정해짐). 홈(cut)은 맞추기 상자에 없어 세로줄은 아래 끝만 맞춤(cols_bottom_only)"},
    "render": RENDER,
    "qa": {"dims": [{"output": OID, "item": "본체 지름 W", "official": 265, "parts": ["Lower"], "axis": "x", "source": "사양표 265 x 1,120 x 265"},
                    {"output": OID, "item": "본체 높이 H", "official": 1120, "parts": ["BaseRing", "Lower", "Upper", "TopCap"], "axis": "y", "source": "사양표·설명서 제품 규격(플레이트 제외)"},
                    {"output": OID, "item": "본체 지름 D", "official": 265, "parts": ["Lower"], "axis": "z", "source": "사양표 265 x 1,120 x 265"}],
           "floor_parts": ["Plate"]},
    "installation": {"test_base": TEST_BASE},
    "appearance": {"rubric": RUBRIC, "rubric_meaning": RUBRIC_MEANING, "common": {
        "silhouette": [23, "XOR 정면 2.6 %. 플레이트·곧은 원뿔 본체·앞뒤로 뚫린 홈(U 바닥)·날개 끝 비례 맞음. 정면 사진 한 장만 비교"],
        "parts": [18, "세이프 플레이트·안쪽 고리·진회색 아래 고리·세로 살 몸체·베이지 위 몸체(두 날개)·날개 끝 테 있음. 세이프 가드(선택)는 없음"],
        "color": [18, "베이지·세로 살·조작부 밝기를 사진에 맞춤(차이 3~13). 홈 안쪽 면이 사진은 진한 베이지, 렌더는 몸체색"],
        "print": [13, "세로 살 줄무늬(둘레 111 개), 조작부 타원·파란 링·숫자·초록 점·LG 로고(단순화). 조작부 아래 이음선은 없음"],
        "details": [9, "U 모양 홈 바닥·날개 끝 테·세로 살 아래 말림·플레이트 가장자리 있음"],
        "shading": [9, "흰 배경 스튜디오 조명과 비슷"]},
        "by_sku": {}, "per_sku_note": {}},
    "package": PACKAGE,
    "index_entry": {},
    "texts": {
        "shared_geometry": "세이프 플레이트(베이지 낮은 원뿔 + 밝은 고리) 위 본체: 진회색 아래 고리, 세로 살 원뿔(아래), 베이지 원뿔(위)이 앞뒤로 뚫린 홈으로 두 날개로 갈라짐, 홈 아래 진한 베이지 조작부(파란 표시 링). 살·조작부 인쇄는 텍스처",
        "grouping_evidence": "SKU 1개 그룹. 사양표 265 x 1,120 x 265·11.1 kg",
        "origin": "원점 = bbox 바닥 가운데 = 세이프 플레이트 밑면 가운데(y=0)",
        "coord_note_md": f"- GLB 는 세이프 플레이트(반드시 장착하는 부속품)를 끼운 모습입니다. 본체 밑면은 y = {RAISE:g} mm(추정), 본체 꼭대기 y = {H:g} mm.\n- 폭·깊이 {2 * PLATE_R:g} 은 플레이트(추정)입니다. 사양표 265 는 본체 지름입니다.\n",
        "color_note": "variant 재질 `FS065PSKA.AKOR__upper`(위 몸체+조작부 텍스처), `__body_slat`(세로 살). 공통: ap_plate(세이프 플레이트), ap_plate_ring(플레이트 안쪽 고리), ap_base_dark(본체 아래 고리), ap_trim(날개 끝 테)",
        "install_note": f"바닥형: 벽면에서 1 m 이상(설명서 p16·p17 그림, 미만이면 '확인 필요'), 온풍 겸용이라 가연성 소재는 배출구에서 1 m 이상(p6). 놓을 자리 {2 * PLATE_R:g} × {2 * PLATE_R:g}(플레이트, 추정), 위 공간 {H:g}(추정 포함, 미만 부적합)",
        "decide_md": f"- 지금 웹에 이 SKU 키가 없습니다(새 키).\n- 세이프 플레이트 지름 {2 * PLATE_R:g}·올라간 높이 {RAISE:g} 는 사진 추정입니다(공식 자료 없음). 놓을 자리·위 공간 계산에 이 값을 쓸지, 본체(265 × 1120)만 쓸지 정해 주세요.\n- 벽 1 m 간격을 배치 경고로 쓸지(설명서 문구는 성능 권장).\n",
        "test_md": f"1. 샘플 집 바닥에 FS065PSKA 를 놓고 크기 {2 * PLATE_R / 1000:.3f}×{H / 1000:.3f}×{2 * PLATE_R / 1000:.3f} m, 플레이트만 바닥에 닿는지, 조작부(파란 링)가 방 쪽(+Z)인지 봅니다.\n2. 벽에서 1 m 안쪽으로 옮겨 경고(확인 필요)가 나오는지 봅니다(앱이 규칙을 쓰는 경우).\n",
        "not_verified_md": "- 앱 편집기 배치·새로고침 유지 (편집기 배치는 추가 설치가 필요해 하지 않음)\n- 웹 조명에서의 베이지 밝기 (Blender 렌더로만 비교)\n- 세이프 가드(뒷면 안전 그릴, 선택 장착), 홈 안쪽 면 색, 뒷면 배출구\n"},
}
write(FAM, spec, cfg)
print("H", H, "SLAT_TILE", SLAT_TILE, "UP_W", UP_W, "R_UP", round(R_UP, 2))
