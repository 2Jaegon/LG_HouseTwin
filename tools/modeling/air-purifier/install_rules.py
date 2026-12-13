"""SKU 마다 설치 규칙 JSON(metadata/installation/<SKU>.json)을 만든다. 값은 사양표·설명서(geometry-spec official).

사용: python tools/modeling/air-purifier/install_rules.py <FAMILY>
- official.install = {"kind": "floor"|"stand", "wall_min_mm" 또는 "side_min_mm", "text", "source": {manual, page}, (stand) "floor_text", "back_wall_test_text"}
  (각 SKU 설명서 '설치 장소 정하기'·'제품 규격' 쪽, _local/lge/air-purifier/manuals/)
- official.booster_on_h_mm: 설명서 '클린부스터 작동 시' 높이 (없으면 null)
- 공식 자료에 숫자가 없는 항목은 value: null + status '확인 필요'.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from family import ROOT, Family  # noqa: E402

TJ = json.loads((ROOT / "docs/modeling/air-purifier/targets.json").read_text(encoding="utf-8"))
T = {s["sku"]: s for g in TJ["groups"] for s in g["skus"]}


def main():
    F = Family(sys.argv[1])
    for sku in F.skus:
        sc, t = F.sku_cfg(sku), T[sku]
        O = F.outputs_of(sku)[0]
        G = F.geo(O["id"])
        off = G["official"]
        I = off["install"]
        bb = G["bbox_mm"]
        spec_src = {"title": "lge.co.kr 상세 페이지 사양표", "url": t["product_url"], "checked_at": "2026-12-07"}
        man = {"title": "LG 제품 사용 설명서(OWM)", **I["source"]}
        w = off["weight_kg"][sku] if isinstance(off.get("weight_kg"), dict) else t["official_spec"]["weight_kg"]
        r = {"sku": sku, "full_code": sc["full"], "install": I["kind"],
             "product_mm": {"body": {k: off["body_mm"][k] for k in ("w", "h", "d")}, "source": spec_src,
                            "glb_bbox": {k: bb[k] for k in ("w", "h", "d")}, "glb_bbox_basis": G.get("bbox_basis")},
             "weight_kg": {"value": w, "status": "공식", "source": spec_src},
             "footprint": {k: ({"value": bb[k], "status": "추정", "basis": G["bbox_wd_estimated"]} if G.get("bbox_wd_estimated") else {"value": bb[k], "status": "공식", "source": spec_src})
                           for k in ("w", "d")},
             "clearances": {"top_min": {"value": bb["h"], "status": "공식" if not G.get("bbox_h_estimated") else "추정", "text": "제품 높이(GLB bbox 높이)", "basis": G.get("bbox_basis")}}}
        if off.get("booster_on_h_mm"):
            r["clearances"]["top_operating"] = {"value": off["booster_on_h_mm"], "status": "공식", "text": "클린부스터 작동 시 높이 (설명서 제품 규격)", "source": man}
        if I["kind"] == "floor":
            r["install_type"] = "바닥에 놓는 형(이동형)"
            r["clearances"]["wall_min"] = {"value": I["wall_min_mm"], "status": "공식", "text": I["text"], "source": man,
                                           "rule": "미만이면 '확인 필요'(설명서: 확보되지 않으면 청정 능력이 떨어질 수 있음 — 설치 불가 문구 아님)"}
            r["reference_surfaces"] = {"floor": "GLB y=0 = 바닥", "centre": "GLB x=z=0 = 바닥 가운데(원통 축)", "top": f"GLB y = {bb['h']:g} mm"}
        else:
            r["install_type"] = "스탠드형(바닥, 하단 스탠드 조립)"
            r["clearances"]["side_min"] = {"value": I["side_min_mm"], "status": "공식", "text": I["text"], "source": man,
                                           "rule": "좌우 각각. 미만이면 '확인 필요'(청정 능력 저하 가능)"}
            r["clearances"]["back_wall_test"] = {"value": I.get("back_wall_test_mm"), "status": "공식(참고, 판정에 안 씀)", "text": I["back_wall_test_text"], "source": man}
            r["floor"] = {"text": I["floor_text"], "status": "공식", "rule": "바닥 직접(단단하고 수평, 턱 없는 곳). 아니면 부적합", "source": man}
            if I.get("wall_option_text"):
                r["wall_mount_option"] = {"text": I["wall_option_text"], "status": "공식(참고)", "note": "벽걸이형은 별도 SKU(…W, 이번 범위 밖)", "source": man}
            r["reference_surfaces"] = {"floor": "GLB y=0 = 바닥(스탠드 다리 끝)", "back": f"GLB z = {-bb['d'] / 2:g} mm (본체 뒷면)", "sides": f"GLB x = ±{bb['w'] / 2:g} mm"}
        r["policy"] = "결과는 '적합 후보'가 최고이며 설치 승인이 아니다"
        F.write(f"metadata/installation/{sku}.json", r)
    print("install rules", F.skus)


if __name__ == "__main__":
    main()
