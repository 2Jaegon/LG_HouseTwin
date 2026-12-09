"""주방 레퍼런스 갤러리 이미지: 줄 세우기 렌더(bl_render.py --lineup) → 웹 썸네일 + 레퍼런스 JSON 기록.

- 렌더(투명 PNG)를 중립 회색 바탕에 얹어 WebP로 apps/web/img/kitchen-references/<ref_id>.webp 에 쓴다
- 레퍼런스 JSON analyzed_by에 image·sha256·image_source·photo_sha256을 적는다 (분석 출처 source는 그대로)
- 사진은 배포하지 않는다. photo_sha256은 photo_map.json의 해시를 그대로 옮긴 것이다
- JSON은 손으로 쓴 줄 모양을 지키려고 analyzed_by의 해당 줄만 바꾼다

실행: uv run python tools/furniture/kitchen_ref/gallery.py --out <폴더>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
IMG_DIR = ROOT / "apps/web/img/kitchen-references"
REF_DIR = ROOT / "data/references"
PHOTO_MAP = Path(__file__).with_name("photo_map.json")
BG = (233, 231, 227, 255)
IMAGE_SOURCE = "HouseTwin 렌더 (모듈 줄 세우기, 사진 미배포)"
KEYS = ("image", "sha256", "image_source", "photo_sha256")


def write_image(png: Path, dest: Path) -> str:
    im = Image.open(png).convert("RGBA")
    bg = Image.new("RGBA", im.size, BG)
    bg.alpha_composite(im)
    dest.parent.mkdir(parents=True, exist_ok=True)
    bg.convert("RGB").save(dest, "WEBP", quality=86, method=6)
    return hashlib.sha256(dest.read_bytes()).hexdigest()


def set_provenance(text: str, values: dict) -> str:
    """analyzed_by 블록 안의 image 줄 자리에 KEYS 네 줄을 둔다. 이미 있으면 바꾼다."""
    start = text.index('"analyzed_by"')
    end = text.index("\n  }", start)
    block = text[start:end]
    indent = re.search(r'\n(\s+)"image"', block)[1]
    block = re.sub(r'\n\s+"(sha256|image_source|photo_sha256)": [^\n]*?,(?=\n)', "", block)
    lines = "".join(f'\n{indent}"{k}": {json.dumps(values[k], ensure_ascii=False)},' for k in KEYS)
    block = re.sub(r'\n\s+"image": [^\n]*?,(?=\n)', lambda _: lines, block, count=1)
    return text[:start] + block + text[end:]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True, help="bl_render.py --lineup 결과가 있는 폴더 (lineups/<ref_id>.png)")
    args = ap.parse_args()
    pm = json.loads(PHOTO_MAP.read_text(encoding="utf-8"))
    n = 0
    for png in sorted((Path(args.out) / "lineups").glob("ref_k*.png")):
        rid = png.stem
        ref_path = REF_DIR / f"{rid}.json"
        ref = json.loads(ref_path.read_text(encoding="utf-8"))
        digest = write_image(png, IMG_DIR / f"{rid}.webp")
        values = {"image": f"/img/kitchen-references/{rid}.webp", "sha256": digest, "image_source": IMAGE_SOURCE,
                  "photo_sha256": [pm[str(p)]["sha256"] for p in ref["analyzed_by"]["photo_ids"]]}
        text = set_provenance(ref_path.read_text(encoding="utf-8"), values)
        assert json.loads(text)["analyzed_by"]["sha256"] == digest
        ref_path.write_text(text, encoding="utf-8")
        n += 1
    print(f"갤러리 이미지 {n}장 → {IMG_DIR}")


if __name__ == "__main__":
    main()
