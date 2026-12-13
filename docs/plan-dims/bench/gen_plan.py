"""치수선이 있는 한국 아파트식 합성 도면. 정답(mm)을 알고 있어 정확도를 잴 수 있다.
usage: python gen_plan.py out.png [variant]
"""
import json, math, sys
from PIL import Image, ImageDraw, ImageFont

FONT = "C:/Windows/Fonts/malgun.ttf"

VARIANTS = {
    "a": dict(
        ext=[(0, 0), (9000, 0), (9000, 1500), (11400, 1500), (11400, 8400), (0, 8400)],
        inner=[((3300, 0), (3300, 8400)), ((0, 4200), (3300, 4200)), ((7800, 4500), (7800, 8400)), ((7800, 4500), (11400, 4500))],
        rooms=[("침실2", 1650, 2100), ("침실3", 1650, 6300), ("거실", 5550, 6000), ("주방", 5550, 1800), ("안방", 9600, 6450), ("욕실", 10200, 3000)],
        top=[0, 9000, 11400], bottom=[0, 3300, 7800, 11400], left=[0, 4200, 8400], right=[0, 1500, 4500, 8400],
        doors=[(3300, 2600), (3300, 5600), (7800, 5200)], windows=[(0, 900, 2400, 0), (4000, 8400, 3000, 0)],
    ),
    "b": dict(
        ext=[(0, 0), (12600, 0), (12600, 9900), (2700, 9900), (2700, 8100), (0, 8100)],
        inner=[((4200, 0), (4200, 5100)), ((0, 5100), (4200, 5100)), ((8700, 0), (8700, 4800)), ((8700, 4800), (12600, 4800)), ((8700, 6600), (12600, 6600)), ((8700, 6600), (8700, 9900))],
        rooms=[("침실2", 2100, 2500), ("주방/식당", 6450, 2400), ("침실3", 10650, 2400), ("거실", 5700, 7400), ("욕실", 10650, 5700), ("안방", 10650, 8250), ("현관", 1350, 6600)],
        top=[0, 4200, 8700, 12600], bottom=[2700, 8700, 12600], left=[0, 5100, 8100], right=[0, 4800, 6600, 9900],
        doors=[(4200, 3800), (8700, 3600), (8700, 7400)], windows=[(700, 0, 2600, 0), (9300, 0, 2600, 0), (3600, 9900, 4200, 0)],
    ),
}


def main(out, variant="a", k=0.075):
    v = VARIANTS[variant]
    xs = [p[0] for p in v["ext"]]; ys = [p[1] for p in v["ext"]]
    W, H = max(xs), max(ys)
    pad = 2600  # mm, 치수선 자리
    img = Image.new("RGB", (int((W + 2 * pad) * k), int((H + 2 * pad) * k)), "white")
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONT, 15); fr = ImageFont.truetype(FONT, 18)
    P = lambda x, y: ((x + pad) * k, (y + pad) * k)

    def wall(a, b, t):
        (x1, y1), (x2, y2) = a, b
        h = t / 2
        d.rectangle([P(min(x1, x2) - h, min(y1, y2) - h), P(max(x1, x2) + h, max(y1, y2) + h)], fill=(40, 40, 40))

    e = v["ext"]
    for i in range(len(e)):
        wall(e[i], e[(i + 1) % len(e)], 200)
    for a, b in v["inner"]:
        wall(a, b, 100)
    for x, y, L, _ in v["windows"]:
        d.rectangle([P(x, y - 100), P(x + L, y + 100)], fill="white", outline=(40, 40, 40))
        d.line([P(x, y), P(x + L, y)], fill=(40, 40, 40), width=1)
    for x, y in v["doors"]:
        d.rectangle([P(x - 60, y), P(x + 60, y + 900)], fill="white")
        c = P(x, y); r = 900 * k
        d.line([c, (c[0] + r, c[1])], fill=(90, 90, 90), width=2)
        d.arc([c[0] - r, c[1] - r, c[0] + r, c[1] + r], 0, 90, fill=(120, 120, 120))
    for name, x, y in v["rooms"]:
        d.text(P(x, y), name, fill=(60, 60, 60), font=fr, anchor="mm")

    def chain(vals, axis, at):
        col = (30, 30, 30)
        for j, off in enumerate([0, 700]):
            pts = vals if j == 0 else [vals[0], vals[-1]]
            if j == 1 and len(vals) == 2:
                continue
            pos = at + (off if at > 0 else -off)
            for a, b in zip(pts, pts[1:]):
                if axis == "x":
                    d.line([P(a, pos), P(b, pos)], fill=col, width=1)
                    d.text(P((a + b) / 2, pos - 120), f"{b - a:,}", fill=col, font=f, anchor="mb")
                else:
                    d.line([P(pos, a), P(pos, b)], fill=col, width=1)
                    t = Image.new("RGBA", (90, 22), (255, 255, 255, 0))
                    ImageDraw.Draw(t).text((45, 11), f"{b - a:,}", fill=col, font=f, anchor="mm")
                    t = t.rotate(90, expand=True)
                    cx, cy = P(pos - 220, (a + b) / 2)
                    img.paste(t, (int(cx - t.width / 2), int(cy - t.height / 2)), t)
            for p in pts:
                if axis == "x":
                    d.line([P(p, pos - 120), P(p, pos + 120)], fill=col, width=1)
                else:
                    d.line([P(pos - 120, p), P(pos + 120, p)], fill=col, width=1)

    chain(v["top"], "x", -1200)
    chain(v["bottom"], "x", H + 1200)
    chain(v["left"], "y", -1200)
    chain(v["right"], "y", W + 1200)
    img.save(out)
    truth = dict(xs=sorted({p[0] for p in e} | {c for a, b in v["inner"] for c in (a[0], b[0])}),
                 ys=sorted({p[1] for p in e} | {c for a, b in v["inner"] for c in (a[1], b[1])}),
                 ext=e, inner=v["inner"], W=W, H=H)
    json.dump(truth, open(out.rsplit(".", 1)[0] + ".truth.json", "w"), ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "a")
