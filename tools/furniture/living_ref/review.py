"""검수 렌더 작업 목록을 만들고, 렌더 결과를 사진과 나란히 붙인 검수 시트·썸네일을 만든다.

    python review.py jobs    --out <출력> [--keys 키 ...]   → <출력>/jobs.json (bl_render.py 입력)
    python review.py compose --out <출력> --refs <사진 폴더> [--keys 키 ...]
                                                      → <출력>/review/<키>/sheet.jpg, <출력>/previews/<변형>.png

사진(<사진 폴더>/1.png ~ 9.png)은 비교 시트에만 잘라 붙이고 패키지에는 넣지 않는다.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from designs import DESIGNS  # noqa: E402

PREVIEW_BG = (222, 221, 220)          # v2 previews 배경색
FONT = "C:/Windows/Fonts/malgun.ttf"


def variant(key: str) -> str:
    return key[len(DESIGNS[key]["category"]) + 1:]


def views_for(key: str, out: Path, has_doors: bool):
    d = DESIGNS[key]
    r = out / "review" / key
    v = [
        {"out": str(r / "thumb.png"), "az": 32, "el": 24, "lens": 50, "res": [1000, 760], "margin": 0.84},
        {"out": str(r / "front.png"), "az": 0, "el": 6, "lens": 70, "res": [900, 640], "margin": 0.86},
        {"out": str(r / "oblique.png"), "az": 35, "el": 22, "lens": 50, "res": [900, 640], "margin": 0.86},
    ]
    c = dict(d["compare"])
    c.update({"out": str(r / "compare.png"), "res": [740, 560], "margin": c.pop("margin", 0.94)})
    v.append(c)
    if has_doors:
        v.append({"out": str(r / "open.png"), "az": 28, "el": 20, "lens": 50, "res": [900, 640], "open": 1.0,
                  "margin": 0.86})
    return v


def make_jobs(out: Path, keys):
    jobs = []
    for key in keys:
        rec = json.loads((out / "build" / f"{key}.json").read_text(encoding="utf-8"))
        m = rec["sizes"]["m"]
        jobs.append({"glb": str(out / m["glb"]), "motions": m["motions"],
                     "views": views_for(key, out, bool(m["motions"]))})
    (out / "jobs.json").write_text(json.dumps(jobs, ensure_ascii=False, indent=1), encoding="utf-8")
    print("jobs", len(jobs), out / "jobs.json")


def flatten(path: Path, bg=None) -> Image.Image:
    """투명 배경 렌더를 단색 위에 얹는다. bg가 없으면 바닥 아래쪽 줄의 중간 색을 쓴다 (수평선이 안 보이게)."""
    im = Image.open(path).convert("RGBA")
    if bg is None:
        w, h = im.size
        px = [im.getpixel((x, y)) for y in range(h - 8, h) for x in range(0, w, 7)]
        px = [p for p in px if p[3] == 255] or [(*PREVIEW_BG, 255)]
        bg = tuple(sorted(p[i] for p in px)[len(px) // 2] for i in range(3))
    base = Image.new("RGBA", im.size, (*bg, 255))
    base.alpha_composite(im)
    return base.convert("RGB")


def fit_h(im: Image.Image, h: int) -> Image.Image:
    return im.resize((round(im.size[0] * h / im.size[1]), h), Image.LANCZOS)


def label(im: Image.Image, text: str, size=20) -> Image.Image:
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT, size)
    tw = d.textlength(text, font=f)
    d.rectangle([0, 0, tw + 16, size + 12], fill=(20, 20, 20))
    d.text((8, 4), text, fill=(255, 255, 255), font=f)
    return im


def row(images, gap=12, bg=(245, 244, 242)):
    W = sum(i.size[0] for i in images) + gap * (len(images) - 1)
    H = max(i.size[1] for i in images)
    S = Image.new("RGB", (W, H), bg)
    x = 0
    for i in images:
        S.paste(i, (x, 0))
        x += i.size[0] + gap
    return S


def stack(a: Image.Image, b: Image.Image, gap=12, bg=(245, 244, 242)) -> Image.Image:
    S = Image.new("RGB", (max(a.size[0], b.size[0]), a.size[1] + b.size[1] + gap), bg)
    S.paste(a, (0, 0))
    S.paste(b, (0, a.size[1] + gap))
    return S


def compose(out: Path, refs: Path, keys):
    (out / "previews").mkdir(parents=True, exist_ok=True)
    for key in keys:
        d = DESIGNS[key]
        r = out / "review" / key
        top = []
        for ph, box in d["crops"]:
            crop = Image.open(refs / f"{ph}.png").convert("RGB").crop(box)
            top.append(label(fit_h(crop, 520), f"사진 {ph} (참고용, 패키지 미포함)"))
        top.append(label(fit_h(flatten(r / "compare.png"), 520), f"{d['fid']} GLB 다시 열기 · 사진 비슷한 각도"))
        bottom = [label(fit_h(flatten(r / "front.png"), 380), "정면 · 중립 조명"),
                  label(fit_h(flatten(r / "oblique.png"), 380), "사선 · 중립 조명")]
        if (r / "open.png").exists():
            bottom.append(label(fit_h(flatten(r / "open.png"), 380), "문 열림 (motions open=1)"))
        stack(row(top), row(bottom)).save(r / "sheet.jpg", quality=88)          # 사진 포함: 로컬 검토용
        stack(row([top[-1]]), row(bottom)).save(r / "sheet_render.jpg", quality=88)   # 렌더만: 패키지용
        thumb = flatten(r / "thumb.png", bg=PREVIEW_BG)
        thumb.save(out / "previews" / f"{variant(key)}.png")
        print("sheet", r / "sheet.jpg")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["jobs", "compose"])
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--refs", type=Path)
    ap.add_argument("--keys", nargs="*")
    a = ap.parse_args()
    keys = a.keys or list(DESIGNS)
    if a.cmd == "jobs":
        make_jobs(a.out, keys)
    else:
        compose(a.out, a.refs, keys)


if __name__ == "__main__":
    main()
