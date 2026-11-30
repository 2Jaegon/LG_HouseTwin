"""BEI3AN-E 검수 기록: 치수 편차, 설치 규칙 경계 시험, 외관 채점표를 qa/에 쓴다.

사용: python tools/modeling/induction/qa_bei3an_e.py
입력: qa/fusion-reopen.json, qa/glb-inspection.json, metadata/installation/<SKU>.json
시험에 쓰는 현장 값은 만든 시험값이다. 공식값·실측값으로 보고하지 않는다.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).parent))
from install_check import evaluate  # noqa: E402

FAM = ROOT / "models" / "lg" / "induction" / "BEI3AN-E"
QA = FAM / "qa"
SKUS = ["BEI3ANHLE", "BEI3ANBLE", "BEI3ANPLE"]


def bb_size(b):
    return [round(b[3] - b[0], 3), round(b[4] - b[1], 3), round(b[5] - b[2], 3)]


def dims():
    fr = json.loads((QA / "fusion-reopen.json").read_text(encoding="utf-8"))["f3d"]["bodies"]
    gl = {n["name"]: n["bbox_mm"] for n in json.loads((QA / "glb-inspection.json").read_text(encoding="utf-8"))["nodes"]}
    g = lambda name: [gl[name]["max"][i] - gl[name]["min"][i] for i in range(3)]  # GLB: x=W, y=H, z=D
    fus = lambda key: bb_size(fr[key])  # Fusion: x=W, y=D, z=H
    glass_w = fus("CeramicGlass/CeramicGlass")[0]
    glass_d = round(fr["CeramicGlass/CeramicGlass"][4] - fr["ControlGlass/ControlGlass"][1], 3)
    total_h = round(fr["CeramicGlass/CeramicGlass"][5] - fr["LowerBody/LowerBody"][2], 3)
    glb_total = json.loads((QA / "glb-inspection.json").read_text(encoding="utf-8"))["size_mm"]
    rows = [
        ("제품 폭 W", 580, glass_w, glb_total["x_w"], "M1 #topic_34", "유리 좌우 끝"),
        ("제품 깊이 D", 520, glass_d, glb_total["z_d"], "M1 #topic_34", "유리 앞뒤 끝"),
        ("제품 높이 H", 59, total_h, glb_total["y_h"], "M1 #topic_34", "유리 윗면~본체 바닥 (GLB는 인쇄 면 0.05 포함)"),
        ("매입 본체 폭", 550, fus("LowerBody/LowerBody")[0], round(g("LowerBody")[0], 2), "M1 #topic_34", "본체 좌우"),
        ("매입 본체 깊이", 470, fus("LowerBody/LowerBody")[1], round(g("LowerBody")[2], 2), "M1 #topic_34", "본체 앞뒤"),
        ("매입 깊이", 55, fus("LowerBody/LowerBody")[2], round(g("LowerBody")[1], 2), "M1 #topic_9·#topic_34", "조리대 윗면(z=0)~본체 바닥"),
        ("타공 검사 폭", 560, fus("Check_Cutout/Check_Cutout")[0], None, "M1 #topic_34", "검사용 형상 (GLB에 없음)"),
        ("타공 검사 깊이", 480, fus("Check_Cutout/Check_Cutout")[1], None, "M1 #topic_34", "검사용 형상"),
        ("상판 윗면~받침판", 65, fus("Check_Cutout/Check_Cutout")[2], None, "M1 #topic_9 e", "검사용 형상"),
    ]
    out = []
    for name, off, f, w, src, ref in rows:
        out.append({"item": name, "official_mm": off, "fusion_mm": f, "glb_mm": w, "dev_fusion_mm": round(f - off, 3),
                    "dev_glb_mm": None if w is None else round(w - off, 3), "source": src, "reference_surface": ref})
    return {"family_id": "BEI3AN-E", "measured_from": ["qa/fusion-reopen.json (F3D 다시 열기)", "qa/glb-inspection.json (최종 GLB accessor)"],
            "rows": out, "max_abs_dev_mm": max(abs(r["dev_glb_mm"] if r["dev_glb_mm"] is not None else r["dev_fusion_mm"]) for r in out),
            "note": "외관 점수로 치수 편차를 상쇄하지 않는다. GLB 높이 +0.05 mm 는 유리 위 인쇄 면(GlassPrint) 때문."}


def install_tests():
    base = dict(cutout_w=560, cutout_d=480, depth_below_top=65, countertop_t=25, bottom_to_support=10, wall_gap=50, hood_gap=600, below="none")
    cases = [("기준값 그대로", {})]
    for k, lab in [("cutout_w", "타공 폭"), ("cutout_d", "타공 깊이"), ("depth_below_top", "상판 윗면~받침판"), ("countertop_t", "상판 두께"),
                   ("bottom_to_support", "제품 바닥~받침판"), ("wall_gap", "벽 간격"), ("hood_gap", "후드 간격")]:
        cases += [(f"{lab} 직전(-1)", {k: base[k] - 1}), (f"{lab} 직후(+1)", {k: base[k] + 1})]
    cases += [("아래 식기세척기 19", {"below": "dishwasher", "bottom_to_below": 19}), ("아래 식기세척기 20", {"below": "dishwasher", "bottom_to_below": 20}),
              ("아래 오븐 9", {"below": "oven", "bottom_to_below": 9}), ("아래 오븐 10", {"below": "oven", "bottom_to_below": 10}),
              ("아래 정수기(근거 없음)", {"below": "water_purifier", "bottom_to_below": 50}),
              ("타공 폭 값 누락", {"cutout_w": None}), ("후드 간격 값 누락", {"hood_gap": None})]
    res = {}
    for sku in SKUS:
        rules = json.loads((FAM / "metadata" / "installation" / f"{sku}.json").read_text(encoding="utf-8"))
        rows = []
        for name, ch in cases:
            site = dict(base, **ch)
            r = evaluate(rules, site)
            rows.append({"case": name, "site_test_values_mm": site, "verdict": r["verdict"], "items": [i for i in r["items"] if i["result"] != "적합 후보"]})
        fs = evaluate(rules, {"case_model": "HZ6085AD", "wall_gap": 50, "hood_gap": 600}, "freestanding_case")
        fs_bad = evaluate(rules, {"case_model": "HZ6085AA", "wall_gap": 50, "hood_gap": 600}, "freestanding_case")
        bic = evaluate(rules, {}, "built_in_case")
        rows += [{"case": "프리스탠딩 HZ6085AD", "verdict": fs["verdict"]}, {"case": "프리스탠딩 HZ6085AA(다른 모델용)", "verdict": fs_bad["verdict"]},
                 {"case": "빌트인 케이스", "verdict": bic["verdict"]}]
        res[sku] = rows
    verdicts = {sku: {r["case"]: r["verdict"] for r in rows} for sku, rows in res.items()}
    expect = {"기준값 그대로": "적합 후보", "타공 폭 직전(-1)": "부적합", "타공 폭 직후(+1)": "확인 필요", "상판 두께 직전(-1)": "부적합",
              "제품 바닥~받침판 직전(-1)": "부적합", "벽 간격 직전(-1)": "부적합", "후드 간격 직후(+1)": "적합 후보",
              "아래 식기세척기 19": "부적합", "아래 식기세척기 20": "적합 후보", "아래 오븐 9": "부적합", "아래 정수기(근거 없음)": "확인 필요",
              "타공 폭 값 누락": "확인 필요", "후드 간격 값 누락": "확인 필요", "프리스탠딩 HZ6085AD": "적합 후보",
              "프리스탠딩 HZ6085AA(다른 모델용)": "확인 필요", "빌트인 케이스": "확인 필요"}
    checks = {sku: {k: v[k] == e for k, e in expect.items()} for sku, v in verdicts.items()}
    return {"note": "site_test_values_mm 는 시험용으로 만든 값이다. 공식값·현장 실측값이 아니다. 결과는 '적합 후보'가 최고이며 설치 승인이 아니다.",
            "checker": "tools/modeling/induction/install_check.py", "results": res,
            "expected_vs_actual_all_pass": all(all(c.values()) for c in checks.values()), "expected_checks": checks}


def appearance():
    rubric = {"silhouette": 30, "burners": 25, "controls_logo": 20, "glass_frame_color": 15, "side_lower": 10}
    common = {
        "silhouette": (28, "외곽·두께·하부 본체 비율이 세 구도에서 맞음. 본체 윗단 플랜지·작은 부품 일부 생략(-2)"),
        "burners": (23, "화구 3개와 표시선 위치가 위에서 본 사진과 1% 안에서 맞음. 표시선이 사진보다 옅음(-2)"),
        "controls_logo": (17, "조작부 글자·눈금·선택 아이콘·숫자 표시·잠금/Wi-Fi 배치 맞음. 아이콘 단순화, 작은 글자 선명도 낮음, LG 로고 단순 표현(-3)"),
        "glass_frame_color": (14, "흰 세라믹 유리, 조작부 유리 색, 어두운 경계선 일치. 유리 반사감 차이(-1)"),
        "side_lower": (8, "양옆 환기구·앞 고정부품·나사 표현. 왼쪽 환기구 위치는 오른쪽과 같다고 가정, 슬롯 안 명암 차이(-2)"),
    }
    color = {"BEI3ANHLE": "조작부 미스트 에센스 화이트: 사진처럼 조리부보다 살짝 회색", "BEI3ANBLE": "조작부 미스트 베이지: 사진과 같은 베이지", "BEI3ANPLE": "조작부 미스트 핑크: 사진과 같은 분홍"}
    out = {}
    for sku in SKUS:
        items = {k: {"score": v[0], "max": rubric[k], "reason": v[1]} for k, v in common.items()}
        items["glass_frame_color"]["reason"] += f" / {color[sku]}"
        total = sum(i["score"] for i in items.values())
        out[sku] = {"photos": {"top": f"{sku} large-m01.jpg", "oblique": f"{sku} large-m03.jpg", "side": f"{sku} large-m04.jpg"},
                    "renders": [f"qa/renders/{sku}-top.png", f"qa/renders/{sku}-oblique.png", f"qa/renders/{sku}-side.png"],
                    "compare_images": [f"qa/compare/{sku}-{v}-compare.jpg (전달 ZIP에만, 공식 사진 포함)" for v in ("top", "oblique", "side")],
                    "items": items, "total": total, "pass_90": total >= 90}
    return {"rubric": rubric, "scorer": "Claude (AI) 눈 비교. 사람이 한 번 더 봐 주는 것을 권함. 90은 경계 통과",
            "meaning": "외관 비교 점수이며 실물 치수·설치 정확도가 아니다", "render": "최종 GLB를 Blender Cycles로 다시 불러와 렌더 (tools/modeling/induction/blender_render_qa.py)",
            "skus": out}


def main():
    QA.mkdir(exist_ok=True)
    for name, fn in [("dimension-check.json", dims), ("installation-tests.json", install_tests), ("appearance-score.json", appearance)]:
        d = fn()
        (QA / name).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        print(name, "ok")
    d = json.loads((QA / "dimension-check.json").read_text(encoding="utf-8"))
    print("max dev", d["max_abs_dev_mm"], [(r["item"], r["dev_fusion_mm"], r["dev_glb_mm"]) for r in d["rows"]])
    t = json.loads((QA / "installation-tests.json").read_text(encoding="utf-8"))
    print("install expected all pass:", t["expected_vs_actual_all_pass"])
    a = json.loads((QA / "appearance-score.json").read_text(encoding="utf-8"))
    print("appearance", {k: v["total"] for k, v in a["skus"].items()})


if __name__ == "__main__":
    main()
