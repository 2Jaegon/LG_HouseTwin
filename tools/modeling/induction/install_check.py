"""설치 규칙 JSON(metadata/installation/<SKU>.json)으로 현장 값을 판정한다. 웹·검수 공용 참고 구현.

판정 원칙
- 공식 최소값보다 작으면 '부적합'. 공식 값이 없는 항목은 '확인 필요'.
- 타공은 허용 범위가 공식 자료에 없으므로: 공식값보다 작으면 '부적합', 같으면 '적합 후보', 크면 '확인 필요(허용 범위 없음)'.
- 모든 필수 항목이 '적합 후보' 이상일 때도 결과는 '적합 후보'까지만. '적합(설치 승인)'은 내지 않는다.
- status가 '확인 필요'인 규칙(도면 기준면 불명 등)은 판정에 쓰지 않고 참고로만 표시한다.
"""
import json
import sys

ORDER = {"부적합": 0, "확인 필요": 1, "적합 후보": 2}


def _min_rule(rule, value, label):
    if rule is None or rule.get("value") is None:
        return "확인 필요", f"{label}: 공식 값 없음"
    if rule.get("status") == "확인 필요":
        return "확인 필요", f"{label}: 규칙 기준면 확인 필요"
    if value is None:
        return "확인 필요", f"{label}: 현장 값 없음"
    return ("적합 후보", f"{label} {value} ≥ {rule['value']}") if value >= rule["value"] else ("부적합", f"{label} {value} < 공식 최소 {rule['value']}")


def _cutout(rule, value, label):
    if rule is None or rule.get("value") is None:
        return "확인 필요", f"{label}: 공식 값 없음"
    if value is None:
        return "확인 필요", f"{label}: 현장 값 없음"
    if value < rule["value"]:
        return "부적합", f"{label} {value} < 공식 {rule['value']}"
    if value == rule["value"]:
        return "적합 후보", f"{label} {value} = 공식 {rule['value']}"
    return "확인 필요", f"{label} {value} > 공식 {rule['value']} (허용 범위가 공식 자료에 없음)"


def evaluate(rules, site, config="built_in"):
    """site: mm 값 dict. config: built_in | freestanding_case | built_in_case"""
    items = []
    if config == "built_in":
        c, u, cl = rules["countertop_cutout"], rules["under_space"], rules["clearances"]
        items += [_cutout(c["width"], site.get("cutout_w"), "타공 폭"),
                  _cutout(c["depth"], site.get("cutout_d"), "타공 깊이"),
                  _min_rule(c["required_depth_below_top"], site.get("depth_below_top"), "상판 윗면~받침판"),
                  _min_rule(c["countertop_thickness_min"], site.get("countertop_t"), "상판 두께"),
                  _min_rule(u["product_bottom_to_support_min"], site.get("bottom_to_support"), "제품 바닥~받침판")]
        below = site.get("below")
        if below == "dishwasher":
            items.append(_min_rule(u["with_dishwasher_below"], site.get("bottom_to_below"), "제품 바닥~식기세척기 쪽 면"))
        elif below == "oven":
            items.append(_min_rule(u["with_oven_below"], site.get("bottom_to_below"), "제품 바닥~오븐 윗면"))
        elif below not in (None, "none"):
            items.append(("확인 필요", f"아래 제품 '{below}' 조합은 공식 근거 없음"))
        items += [_min_rule(cl["front_side_back_from_wall_min"], site.get("wall_gap"), "벽과 간격"),
                  _min_rule(cl["hood_above_min"], site.get("hood_gap"), "후드까지")]
    elif config == "freestanding_case":
        fc = rules["case_configs"]["freestanding_case"]
        items.append(("적합 후보", "타공 필요 없음") if site.get("case_model") in fc["models"] else ("확인 필요", "이 SKU용 프리스탠딩 케이스 모델이 아님"))
        items += [_min_rule({"value": fc["clearances"]["side_back_min"], "status": "공식"}, site.get("wall_gap"), "옆·뒤 간격"),
                  _min_rule({"value": fc["clearances"]["hood_above_min"], "status": "공식"}, site.get("hood_gap"), "후드까지")]
    else:
        items.append(("확인 필요", "빌트인 케이스 조건은 문서 간 단위·적용 범위가 확인 필요"))
    worst = min(items, key=lambda x: ORDER[x[0]])[0]
    return {"verdict": worst, "items": [{"result": r, "detail": d} for r, d in items],
            "note": "앱 판정은 공식 수치 대조일 뿐이며 설치 승인이 아니다. 최종 확인은 설치 기사."}


if __name__ == "__main__":
    rules = json.load(open(sys.argv[1], encoding="utf-8"))
    print(json.dumps(evaluate(rules, json.loads(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else "built_in"), ensure_ascii=False, indent=1))
