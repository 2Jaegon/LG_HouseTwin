"""가전 3D 모델별 문 열림 지원 표를 만든다 → docs/door-support.md

전달받은 모델(apps/web/models/products/index.json)마다
  웹 개폐 확인       rigs/<SKU>.json(경첩·서랍)과 웹 컨트롤러(apps/web/js/rigs/handoff.js RIG_MAKERS)가 둘 다 있다
  애니메이션 재연결   GLB 안에 열림 클립이 있다. 문 부위에 잇기만 하면 된다
  GLB 재내보내기 필요 문짝 이름의 노드는 따로 있는데 경첩 원점·축·여는 각도가 없다
  자료 부족          문이 몸통과 한 덩어리이거나 문짝 노드를 못 찾는다
  해당 없음          문 없는 제품군 (공기청정기·TV·인덕션 등)
로 나눈다. 브라우저에서 억지로 돌리거나 자르지 않기 때문에 경첩 자료가 없으면 열지 않는다.

    uv run python tools/catalog/door_support.py          # 표 다시 쓰기
    uv run python tools/catalog/door_support.py --check  # 표가 지금 파일과 같은지만 확인
"""
from __future__ import annotations

import json
import re
import struct
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "apps/web/models/products"
OUT = ROOT / "docs/door-support.md"

STATUSES = ("웹 개폐 확인", "애니메이션 재연결", "GLB 재내보내기 필요", "자료 부족", "해당 없음")
# apps/web/js/rigs/parts.js DOOR_CATEGORIES와 같게
DOOR_CATEGORIES = {"refrigerator", "kimchi_refrigerator", "freezer", "wine_cellar", "dishwasher", "oven", "microwave",
                   "washer", "dryer", "wash_tower", "washer_dryer", "styler", "shoe_care"}
CATEGORY_KO = {"refrigerator": "냉장고", "kimchi_refrigerator": "김치냉장고", "freezer": "냉동고", "wine_cellar": "와인셀러",
               "dishwasher": "식기세척기", "oven": "오븐", "microwave": "전자레인지", "washer": "세탁기", "dryer": "건조기",
               "wash_tower": "워시타워", "washer_dryer": "워시콤보", "styler": "스타일러", "shoe_care": "슈케어"}

_DOOR = re.compile(r"door|lid", re.I)
# 문짝 자체가 아닌 것: 씰·손잡이·장식·경첩 부품·세제 서랍, 그리고 같은 이름의 복제(_-184 같은 꼬리)
_NOT_LEAF = re.compile(r"seal|liner|molding|trim|handle|hinge|pin|plate|slot|arch|rim|surround|backing|recess|drawer|seam|gasket|_-\d+$", re.I)


def door_nodes(names: list[str]) -> list[str]:
    """노드 이름 중 문짝으로 보이는 것 (이름만 본다. 정말 문짝만 떨어져 있는지는 원본으로 확인해야 한다)"""
    return [n for n in names if _DOOR.search(n) and not _NOT_LEAF.search(n)]


def rig_makers(handoff_js: str) -> set[str]:
    """handoff.js의 RIG_MAKERS에 적힌 모델명"""
    block = handoff_js.split("export const RIG_MAKERS = {", 1)[1].split("\n};", 1)[0]
    keys = set(re.findall(r"^\s*([A-Z][A-Z0-9]{4,}):", block, re.M))
    return keys | set(re.findall(r'"([A-Z][A-Z0-9]{4,})"', block))


def classify(category: str | None, *, rig: bool, maker: bool, anims: int, door_nodes: list[str]) -> str:
    if category not in DOOR_CATEGORIES:
        return "해당 없음"
    if rig and maker:
        return "웹 개폐 확인"
    if anims > 0:
        return "애니메이션 재연결"
    if door_nodes:
        return "GLB 재내보내기 필요"
    return "자료 부족"


def _glb(path: Path) -> dict:
    with path.open("rb") as f:
        f.read(12)
        ln, _ = struct.unpack("<II", f.read(8))
        return json.loads(f.read(ln))


def _needs(status: str, sku: str, leaves: list[str], rig: bool) -> str:
    if status == "애니메이션 재연결":
        return "GLB 안 열림 클립 이름과 문 부위 짝 (rigs/%s.json)" % sku
    if status == "GLB 재내보내기 필요":
        what = f"문 노드 {', '.join(leaves[:3])}" if leaves else "문 노드"
        extra = " · 웹 컨트롤러 등록(handoff.js)" if rig else ""
        return f"{what}의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/{sku}.json(최대 각도, 공식 값이면 출처){extra}"
    if status == "자료 부족":
        return f"문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/{sku}.json"
    return ""


