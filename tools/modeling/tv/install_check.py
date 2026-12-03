"""TV 설치 규칙 JSON(metadata/installation/<SKU>.json)으로 현장 값을 판정한다. 웹·검수 공용 참고 구현.

판정 원칙 (인덕션 install_check 와 같음)
- 공식 최소값보다 작으면 '부적합', 공식 값이 없거나 현장 값이 없으면 '확인 필요'. 최고는 '적합 후보' (설치 승인 아님).
- 스탠드형(config=stand): 가구 윗면 폭·깊이 ≥ 스탠드 폭·깊이(가장자리 걸침 금지), 천장·좌우 벽 ≥ 100, 스탠드 뒤~벽 ≥ 100, 가구 허용 하중 ≥ 제품 무게.
- 벽걸이형(config=wall): 벽 재질(설명서 예시), 거치대(포함품이면 적합 후보, 다른 거치대는 VESA 가 맞아도 확인 필요, 안 맞으면 부적합),
  TV 가 벽 면 안에 들어가는지(기하). 통풍 간격은 숫자가 없어 참고로만.
site 값(mm, kg): stand → furniture_w, furniture_d, back_gap, side_gap, ceiling_gap, furniture_load_kg
                 wall  → wall_material, bracket, bracket_vesa_w, bracket_vesa_h, wall_w, wall_h, mount_bottom, tv_x_from_left
"""
import json
import sys

ORDER = {"부적합": 0, "확인 필요": 1, "적합 후보": 2}


def _min(rule, value, label):
    if rule is None or rule.get("value") is None:
        return "확인 필요", f"{label}: 공식 값 없음"
    if value is None:
        return "확인 필요", f"{label}: 현장 값 없음"
    return ("적합 후보", f"{label} {value} ≥ {rule['value']}") if value >= rule["value"] else ("부적합", f"{label} {value} < 공식 {rule['value']}")


def evaluate(rules, site, config=None):
    config = config or ("stand" if rules["install_type"] == "스탠드형" else "wall")
    items, ref = [], []
    if config == "stand":
        fp, cl = rules["stand_footprint"], rules["clearances"]
        items += [_min(fp["w"], site.get("furniture_w"), "가구 윗면 폭(스탠드 폭)"), _min(fp["d"], site.get("furniture_d"), "가구 윗면 깊이(스탠드 깊이)"),
                  _min(cl["back_wall_from_stand_min"], site.get("back_gap"), "스탠드 뒤~벽"), _min(cl["side_wall_min"], site.get("side_gap"), "좌우 벽"),
                  _min(cl["ceiling_min"], site.get("ceiling_gap"), "천장")]
        load = site.get("furniture_load_kg")
        w = rules["weight_kg"]["value"]
        items.append(("확인 필요", "가구 허용 하중: 현장 값 없음") if load is None else
                     ("부적합", f"가구 허용 하중 {load} kg < 제품 무게 {w} kg") if load < w else ("적합 후보", f"가구 허용 하중 {load} ≥ 제품 무게 {w} kg (무게 비교만)"))
    else:
        v, wm = rules["vesa"], rules["wall_material"]
        m = site.get("wall_material")
        items.append(("확인 필요", "벽 재질: 현장 값 없음") if m is None else ("적합 후보", f"벽 재질 {m} (설명서 예시)") if m in wm["ok_examples"]
                     else ("확인 필요", f"벽 재질 {m}: 설명서 예시(콘크리트·자연석·조적 벽돌) 밖 → 무게를 견디는지 확인"))
        b = site.get("bracket")
        if b is None:
            items.append(("확인 필요", "거치대: 현장 값 없음"))
        elif b == rules["bracket"]["included"].split()[0]:
            items.append(("적합 후보", f"거치대 {b} (포함품)"))
        elif (site.get("bracket_vesa_w"), site.get("bracket_vesa_h")) in [(v["w"]["value"], v["h"]["value"])] + [(o["w"], o["h"]) for o in v.get("options", [])]:
            items.append(("확인 필요", f"다른 거치대 {b}: VESA 는 맞으나 벽과 거리·하중은 공식 확인 필요"))
        else:
            items.append(("부적합", f"다른 거치대 {b}: VESA {site.get('bracket_vesa_w')}×{site.get('bracket_vesa_h')} ≠ {v['w']['value']}×{v['h']['value']}"))
        P = rules["product_mm"]["without_stand"]
        keys = ("wall_w", "wall_h", "mount_bottom", "tv_x_from_left")
        if any(site.get(k) is None for k in keys):
            items.append(("확인 필요", "벽 크기·거는 자리: 현장 값 없음"))
        else:
            x0, y0 = site["tv_x_from_left"], site["mount_bottom"]
            fits = x0 >= 0 and y0 >= 0 and x0 + P["w"] <= site["wall_w"] and y0 + P["h"] <= site["wall_h"]
            items.append(("적합 후보", f"TV {P['w']}×{P['h']} 가 벽 {site['wall_w']}×{site['wall_h']} 안") if fits
                         else ("부적합", f"TV {P['w']}×{P['h']} 가 벽 {site['wall_w']}×{site['wall_h']} 밖으로 나감 (x {x0}, 밑 {y0})"))
        ref.append(rules["clearance"]["text"] + " (숫자 없음, 참고)")
        ref.append(f"벽 돌출 깊이 공식 값 없음 ({rules['bracket']['included'].split()[0]})")
    worst = min(items, key=lambda x: ORDER[x[0]])[0]
    return {"verdict": worst, "items": [{"result": r, "detail": d} for r, d in items], "reference": ref,
            "note": "앱 판정은 공식 수치 대조일 뿐이며 설치 승인이 아니다. 최종 확인은 설치 기사."}


if __name__ == "__main__":
    rules = json.load(open(sys.argv[1], encoding="utf-8"))
    print(json.dumps(evaluate(rules, json.loads(sys.argv[2])), ensure_ascii=False, indent=1))
