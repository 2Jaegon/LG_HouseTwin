"""비교 시트: 주방(마감 조합)마다 사진 크롭 | 같은 각도 렌더 | 중립 정면 컷을 한 줄씩 나란히.

- 렌더는 bl_render.py --review 결과 (그 주방 마감 조합을 입힌 모듈, 사진 각도 photo_view·정면)
- 크롭은 photo_map.json의 box_px. 사진이 들어가므로 시트는 저장소 밖 <out>/review에만 두고 ZIP에도 넣지 않는다
- 모듈이 아닌 크롭(마감만·보류·코너 프리셋)도 한 줄로 남겨 무엇을 안 만들었는지 보이게 한다
- 점수는 이 시트를 보고 외형·재질을 따로 매겨 scores.json에 적는다 (평균 내지 않음)

실행: uv run python tools/furniture/kitchen_ref/review.py --out <출력 폴더> --refs <사진 폴더>
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
PHOTO_MAP = HERE / "photo_map.json"
BG, INK, MUTED = (233, 231, 227), (40, 38, 35), (120, 116, 110)
CELL_W, CELL_H, PAD, HEAD = 420, 315, 12, 30
FONT = Path("C:/Windows/Fonts/malgun.ttf")


def _font(size: int):
    return ImageFont.truetype(str(FONT), size) if FONT.is_file() else ImageFont.load_default()


def _fit(img: Image.Image) -> Image.Image:
    """칸 크기에 맞춰 줄이고 가운데 놓는다. 투명 렌더는 시트 바탕색 위에 얹는다."""
    img = img.convert("RGBA")
    img.thumbnail((CELL_W, CELL_H))
    cell = Image.new("RGBA", (CELL_W, CELL_H), BG + (255,))
    cell.alpha_composite(img, ((CELL_W - img.width) // 2, (CELL_H - img.height) // 2))
    return cell.convert("RGB")


def _note(text: str) -> Image.Image:
    cell = Image.new("RGB", (CELL_W, CELL_H), BG)
    ImageDraw.Draw(cell).multiline_text((20, CELL_H // 2 - 20), text, font=_font(18), fill=MUTED, spacing=6)
    return cell


def kitchen_no(ref_id: str) -> str:
    return f"K{int(ref_id.split('_')[1][1:])}"


def rows_for(lu: dict, pm: dict, refs: Path, out: Path) -> list[tuple[str, list[Image.Image]]]:
    k = kitchen_no(lu["reference_id"])
    mods = {m["module_id"] for m in lu["modules"]}
    rows = []
    for pid, ph in sorted(pm.items(), key=lambda kv: int(kv[0])):
        if ph["kitchen"] != k:
            continue
        photo = Image.open(refs / ph["file"])
        for c in ph["crops"]:
            x0, y0, x1, y1 = c["box_px"]
            crop = _fit(photo.crop((x0, y0, x1, y1)))
            t = c["target"]
            if t in mods:
                rd = out / "review" / "renders" / lu["reference_id"]
                cells = [crop] + [_fit(Image.open(rd / f"{t}_{v}.png")) if (rd / f"{t}_{v}.png").is_file() else _note("렌더 없음") for v in ("photo", "front")]
            else:
                why = "마감만 (모듈 없음)" if t.startswith("finish:") else "코너 프리셋 (편집기 장)" if t.startswith("preset:") else "보류 (만들지 않음)"
                cells = [crop, _note(f"{why}\n{t}"), _note("")]
            rows.append((f"사진 {pid} · {c['crop_id']} · {c['name']} → {t} ({c['status']})", cells))
    return rows


def sheet(lu: dict, rows: list, path: Path) -> Path:
    w = PAD + 3 * (CELL_W + PAD)
    h = 70 + len(rows) * (HEAD + CELL_H + PAD) + PAD
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    d.text((PAD, 14), f"{lu['title']}  ·  {lu['palette_id']}", font=_font(22), fill=INK)
    for i, label in enumerate(("사진 크롭 (조명·그림자 포함, 원색 아님)", "같은 각도 렌더 (마감 조합 적용)", "중립 정면 컷")):
        d.text((PAD + i * (CELL_W + PAD), 46), label, font=_font(15), fill=MUTED)
    y = 70
    for label, cells in rows:
        d.text((PAD, y + 4), label[:110], font=_font(16), fill=INK)
        y += HEAD
        for i, c in enumerate(cells):
            img.paste(c, (PAD + i * (CELL_W + PAD), y))
        y += CELL_H + PAD
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, quality=88)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--refs", required=True, type=Path)
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    pm = json.loads(PHOTO_MAP.read_text(encoding="utf-8"))
    lus = json.loads((a.out / "build" / "lineups.json").read_text(encoding="utf-8"))
    for lu in lus:
        if a.only and lu["reference_id"] not in a.only:
            continue
        rows = rows_for(lu, pm, a.refs, a.out)
        print(sheet(lu, rows, a.out / "review" / f"{lu['reference_id']}.jpg"), len(rows), "줄")


if __name__ == "__main__":
    main()
