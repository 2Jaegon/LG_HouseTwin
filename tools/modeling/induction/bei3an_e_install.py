"""BEI3AN-E (BEI3ANHLE · BEI3ANBLE · BEI3ANPLE) 공식 출처와 SKU별 설치 규칙 JSON을 만든다.

사용: python tools/modeling/induction/bei3an_e_install.py
출력: models/lg/induction/BEI3AN-E/references/sources.json
      models/lg/induction/BEI3AN-E/metadata/installation/<SKU>.json

값은 아래 출처 문구를 그대로 옮긴 것이다. 추정·유사 모델 수치·임의 여유를 넣지 않는다.
도면에서 읽은 값은 basis="figure"로, 의미나 기준면이 분명하지 않은 값은 status="확인 필요"로 남긴다.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FAM = ROOT / "models" / "lg" / "induction" / "BEI3AN-E"
CHECKED = "2026-11-30"
MANUAL = "http://gscs-manual.lge.com/CVZ/MFL71922909/ko-kr/main.html"
SKUS = {
    "BEI3ANHLE": {"full": "BEI3ANHLE.AKOR", "url": "https://www.lge.co.kr/product/electric-ranges/bei3anhle?modelId=MD10630830&pdpType=PURCHASE"},
    "BEI3ANBLE": {"full": "BEI3ANBLE.AKOR", "url": "https://www.lge.co.kr/product/electric-ranges/bei3anble?modelId=MD10630828&pdpType=PURCHASE"},
    "BEI3ANPLE": {"full": "BEI3ANPLE.AKOR", "url": "https://www.lge.co.kr/product/electric-ranges/bei3anple?modelId=MD10630831&pdpType=PURCHASE"},
}

SOURCES = {
    "PDP": {"kind": "제품 상세 사양표", "publisher": "LG전자 LGE.COM", "checked_at": CHECKED,
            "urls": {s: v["url"] for s, v in SKUS.items()},
            "fields": ["크기/무게 > 제품 크기 (WXHXD,mm) = 580 x 59 x 520",
                       "크기/무게 > 싱크대 타공치수 (W X H X D)(mm) = 560 x 65 x 480",
                       "고지정보 > 정격전압 = 220V / 60Hz", "고지정보 > 소비전력 (W) = 3,400"],
            "applies_to": list(SKUS)},
    "M1": {"kind": "제품 사용설명서 (온라인, 한글)", "publisher": "LG전자 고객지원", "document": "MFL71922909",
           "manual_code": "OLM", "date": "2026.06.19", "checked_at": CHECKED, "url": MANUAL,
           "listed_for": list(SKUS),
           "list_api": "https://www.lge.co.kr/support/manuals/searchManualDriverList.lgajax?modelCode=<SKU>&type=manual",
           "applies_pattern": "BEI3AN***** (규격표는 BEI3AN**O* 를 따로 적음. 이 그룹은 O 가 없는 E 모델)",
           "topics": {
               "topic_9": {"title": "전기레인지 설치하기", "topic_id": "t_00139383_r12",
                           "figures": ["res/fig/t_00139383_r12/installation1.svg", "res/fig/t_00139383_r12/installation2.svg",
                                       "res/fig/t_00139383_r12/installation3.svg", "res/fig/t_00139383_r12/installation4.png"]},
               "topic_34": {"title": "제품 규격 정보", "topic_id": "t_00139380_r16"},
               "topic_11": {"title": "프리스탠딩 케이스 설치하기", "topic_id": "t_00152732_r7"},
               "topic_18": {"title": "구성품", "topic_id": "t_00152757_r11"},
               "topic_8": {"title": "설치할 때 알아두기", "topic_id": "t_00045772_r4"},
               "topic_2": {"title": "제품을 설치할 때", "topic_id": "t_00152691_r4"},
               "topic_10": {"title": "접지할 때 알아두기", "topic_id": "t_00046318_r3"}},
           "page_note": "온라인 설명서라 쪽 번호가 없다. 위치는 topic 주소(#topic_N)와 그림 파일명으로 남긴다."},
    "G1": {"kind": "전기레인지 설치 가이드 (공통)", "publisher": "LG전자 LGE.COM", "checked_at": CHECKED,
           "url": "https://www.lge.co.kr/story/user-guide/electric-ranges-install-guide",
           "applies_pattern": "'빌트인 (화이트 상판)' 항목은 BEI3W*** · BEF3W*** 로 적혀 있다",
           "applicability": "확인 필요 — 모델 표기가 BEI3AN 과 글자 그대로 맞지 않는다. 그래서 설치 규칙으로 쓰지 않고 대조용으로만 남긴다."},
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
        "family_id": "BEI3AN-E",
        "checked_at": CHECKED,
        "sources": ["PDP", "M1", "G1"],
        "notice": "공식 출처 값만 담았다. 화면 배치용 추정값은 이 파일에 넣지 않는다. 앱 판정 결과는 최종 설치 승인이 아니다.",
        "product_envelope": {
            "width": v(580, "PDP+M1", "PDP 사양표; M1 #topic_34 '제품: 580 (W) × 520 (D) × 59 (H)'; M1 #topic_9 그림 ③=c", raw="580 (W)"),
            "depth": v(520, "PDP+M1", "M1 #topic_34; M1 #topic_9 그림 ②=b", raw="520 (D)"),
            "height": v(59, "PDP+M1", "M1 #topic_34; M1 #topic_9 그림 ①=a", raw="59 (H)",
                        ref="유리 상판 윗면 ~ 본체 바닥 (그림 ①)"),
            "order_original": "사양표 W x H x D, 설명서 W × D × H",
            "embedded_body": {
                "width": v(550, "M1", "#topic_34 '제품 매입 치수 : 550 (W) × 470 (D) × 55 (H)'"),
                "depth": v(470, "M1", "#topic_34"),
                "height": v(55, "M1", "#topic_34; #topic_9 'a 59 mm (제품 매립 깊이 : 55 mm)'",
                            ref="상판 윗면(조리대 접촉면) ~ 본체 바닥"),
            },
            "above_counter_height": {"value": 4, "unit": "mm", "basis": "derived", "status": "공식값 계산",
                                     "formula": "height 59 − 매립 깊이 55", "note": "배치 기준점 확인용. 설치 판정 규칙이 아니다."},
        },
        "countertop_cutout": {
            "config": "built_in",
            "width": v(560, "PDP+M1", "PDP 사양표 '싱크대 타공치수'; M1 #topic_34 '매입절취 : 560 (W)'; M1 그림 installation1.svg"),
            "depth": v(480, "PDP+M1", "PDP 사양표; M1 #topic_34 '480 (D)'; M1 그림 installation1.svg"),
            "required_depth_below_top": v(65, "PDP+M1", "PDP 사양표 'H 65'; M1 #topic_34 '65 (H)'; M1 #topic_9 'e 65 mm', 그림 installation2.svg ⑤",
                                          ref="상판 윗면 ~ 받침판 윗면 (그림 installation2 ⑤)", raw="65 (H), e 65 mm"),
            "tolerance": unknown("설명서·사양표에 타공 허용 범위가 없다"),
            "corner_radius": unknown("설명서·사양표에 코너 반경이 없다"),
            "countertop_thickness_min": v(25, "M1", "그림 t_00139383_r12/installation2.svg '최소 25'", basis="figure",
                                          ref="상판 두께 (그림 단면)", note="도면에서 읽은 값"),
            "front_edge_min": v(40, "M1", "그림 t_00139383_r12/installation1.svg '최소 40'", basis="figure", status="확인 필요",
                                ref="상판 앞 끝 ~ 타공 앞 끝으로 보이나 글로 적힌 설명이 없다"),
            "countertop_material": {"text": "내열온도 100 ℃ 이상, 열경화성 수지 화장판 또는 동등 이상", "source": "M1", "locator": "#topic_9", "status": "공식"},
        },
        "under_space": {
            "product_bottom_to_support_min": v(10, "M1", "#topic_9 'd 10 mm', 그림 installation2.svg ④", ref="제품 바닥 ~ 받침판 윗면",
                                               raw="d 10 mm"),
            "support_board_thickness_min": v(5, "M1", "#topic_9 '최소 5 mm 이상인 받침판'; 그림 installation2.svg 아래 '최소 5'"),
            "counter_underside_gap_min": v(5, "M1", "그림 installation2.svg 위쪽 '최소 5'", basis="figure", status="확인 필요",
                                           ref="상판 아랫면 ~ 앞판(하부장 문·띠) 윗면으로 보인다. 글 설명 없음"),
            "body_must_not_touch_support": {"text": "제품 몸통이 받침판에 닿으면 안 된다 (금지 그림)", "source": "M1", "locator": "그림 installation2.svg 확대 원", "status": "공식"},
            "with_oven_below": v(10, "M1", "#topic_9 '아래쪽에 오븐이 설치되어 있는 경우 오븐의 윗면과 최소 d mm 이상'",
                                 ref="제품 바닥 ~ 오븐 윗면"),
            "with_dishwasher_below": v(20, "M1", "#topic_9 '식기세척기 상단에 제품 설치 시, 반드시 d를 20 mm 이상'",
                                       ref="제품 바닥 ~ 아래 면(d와 같은 기준)",
                                       note="식기세척기 조합은 이 조건으로 공식 언급이 있다. 식기세척기 모델별 조건은 확인하지 않았다."),
            "with_other_appliance_below": unknown("오븐·식기세척기 말고 다른 제품은 언급이 없다"),
        },
        "clearances": {
            "front_side_back_from_wall_min": v(50, "M1", "#topic_9 '전면, 측면, 후면은 … 벽으로부터 최소 50 mm'; #topic_8; #topic_2 '5 cm 이상'; 그림 installation1 '최소 50'"),
            "hood_above_min": v(600, "M1", "#topic_8·#topic_11 '윗면에 후드를 설치할 경우 600 mm 이상'", ref="제품 윗면 ~ 후드"),
            "figure_min_600_left": v(600, "M1", "그림 installation1.svg 왼쪽 '최소 600'", basis="figure", status="확인 필요",
                                     ref="그림에서 무엇과 무엇 사이인지 글 설명이 없다. 규칙으로 쓰지 않는다"),
        },
        "ventilation": {
            "text": "전면·측면·후면 50 mm 이상은 공기 순환과 과열 방지를 위한 것", "source": "M1", "locator": "#topic_9",
            "opening_area": unknown("하부장 통풍구 크기·위치 수치가 없다 (그림 installation1의 화살표만 있음)"),
        },
        "power": {
            "rated_voltage": {"value": "220 V ~ 60 Hz", "source": "PDP+M1", "locator": "M1 #topic_34; PDP 고지정보", "status": "공식"},
            "max_power_w": {"value": 3400, "source": "PDP+M1", "locator": "M1 #topic_34 '최대 소비 전력 3400 W'", "status": "공식"},
            "connection": {"value": "플러그", "source": "M1", "locator": "#topic_9 '플러그 전원을 연결하세요'", "status": "공식"},
            "grounding": {"value": "반드시 접지", "source": "M1", "locator": "#topic_2; #topic_10", "status": "공식"},
            "circuit_breaker": unknown("차단기 용량·전용 회로 조건 수치가 설명서에 없다"),
            "outlet_position": unknown("콘센트 위치 수치가 없다"),
        },
        "fixing": {"text": "유리 상판 아래 쿠션이 싱크대와 밀착되도록 고정", "source": "M1", "locator": "#topic_9; 그림 installation3.svg", "status": "공식",
                   "clips_or_screws": unknown("고정 부품 수치가 없다")},
        "case_configs": {
            "built_in": {"status": "공식", "uses": ["countertop_cutout", "under_space", "clearances"]},
            "built_in_case": {
                "status": "확인 필요",
                "rule_text": {"text": "공간이 부족하면 빌트인 케이스로 확보. 제품과 하단 d 이상, 케이스 윗면과 설치장 하단 e 이상",
                              "source": "M1", "locator": "#topic_9"},
                "models": {
                    "HZ6020AD": {"manual_raw": "58.0 X 52.0 X 2.0 (가로 X 세로 X 높이)", "manual_unit": None,
                                 "guide_raw": "HZ6020AD.BKOR 580 X 20 X 520 (mm)", "source": "M1 #topic_18; G1"},
                    "HZ6060AD": {"manual_raw": "58.0 X 52.0 X 6.5 (가로 X 세로 X 높이)", "manual_unit": None,
                                 "guide_raw": "HZ6060AD.BKOR 580 X 65 X 520 (mm)", "source": "M1 #topic_18; G1"},
                },
                "guide_cutout_raw": {"HZ6020AD": "560 X 51.5~74 X 480 (mm), 빌트인 케이스 포함(23.5mm) 깊이 75mm",
                                     "HZ6060AD": "560 X 10↑ X 480 (mm), 빌트인 케이스 포함(65mm) 깊이 75mm"},
                "conflicts": ["설명서 케이스 치수에 단위가 없다 (cm로 보면 가이드와 맞음)",
                              "가이드 화이트 상판 항목의 2.0cm 케이스 설명이 케이스 높이 20mm와 다르게 23.5mm로 적혀 있다",
                              "가이드 모델 표기 BEI3W*** 가 BEI3AN 과 글자 그대로 맞지 않는다"],
                "purchase": "가이드: 빌트인 케이스는 전문 설치 부품이라 따로 살 수 없음",
            },
            "freestanding_case": {
                "status": "공식",
                "models": {"HZ6085AD": {"height_mm": 85, "raw": "HZ6085AD(실버) - 85 mm (BEI3AN***** 모델에 한함)"},
                           "HZ6150AD": {"height_mm": 150, "raw": "HZ6150AD(실버) - 150 mm (BEI3AN***** 모델에 한함)",
                                        "leveling_foot_mm": 10}},
                "source": "M1", "locator": "#topic_11; #topic_18",
                "cutout": "필요 없음 (G1)",
                "clearances": {"hood_above_min": 600, "side_back_min": 50},
                "note": "프리스탠딩 케이스는 빌트인 설치에는 쓰지 않는다 (#topic_11)",
                "case_outer_raw": {"HZ6085AD": "58.0 X 52.0 X 8.5", "HZ6150AD": "58.0 X 52.0 X 15"},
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
