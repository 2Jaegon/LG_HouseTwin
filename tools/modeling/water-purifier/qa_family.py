"""정수기 검수 기록: 출력별 치수 편차, 설치 형상 검사(바닥 접지·원점·bbox)와 규칙 경계 시험, 외관 채점표를 qa/ 에 쓴다.

사용: python tools/modeling/water-purifier/qa_family.py <FAMILY>
입력: qa/fusion-reopen.json·glb-inspection.json (출력별), metadata/installation/<SKU>.json, build-config qa·installation·appearance
build-config qa.dims = [{"output", "item", "official", "parts": "all"|[컴포넌트], "axis": "x"|"y"|"z", "measure": "span"|"max"|"min", "source"}]
             qa.floor_parts = 바닥(y=0)에 닿아도 되는 컴포넌트 (출력별 dict 또는 list)
시험 현장 값은 만든 시험값이다. 공식값·실측값으로 보고하지 않는다.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from family import ROOT, Family  # noqa: E402
from install_check import evaluate  # noqa: E402

F = Family(sys.argv[1])
QA = F.dir / "qa"
FR = json.loads((QA / "fusion-reopen.json").read_text(encoding="utf-8"))
GL = json.loads((QA / "glb-inspection.json").read_text(encoding="utf-8"))
CFG = F.cfg
DECALS = {d["name"] for d in CFG.get("decals", [])}
AX = {"x": 0, "y": 1, "z": 2}


def fus_box(oid, parts):
    b = [v for k, v in FR[oid]["f3d"]["bodies"].items() if parts == "all" or k.split("/")[0] in parts]
    return [min(x[i] for x in b) for i in range(3)] + [max(x[i + 3] for x in b) for i in range(3)]


def glb_box(oid, parts):
    n = [x["bbox_mm"] for x in GL[oid]["nodes"] if parts == "all" or x["name"] in parts]  # all = GLB 전체(인쇄 데칼 포함)
    return [min(x["min"][i] for x in n) for i in range(3)] + [max(x["max"][i] for x in n) for i in range(3)]


def measure(b, axis, how):
    i = AX[axis]
    return {"span": b[i + 3] - b[i], "max": b[i + 3], "min": b[i]}[how]


def dims():
    out = {}
    for r in CFG["qa"]["dims"]:
        oid = r.get("output", F.outputs[0]["id"])
        how = r.get("measure", "span")
        f, g = measure(fus_box(oid, r["parts"]), r["axis"], how), measure(glb_box(oid, r["parts"]), r["axis"], how)
        out.setdefault(oid, []).append({"item": r["item"], "official_mm": r["official"], "fusion_mm": round(f, 3), "glb_mm": round(g, 3),
                                        "dev_fusion_mm": round(f - r["official"], 3), "dev_glb_mm": round(g - r["official"], 3), "source": r["source"],
                                        **({"note": r["note"]} if r.get("note") else {})})
    allrows = [x for v in out.values() for x in v]
    return {"family_id": F.id, "measured_from": ["qa/fusion-reopen.json (F3D 다시 열기, 출력별)", "qa/glb-inspection.json (최종 GLB accessor)"],
            "outputs": out, "max_abs_dev_mm": max(abs(x["dev_glb_mm"]) for x in allrows), "max_abs_dev_fusion_mm": max(abs(x["dev_fusion_mm"]) for x in allrows),
            "note": "외관 점수로 치수 편차를 상쇄하지 않는다. 'all' 은 GLB 전체(인쇄 데칼 판 포함). Fusion 에는 데칼이 없어 데칼이 바깥 면이면 Fusion 값이 0.05 mm 작다"}


def geometry_checks():
    res = {}
    fp = CFG["qa"].get("floor_parts", [])
    for O in F.outputs:
        oid = O["id"]
        bb = F.geo(oid)["bbox_mm"]
        allb = [x["bbox_mm"] for x in GL[oid]["nodes"]]
        lo = [min(x["min"][i] for x in allb) for i in range(3)]
        hi = [max(x["max"][i] for x in allb) for i in range(3)]
        floor = fp.get(oid, []) if isinstance(fp, dict) else fp
        touching = sorted(x["name"] for x in GL[oid]["nodes"] if abs(x["bbox_mm"]["min"][1]) < 1e-3)
        r = {"bbox_mm": {"glb": [round(h - l, 3) for l, h in zip(lo, hi)], "spec": [bb["w"], bb["h"], bb["d"]],
                         "pass": all(abs((h - l) - s) < 0.06 for l, h, s in zip(lo, hi, (bb["w"], bb["h"], bb["d"])))},
             "origin_bottom_centre": {"min_y": round(lo[1], 3), "centre_x": round((lo[0] + hi[0]) / 2, 3), "centre_z": round((lo[2] + hi[2]) / 2, 3),
                                      "pass": abs(lo[1]) < 1e-3 and abs(lo[0] + hi[0]) < 0.1 and abs(lo[2] + hi[2]) < 0.1}}
        if O["install"] in ("desk", "stand", "builtin_body"):
            r["floor_contact"] = {"parts_at_y0": touching, "allowed": floor, "pass": bool(touching) and set(touching) <= set(floor)}
        res[oid] = r
    return res


def cases_for(rules, base):
    k = rules["install"]
    if k == "desk":
        fp, cl = rules["footprint"], rules["clearances"]
        w, d, wt = fp["w"]["value"], fp["d"]["value"], rules["weight_kg"]["value"]
        bg = base["back_gap"]
        return [("기준값 그대로", {}, "적합 후보"),
                ("받침 폭 = 제품 폭", {"counter_w": w}, "적합 후보"), ("받침 폭 = 제품 폭 -1", {"counter_w": w - 1}, "부적합"),
                ("받침 깊이 = 뒤 간격 + 제품 깊이", {"counter_d": bg + d}, "적합 후보"), ("받침 깊이 = 뒤 간격 + 제품 깊이 -1", {"counter_d": bg + d - 1}, "부적합"),
                ("위 공간 150", {"top_gap": 150}, "적합 후보"), ("위 공간 149", {"top_gap": 149}, "부적합"),
                ("뒤 벽 10 (받침 깊이 넉넉)", {"back_gap": 10}, "적합 후보"), ("뒤 벽 9", {"back_gap": 9}, "부적합"),
                ("좌우 100", {"side_gap": 100}, "적합 후보"), ("좌우 99", {"side_gap": 99}, "부적합"),
                ("받침 하중 = 제품 무게", {"counter_load_kg": wt}, "적합 후보"), ("받침 하중 < 제품 무게", {"counter_load_kg": wt - 0.1}, "부적합"),
                ("위 공간 값 누락", {"top_gap": None}, "확인 필요"), ("받침 하중 값 누락", {"counter_load_kg": None}, "확인 필요")]
    if k == "stand":
        side_known = rules["clearances"]["side_min"].get("value") is not None
        c = [("기준값 그대로", {}, "적합 후보" if side_known else "확인 필요"),
             ("바닥 아님(선반 위)", {"on_floor": False}, "부적합"), ("뒤 벽 100", {"back_gap": 100}, None), ("뒤 벽 99", {"back_gap": 99}, "부적합"),
             ("뒤 벽 150", {"back_gap": 150}, None), ("뒤 벽 151", {"back_gap": 151}, "확인 필요"),
             ("상부장 350", {"top_gap": 350}, None), ("상부장 349", {"top_gap": 349}, "부적합"), ("상부장 값 누락", {"top_gap": None}, "확인 필요")]
        return [(n, ch, e if e else ("적합 후보" if side_known else "확인 필요")) for n, ch, e in c]
    us, fh = rules["under_sink"], rules["faucet_hole"]
    bw, bh, bd = us["body_w"]["value"], us["body_h"]["value"], us["body_d"]["value"]
    return [("기준값 그대로", {}, "적합 후보"), ("타공 28", {"hole_dia": fh["dia"]["value"]}, "적합 후보"), ("타공 27", {"hole_dia": fh["dia"]["value"] - 1}, "부적합"),
            ("타공 = 장식 링 지름", {"hole_dia": fh["deco_ring_dia"]["value"]}, "부적합"),
            ("싱크대 아래 폭 = 본체 + 좌우 100×2", {"cabinet_w": bw + 2 * base["side_gap"]}, "적합 후보"), ("싱크대 아래 폭 -1", {"cabinet_w": bw + 2 * base["side_gap"] - 1}, "부적합"),
            ("싱크대 아래 높이 = 본체", {"cabinet_h": bh}, "적합 후보"), ("싱크대 아래 높이 -1", {"cabinet_h": bh - 1}, "부적합"),
            ("싱크대 아래 깊이 = 본체 + 뒤 간격", {"cabinet_d": bd + base["back_gap"]}, "적합 후보"), ("싱크대 아래 깊이 -1", {"cabinet_d": bd + base["back_gap"] - 1}, "부적합"),
            ("파우셋~본체 730", {"faucet_to_body": 730}, "적합 후보"), ("파우셋~본체 731", {"faucet_to_body": 731}, "부적합"),
            ("타공 값 누락", {"hole_dia": None}, "확인 필요")]


def install_tests():
    IC = CFG["installation"]
    res, checks = {}, {}
    for sku in F.skus:
        rules = json.loads((F.dir / "metadata" / "installation" / f"{sku}.json").read_text(encoding="utf-8"))
        base = dict(IC["test_base"])
        rows, expect = [], {}
        for name, ch, exp in cases_for(rules, base):
            site = dict(base, **ch)
            r = evaluate(rules, site)
            rows.append({"case": name, "site_test_values": site, "verdict": r["verdict"], "expected": exp,
                         "items": [i for i in r["items"] if i["result"] != "적합 후보"]})
            expect[name] = r["verdict"] == exp
        res[sku] = rows
        checks[sku] = expect
    return {"note": "site_test_values 는 시험용으로 만든 값이다. 공식값·현장 실측값이 아니다. 결과는 '적합 후보'가 최고이며 설치 승인이 아니다.",
            "checker": "tools/modeling/water-purifier/install_check.py", "geometry": geometry_checks(), "results": res,
            "expected_vs_actual_all_pass": all(all(c.values()) for c in checks.values()), "expected_checks": checks}


def appearance():
    A = CFG["appearance"]
    rubric = A["rubric"]
    out = {}
    xp = ROOT / "_local" / "work" / F.id / "compare-xor.json"
    xor = json.loads(xp.read_text(encoding="utf-8")) if xp.exists() else {}
    for sku in F.skus:
        sc = F.sku_cfg(sku)
        views = sc.get("photo_views", CFG["photos"].get("views", {}))
        items = dict(A["common"], **A.get("by_sku", {}).get(sku, {}))
        items = {k: {"score": v[0], "max": rubric[k], "reason": v[1]} for k, v in items.items()}
        total = sum(i["score"] for i in items.values())
        out[sku] = {"photos": {v: f"{sc['photo_model']}_large-{m}.jpg" for v, m in views.items()},
                    "renders": [f"qa/renders/{sku}-{v}.png" for v in views],
                    "compare_images": [f"qa/compare/{sku}-{v}-compare.jpg (전달 ZIP 에만, 공식 사진 포함)" for v in views],
                    "silhouette_xor_percent": {v: xor.get(f"{sku}-{v}") for v in views},
                    "note": A.get("per_sku_note", {}).get(sku), "items": items, "total": total, "pass_90": total >= 90}
    return {"rubric": rubric, "scorer": "Claude (AI) 눈 비교 + 같은 카메라 실루엣 차이(XOR). 사람이 한 번 더 봐 주는 것을 권함",
            "meaning": "외관 비교 점수이며 실물 치수·설치 정확도가 아니다",
            "render": "최종 GLB 를 Blender Cycles 로 다시 불러와 공식 사진마다 맞춘 핀홀 카메라(metadata/photo-cameras.json)로 렌더 (tools/modeling/water-purifier/blender_render_qa.py)",
            "skus": out}


def main():
    for name, fn in [("dimension-check.json", dims), ("installation-tests.json", install_tests), ("appearance-score.json", appearance)]:
        (QA / name).write_text(json.dumps(fn(), ensure_ascii=False, indent=1), encoding="utf-8")
    d = json.loads((QA / "dimension-check.json").read_text(encoding="utf-8"))
    t = json.loads((QA / "installation-tests.json").read_text(encoding="utf-8"))
    a = json.loads((QA / "appearance-score.json").read_text(encoding="utf-8"))
    geo = {k: all(x.get("pass", True) for x in v.values()) for k, v in t["geometry"].items()}
    bad = {s: [k for k, ok in c.items() if not ok] for s, c in t["expected_checks"].items() if not all(c.values())}
    print(f"max dev {d['max_abs_dev_mm']} | install geometry {geo} expected all pass {t['expected_vs_actual_all_pass']} {bad if bad else ''} | "
          f"appearance {{{', '.join(f'{k}: {v['total']}' for k, v in a['skus'].items())}}}")


if __name__ == "__main__":
    main()
