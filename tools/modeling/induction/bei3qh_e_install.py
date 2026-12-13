"""BEI3QH-E (BEI3QEBLOE · BEI3QMBLOE · BEI3HRBLE · BEI3HSBLE) 공식 출처와 SKU별 설치 규칙 JSON을 만든다.

사용: python tools/modeling/induction/bei3qh_e_install.py
(bei3qk_oe_install.py 를 복사해 SKU·적용 칸·575×515 값·케이스 모델(AA)만 바꿨다. 설명서는 이 SKU 들의 M1 = MFL71922911,
 BEI3QEBL**·BEI3QMBL**·BEI3QRBL** 칸과 BEI3H****(BEI3HK*** 제외) 칸. 두 칸의 외형·매입·타공·설치 간격·케이스 값이 같다)
출력: models/lg/induction/BEI3QH-E/references/sources.json
      models/lg/induction/BEI3QH-E/metadata/installation/<SKU>.json

값은 아래 출처 문구를 그대로 옮긴 것이다. 추정·유사 모델 수치·임의 여유를 넣지 않는다.
도면에서 읽은 값은 basis="figure"로, 의미나 기준면이 분명하지 않은 값은 status="확인 필요"로 남긴다.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FAM = ROOT / "models" / "lg" / "induction" / "BEI3QH-E"
CHECKED = "2026-12-02"
PDP_FETCHED = "2026-11-30"
FIG_NOTE = ("M1 그림 t_00184035_r2 의 글자는 윤곽선(path)이라 텍스트로 읽지 못했다(2026-12-02 웹에서 읽기만 함, 파일 저장 안 함). "
            "BEI3AN 설명서(MFL71922909) 그림 t_00139383_r12(_local 보관)와 대조해 파일 크기(약 625k·558k자 / 625,222·558,377 바이트), "
            "installation2 번호 원 위치(약 54,74 · 161,52), installation3 viewBox(93.6×99.9)·번호 원 위치(약 28.5,63.1 · 84.9,53.7)가 같아 "
            "같은 그림으로 보고 그 판독값을 옮겼다")
MANUAL = "http://gscs-manual.lge.com/CVZ/MFL71922911/ko-kr/main.html"
SKUS = {
    "BEI3QEBLOE": {"full": "BEI3QEBLOE.AKOR", "col": "BEI3QEBL**", "url": "https://www.lge.co.kr/product/electric-ranges/bei3qebloe?modelId=MD10630843&pdpType=PURCHASE"},
    "BEI3QMBLOE": {"full": "BEI3QMBLOE.AKOR", "col": "BEI3QMBL**", "url": "https://www.lge.co.kr/product/electric-ranges/bei3qmbloe?modelId=MD10630844&pdpType=PURCHASE"},
    "BEI3HRBLE": {"full": "BEI3HRBLE.AKOR", "col": "BEI3H****(BEI3HK*** 제외)", "url": "https://www.lge.co.kr/product/electric-ranges/bei3hrble?modelId=MD10666831&pdpType=PURCHASE"},
    "BEI3HSBLE": {"full": "BEI3HSBLE.AKOR", "col": "BEI3H****(BEI3HK*** 제외)", "url": "https://www.lge.co.kr/product/electric-ranges/bei3hsble?modelId=MD10666826&pdpType=PURCHASE"},
}

SOURCES = {
    "PDP": {"kind": "제품 상세 사양표", "publisher": "LG전자 LGE.COM", "checked_at": PDP_FETCHED, "local_copy": "_local/lge/html/<sku>.html (2026-12-02 다시 읽음)",
            "urls": {s: v["url"] for s, v in SKUS.items()},
            "fields": ["크기/무게 > 제품 크기 (WXHXD,mm) = 575 x 59 x 515",
                       "크기/무게 > 싱크대 타공치수 (W X H X D)(mm) = 560 x 65 x 480",
                       "고지정보 > 정격전압 = 220V / 60Hz", "고지정보 > 소비전력 (W) = 3,400"],
            "applies_to": list(SKUS)},
    "M1": {"kind": "제품 사용설명서 (온라인, 한글)", "publisher": "LG전자 고객지원", "document": "MFL71922911",
           "manual_code": "OLM", "date": "2026.07.03", "checked_at": CHECKED, "url": MANUAL,
           "listed_for": list(SKUS),
           "list_api": "https://www.lge.co.kr/support/manuals/searchManualDriverList.lgajax?modelCode=<SKU>&type=manual",
           "applies_pattern": "BEI3QEBL**·BEI3QMBL**·BEI3QRBL** 칸(QE·QM)과 BEI3H****(BEI3HK*** 제외) 칸(HR·HS). 규격표(#topic_35)는 두 칸이 따로 있으나 외형·매입·타공·최대 소비 전력이 같고 좌측 버너 터보만 다르다. 설치 표(#topic_9) b·c 는 BEI3QE/QM/QR·BEI3H****(HK 제외) 한 칸, d·e 는 BEI3Q*****·BEI3H**** 한 칸. 케이스 목록(#topic_11·#topic_12)도 한 칸. 같은 설명서의 BEI3QK****·BEI3HK*** 칸(580×520, 케이스 AD)은 쓰지 않음",
           "local_copy": "_local/lge/manuals/MFL71922911/topics/topic_N.html",
           "topics": {
               "topic_9": {"title": "전기레인지 설치하기", "topic_id": "t_00184035_r2",
                           "figures": ["res/fig/t_00184035_r2/installation1.svg", "res/fig/t_00184035_r2/installation2.svg",
                                       "res/fig/t_00184035_r2/installation3.svg", "res/fig/t_00184035_r2/installation4.png"],
                           "figure_note": FIG_NOTE},
               "topic_35": {"title": "제품 규격 정보", "topic_id": "t_00184043_r2"},
               "topic_11": {"title": "프리스탠딩 케이스 설치하기", "topic_id": "t_00184036_r3"},
               "topic_12": {"title": "케이스 부속품", "topic_id": "t_00184037_r2"},
               "topic_18": {"title": "전기레인지 (각 부 명칭 및 기능)", "topic_id": "t_00184038_r3"},
               "topic_8": {"title": "설치할 때 알아두기", "topic_id": "t_00045772_r4"},
               "topic_2": {"title": "제품을 설치할 때", "topic_id": "t_00152691_r4"},
               "topic_10": {"title": "접지할 때 알아두기", "topic_id": "t_00046318_r3"}},
           "page_note": "온라인 설명서라 쪽 번호가 없다. 위치는 topic 주소(#topic_N)와 그림 파일명으로 남긴다."},
    "G1": {"kind": "전기레인지 설치 가이드 (공통)", "publisher": "LG전자 LGE.COM", "checked_at": CHECKED,
           "url": "https://www.lge.co.kr/story/user-guide/electric-ranges-install-guide",
           "applies_pattern": "'빌트인 (화이트 상판)' 항목은 BEI3W*** · BEF3W*** 로 적혀 있다",
           "checked_at_note": "BEI3AN-E 작업(2026-11-30) 때 확인한 내용. 이번에 다시 받지 않았다",
           "applicability": "확인 필요 — 모델 표기가 BEI3QE·QM·HR·HS 와 글자 그대로 맞지 않는다. 그래서 설치 규칙으로 쓰지 않고 대조용으로만 남긴다."},
}


def v(value, source, locator, basis="text", status="공식", unit="mm", raw=None, ref=None, note=None):
    d = {"value": value, "unit": unit, "raw": raw, "source": source, "locator": locator, "basis": basis, "status": status}
    if ref:
        d["reference_surface"] = ref
    if note:
        d["note"] = note
    return d


def unknown(reason):
    return {"value": None, "status": "확인 필요", "reason": reason}


def rules(sku):
    return {
        "sku": sku,
        "full_code": SKUS[sku]["full"],
        "family_id": "BEI3QH-E",
        "checked_at": CHECKED,
        "sources": ["PDP", "M1", "G1"],
        "notice": "공식 출처 값만 담았다. 화면 배치용 추정값은 이 파일에 넣지 않는다. 앱 판정 결과는 최종 설치 승인이 아니다.",
        "product_envelope": {
            "width": v(575, "PDP+M1", f"PDP 사양표 575 x 59 x 515; M1 #topic_35 '제품: 575 (W) × 515 (D) × 59 (H)' ({SKUS[sku]['col']} 칸); M1 #topic_9 표 c 575 mm", raw="575 (W)"),
            "depth": v(515, "PDP+M1", "M1 #topic_35; M1 #topic_9 표 b 515 mm (BEI3QEBL**·QMBL**·QRBL**·BEI3H****(BEI3HK*** 제외) 칸)", raw="515 (D)"),
            "height": v(59, "PDP+M1", "M1 #topic_35; M1 #topic_9 표 a 59 mm", raw="59 (H)",
                        ref="유리 상판 윗면 ~ 본체 바닥 (그림 ①)"),
            "order_original": "사양표 W x H x D, 설명서 W × D × H",
            "embedded_body": {
                "width": v(550, "M1", "#topic_35 '제품 매입 치수: 550 (W) × 470 (D) × 55 (H)'"),
                "depth": v(470, "M1", "#topic_35"),
                "height": v(55, "M1", "#topic_35; #topic_9 'a 59 mm (제품 매립 깊이 : 55 mm)'",
                            ref="상판 윗면(조리대 접촉면) ~ 본체 바닥"),
            },
            "above_counter_height": {"value": 4, "unit": "mm", "basis": "derived", "status": "공식값 계산",
                                     "formula": "height 59 − 매립 깊이 55", "note": "배치 기준점 확인용. 설치 판정 규칙이 아니다."},
        },
        "countertop_cutout": {
            "config": "built_in",
            "width": v(560, "PDP+M1", "PDP 사양표 '싱크대 타공치수'; M1 #topic_35 '매입절취 : 560 (W)'; M1 그림 t_00184035_r2/installation1.svg"),
            "depth": v(480, "PDP+M1", "PDP 사양표; M1 #topic_35 '480 (D)'; M1 그림 t_00184035_r2/installation1.svg"),
            "required_depth_below_top": v(65, "PDP+M1", "PDP 사양표 'H 65'; M1 #topic_35 '65 (H)'; M1 #topic_9 'e 65 mm', 그림 t_00184035_r2/installation2.svg ⑤",
                                          ref="상판 윗면 ~ 받침판 윗면 (그림 installation2 ⑤)", raw="65 (H), e 65 mm"),
            "tolerance": unknown("설명서·사양표에 타공 허용 범위가 없다"),
            "corner_radius": unknown("설명서·사양표에 코너 반경이 없다"),
            "countertop_thickness_min": v(25, "M1", "그림 t_00184035_r2/installation2.svg '최소 25'", basis="figure",
                                          ref="상판 두께 (그림 단면)", note="도면에서 읽은 값. " + FIG_NOTE),
            "front_edge_min": v(40, "M1", "그림 t_00184035_r2/installation1.svg '최소 40'", basis="figure", status="확인 필요",
                                ref="상판 앞 끝 ~ 타공 앞 끝으로 보이나 글로 적힌 설명이 없다"),
            "countertop_material": {"text": "내열온도 100 ℃ 이상, 열경화성 수지 화장판 또는 동등 이상", "source": "M1", "locator": "#topic_9", "status": "공식"},
        },
        "under_space": {
            "product_bottom_to_support_min": v(10, "M1", "#topic_9 'd 10 mm', 그림 t_00184035_r2/installation2.svg ④", ref="제품 바닥 ~ 받침판 윗면",
                                               raw="d 10 mm"),
            "support_board_thickness_min": v(5, "M1", "#topic_9 '최소 5 mm 이상인 받침판'; 그림 t_00184035_r2/installation2.svg 아래 '최소 5'"),
            "counter_underside_gap_min": v(5, "M1", "그림 t_00184035_r2/installation2.svg 위쪽 '최소 5'", basis="figure", status="확인 필요",
                                           ref="상판 아랫면 ~ 앞판(하부장 문·띠) 윗면으로 보인다. 글 설명 없음"),
            "body_must_not_touch_support": {"text": "제품 몸통이 받침판에 닿으면 안 된다 (금지 그림)", "source": "M1", "locator": "그림 t_00184035_r2/installation2.svg 확대 원", "status": "공식"},
            "with_oven_below": v(10, "M1", "#topic_9 '아래쪽에 오븐이 설치되어 있는 경우 오븐의 윗면과 최소 d mm 이상'",
                                 ref="제품 바닥 ~ 오븐 윗면"),
            "with_dishwasher_below": v(20, "M1", "#topic_9 '식기세척기 상단에 제품 설치 시, 반드시 d를 20 mm 이상'",
                                       ref="제품 바닥 ~ 아래 면(d와 같은 기준)",
                                       note="식기세척기 조합은 이 조건으로 공식 언급이 있다. 식기세척기 모델별 조건은 확인하지 않았다."),
            "with_other_appliance_below": unknown("오븐·식기세척기 말고 다른 제품은 언급이 없다"),
        },
        "clearances": {
            "front_side_back_from_wall_min": v(50, "M1", "#topic_9 '전면, 측면, 후면은 … 벽으로부터 최소 50 mm'; #topic_8; #topic_2 '5 cm 이상'; 그림 t_00184035_r2/installation1 '최소 50'"),
            "hood_above_min": v(600, "M1", "#topic_8·#topic_11 '윗면에 후드를 설치할 경우 600 mm 이상'", ref="제품 윗면 ~ 후드"),
            "figure_min_600_left": v(600, "M1", "그림 t_00184035_r2/installation1.svg 왼쪽 '최소 600'", basis="figure", status="확인 필요",
                                     ref="그림에서 무엇과 무엇 사이인지 글 설명이 없다. 규칙으로 쓰지 않는다"),
        },
        "ventilation": {
            "text": "전면·측면·후면 50 mm 이상은 공기 순환과 과열 방지를 위한 것", "source": "M1", "locator": "#topic_9",
            "opening_area": unknown("하부장 통풍구 크기·위치 수치가 없다 (그림 t_00184035_r2/installation1의 화살표만 있음)"),
        },
        "power": {
            "rated_voltage": {"value": "220 V ~ 60 Hz", "source": "PDP+M1", "locator": "M1 #topic_35; PDP 고지정보", "status": "공식"},
            "max_power_w": {"value": 3400, "source": "PDP+M1", "locator": "M1 #topic_35 '최대 소비 전력 3400 W'", "status": "공식"},
            "connection": {"value": "플러그", "source": "M1", "locator": "#topic_9 '플러그 전원을 연결하세요'", "status": "공식"},
            "grounding": {"value": "반드시 접지", "source": "M1", "locator": "#topic_2; #topic_10", "status": "공식"},
            "dedicated_outlet": {"value": "AC 220 V / 16 A 전용 콘센트, 다른 가전 같이 연결 금지", "source": "M1", "locator": "#topic_10", "status": "공식"},
            "circuit_breaker": unknown("차단기 용량 수치가 설명서에 없다 (콘센트 16 A 전용만 적힘)"),
            "outlet_position": unknown("콘센트 위치 수치가 없다"),
        },
        "fixing": {"text": "유리 상판 아래 쿠션이 싱크대와 밀착되도록 고정", "source": "M1", "locator": "#topic_9 '세라믹 유리 상판 하단 부에 붙어있는 쿠션이 싱크대와 밀착되도록'; 그림 t_00184035_r2/installation3.svg", "status": "공식",
                   "clips_or_screws": unknown("고정 부품 수치가 없다")},
        "case_configs": {
            "built_in": {"status": "공식", "uses": ["countertop_cutout", "under_space", "clearances"]},
            "built_in_case": {
                "status": "확인 필요",
                "rule_text": {"text": "공간이 부족하면 빌트인 케이스로 확보. 제품과 하단 d 이상, 케이스 윗면과 설치장 하단 e 이상",
                              "source": "M1", "locator": "#topic_9"},
                "models": {
                    "HZ6020AA": {"manual_raw": "57.9 X 51.9 X 2.35 (가로 X 세로 X 높이)", "manual_unit": None,
                                 "guide_raw": None, "source": "M1 #topic_12"},
                    "HZ6060AA": {"manual_raw": "57.9 X 51.9 X 6.5 (가로 X 세로 X 높이)", "manual_unit": None,
                                 "guide_raw": None, "source": "M1 #topic_12"},
                },
                "guide_cutout_raw": None,
                "conflicts": ["설명서 케이스 치수에 단위가 없다 (cm로 보면 575×515 제품보다 4 mm 큼)",
                              "G1 가이드의 AA 케이스 값은 이번에 확인하지 않았다 (G1 은 AD 케이스·BEI3W*** 표기만 확인됨)",
                              "가이드 모델 표기 BEI3W*** 가 BEI3QE·QM·HR·HS 와 글자 그대로 맞지 않는다"],
                "purchase": "가이드(AD 케이스 기준): 빌트인 케이스는 전문 설치 부품이라 따로 살 수 없음. AA 케이스는 확인 안 함",
            },
            "freestanding_case": {
                "status": "공식",
                "models": {"HZ6085AA": {"height_mm": 85, "raw": "HZ6085AA(실버) - 85 mm (BEI3QEBL**, BEI3QMBL**, BEI3QRBL**, BEI3HSBLE, BEI3HRBLE 모델에 한함)"},
                           "HZ6150AA": {"height_mm": 150, "raw": "HZ6150AA(실버) - 150 mm (BEI3QEBL**, BEI3QMBL**, BEI3QRBL**, BEI3HSBLE, BEI3HRBLE 모델에 한함)",
                                        "leveling_foot_mm": 10}},
                "source": "M1", "locator": "#topic_11; #topic_12",
                "cutout": "필요 없음 (G1)",
                "clearances": {"hood_above_min": 600, "side_back_min": 50},
                "note": "프리스탠딩 케이스는 빌트인 설치에는 쓰지 않는다 (#topic_11)",
                "case_outer_raw": {"HZ6085AA": "57.9 X 51.9 X 8.5", "HZ6150AA": "57.9 X 51.9 X 15"},
                "other_size_models": "HZ6085AD·HZ6150AD 는 BEI3QK****·BEI3HK***(580×520) 전용 (#topic_11)",
            },
        },
        "required_for_fit_verdict": ["countertop_cutout.width", "countertop_cutout.depth", "countertop_cutout.required_depth_below_top",
                                     "under_space.product_bottom_to_support_min", "clearances.front_side_back_from_wall_min"],
        "missing_for_fit_verdict": ["countertop_cutout.tolerance", "countertop_cutout.corner_radius"],
        "verdict_policy": "필수값이 모두 공식이면 '적합 후보'까지만 표시한다. 허용 범위가 없으므로 타공 치수는 공식값과 같거나 크다/작다만 비교하고, 최종 승인은 현장 기사 확인으로 남긴다.",
    }


def main():
    (FAM / "references").mkdir(parents=True, exist_ok=True)
    (FAM / "metadata" / "installation").mkdir(parents=True, exist_ok=True)
    (FAM / "references" / "sources.json").write_text(json.dumps(SOURCES, ensure_ascii=False, indent=1), encoding="utf-8")
    for sku in SKUS:
        (FAM / "metadata" / "installation" / f"{sku}.json").write_text(json.dumps(rules(sku), ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", len(SKUS), "installation files")


if __name__ == "__main__":
    main()
