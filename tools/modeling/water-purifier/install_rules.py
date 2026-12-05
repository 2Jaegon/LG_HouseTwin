"""SKU 마다 설치 규칙 JSON(metadata/installation/<SKU>.json)을 만든다. 값은 사양표(geometry-spec official)와 LG 공식 정수기 설치가이드.

사용: python tools/modeling/water-purifier/install_rules.py <FAMILY>
- 설치가이드 숫자는 docs/modeling/water-purifier/targets.json install_guide (2026-12-05 조회, 그림은 _local/lge/water-purifier/install-guide/).
- 공식 자료에 숫자가 없는 항목은 value: null + status '확인 필요' (판정에 쓰지 않고 참고로만).
- 출력이 여럿인 SKU(빌트인 본체·파우셋)는 본체 출력(install 이 builtin_body 또는 첫 출력)의 공식값을 쓴다.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from family import ROOT, Family  # noqa: E402

TJ = json.loads((ROOT / "docs/modeling/water-purifier/targets.json").read_text(encoding="utf-8"))
IG = TJ["install_guide"]
T = {s["sku"]: s for g in TJ["groups"] for s in g["skus"]}
GUIDE = {"title": "LG 공식 정수기 설치가이드", "url": IG["url"], "checked_at": IG["queried_at"]}


def main():
    F = Family(sys.argv[1])
    IC = F.cfg.get("installation", {})
    for sku in F.skus:
        sc, t = F.sku_cfg(sku), T[sku]
        O = F.outputs_of(sku)[0]
        off = F.geo(O["id"])["official"]
        spec_src = {"title": "lge.co.kr 상세 페이지 사양표", "url": t["product_url"], "checked_at": "2026-12-05"}
        w = off["weight_kg"][sku] if isinstance(off.get("weight_kg"), dict) else t["official_spec"]["weight_kg"]
        r = {"sku": sku, "full_code": sc["full"], "install": O["install"],
             "product_mm": {"body": {k: off["body_mm"][k] for k in ("w", "h", "d")}, "source": spec_src},
             "weight_kg": {"value": w, "status": "공식" if w is not None else "확인 필요", "source": spec_src,
                           "load_rule": "받침 허용 하중 숫자는 공식 자료에 없음. 앱은 허용 하중이 제품 무게보다 작으면 부적합, 값이 없으면 확인 필요로만 판정 (물 무게 제외)"}}
        if off.get("with_outlet_mm"):
            r["product_mm"]["with_outlet"] = {k: off["with_outlet_mm"][k] for k in ("h", "d")}
            r["product_mm"]["with_outlet_source"] = off["with_outlet_mm"].get("source") or off["with_outlet_mm"].get("reason")
        if O["install"] == "desk":
            D = IG["desk"]
            fd = IC.get("footprint_d", {"value": off["body_mm"]["d"], "basis": "사양표 깊이(본체, 출수부 제외). 출수부는 위쪽에서 앞으로 나와 받침면에 닿지 않음"})
            r.update({
                "install_type": "데스크형(카운터 위)",
                "footprint": {"w": {"value": off["body_mm"]["w"], "status": "공식", "source": spec_src},
                              "d": {"value": fd["value"], "status": "공식", "basis": fd["basis"], "source": spec_src}},
                "clearances": {"top_min": {"value": D["top_clearance_mm"], "status": "공식", "text": D["total_height_note"]},
                               "back_wall_min": {"value": D["wall_clearance_mm"], "status": "공식", "text": "벽면 측으로 10mm"},
                               "side_min": {"value": D["side_clearance_mm"], "status": "공식", "text": "옆면 측으로 100mm 이상",
                                            "interpretation": "문구에 좌우 합인지 한쪽인지 없음. 여기서는 가까운 옆면(벽·물건) 하나까지 거리로 판정(보수적). jiye 카탈로그는 clearance_mm.side_total 100 으로 기록 → 웹개발자 결정"},
                               "note": D["note"], "source": GUIDE},
                "sink_hole": {"text": D["sink_hole_mm"], "status": "공식(참고)", "rule": "싱크대 타공은 설치 기사 작업. 앱 판정에 쓰지 않음", "source": GUIDE},
                "reference_surfaces": {"floor": "GLB y=0 = 받침(카운터) 윗면", "back": f"GLB z = {-F.geo(O['id'])['bbox_mm']['d'] / 2:g} mm (본체 뒷면)",
                                       "sides": f"GLB x = ±{off['body_mm']['w'] / 2:g} mm", "top": f"GLB y = {F.geo(O['id'])['bbox_mm']['h']:g} mm (출수부 윗면)"}})
        elif O["install"] == "stand":
            S = IG["stand"]
            r.update({
                "install_type": "스탠드형(바닥)",
                "footprint": {"w": {"value": off["body_mm"]["w"], "status": "공식", "source": spec_src}, "d": {"value": off["body_mm"]["d"], "status": "공식", "source": spec_src}},
                "clearances": {"back_wall_min": {"value": S["wall_gap_mm"][0], "status": "공식", "text": f"벽면과 {S['wall_gap_mm'][0] // 10}~{S['wall_gap_mm'][1] // 10} cm"},
                               "back_wall_max": {"value": S["wall_gap_mm"][1], "status": "공식", "text": "범위를 넘으면 확인 필요 (부적합 아님)"},
                               "top_cabinet_min": {"value": S["cabinet_top_clearance_mm"], "status": "공식", "text": "상부장과 최소 35 cm"},
                               "side_min": IC.get("stand_side_min", {"value": None, "status": "확인 필요", "reason": "설치가이드 스탠드 항목에 좌우 간격 숫자 없음"}),
                               "source": GUIDE},
                "floor": {"text": S["floor"], "status": "공식", "rule": "바닥에 직접(슬라이딩 선반·받침대 위는 부적합)", "source": GUIDE},
                "drain_hose": {"text": S["drain_hose"], "status": "공식", "source": GUIDE}})
        else:  # builtin: 본체는 싱크대 아래, 파우셋은 싱크대 상판 타공
            B = IG["builtin"]
            r.update({
                "install_type": "빌트인(언더싱크 본체 + 상판 파우셋)",
                "faucet_hole": {"dia": {"value": B["faucet_hole_dia_mm"], "status": "공식"}, "deco_ring_dia": {"value": B["deco_ring_dia_mm"], "status": "공식"},
                                "rule": "타공 지름은 파우셋 구멍 이상, 장식 링 지름 미만", "source": GUIDE},
                "under_sink": {"body_w": {"value": off["body_mm"]["w"], "status": "공식", "source": spec_src},
                               "body_h": {"value": off["body_mm"]["h"], "status": "공식", "source": spec_src},
                               "body_d": {"value": off["body_mm"]["d"], "status": "공식", "source": spec_src},
                               "back_wall_min": {"value": B["wall_clearance_mm"], "status": "공식"}, "side_min": {"value": B["side_clearance_mm"], "status": "공식"},
                               "faucet_to_body_max": {"value": B["faucet_to_body_max_mm"], "status": "공식"},
                               "source": GUIDE, "note": B["note"]},
                "other": {"under_sink_free_mm": B["under_sink_free_mm"], "power_hole_mm": B["power_hole_mm"], "raw_water_hole_mm": B["raw_water_hole_mm"],
                          "faucet_rotation_deg": B["faucet_rotation_deg"], "status": "공식(참고, 판정에 안 씀)", "source": GUIDE}})
        r["policy"] = "결과는 '적합 후보'가 최고이며 설치 승인이 아니다. 최종 확인은 설치 기사"
        F.write(f"metadata/installation/{sku}.json", r)
    print("install rules", F.skus)


if __name__ == "__main__":
    main()
