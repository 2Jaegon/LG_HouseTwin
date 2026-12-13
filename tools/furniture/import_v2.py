"""v2 가구 웹 패키지를 편집기 폴더로 옮긴다 (docs/furniture-v2.md).

    uv run python tools/furniture/import_v2.py --v2 HouseTwin-furniture-v2-web-20261208.zip \
        --add HouseTwin-furniture-living-ref-web-20261208.zip --out apps/web/models/furniture2

- 입력은 ZIP 그대로 읽는다 (풀지 않는다). 받은 파일 안의 코드(뷰어·serve.py)는 실행하지도 옮기지도 않는다.
- catalog.json: v2 카탈로그 뒤에 추가분(catalog-additions.json)을 차례로 붙인다. 같은 id가 있으면 아무것도 쓰지 않고 멈춘다.
- models/<id>/<id>.glb: 바이트 그대로 복사한다 (전달본 검수 결과를 지키려고 다시 누르지 않는다).
- previews/<변형>.webp: 1000×760 PNG를 폭 360 px webp로 줄인다 (라이브러리 타일용).
- 벽에 거는 가구(mounting "wall")도 카탈로그에는 둔다. 편집기 목록에서 빼는 건 웹·서버가 정한다.
"""
from __future__ import annotations

import argparse
import copy
import io
import json
import shutil
import sys
import zipfile
from pathlib import Path, PurePosixPath

THUMB_W = 360
THUMB_Q = 82
# 편집기가 읽는 필드. 없으면 들여오지 않는다
REQUIRED = ("id", "category", "label", "variant", "size", "dimensionsMm", "glb", "thumbnail", "mounting")
SIZES = ("s", "m", "l")


def web_thumb(path: str) -> str:
    """previews/<이름>.png → previews/<이름>.webp"""
    p = PurePosixPath(path)
    return str(p.with_suffix(".webp"))


def _check(asset: dict) -> None:
    missing = [k for k in REQUIRED if asset.get(k) in (None, "")]
    if missing:
        raise ValueError(f"{asset.get('id', '?')}: 필드가 없어요 {missing}")
    d = asset["dimensionsMm"]
    if not all(isinstance(d.get(k), (int, float)) and d[k] > 0 for k in ("width", "depth", "height")):
        raise ValueError(f"{asset['id']}: dimensionsMm 값이 이상해요 {d}")
    if asset["size"] not in SIZES:
        raise ValueError(f"{asset['id']}: size는 s·m·l 중 하나여야 해요 ({asset['size']})")


def merge_catalogs(base: dict, additions: list[dict]) -> dict:
    """v2 카탈로그 + 추가분 → 편집기 카탈로그 (새 dict). 입력은 바꾸지 않는다."""
    for c in [base, *additions]:
        if c.get("schemaVersion") != 3 or not isinstance(c.get("assets"), list):
            raise ValueError(f"schemaVersion 3 카탈로그가 아니에요: {c.get('collection')}")
    out = {k: copy.deepcopy(v) for k, v in base.items() if k != "assets"}
    seen: set[str] = set()
    assets = []
    for c in [base, *additions]:
        for a in c["assets"]:
            _check(a)
            if a["id"] in seen:
                raise ValueError(f"같은 id가 두 번 있어요: {a['id']}")
            seen.add(a["id"])
            a = copy.deepcopy(a)
            a["thumbnail"] = web_thumb(a["thumbnail"])
            assets.append(a)
    out["assets"] = assets
    out["collections"] = [c.get("collection") for c in [base, *additions]]
    return out


def _catalog_in(z: zipfile.ZipFile) -> dict:
    names = set(z.namelist())
    for n in ("catalog.json", "catalog-additions.json"):
        if n in names:
            return json.loads(z.read(n).decode("utf-8"))
    raise ValueError(f"{z.filename}: catalog.json도 catalog-additions.json도 없어요")


def _thumb(png: bytes) -> bytes:
    from PIL import Image  # 도구에서만 쓴다 (서버·웹은 안 씀)

    im = Image.open(io.BytesIO(png))
    im.load()
    h = round(im.height * THUMB_W / im.width)
    im = im.convert("RGBA").resize((THUMB_W, h), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=THUMB_Q, method=6)
    return buf.getvalue()


def build(v2: Path, adds: list[Path], out: Path) -> dict:
    zips = [zipfile.ZipFile(p) for p in [v2, *adds]]
    try:
        cats = [_catalog_in(z) for z in zips]
        merged = merge_catalogs(cats[0], cats[1:])
        src_of = {}  # id → (zip, 원래 썸네일)
        for z, c in zip(zips, cats):
            names = set(z.namelist())
            for a in c["assets"]:
                if a["glb"] not in names or a["thumbnail"] not in names:
                    raise ValueError(f"{a['id']}: 패키지에 파일이 없어요 ({a['glb']}, {a['thumbnail']})")
                src_of[a["id"]] = (z, a["glb"], a["thumbnail"])
        tmp = out.with_name(out.name + ".tmp")
        if tmp.exists():
            shutil.rmtree(tmp)
        (tmp / "previews").mkdir(parents=True)
        done_thumbs = set()
        for a in merged["assets"]:
            z, glb, png = src_of[a["id"]]
            dst = tmp / a["glb"]
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(z.read(glb))
            if a["thumbnail"] not in done_thumbs:
                (tmp / a["thumbnail"]).write_bytes(_thumb(z.read(png)))
                done_thumbs.add(a["thumbnail"])
        (tmp / "catalog.json").write_text(json.dumps(merged, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        if out.exists():
            shutil.rmtree(out)
        tmp.rename(out)
        return merged
    finally:
        for z in zips:
            z.close()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--v2", type=Path, required=True, help="HouseTwin-furniture-v2-web-*.zip")
    ap.add_argument("--add", type=Path, action="append", default=[], help="추가분 웹 ZIP (catalog-additions.json)")
    ap.add_argument("--out", type=Path, default=Path("apps/web/models/furniture2"))
    a = ap.parse_args(argv)
    merged = build(a.v2, a.add, a.out)
    n = len(merged["assets"])
    wall = sum(1 for x in merged["assets"] if x["mounting"] != "floor")
    doors = sum(1 for x in merged["assets"] if x.get("motions"))
    print(f"{a.out}: 가구 {n}개 (문 달린 것 {doors}, 벽걸이 {wall}), 썸네일 {len({x['thumbnail'] for x in merged['assets']})}장")
    return 0


if __name__ == "__main__":
    sys.exit(main())
