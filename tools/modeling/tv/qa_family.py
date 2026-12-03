"""TV 검수 기록: 출력별 치수 편차, 설치 형상 검사(가구 위 다리 접지·벽면 VESA 부착)와 규칙 경계 시험, 외관 채점표를 qa/ 에 쓴다.

사용: python tools/modeling/tv/qa_family.py <FAMILY>
입력: qa/fusion-reopen.json·glb-inspection.json (출력별), _local/work/<FAMILY>/fusion-build.json (VESA 구멍 중심), metadata/installation/<SKU>.json
시험 현장 값은 만든 시험값이다. 공식값·실측값으로 보고하지 않는다.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from family import ROOT, Family, glb_frame  # noqa: E402
from install_check import evaluate  # noqa: E402

F = Family(sys.argv[1])
QA = F.dir / "qa"
FR = json.loads((QA / "fusion-reopen.json").read_text(encoding="utf-8"))
GL = json.loads((QA / "glb-inspection.json").read_text(encoding="utf-8"))
FB = json.loads((ROOT / "_local" / "work" / F.id / "fusion-build.json").read_text(encoding="utf-8"))
CFG = F.cfg


def fus_bbox(oid, pred):
    b = [v for k, v in FR[oid]["f3d"]["bodies"].items() if pred(k)]
    return [min(x[0] for x in b), min(x[1] for x in b), min(x[2] for x in b), max(x[3] for x in b), max(x[4] for x in b), max(x[5] for x in b)]


def glb_bbox(oid, pred):
    n = [x["bbox_mm"] for x in GL[oid]["nodes"] if pred(x["name"])]
    return [min(x["min"][i] for x in n) for i in range(3)] + [max(x["max"][i] for x in n) for i in range(3)]


def dims():
    out = {}
    for O in F.outputs:
        oid = O["id"]
        P = F.size(O["size"])
        off = P["official"]
        src = "사양표 (lge.co.kr, 2026-12-03)"
        body = lambda k: not k.startswith("Stand")
        fa, fbd = fus_bbox(oid, lambda k: True), fus_bbox(oid, body)  # Fusion: x, y=깊이, z=높이
        ga, gbd = glb_bbox(oid, lambda n: True), glb_bbox(oid, lambda n: n not in ("Stand", "Logo"))  # GLB: x, y=높이, z=깊이
        vh = sorted(FB[oid]["vesa_hole_centres_mm"])
        vw, vhh = round(vh[-1][0] - vh[0][0], 3), round(max(p[1] for p in vh) - min(p[1] for p in vh), 3)
        rows = []
        if O["install"] == "stand":
            fs, gs = fus_bbox(oid, lambda k: k.startswith("Stand")), glb_bbox(oid, lambda n: n == "Stand")
            rows += [("전체 폭 W (스탠드 포함)", off["with_stand_mm"]["w"], fa[3] - fa[0], ga[3] - ga[0]),
                     ("전체 높이 H (스탠드 포함)", off["with_stand_mm"]["h"], fa[5] - fa[2], ga[4] - ga[1]),
                     ("전체 깊이 D (스탠드 포함)", off["with_stand_mm"]["d"], fa[4] - fa[1], ga[5] - ga[2]),
                     ("스탠드 폭", off["stand_wd_mm"]["w"], fs[3] - fs[0], gs[3] - gs[0]),
                     ("스탠드 깊이", off["stand_wd_mm"]["d"], fs[4] - fs[1], gs[5] - gs[2]),
                     ("몸체 높이 (스탠드 제외)", off["without_stand_mm"]["h"], fbd[5] - fbd[2], gbd[4] - gbd[1]),
                     ("몸체 깊이 (스탠드 제외)", off["without_stand_mm"]["d"], fbd[4] - fbd[1], gbd[5] - gbd[2]),
                     ("바닥~몸체 밑 (포함 높이 - 제외 높이)", off["with_stand_mm"]["h"] - off["without_stand_mm"]["h"], fbd[2], gbd[1])]
        else:
            rows += [("폭 W (스탠드 제외)", off["without_stand_mm"]["w"], fa[3] - fa[0], ga[3] - ga[0]),
                     ("높이 H (스탠드 제외)", off["without_stand_mm"]["h"], fa[5] - fa[2], ga[4] - ga[1]),
                     ("깊이 D (스탠드 제외, GLB 는 로고 데칼 0.05 포함)", off["without_stand_mm"]["d"], fa[4] - fa[1], ga[5] - ga[2]),
                     ("깊이 D (로고 데칼 뺀 몸체)", off["without_stand_mm"]["d"], fbd[4] - fbd[1], gbd[5] - gbd[2])]
        VL = off.get("vesa_options_mm") or [off["vesa_mm"]]
        if len(VL) == 1:
            rows += [("VESA 가로 간격", VL[0]["w"], vw, None), ("VESA 세로 간격", VL[0]["h"], vhh, None)]
        else:  # 선택: VESA 규격 여럿(115QNED90) — 규격마다 세로 간격이 맞는 구멍 줄이 있는지
            ys = sorted({p[1] for p in vh})
            span = lambda h: next((round(b - a, 3) for a in ys for b in ys if abs(b - a - h) < 0.01), vhh)  # noqa: E731
            rows += [("VESA 가로 간격", VL[0]["w"], vw, None)] + [(f"VESA 세로 간격 ({v['w']}×{v['h']})", v["h"], span(v["h"]), None) for v in VL]
        out[oid] = [{"item": n, "official_mm": o, "fusion_mm": round(f, 3), "glb_mm": None if g is None else round(g, 3),
                     "dev_fusion_mm": round(f - o, 3), "dev_glb_mm": None if g is None else round(g - o, 3), "source": src} for n, o, f, g in rows]
    allrows = [r for v in out.values() for r in v]
    body_only = [r for r in allrows if "데칼 0.05" not in r["item"]]
    return {"family_id": F.id, "measured_from": ["qa/fusion-reopen.json (F3D 다시 열기, 출력별)", "qa/glb-inspection.json (최종 GLB accessor)",
                                                  "_local/work/<FAMILY>/fusion-build.json (VESA 구멍 원통 면 중심)"],
            "outputs": out,
            "max_abs_dev_mm": max(abs(r["dev_glb_mm"] if r["dev_glb_mm"] is not None else r["dev_fusion_mm"]) for r in allrows),
            "max_abs_dev_mm_without_logo_decal": max(abs(r["dev_glb_mm"] if r["dev_glb_mm"] is not None else r["dev_fusion_mm"]) for r in body_only),
            "note": "외관 점수로 치수 편차를 상쇄하지 않는다. 벽걸이 GLB 깊이 +0.05 mm 는 턱 앞 로고 데칼 면(Logo). 스탠드형은 데칼이 bbox 안"}


def geometry_checks():
    res = {}
    for O in F.outputs:
        oid = O["id"]
        P = F.size(O["size"])
        nodes = {n["name"]: n["bbox_mm"] for n in GL[oid]["nodes"]}
        if O["install"] == "stand":
            st = nodes["Stand"]
            others = min(v["min"][1] for k, v in nodes.items() if k != "Stand")
            res[oid] = {"floor_contact": {"stand_min_y_mm": st["min"][1], "pass": abs(st["min"][1]) < 1e-6},
                        "only_legs_touch_floor": {"lowest_other_part_y_mm": round(others, 3), "pass": others >= P["stand"]["body_lift"] - 1e-3},
                        "stand_footprint_mm": {"x": [st["min"][0], st["max"][0]], "z": [st["min"][2], st["max"][2]],
                                               "pass": abs(st["max"][0] - st["min"][0] - P["official"]["stand_wd_mm"]["w"]) < 0.01 and abs(st["max"][2] - st["min"][2] - P["official"]["stand_wd_mm"]["d"]) < 0.01},
                        "centre_of_footprint_vs_origin_mm": [round((st["min"][0] + st["max"][0]) / 2, 3), round((st["min"][2] + st["max"][2]) / 2, 3)]}
        else:
            back = min(v["min"][2] for v in nodes.values())
            plate = nodes["RearPlate"]["min"][2]
            c, lift, bbox = glb_frame(P, "wall")
            vh = FB[oid]["vesa_hole_centres_mm"]
            res[oid] = {"wall_plane_z_mm": back, "rear_plate_is_contact": {"rear_plate_min_z_mm": plate, "pass": abs(plate - back) < 1e-3},
                        "back_plane_at_half_depth": {"expected_mm": -bbox["d"] / 2, "pass": abs(back + bbox["d"] / 2) < 0.01},
                        "vesa_holes_glb_mm": [[x, y, back] for x, y in sorted(vh)],
                        "vesa_pattern_pass": sorted({abs(x) for x, _ in vh}) == [P["official"]["vesa_mm"]["w"] / 2] and round(max(y for _, y in vh) - min(y for _, y in vh), 3) == P["official"]["vesa_mm"]["h"],
                        "vesa_center_h_mm": round(sum(y for _, y in vh) / 4, 3), "vesa_center_h_status": "사진 추정 (공식 도면 없음)"}
            VL = P["official"].get("vesa_options_mm")
            if VL and len(VL) > 1:  # 선택: VESA 규격 여럿 — 규격마다 네 구멍이 다 있는지
                hs = {(round(abs(x), 2), round(y, 2)) for x, y in vh}
                pats = P["vesa_holes"]["patterns"]
                res[oid]["vesa_pattern_pass"] = all((round(v["w"] / 2, 2), round(p["center_h_b"] + s * v["h"] / 2, 2)) in hs for v, p in zip(VL, pats) for s in (-1, 1))
                res[oid]["vesa_center_h_mm"] = {f"{v['w']}x{v['h']}": p["center_h_b"] for v, p in zip(VL, pats)}
    return res


def install_tests():
    IC = CFG["installation"]
    res, checks = {}, {}
    for sku in F.skus:
        rules = json.loads((F.dir / "metadata" / "installation" / f"{sku}.json").read_text(encoding="utf-8"))
        rows, expect = [], {}
        size = F.output_of(sku)["size"]
        if rules["install_type"] == "스탠드형":
            base = dict(IC.get("stand_test_base_by_size", {}).get(size, IC.get("stand_test_base")))  # 크기별 시험 기준값이 있으면 그것
            fp, cl = rules["stand_footprint"], rules["clearances"]
            cases = [("기준값 그대로", {}, "적합 후보"),
                     ("가구 폭 = 스탠드 폭", {"furniture_w": fp["w"]["value"]}, "적합 후보"), ("가구 폭 = 스탠드 폭 -1", {"furniture_w": fp["w"]["value"] - 1}, "부적합"),
                     ("가구 깊이 = 스탠드 깊이", {"furniture_d": fp["d"]["value"]}, "적합 후보"), ("가구 깊이 = 스탠드 깊이 -1", {"furniture_d": fp["d"]["value"] - 1}, "부적합"),
                     ("뒤 벽 100", {"back_gap": 100}, "적합 후보"), ("뒤 벽 99", {"back_gap": 99}, "부적합"),
                     ("좌우 벽 100", {"side_gap": 100}, "적합 후보"), ("좌우 벽 99", {"side_gap": 99}, "부적합"),
                     ("천장 100", {"ceiling_gap": 100}, "적합 후보"), ("천장 99", {"ceiling_gap": 99}, "부적합"),
                     ("가구 하중 = 제품 무게", {"furniture_load_kg": rules["weight_kg"]["value"]}, "적합 후보"),
                     ("가구 하중 < 제품 무게", {"furniture_load_kg": rules["weight_kg"]["value"] - 0.1}, "부적합"),
                     ("가구 하중 값 누락", {"furniture_load_kg": None}, "확인 필요"), ("뒤 벽 값 누락", {"back_gap": None}, "확인 필요")]
        else:
            base = dict(IC.get("wall_test_base_by_size", {}).get(size, IC.get("wall_test_base")))
            ww, wh = base["wall_w"], base["wall_h"]
            vw, vh = rules["vesa"]["w"]["value"], rules["vesa"]["h"]["value"]  # 사양표 VESA, 안 맞는 거치대는 각 +100
            tw, th = rules["product_mm"]["without_stand"]["w"], rules["product_mm"]["without_stand"]["h"]
            cases = [(f"기준값 그대로 (콘크리트·{base['bracket']})", {}, "적합 후보"), ("벽 재질 자연석", {"wall_material": "natural_stone"}, "적합 후보"),
                     ("벽 재질 석고보드", {"wall_material": "gypsum_board"}, "확인 필요"), ("벽 재질 값 누락", {"wall_material": None}, "확인 필요"),
                     (f"다른 거치대 VESA {vw}×{vh}", {"bracket": f"OTHER-{vw}", "bracket_vesa_w": vw, "bracket_vesa_h": vh}, "확인 필요"),
                     (f"다른 거치대 VESA {vw + 100}×{vh + 100}", {"bracket": f"OTHER-{vw + 100}", "bracket_vesa_w": vw + 100, "bracket_vesa_h": vh + 100}, "부적합"),
                     *[(f"다른 거치대 VESA {o['w']}×{o['h']} (설명서 둘째 이후 규격)", {"bracket": f"OTHER-{o['w']}x{o['h']}", "bracket_vesa_w": o["w"], "bracket_vesa_h": o["h"]}, "확인 필요")
                       for o in rules["vesa"].get("options", [])[1:]],
                     ("벽 폭 = TV 폭 (왼쪽 0)", {"wall_w": tw, "tv_x_from_left": 0}, "적합 후보"), ("벽 폭 = TV 폭 -1", {"wall_w": tw - 1, "tv_x_from_left": 0}, "부적합"),
                     ("TV 위끝 = 벽 위끝", {"mount_bottom": wh - th}, "적합 후보"), ("TV 위끝 = 벽 위끝 +1", {"mount_bottom": wh - th + 1}, "부적합"),
                     ("벽 크기 값 누락", {"wall_w": None}, "확인 필요")]
        for name, ch, exp in cases:
            site = dict(base, **ch)
            r = evaluate(rules, site)
            rows.append({"case": name, "site_test_values": site, "verdict": r["verdict"], "expected": exp,
                         "items": [i for i in r["items"] if i["result"] != "적합 후보"], "reference": r["reference"]})
            expect[name] = r["verdict"] == exp
        res[sku] = rows
        checks[sku] = expect
    return {"note": "site_test_values 는 시험용으로 만든 값이다. 공식값·현장 실측값이 아니다. 결과는 '적합 후보'가 최고이며 설치 승인이 아니다.",
            "checker": "tools/modeling/tv/install_check.py", "geometry": geometry_checks(), "results": res,
            "expected_vs_actual_all_pass": all(all(c.values()) for c in checks.values()), "expected_checks": checks}


def appearance():
    A = CFG["appearance"]
    rubric = A["rubric"]
    ph = CFG["photos"]
    out = {}
    for sku in F.skus:
        sc = F.sku_cfg(sku)
        sc_items = dict(A["common"], **A.get("by_output", {}).get(F.output_of(sku)["id"], {}))  # 출력(크기×설치)별로 다른 항목만 덮어씀
        items = {k: {"score": v[0], "max": rubric[k], "reason": v[1]} for k, v in sc_items.items()}
        total = sum(i["score"] for i in items.values())
        out[sku] = {"photos": {v: f"{sc['photo_model']} large-{ph[v]}.jpg" for v in ("front", "side", "back", "oblique")},
                    "renders": [f"qa/renders/{sku}-{v}.png" for v in ("front", "side", "back", "oblique", "logo")],
                    "compare_images": [f"qa/compare/{sku}-{v}-compare.jpg (전달 ZIP 에만, 공식 사진 포함)" for v in ("front", "side", "back", "oblique")],
                    "note": A["per_sku_note"].get(sku), "items": items, "total": total, "pass_90": total >= 90}
    xp = ROOT / "_local" / "work" / F.id / "compare-xor.json"
    return {"rubric": rubric, "scorer": "Claude (AI) 눈 비교 + 같은 배율 실루엣 차이(XOR). 사람이 한 번 더 봐 주는 것을 권함",
            "meaning": "외관 비교 점수이며 실물 치수·설치 정확도가 아니다",
            "render": "최종 GLB 를 Blender Cycles 로 다시 불러와 사진과 같은 px/mm 정사영(정면·옆·뒤)과 맞춘 원근(사선)으로 렌더 (tools/modeling/tv/blender_render_qa.py)",
            "silhouette_xor_percent": json.loads(xp.read_text(encoding="utf-8")) if xp.exists() else None, "skus": out}


def main():
    for name, fn in [("dimension-check.json", dims), ("installation-tests.json", install_tests), ("appearance-score.json", appearance)]:
        (QA / name).write_text(json.dumps(fn(), ensure_ascii=False, indent=1), encoding="utf-8")
    d = json.loads((QA / "dimension-check.json").read_text(encoding="utf-8"))
    t = json.loads((QA / "installation-tests.json").read_text(encoding="utf-8"))
    a = json.loads((QA / "appearance-score.json").read_text(encoding="utf-8"))
    geo = {k: all(x.get("pass", True) for x in v.values() if isinstance(x, dict)) and v.get("vesa_pattern_pass", True) for k, v in t["geometry"].items()}
    print(f"max dev {d['max_abs_dev_mm']} (body {d['max_abs_dev_mm_without_logo_decal']}) | install geometry {geo} expected all pass {t['expected_vs_actual_all_pass']} | "
          f"appearance {{{', '.join(f'{k}: {v['total']}' for k, v in a['skus'].items())}}}")


if __name__ == "__main__":
    main()
