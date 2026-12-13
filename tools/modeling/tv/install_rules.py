"""SKU 마다 설치 규칙 JSON(metadata/installation/<SKU>.json)을 만든다. 값은 사양표(geometry-spec official)와 사용설명서 문장.

사용: python tools/modeling/tv/install_rules.py <FAMILY>
- 설명서 쪽 번호는 build-config installation.manual_pages[<model_name>] (저장한 PDF 를 열어 찾은 쪽).
- 공식 자료에 숫자가 없는 항목은 value: null + status '확인 필요' (판정에 쓰지 않고 참고로만).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from family import ROOT, Family, glb_frame  # noqa: E402

F = Family(sys.argv[1])
T = {s["sku"]: s for g in json.loads((ROOT / "docs/modeling/tv/targets.json").read_text(encoding="utf-8"))["groups"] for s in g["skus"]}
MP = F.cfg["installation"]["manual_pages"]


def vesa_more(off, vh, man, pg):
    """선택 (115QNED90): 설명서 VESA 규격이 여럿이면 options·규격별 구멍 높이, 나사 규격이 설명서에 있으면 screw. 없으면 빈 dict (그룹 1~5 그대로)"""
    out = {}
    if len(off.get("vesa_options_mm") or []) > 1:
        out["options"] = off["vesa_options_mm"]
        out["options_note"] = "설명서 VESA 표의 규격 모두. w·h 는 options 첫째(코드 호환용)이며 어느 하나가 기본이라는 뜻이 아님"
        out["hole_center_h_by_option"] = {f"{v['w']}x{v['h']}": {"value": p["center_h_b"], "status": "사진 추정"} for v, p in zip(off["vesa_options_mm"], vh["patterns"])}
        out["source_manual"] = dict(man, page=pg["wall"])
    if vh.get("screw"):
        out["screw"] = {"value": vh["screw"], "count": vh.get("screw_count"), "status": "공식", "source": dict(man, page=pg["wall"])}
    return out


for sku in F.skus:
    sc, t = F.sku_cfg(sku), T[sku]
    O = F.output_of(sku)
    P = F.size(O["size"])
    off = P["official"]
    c, lift, bb = glb_frame(P, O["install"])
    g = lambda v: f"{round(v, 3):g}"  # noqa: E731
    pg = MP[sc["model_name"]]
    man = {"title": f"{sc['model_name']} 사용설명서", "date": t["manual"]["user_manual_pdf"]["date"], "url": t["manual"]["user_manual_pdf"]["url"],
           "local": t["local_files"]["user_manual_pdf"]}
    spec_src = {"title": "lge.co.kr 상세 페이지 사양표", "url": t["product_url"], "checked_at": "2026-12-03"}
    common = {
        "product_mm": {"without_stand": off["without_stand_mm"], "with_stand": off["with_stand_mm"], "source": spec_src,
                       **({"with_stand_note": off["with_stand_note"]} if off.get("with_stand_note") else {})},  # 선택: 포함 높이가 범위(115QNED90)
        "furniture_edge": {"text": "항상 TV가 지지 가구의 가장자리에 걸치지 않도록 주의하십시오.", "source": dict(man, page=pg["edge"]),
                           "rule": "스탠드 바닥 자리(폭×깊이)가 가구 윗면 안에 들어가야 한다"},
    }
    if O["install"] == "stand":
        rules = {"sku": sku, "full_code": sc["full"], "install_type": "스탠드형", **common,
                 "stand_footprint": {"w": {"value": off["stand_wd_mm"]["w"], "status": "공식", "source": spec_src},
                                     "d": {"value": off["stand_wd_mm"]["d"], "status": "공식", "source": spec_src}, "part": off["stand_part"]},
                 "clearances": {"ceiling_min": {"value": 100, "status": "공식", "text": "천장과 좌우 벽면에서 최소 10 cm 이상"},
                                "side_wall_min": {"value": 100, "status": "공식", "text": "천장과 좌우 벽면에서 최소 10 cm 이상"},
                                "back_wall_from_stand_min": {"value": 100, "status": "공식", "text": "스탠드와 뒤쪽 벽면의 사이가 최소 10 cm 이상"},
                                "note": "설명서 '(모델별로 상이할 수 있습니다.)'", "source": dict(man, page=pg["stand"], section="스탠드로 설치하기")},
                 "weight_kg": {"value": off["weight_kg"]["with_stand"], "status": "공식", "source": spec_src,
                               "furniture_load_rule": "가구 하중 기준 숫자는 공식 자료에 없음. 앱은 가구 허용 하중이 제품 무게보다 작으면 부적합, 값이 없으면 확인 필요로만 판정"},
                 "reference_surfaces": {"floor": "GLB y=0 = 다리 밑면 = 가구 윗면", "stand_back": f"GLB z = {g(c - P['stand']['toe_back_z'])} mm (뒤 발끝)",
                                        "tv_sides": f"GLB x = ±{g(bb['w'] / 2)} mm", "tv_top": f"GLB y = {g(bb['h'])} mm"}}
    else:
        bracket = off["wall_part"].split()[0]
        back_z = g(c - P["rear_plate"]["d"])
        rules = {"sku": sku, "full_code": sc["full"], "install_type": "벽걸이형", **{k: v for k, v in common.items() if k == "product_mm"},
                 "vesa": {"w": {"value": off["vesa_mm"]["w"], "status": "공식"}, "h": {"value": off["vesa_mm"]["h"], "status": "공식"}, "source": spec_src,
                          "screw": {"value": None, "status": "확인 필요", "reason": "나사 규격이 사양표·저장한 설명서에 없음"},
                          "hole_center_h_from_body_bottom": {"value": F.size(O["size"])["vesa_holes"]["center_h_b"], "status": "사진 추정", "reason": "공식 도면 없음 (m06 사진)"},
                          **vesa_more(off, F.size(O["size"])["vesa_holes"], man, pg)},
                 "bracket": {"included": off["wall_part"], "recommended": "LG 벽걸이 제품 사용을 권장", "other_bracket": "LG 에서 제공하지 않는 벽걸이는 외부 기기 연결을 위해 벽과의 거리가 충분히 확보된 제품",
                             "flush_note": "벽밀착 벽걸이로 제품을 설치한 경우 반드시 벽에 밀착해서 사용", "source": dict(man, page=pg["wall"], section="벽걸이로 설치하기")},
                 "wall_material": {"ok_examples": ["concrete", "natural_stone", "brick"], "text": "벽면이 콘크리트, 자연석, 조적 벽돌과 같이 TV의 무게를 충분히 견딜 수 있는 재질인지 확인",
                                   "status": "공식(예시 목록)", "source": dict(man, page=pg["wall"])},
                 "clearance": {"value": None, "status": "확인 필요", "text": "TV 통풍구가 막히지 않도록 제품 주변에 일정한 공간을 두어 설치", "reason": "숫자 없음 → 판정에 쓰지 않음"},
                 "wall_projection_depth_mm": {"value": None, "status": "확인 필요", "reason": f"{bracket} 장착 시 벽~뒷면 거리가 공식 자료에 없음. 웹 GLB 는 뒷면을 벽에 붙인 상태"},
                 "weight_kg": {"value": off["weight_kg"]["without_stand"], "status": "공식", "source": spec_src},
                 "reference_surfaces": {"wall": f"GLB z = {back_z} mm (뒤 가운데 판 = 벽면)", "body_bottom": "GLB y = 0",
                                        "vesa_center": f"GLB (0, {g(P['vesa_holes']['center_h_b'])}, {back_z}) mm (사진 추정)"}}
    rules["policy"] = "결과는 '적합 후보'가 최고이며 설치 승인이 아니다. 최종 확인은 설치 기사"
    F.write(f"metadata/installation/{sku}.json", rules)
print("install rules", F.skus)
