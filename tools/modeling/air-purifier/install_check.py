"""공기청정기 설치 규칙 JSON(metadata/installation/<SKU>.json)으로 현장 값을 판정한다. 웹·검수 공용 참고 구현.
(정수기 install_check.py 와 같은 원칙, 공기청정기 설명서 '설치 장소 정하기' 기준으로 다시 씀)

판정 원칙
- 공식 최소값보다 작으면 '부적합', 공식 값이 없거나 현장 값이 없으면 '확인 필요'. 최고는 '적합 후보' (설치 승인 아님).
- 설명서 간격 문구는 "간격을 유지하여 설치하세요 — 확보되지 않으면 청정 능력이 떨어질 수 있습니다" 라서 설치 불가가 아니다.
  그래서 간격 부족은 '부적합'이 아니라 '확인 필요(성능 저하 가능)'로 판정한다.
- 바닥형(floor): 놓을 자리 폭·깊이 ≥ 제품, 벽까지 ≥ 설명서 값(1 m), 위 공간(바닥에서 위 물건까지) ≥ 제품 높이(미만 부적합),
  클린부스터 작동 높이가 공식으로 있으면 그 미만은 '확인 필요'(부스터가 올라오면 닿을 수 있음).
- 스탠드형(stand, 월핏): 바닥 직접(단단하고 수평, 턱 없음 — 아니면 부적합), 놓을 자리 폭·깊이 ≥ 제품, 좌우 ≥ 1 m(미만 확인 필요),
  위 공간 ≥ 제품 높이(다리 포함). 뒤 벽 간격은 설명서에 '시험 조건 0.1 m'로만 있어 판정하지 않는다(참고).
site 값(mm): floor → space_w, space_d, wall_gap, top_height
             stand → on_floor(bool), space_w, space_d, side_gap, top_height, (back_gap 참고)
"""
import json
import sys

ORDER = {"부적합": 0, "확인 필요": 1, "적합 후보": 2}


def _min(rule, value, label, need=None, bad="부적합", why=""):
    v = None if rule is None else rule.get("value")
    if v is None:
        return "확인 필요", f"{label}: 공식 값 없음"
    if value is None:
        return "확인 필요", f"{label}: 현장 값 없음"
    need = v if need is None else need
    return ("적합 후보", f"{label} {value} ≥ {need:g}") if value >= need else (bad, f"{label} {value} < {need:g}{why}")


def evaluate(rules, site):
    items, ref = [], []
    kind = rules["install"]
    fp, cl = rules["footprint"], rules["clearances"]
    if kind == "stand":
        f = site.get("on_floor")
        items.append(("확인 필요", "바닥 직접 설치: 현장 값 없음") if f is None else ("적합 후보", "바닥 직접 설치") if f
                     else ("부적합", "바닥이 아님(" + rules["floor"]["text"] + ")"))
    items += [_min(fp["w"], site.get("space_w"), "놓을 자리 폭(제품 폭)"), _min(fp["d"], site.get("space_d"), "놓을 자리 깊이(제품 깊이)")]
    if kind == "floor":
        items.append(_min(cl["wall_min"], site.get("wall_gap"), "벽까지 간격", bad="확인 필요", why=" (설명서 권장 미만: 청정 능력 저하 가능)"))
    else:
        items.append(_min(cl["side_min"], site.get("side_gap"), "좌우 간격", bad="확인 필요", why=" (설명서 권장 미만: 청정 능력 저하 가능)"))
        ref.append(cl["back_wall_test"]["text"])
    th = site.get("top_height")
    items.append(_min(cl["top_min"], th, "위 공간(바닥에서 위 물건까지, 제품 높이)"))
    op = cl.get("top_operating")
    if op and op.get("value") is not None and th is not None and th >= cl["top_min"]["value"]:
        items.append(_min(op, th, "위 공간(클린부스터 작동 높이)", bad="확인 필요", why=" (부스터가 올라오면 닿을 수 있음)"))
    worst = min(items, key=lambda x: ORDER[x[0]])[0]
    return {"verdict": worst, "items": [{"result": r, "detail": d} for r, d in items], "reference": ref,
            "note": "앱 판정은 공식 수치 대조일 뿐이며 설치 승인이 아니다."}


if __name__ == "__main__":
    print(json.dumps(evaluate(json.load(open(sys.argv[1], encoding="utf-8")), json.loads(sys.argv[2])), ensure_ascii=False, indent=1))
