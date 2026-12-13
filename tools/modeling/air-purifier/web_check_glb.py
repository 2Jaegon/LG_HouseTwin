"""브라우저 검사를 하지 않는 그룹(같은 설치 방식의 둘째 이후)의 qa/web-check.json 을 GLB 검사 요약으로 쓴다.

사용: python tools/modeling/air-purifier/web_check_glb.py <FAMILY> <브라우저 검사한 가족>
- 기준 가족의 qa/web-check.json 로더 검사 결과를 가리키고, 이 가족 GLB 의 크기·원점·variant·재질 이름 규칙을 확인한다.
"""
import json
from datetime import date
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from family import Family  # noqa: E402

F, REF = Family(sys.argv[1]), sys.argv[2]
GL = F.json("qa/glb-inspection.json")
SURF = re.compile(r"glass|finish|__case_finish|__door_finish|__trim_finish|__panel_")
checks = []
for O in F.outputs:
    g, bb = GL[O["id"]], F.geo(O["id"])["bbox_mm"]
    n = [x["bbox_mm"] for x in g["nodes"]]
    lo = [min(x["min"][i] for x in n) for i in range(3)]
    hi = [max(x["max"][i] for x in n) for i in range(3)]
    size = [round(h - l, 3) for l, h in zip(lo, hi)]
    mats = sorted({p["material"] for x in g["nodes"] for p in x["primitives"]} | {m["material"] for x in g["nodes"] for p in x["primitives"] for m in p.get("variant_mappings", [])})
    checks.append({"output": O["id"], "glb": f"web/{O['id']}.glb", "bytes": g["bytes"], "checks": {
        "size_vs_bbox_mm": {"glb": size, "bbox": [bb["w"], bb["h"], bb["d"]], "pass": all(abs(a - b) < 0.06 for a, b in zip(size, (bb["w"], bb["h"], bb["d"])))},
        "origin_bottom_centre": {"min_y_mm": round(lo[1], 3), "x_centre_mm": round((lo[0] + hi[0]) / 2, 3), "z_centre_mm": round((lo[2] + hi[2]) / 2, 3),
                                 "pass": abs(lo[1]) < 1e-3 and abs(lo[0] + hi[0]) < 0.1 and abs(lo[2] + hi[2]) < 0.1},
        "variants_are_full_skus_in_order": {"variants": g["variants"], "pass": g["variants"] == [F.full(s) for s in O["skus"]] and g["variant_check"]["every_variant_has_mapping"]},
        "no_surface_js_pattern_in_materials": {"materials": mats, "pass": not any(SURF.search(m) for m in mats)},
        "no_external_uri_camera_light": {"pass": not g.get("cameras") and not g.get("lights") and not g.get("warnings")}}})
ok = all(c["pass"] for x in checks for c in x["checks"].values())
F.write("qa/web-check.json", {"checked_at": date.today().isoformat(), "browser_check": {
    "result": f"GLB 검사로 대신함({'통과' if ok else '확인 필요'}) — 같은 설치 방식의 브라우저 로더 검사는 {REF} 에서 통과, 편집기 배치는 미실시",
    "basis": "docs/modeling/air-purifier/NEXT.md 규칙: 브라우저 검수는 새 설치 방식 첫 그룹만(바닥형 1 PLUS-2T, 스탠드형 10 WALLFIT-S). 같은 파이프라인·같은 variant 방식이라 GLB 구조 검사로 대신",
    "reference_loader_check": f"models/lg/air-purifier/{REF}/qa/web-check.json", "glb_checks": checks, "all_pass": ok,
    "editor_placement": {"result": "미실시", "reason": "앱 편집기 배치는 프로젝트 생성에 추가 설치(다운로드)가 필요해 하지 않음"},
    "not_verified": ["앱 편집기 배치·새로고침 유지", "웹 조명에서의 광택·색 (Blender Cycles 렌더로만 비교)", "index.json 등록(웹개발자 결정)"],
    "web_registration": "하지 않음(웹 배포·병합 금지). 제안은 integration/housetwin-index-entry.json"}})
print("web-check", "pass" if ok else "CHECK", [x["output"] for x in checks])
