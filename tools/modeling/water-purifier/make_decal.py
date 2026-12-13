"""정수기 인쇄 데칼(조작부 글자·아이콘·로고) 투명 PNG 를 만든다. 사진을 잘라 쓰지 않고 글꼴·도형으로 다시 그린다.

사용: python tools/modeling/water-purifier/make_decal.py <FAMILY> <textures 폴더>
build-config decal_kinds.<kind> = {"size_mm": [w, h], "px_per_mm": 12, "elements": [...]}
  요소: {"t": "text", "text", "x", "y", "h", "rgb", "anchor"(기본 mm 가운데), "bold"} · {"t": "lg"} (LG 얼굴 마크 + 글자, h = 높이)
        {"t": "drop", "x", "y", "h", "rgb", "outline"(선만), "bubbles"(오른쪽 위 거품 3개)} (물방울) · {"t": "digits", "text", "x", "y", "h", "rgb"} (7세그먼트)
        {"t": "rect", "x0","y0","x1","y1","rgb","r"} · {"t": "cup", "x", "y", "h"} (컵 선 아이콘) · {"t": "chev", "x", "y", "h", "dir": "up"|"down"} (꺾쇠)
  x·y 는 데칼 왼쪽 위에서 mm. 출력: <textures>/<FAMILY>_<kind>.png
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from family import Family  # noqa: E402

FONT = "C:/Windows/Fonts/malgun.ttf"
FONT_B = "C:/Windows/Fonts/malgunbd.ttf"
SEG = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg", "-": "g"}


def font(px, bold=False):
    p = FONT_B if bold and Path(FONT_B).exists() else FONT
    return ImageFont.truetype(p, max(6, int(px)))


def draw_kind(k):
    s = k["px_per_mm"]
    W, H = int(k["size_mm"][0] * s), int(k["size_mm"][1] * s)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for e in k["elements"]:
        rgb = tuple(e.get("rgb", [150, 150, 150])) + (255,)
        t = e["t"]
        if t == "rect":
            d.rounded_rectangle([e["x0"] * s, e["y0"] * s, e["x1"] * s, e["y1"] * s], radius=e.get("r", 0) * s, fill=rgb)
            continue
        x, y, h = e["x"] * s, e["y"] * s, e["h"] * s
        if t == "text":
            d.text((x, y), e["text"], fill=rgb, font=font(h, e.get("bold")), anchor=e.get("anchor", "mm"))
        elif t == "lg":  # 동그란 얼굴 마크 + 'LG'
            r = h / 2
            cx = x - h * 0.55
            d.ellipse([cx - r, y - r, cx + r, y + r], outline=rgb, width=max(1, int(h * 0.12)))
            d.ellipse([cx - r * 0.55, y - r * 0.45, cx - r * 0.25, y - r * 0.15], fill=rgb)
            d.text((x + h * 0.15, y), "LG", fill=rgb, font=font(h * 1.05, True), anchor="lm")
        elif t == "drop":
            def blob(k, f):
                d.polygon([(x, y - h / 2 * k), (x - h * 0.33 * k, y + h * 0.08), (x + h * 0.33 * k, y + h * 0.08)], fill=f)
                d.ellipse([x - h * 0.34 * k, y + h / 2 - h * 0.65 * k, x + h * 0.34 * k, y + h / 2 - (1 - k) * h * 0.12], fill=f)
            blob(1.0, rgb)
            if e.get("outline"):
                blob(0.78, (0, 0, 0, 0))
            elif e.get("hollow"):
                d.ellipse([x - h * 0.22, y, x + h * 0.22, y + h * 0.38], fill=(0, 0, 0, 0))
            if e.get("bubbles"):
                lw = max(1, int(h * 0.07))
                for bx, by, br in ((0.42, -0.05, 0.11), (0.62, -0.22, 0.09), (0.66, 0.04, 0.07)):
                    d.ellipse([x + bx * h - br * h, y + by * h - br * h, x + bx * h + br * h, y + by * h + br * h], outline=rgb, width=lw)
        elif t == "cup":
            lw = max(1, int(h * 0.09))
            d.line([(x - h * 0.3, y - h * 0.15), (x - h * 0.24, y + h / 2), (x + h * 0.24, y + h / 2), (x + h * 0.3, y - h * 0.15)], fill=rgb, width=lw)
            d.line([(x - h * 0.05, y - h / 2), (x - h * 0.05, y - h * 0.05), (x + h * 0.12, y - h * 0.05)], fill=rgb, width=lw)
        elif t == "chev":
            lw = max(1, int(h * 0.12))
            sg = -1 if e.get("dir", "up") == "up" else 1
            d.line([(x - h / 2, y - sg * h / 4), (x, y + sg * h / 4), (x + h / 2, y - sg * h / 4)], fill=rgb, width=lw)
        elif t == "digits":  # 7세그먼트 숫자 (가운데 x, y)
            n = len(e["text"])
            cw, gap, th = h * 0.5, h * 0.18, max(1.0, h * 0.09)
            x0 = x - (n * cw + (n - 1) * gap) / 2
            for i, ch in enumerate(e["text"]):
                L, T = x0 + i * (cw + gap), y - h / 2
                seg = {"a": (L, T, L + cw, T + th), "g": (L, T + h / 2 - th / 2, L + cw, T + h / 2 + th / 2), "d": (L, T + h - th, L + cw, T + h),
                       "f": (L, T, L + th, T + h / 2), "b": (L + cw - th, T, L + cw, T + h / 2), "e": (L, T + h / 2, L + th, T + h), "c": (L + cw - th, T + h / 2, L + cw, T + h)}
                for sg in SEG.get(ch, ""):
                    d.rectangle(seg[sg], fill=rgb)
        else:
            raise ValueError(t)
    return im


def main():
    F = Family(sys.argv[1])
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    made = []
    for kind, k in F.cfg.get("decal_kinds", {}).items():
        p = out / f"{F.id}_{kind}.png"
        draw_kind(k).save(p)
        made.append(p.name)
    print("decals", made)


if __name__ == "__main__":
    main()