def build_rows() -> list[dict]:
    index = json.loads((MODELS / "index.json").read_text(encoding="utf-8"))["models"]
    catalog = {p["sku"]: p for p in json.loads((ROOT / "data/catalog/products.json").read_text(encoding="utf-8"))["products"]}
    makers = rig_makers((ROOT / "apps/web/js/rigs/handoff.js").read_text(encoding="utf-8"))
    scans: dict[str, tuple[int, list[str]]] = {}
    rows = []
    for sku, m in sorted(index.items(), key=lambda kv: (catalog.get(kv[0], {}).get("category") or "", kv[0])):
        cat = catalog.get(sku, {}).get("category")
        file = m.get("file", "")
        if file not in scans:
            try:
                g = _glb(MODELS / file)
                scans[file] = (len(g.get("animations", [])), door_nodes([n.get("name", "") for n in g.get("nodes", [])]))
            except (OSError, ValueError, struct.error):
                scans[file] = (0, [])
        anims, leaves = scans[file]
        rig = bool(m.get("rig"))
        status = classify(cat, rig=rig, maker=sku in makers, anims=anims, door_nodes=leaves)
        rows.append({"sku": sku, "category": cat, "file": file, "anims": anims, "leaves": leaves, "rig": rig,
                     "status": status, "needs": _needs(status, sku, leaves, rig)})
    return rows


def render(rows: list[dict]) -> str:
    door = [r for r in rows if r["status"] != "해당 없음"]
    none = [r for r in rows if r["status"] == "해당 없음"]
    count = Counter(r["status"] for r in rows)
    out = [
        "# 가전 3D 모델 문 열림 지원 표",
        "",
        "`tools/catalog/door_support.py`가 만든다. 모델·컨트롤러가 바뀌면 `uv run python tools/catalog/door_support.py`로 다시 쓴다.",
        "",
        "편집기에서 가전을 고르고 3D 위 메뉴의 **문 열기**를 누르면 문·서랍마다 닫힘 · 중간 · 완전 열림(식기세척기는 자동문열림도)을 고를 수 있다.",
        "'웹 개폐 확인'이 아닌 문 달린 모델은 '이 모델은 문 열림 미리보기 준비 중'만 보이고 버튼은 없다. 문 없는 제품군은 문 열기 메뉴가 아예 없다.",
        "각도는 전달받은 모델의 화면 재현값이다. LGE.COM 공식 최대 각도가 있는 문만 °를 적고 나머지는 '미리보기'로 적는다. 문 열림 상태는 설치 판정에 쓰지 않는다.",
        "",
        "## 요약",
        "",
        "| 구분 | 모델 수 | 뜻 |",
        "|---|---:|---|",
        f"| 웹 개폐 확인 | {count['웹 개폐 확인']} | rigs/<SKU>.json(경첩·서랍) + 웹 컨트롤러(handoff.js) 있음. 편집기에 놓고 문마다 열고 닫아 봤다 (`tests/e2e/door_all.js`) |",
        f"| 애니메이션 재연결 | {count['애니메이션 재연결']} | GLB 안에 열림 클립이 있어 문 부위에 잇기만 하면 된다 |",
        f"| GLB 재내보내기 필요 | {count['GLB 재내보내기 필요']} | 문짝 이름의 노드는 있는데 경첩 원점·축·각도가 없다. 노드 이름만 본 것이라 문짝만 떨어져 있는지는 원본으로 확인 |",
        f"| 자료 부족 | {count['자료 부족']} | 문이 몸통과 한 덩어리(또는 문짝 노드를 못 찾음). 문을 뗀 원본과 경첩 자료가 있어야 한다 |",
        f"| 해당 없음 | {count['해당 없음']} | 문 없는 제품군 |",
        "",
        "카탈로그에는 있지만 3D 모델이 아직 없는 제품은 이 표에 없다 (3D 모델이 오면 다시 만든다).",
        "",
        "## 문 달린 제품 (모델별)",
        "",
        "| 제품군 | 모델명 | 상태 | GLB | 문짝으로 보이는 노드 | 필요한 것 |",
        "|---|---|---|---|---|---|",
    ]
    for r in door:
        leaves = ", ".join(r["leaves"][:4]) + (" …" if len(r["leaves"]) > 4 else "") if r["status"] != "웹 개폐 확인" else "rigs/" + r["sku"] + ".json"
        out.append(f"| {CATEGORY_KO.get(r['category'], r['category'])} | {r['sku']} | {r['status']} | `{r['file']}` | {leaves or '없음'} | {r['needs'] or '—'} |")
    by_cat: dict[str, list[str]] = {}
    for r in none:
        by_cat.setdefault(r["category"] or "(카탈로그 없음)", []).append(r["sku"])
    out += ["", "## 해당 없음 (문 없는 제품군)", "", "| 제품군 | 모델 수 | 모델명 |", "|---|---:|---|"]
    for cat, skus in sorted(by_cat.items()):
        out.append(f"| {cat} | {len(skus)} | {', '.join(skus)} |")
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> int:
    text = render(build_rows())
    if "--check" in argv:
        same = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("같음" if same else f"{OUT.relative_to(ROOT)}가 지금 모델과 달라요. 다시 만드세요")
        return 0 if same else 1
    OUT.write_text(text, encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)} 썼어요: " + ", ".join(f"{k} {v}" for k, v in Counter(r['status'] for r in build_rows()).items()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
