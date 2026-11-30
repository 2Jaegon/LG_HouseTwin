"""LGE.COM 상세 페이지 원문(_local/lge)에서 인덕션 전수 목록을 만든다.

사용: python tools/modeling/induction/build_inventory.py
입력: _local/lge/pdp.json, _local/lge/html/<slug>.html  (lge_pdp.py로 받은 것)
출력: docs/modeling/induction/inventory.json, docs/modeling/induction/inventory.md

판정은 공식 상세 페이지 사양표의 '화구 > 사양' 값만 쓴다. 제품명으로 판정하지 않는다.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "_local" / "lge"
OUT = ROOT / "docs" / "modeling" / "induction"
CHECKED_AT = "2026-11-30"
CATEGORY_URL = "https://www.lge.co.kr/category/electric-ranges"

STATUS_KO = {
    "ACTIVE": "현행 판매",
    "SOLD_OUT": "품절(페이지 유지)",
    "DISCONTINUED": "단종(페이지만 남음)",
    "NOT_FOR_SALE": "판매 전/미판매(페이지 등록)",
    "READY_FOR_SALE": "판매 준비(페이지 등록)",
}
# 대표 1종: 같은 상세 페이지의 색상 옵션 3개. 형상 공유는 사진 대조 뒤 확정한다.
REPRESENTATIVE = {"BEI3ANHLE", "BEI3ANBLE", "BEI3ANPLE"}


def flight(slug):
    h = (SRC / "html" / f"{slug}.html").read_text(encoding="utf-8")
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', h, re.S)
    return "".join(json.loads('"' + c + '"') for c in chunks)


def grouped_spec(txt):
    g = {}
    for title, items in re.findall(r'\{"title":"([^"]*)","items":\[(.*?)\]\}', txt):
        for n, v in re.findall(r'"name":"([^"]*)","value":"([^"]*)"', items):
            g.setdefault(f"{title}/{n}", v)
    return g


def own_status(txt, sku):
    m = re.search(r'"modelName":"%s".{0,400}?"modelStatusCode":"(\w+)"' % re.escape(sku), txt, re.S)
    if m:
        return m.group(1)
    m = re.search(r'"modelStatusCode":"(\w+)"', txt)
    return m.group(1) if m else None


def dims(s):
    nums = [int(n) for n in re.findall(r"\d+", s or "")]
    return nums if len(nums) == 3 else None


def main():
    pdp = json.loads((SRC / "pdp.json").read_text(encoding="utf-8"))
    listed = [s for s in pdp if s in LISTED]
    rows, bundles = [], []
    for slug, x in pdp.items():
        if "error" in x:
            rows.append({"slug": slug, "error": x["error"]})
            continue
        txt = flight(slug)
        g = grouped_spec(txt)
        title = (x.get("title") or "").split(" | ")[0].strip()
        url = x["final_url"].replace("https://www.lge.co.kr", "")
        burner = g.get("화구/사양")
        full = [c for c in x["full_codes"] if c.upper().startswith(slug.upper().replace("-", "-"))]
        sku = slug.upper()
        if slug[0].isdigit():  # 식기세척기 + 인덕션 묶음 상품
            comp = re.findall(r"\b(BE[IF]3[A-Z0-9]{4,6})\b", txt)
            comp = max(set(comp), key=comp.count) if comp else None
            bundles.append({"bundle_code": full[0] if full else sku, "title": title, "induction_sku": comp,
                            "install_type_spec": g.get("기본 사양/설치타입"), "url": "https://www.lge.co.kr" + url,
                            "listed_in_category": slug in LISTED})
            continue
        status = own_status(txt, sku)
        if burner is None:
            kind, include, reason = "unknown", False, "사양표에 화구 사양 없음 [확인 필요]"
        elif "라디언트" in burner or "하이라이트" in burner:
            kind, include, reason = "hybrid", False, f"하이브리드 제외 (화구 사양: {burner})"
        elif re.fullmatch(r"인덕션 \d구( \(와이드존\))?", burner):
            kind, include, reason = "induction", True, None
        else:
            kind, include, reason = "unknown", False, f"화구 사양 해석 불가: {burner} [확인 필요]"
        portable = "포터블" in title
        rows.append({
            "sku": sku,
            "full_code": full[0] if full else None,
            "channel": "LGE.COM 공식몰",
            "checked_at": CHECKED_AT,
            "url": "https://www.lge.co.kr" + url,
            "listed_in_category": slug in LISTED,
            "status": status,
            "status_ko": STATUS_KO.get(status, "[확인 필요]"),
            "title": title,
            "burner_spec": burner,
            "kind": kind,
            "include": include,
            "exclude_reason": reason,
            "color_label_official": g.get("디자인/글라스컬러"),
            "glass_spec": g.get("디자인/글라스"),
            "control_spec": g.get("디자인/조작방법"),
            "product_dims_mm_spec": {"raw": g.get("크기/무게/제품 크기 (WXHXD,mm)"), "order": "W x H x D",
                                     "values": dims(g.get("크기/무게/제품 크기 (WXHXD,mm)")),
                                     "source": "제품 상세 사양표 '크기/무게 > 제품 크기 (WXHXD,mm)'"},
            "cutout_mm_spec": {"raw": g.get("크기/무게/싱크대 타공치수 (W X H X D)(mm)"), "order": "W x H x D",
                               "values": dims(g.get("크기/무게/싱크대 타공치수 (W X H X D)(mm)")),
                               "source": "제품 상세 사양표 '크기/무게 > 싱크대 타공치수 (W X H X D)(mm)'",
                               "note": "사양표 값. 허용 범위·코너 반경·상판 두께·이격은 설치 설명서로 따로 확인"},
            "release": g.get("고지정보/동일모델의 출시년월"),
            "color_options_on_page": [c["modelName"] for c in x.get("colors", [])],
            "install_configs": {"built_in": "사양표 타공치수 있음 — 설치 설명서 확인 전", "case": "[확인 필요]",
                                "portable": portable},
            "series_tag": (re.match(r"(BE[IF]3[A-Z]{2})", sku) or [None, None])[1] or sku,
            "family_id": "BEI3AN-E" if sku in REPRESENTATIVE else None,
            "family_status": "대표 후보 — 사진 대조 전" if sku in REPRESENTATIVE else "미정 — 사진 대조 필요",
            "modeling_status": "대표 후보 · 미착수" if sku in REPRESENTATIVE else ("보류 — 포터블(설치형 아님), 제작 여부 결정 필요" if portable and include else ("제외" if not include else "미착수")),
        })
    inc = [r for r in rows if r.get("include")]
    built_in = [r for r in inc if not r["install_configs"]["portable"]]
    summary = {
        "checked_at": CHECKED_AT,
        "category_url": CATEGORY_URL,
        "category_cards": len(LISTED),
        "pages_read": len(pdp),
        "pure_induction_skus": len(inc),
        "pure_induction_built_in_skus": len(built_in),
        "pure_induction_portable_skus": len(inc) - len(built_in),
        "by_status": {k: sum(1 for r in inc if r["status"] == k) for k in sorted({r["status"] for r in inc}, key=str)},
        "excluded_hybrid_skus": sorted(r["sku"] for r in rows if r.get("kind") == "hybrid"),
        "bundles_not_counted": len(bundles),
        "unique_shapes": None,
        "unique_shapes_note": "형상 그룹은 공식 사진·도면 대조 뒤 확정한다. 지금은 집계하지 않는다.",
        "not_checked": ["LG 공식 B2B·SKS 채널", "케이스(프리스탠딩) 설치 구성", "설치 설명서 기준 타공 허용 범위"],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    data = {"summary": summary, "skus": sorted(rows, key=lambda r: (not r.get("include", False), r.get("series_tag") or "", r.get("sku") or "")),
            "bundles": bundles}
    (OUT / "inventory.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

    md = ["# LG 순수 인덕션 전수 목록", "",
          f"- 확인일: {CHECKED_AT} · 채널: LGE.COM 공식몰 ([전기레인지 목록]({CATEGORY_URL}), 상품 {len(LISTED)}개를 마지막 페이지까지 확인)",
          "- 판정 근거: 각 상세 페이지 사양표의 `화구 > 사양` 값. 제품명으로 판정하지 않았다.",
          "- 색상 옵션(같은 상세 페이지의 다른 모델코드)은 각각 열어 따로 확인했다.",
          f"- 순수 인덕션 SKU **{summary['pure_induction_skus']}개** (빌트인 {summary['pure_induction_built_in_skus']} · 포터블 {summary['pure_induction_portable_skus']})",
          f"- 상태별: " + ", ".join(f"{STATUS_KO.get(k, k)} {v}" for k, v in summary["by_status"].items()),
          "- 고유 형상 수: **미집계** (공식 사진·도면 대조 뒤 확정)",
          "- 아직 확인하지 않음: " + ", ".join(summary["not_checked"]), "",
          "## 순수 인덕션", "",
          "| SKU | 전체 코드 | 상태 | 목록 노출 | 화구 | 글라스 색상(공식) | 제품 크기 W×H×D | 사양표 타공 W×H×D | 출시 | 형상 그룹 | 모델링 |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in data["skus"]:
        if not r.get("include"):
            continue
        md.append(f"| [{r['sku']}]({r['url']}) | {r['full_code'] or '-'} | {r['status_ko']} | {'O' if r['listed_in_category'] else '색상 옵션'} | {r['burner_spec']} | "
                  f"{r['color_label_official'] or '-'} | {r['product_dims_mm_spec']['raw'] or '-'} | {r['cutout_mm_spec']['raw'] or '-'} | {r['release'] or '-'} | "
                  f"{r['family_id'] or r['family_status']} | {r['modeling_status']} |")
    md += ["", "## 제외", "", "| SKU | 이유 | URL |", "|---|---|---|"]
    for r in data["skus"]:
        if r.get("include") is False:
            md.append(f"| {r['sku']} | {r['exclude_reason']} | {r['url']} |")
    md += ["", "## 묶음 상품 (식기세척기 + 인덕션) — SKU 수에 넣지 않음", "",
           "같은 인덕션 모델을 묶어 파는 상품이다. 인덕션 SKU는 위 표에 한 번만 센다. 아래 식기세척기 조합의 공식 근거 후보로 남긴다 [확인 필요].", "",
           "| 묶음 코드 | 들어 있는 인덕션 | 사양표 설치타입 | URL |", "|---|---|---|---|"]
    for b in bundles:
        md.append(f"| {b['bundle_code']} | {b['induction_sku']} | {b['install_type_spec'] or '-'} | {b['url']} |")
    (OUT / "inventory.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


# 2026-11-30 전기레인지 목록(9/9 페이지)에 노출된 상품 53개
LISTED = set("""bef3amb4e bei3ambloe bef3asmle bei3qkbloe bei3qebloe bei3asmloe bef3anhloe bei3qmbloe bei3asmle bei3anhle bei3amb4e
bei3asb4e bei3ass4e bei3asb2oe bei3qrble bei3csqe bei3hsble hei1v9e bei3hrble bef3anhle bey3mse bey3srble bey3gs2e bey3gsu1e bef3asmloe
6ew2e-qkboe 6ew3e-qkboe 6ew2e-anhoe 6ew2e-qkhoe 1bge-qkboe 6bg2e-amboe 4bge-qkboe bei3hkhle bei3amb4 bef3wbqt bef3mq1 bef3amb4 bei3anbl
bef3anpl bei3anhlo bei3asml bei3anploe bey3ms bey3gs2 bey3srbl 6pf3e-asmoe 6pf3e-qeboe 5bg2-anhlo 6bg3-anhloe 5bg2-qelo 6bg3-qeloe
bei3abwle bef3abwle""".split())

if __name__ == "__main__":
    main()
