"""정수기 설치 규칙 JSON(metadata/installation/<SKU>.json)으로 현장 값을 판정한다. 웹·검수 공용 참고 구현.

판정 원칙 (인덕션·TV install_check 와 같음)
- 공식 최소값보다 작으면 '부적합', 공식 값이 없거나 현장 값이 없으면 '확인 필요'. 최고는 '적합 후보' (설치 승인 아님).
- 데스크형: 받침 폭 ≥ 제품 폭, 받침 깊이 ≥ 뒤 간격 + 제품 깊이(앞으로 걸침 금지), 위 ≥ 150, 뒤 벽 ≥ 10, 좌우 ≥ 100, 받침 허용 하중 ≥ 무게.
- 스탠드형: 바닥 직접(on_floor), 뒤 벽 100~150 (150 넘으면 확인 필요), 상부장 ≥ 350, 좌우(공식 숫자 없으면 확인 필요).
- 빌트인: 상판 타공 지름 28 이상·장식 링 52 미만, 싱크대 아래 폭·높이·깊이 ≥ 본체(+ 뒤 10, 좌우 100), 파우셋~본체 거리 ≤ 730.
site 값(mm, kg): desk    → counter_w, counter_d, back_gap, side_gap, top_gap, counter_load_kg
                 stand   → on_floor(bool), back_gap, side_gap, top_gap
                 builtin → hole_dia, cabinet_w, cabinet_h, cabinet_d, back_gap, side_gap, faucet_to_body
"""
import json
import sys

ORDER = {"부적합": 0, "확인 필요": 1, "적합 후보": 2}


def _min(rule, value, label, need=None):
    v = None if rule is None else rule.get("value")
    if v is None:
        return "확인 필요", f"{label}: 공식 값 없음"
    if value is None:
        return "확인 필요", f"{label}: 현장 값 없음"
    need = v if need is None else need
    return ("적합 후보", f"{label} {value} ≥ {need:g}") if value >= need else ("부적합", f"{label} {value} < {need:g}")


def _max(rule, value, label, bad="부적합"):
    v = None if rule is None else rule.get("value")
    if v is None:
        return "확인 필요", f"{label}: 공식 값 없음"
    if value is None:
        return "확인 필요", f"{label}: 현장 값 없음"
    return ("적합 후보", f"{label} {value} ≤ {v}") if value <= v else (bad, f"{label} {value} > {v}")


def evaluate(rules, site):
    items, ref = [], []
    kind = rules["install"]
    if kind == "desk":
        fp, cl = rules["footprint"], rules["clearances"]
        bg = site.get("back_gap")
        items += [_min(fp["w"], site.get("counter_w"), "받침 폭(제품 폭)"),
                  _min(fp["d"], site.get("counter_d"), "받침 깊이(뒤 간격 + 제품 깊이)", None if bg is None else bg + fp["d"]["value"]),
                  _min(cl["top_min"], site.get("top_gap"), "제품 위 공간"), _min(cl["back_wall_min"], bg, "뒤 벽"), _min(cl["side_min"], site.get("side_gap"), "좌우")]
        load = site.get("counter_load_kg")
        w = rules["weight_kg"]["value"]
        items.append(("확인 필요", "받침 허용 하중: 현장 값 없음") if load is None or w is None else
                     ("부적합", f"받침 허용 하중 {load} kg < 제품 무게 {w} kg") if load < w else ("적합 후보", f"받침 허용 하중 {load} ≥ 제품 무게 {w} kg (무게 비교만)"))
        ref.append(rules["sink_hole"]["text"] + " (참고)")
    elif kind == "stand":
        cl = rules["clearances"]
        f = site.get("on_floor")
        items.append(("확인 필요", "바닥 직접 설치: 현장 값 없음") if f is None else ("적합 후보", "바닥 직접 설치") if f else ("부적합", "바닥이 아님(" + rules["floor"]["text"] + ")"))
        items += [_min(cl["back_wall_min"], site.get("back_gap"), "뒤 벽"), _max(cl["back_wall_max"], site.get("back_gap"), "뒤 벽(최대)", bad="확인 필요"),
                  _min(cl["top_cabinet_min"], site.get("top_gap"), "상부장까지"), _min(cl["side_min"], site.get("side_gap"), "좌우")]
        ref.append(rules["drain_hose"]["text"])
    else:
        fh, us = rules["faucet_hole"], rules["under_sink"]
        d = site.get("hole_dia")
        items.append(_min(fh["dia"], d, "상판 타공 지름"))
        items.append(("확인 필요", "장식 링: 현장 값 없음") if d is None else ("적합 후보", f"타공 {d} < 장식 링 {fh['deco_ring_dia']['value']}")
                     if d < fh["deco_ring_dia"]["value"] else ("부적합", f"타공 {d} ≥ 장식 링 {fh['deco_ring_dia']['value']} (가려지지 않음)"))
        bg, sg = site.get("back_gap"), site.get("side_gap")
        items += [_min(us["body_w"], site.get("cabinet_w"), "싱크대 아래 폭(본체 폭 + 좌우 간격 ×2)", None if sg is None else us["body_w"]["value"] + 2 * sg),
                  _min(us["body_h"], site.get("cabinet_h"), "싱크대 아래 높이"),
                  _min(us["body_d"], site.get("cabinet_d"), "싱크대 아래 깊이(본체 깊이 + 뒤 간격)", None if bg is None else us["body_d"]["value"] + bg),
                  _min(us["back_wall_min"], bg, "뒤 벽"), _min(us["side_min"], sg, "좌우"), _max(us["faucet_to_body_max"], site.get("faucet_to_body"), "파우셋~본체 거리")]
        ref.append(us["note"])
    worst = min(items, key=lambda x: ORDER[x[0]])[0]
    return {"verdict": worst, "items": [{"result": r, "detail": d} for r, d in items], "reference": ref,
            "note": "앱 판정은 공식 수치 대조일 뿐이며 설치 승인이 아니다. 최종 확인은 설치 기사."}


if __name__ == "__main__":
    print(json.dumps(evaluate(json.load(open(sys.argv[1], encoding="utf-8")), json.loads(sys.argv[2])), ensure_ascii=False, indent=1))
