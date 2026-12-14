"""정답을 아는 합성 평면도. 치수선(나눈 줄 + 전체 줄), 문·창, 바닥색, 가구, 워터마크를 그린다.

테스트에서 그림을 만들어 벽 찾기·치수 눈금 찾기·mm 맞추기를 AI 없이 확인한다.
좌표는 mm, 집 왼쪽 위 바깥벽 중심이 (0, 0). 그림 픽셀 = (mm + PAD) × k.
"""
from __future__ import annotations

import io
import math

from PIL import Image, ImageDraw, ImageFont

FONT = "C:/Windows/Fonts/malgun.ttf"
PAD = 2600  # 치수선 자리 (mm)
EXT_T, INNER_T = 200, 100

# 열린 자리: (종류, (x1, y1), (x2, y2)). 벽 중심선 위의 구간
PLANS = {
    "a": dict(
        ext=[(0, 0), (9000, 0), (9000, 1500), (11400, 1500), (11400, 8400), (0, 8400)],
        inner=[((3300, 0), (3300, 8400)), ((0, 4200), (3300, 4200)), ((7800, 4500), (7800, 8400)), ((7800, 4500), (11400, 4500))],
        openings=[("door", (3300, 2600), (3300, 3500)), ("door", (3300, 5600), (3300, 6500)), ("door", (7800, 5200), (7800, 6100)),
                  ("window", (0, 900), (0, 3300)), ("window", (4000, 8400), (7000, 8400))],
        rooms=[("침실2", 1650, 2100), ("침실3", 1650, 6300), ("거실", 5550, 6000), ("주방", 5550, 1800), ("안방", 9600, 6450)],
        dims={"top": [[0, 9000, 11400]], "bottom": [[0, 3300, 7800, 11400]], "left": [[0, 4200, 8400]], "right": [[0, 1500, 4500, 8400]]},
    ),
    "b": dict(
        ext=[(0, 0), (12600, 0), (12600, 9900), (2700, 9900), (2700, 8100), (0, 8100)],
        inner=[((4200, 0), (4200, 5100)), ((0, 5100), (4200, 5100)), ((8700, 0), (8700, 4800)), ((8700, 4800), (12600, 4800)),
               ((8700, 6600), (12600, 6600)), ((8700, 6600), (8700, 9900))],
        openings=[("door", (4200, 3800), (4200, 4700)), ("door", (8700, 3600), (8700, 4500)), ("door", (8700, 7400), (8700, 8300)),
                  ("window", (700, 0), (3300, 0)), ("window", (9300, 0), (11900, 0)), ("window", (3600, 9900), (7800, 9900))],
        rooms=[("침실2", 2100, 2500), ("주방/식당", 6450, 2400), ("침실3", 10650, 2400), ("거실", 5700, 7400), ("욕실", 10650, 5700)],
        dims={"top": [[0, 4200, 8700, 12600]], "bottom": [[2700, 8700, 12600]], "left": [[0, 5100, 8100]],
              "right": [[0, 4800, 6600, 9900]]},
    ),
    # 지예 집도면처럼: 두 줄 치수(나눈 줄 + 전체 줄), 위·아래 눈금이 70 mm 떨어진 두 벽, 오른쪽 합이 전체와 다름
    "c": dict(
        ext=[(0, 0), (10970, 0), (10970, 1000), (19860, 1000), (19860, 15290), (10900, 15290), (10900, 15540), (0, 15540)],
        inner=[((5000, 0), (5000, 15540)), ((0, 5120), (5000, 5120)), ((0, 9620), (5000, 9620)), ((0, 13440), (5000, 13440)),
               ((10970, 1000), (10970, 8000)), ((10900, 8000), (10900, 15290)), ((10900, 8000), (10970, 8000)),
               ((14520, 1000), (14520, 6630)), ((14700, 8980), (14700, 15290)), ((10970, 6630), (19860, 6630)),
               ((10900, 8980), (19860, 8980)), ((10900, 13400), (19860, 13400)), ((17060, 1000), (17060, 4330)),
               ((14520, 4330), (19860, 4330))],
        openings=[("door", (5000, 2000), (5000, 2900)), ("door", (5000, 10500), (5000, 11400)), ("door", (10970, 3000), (10970, 3900)),
                  ("door", (14700, 10000), (14700, 10900)), ("window", (800, 0), (4200, 0)), ("window", (11800, 1000), (13800, 1000)),
                  ("window", (19860, 9800), (19860, 12600)), ("window", (1000, 15540), (4000, 15540))],
        rooms=[("침실", 2500, 2600), ("주방 및 식당", 8000, 3500), ("거실", 8000, 11000), ("침실", 2500, 11500), ("침실", 17200, 11000)],
        dims={"top": [[0, 5000, 10970, 14520, 17060, 19860], [0, 19860]],
              "bottom": [[0, 5000, 10900, 14700, 19860], [0, 19860]],
              "left": [[0, 1000, 5120, 9620, 13440, 15540], [0, 15540]],
              "right": [[0, 800, 4330, 6630, 8980, 13400, 15290], [0, 15290]]},
        # 오른쪽 마지막 칸을 1,800으로 적어 나눈 합(15,200)이 전체(15,290)와 다르게. 800 눈금에는 벽이 없다
        labels={("right", 0, 5): 1800},
    ),
    # 집도면 현관 옆 세로벽처럼: 그림은 곧은 한 줄(14,610)인데 위 치수는 14,520, 아래 치수는 14,700으로 적었다.
    # 그 줄을 가로지르는 벽(양쪽에서 와 닿는 6,630 · 8,980 · 13,400)과 한쪽에서만 닿는 4,330, 현관문 자리 7,800 ~ 8,700
    "e": dict(
        ext=[(0, 0), (10970, 0), (10970, 1000), (19860, 1000), (19860, 15290), (10900, 15290), (10900, 15540), (0, 15540)],
        inner=[((5000, 0), (5000, 15540)), ((0, 5120), (5000, 5120)), ((0, 9620), (5000, 9620)), ((0, 13440), (5000, 13440)),
               ((10970, 1000), (10970, 8000)), ((10900, 8000), (10900, 15290)), ((10900, 8000), (10970, 8000)),
               ((14610, 1000), (14610, 15290)), ((10970, 6630), (19860, 6630)),
               ((10900, 8980), (19860, 8980)), ((10900, 13400), (19860, 13400)), ((17060, 1000), (17060, 4330)),
               ((14610, 4330), (19860, 4330))],
        openings=[("door", (5000, 2000), (5000, 2900)), ("door", (5000, 10500), (5000, 11400)), ("door", (10970, 3000), (10970, 3900)),
                  ("door", (14610, 7800), (14610, 8700)), ("window", (800, 0), (4200, 0)), ("window", (11800, 1000), (13800, 1000)),
                  ("window", (19860, 9800), (19860, 12600)), ("window", (1000, 15540), (4000, 15540))],
        rooms=[("침실", 2500, 2600), ("주방 및 식당", 8000, 3500), ("거실", 8000, 11000), ("침실", 2500, 11500), ("침실", 17200, 11000)],
        dims={"top": [[0, 5000, 10970, 14610, 17060, 19860], [0, 19860]],
              "bottom": [[0, 5000, 10900, 14610, 19860], [0, 19860]],
              "left": [[0, 1000, 5120, 9620, 13440, 15540], [0, 15540]],
              "right": [[0, 800, 4330, 6630, 8980, 13400, 15290], [0, 15290]]},
        labels={("top", 0, 2): 3550, ("top", 0, 3): 2540, ("bottom", 0, 2): 3800, ("bottom", 0, 3): 5160},
    ),
    # 집도면 오른쪽 800 눈금처럼: 오른쪽에서 들어온 바깥벽(1,100) 바로 위에 눈금을 그렸는데(900), 집 가운데 작은 덕트 벽이
    # 그 눈금과 같은 높이(900)에 있다. 숫자는 벽까지 1,100. 그 아래 치수 없는 벽(2,000)은 오른쪽 눈금 사이 비율로 선다
    "f": dict(
        ext=[(0, 0), (8000, 0), (8000, 1100), (12000, 1100), (12000, 9000), (0, 9000)],
        inner=[((4000, 0), (4000, 900)), ((4000, 900), (5000, 900)), ((5000, 0), (5000, 900)),
               ((0, 4500), (6000, 4500)), ((6000, 0), (6000, 9000)), ((6000, 2000), (12000, 2000)), ((6000, 5000), (12000, 5000))],
        openings=[("door", (6000, 3000), (6000, 3900)), ("door", (6000, 6000), (6000, 6900)), ("window", (1000, 9000), (4000, 9000))],
        rooms=[("거실", 3000, 6500), ("침실", 9000, 3500), ("발코니", 9000, 1550), ("침실", 9000, 7000)],
        dims={"top": [[0, 4000, 5000, 6000, 8000, 12000]], "bottom": [[0, 6000, 12000]], "left": [[0, 4500, 9000]],
              "right": [[0, 900, 5000, 9000]]},
        labels={("right", 0, 0): 1100, ("right", 0, 1): 3900},
    ),
    # 집도면처럼 그린 문·창: 문짝이 가는 선으로 그려진 양개문(door2), 다른 벽에 바로 붙은 문(벽 끝이 그 벽까지 안 감),
    # 방과 발코니 사이 창 + 발코니 바깥 창(나란한 두 벽에 같은 자리 창), 발코니 없는 바깥 창, 벽에 붙은 주방 상판
    "d": dict(
        ext=[(0, 0), (12000, 0), (12000, 9000), (0, 9000)],
        inner=[((5000, 0), (5000, 7500)), ((0, 7500), (12000, 7500)), ((0, 4000), (5000, 4000))],
        openings=[("door2", (5000, 2000), (5000, 3600)), ("door", (4100, 4000), (4950, 4000)), ("door", (5000, 5000), (5000, 5900)),
                  ("window", (1000, 7500), (4000, 7500)), ("window", (1000, 9000), (4000, 9000)),
                  ("window", (6000, 7500), (11000, 7500)), ("window", (6000, 9000), (11000, 9000)),
                  ("window", (12000, 1000), (12000, 3000))],
        rooms=[("침실", 2500, 2000), ("침실", 2500, 5800), ("거실", 8500, 4000), ("발코니", 2500, 8250), ("발코니", 8500, 8250)],
        dims={"top": [[0, 5000, 12000]], "bottom": [[0, 5000, 12000]], "left": [[0, 4000, 7500, 9000]], "right": [[0, 7500, 9000]]},
        counter=((5000, 500), (5000, 1900)),  # 이 벽에 붙여 그린 회색 주방 상판 (가스레인지·개수대 흰 칸 둘)
    ),
}


STAIRS = {"x": (4300, 6100), "y": (1000, 3000), "step": 250}   # 계단 디딤판 자리 (mm, 가로 선)


def _font(size):
    try:
        return ImageFont.truetype(FONT, size)
    except OSError:
        return ImageFont.load_default()


def draw_plan(name="a", k=0.075, rotate_deg=0.0, wall="solid", floor=None, watermark=False, furniture=False,
              jpeg=None, labels=None, scale_out=1.0, stairs=False):
    """합성 도면 그림(bytes)과 정답을 돌려준다.

    wall: solid(검정) | gray(회색으로 칠함) | hatch(빗금)
    floor: 바닥 색 (예: (205, 140, 70)) 또는 None
    labels: {(변, 줄, 칸): 적을 숫자} 그림 길이와 다른 숫자를 적고 싶을 때
    scale_out: 그린 뒤 그림을 이만큼 줄이거나 키운다 (해상도 바꾸기)
    stairs: 방 안에 계단 디딤판(가늘고 짧은 나란한 선 여럿)을 그린다. 정답 벽은 아니다
    """
    spec = PLANS[name]
    labels = {**spec.get("labels", {}), **(labels or {})}
    xs = [p[0] for p in spec["ext"]]
    ys = [p[1] for p in spec["ext"]]
    W, H = max(xs), max(ys)
    img = Image.new("RGB", (int((W + 2 * PAD) * k), int((H + 2 * PAD) * k)), "white")
    d = ImageDraw.Draw(img)

    def P(x, y):
        return ((x + PAD) * k, (y + PAD) * k)

    bg = floor or (255, 255, 255)
    if floor:
        d.polygon([P(x, y) for x, y in spec["ext"]], fill=floor)
    wall_fill = {"solid": (35, 35, 35), "gray": (120, 120, 120), "hatch": (255, 255, 255)}[wall]

    def wall_rect(a, b, t):
        (x1, y1), (x2, y2) = a, b
        h = t / 2
        box = [P(min(x1, x2) - h, min(y1, y2) - h), P(max(x1, x2) + h, max(y1, y2) + h)]
        if wall == "hatch":
            d.rectangle(box, fill="white", outline=(30, 30, 30), width=max(1, int(30 * k)))
            (bx0, by0), (bx1, by1) = box
            step = max(3, int(150 * k))
            for s in range(int(bx0 - (by1 - by0)), int(bx1) + 1, step):
                d.line([(s, by1), (s + (by1 - by0), by0)], fill=(30, 30, 30), width=1)
            # 빗금이 띠 밖으로 나가지 않게 바깥을 다시 칠하는 대신, 띠 안만 남긴다
        else:
            d.rectangle(box, fill=wall_fill)

    e = spec["ext"]
    walls = [(e[i], e[(i + 1) % len(e)], EXT_T, True) for i in range(len(e))] + [(a, b, INNER_T, False) for a, b in spec["inner"]]
    for a, b, t, _ in walls:
        wall_rect(a, b, t)
    if wall == "hatch":  # 빗금이 벽 띠 밖으로 삐져나온 것을 지운다: 벽 밖은 다시 바닥색
        mask = Image.new("L", img.size, 0)
        md = ImageDraw.Draw(mask)
        for (x1, y1), (x2, y2), t, _ in walls:
            h = t / 2
            md.rectangle([P(min(x1, x2) - h, min(y1, y2) - h), P(max(x1, x2) + h, max(y1, y2) + h)], fill=255)
        base = Image.new("RGB", img.size, "white")
        if floor:
            ImageDraw.Draw(base).polygon([P(x, y) for x, y in spec["ext"]], fill=floor)
        img = Image.composite(img, base, mask)
        d = ImageDraw.Draw(img)

    for kind, (x1, y1), (x2, y2) in spec["openings"]:
        horiz = y1 == y2
        t = EXT_T + 20
        if horiz:
            d.rectangle([P(min(x1, x2), y1 - t / 2), P(max(x1, x2), y1 + t / 2)], fill=bg)
        else:
            d.rectangle([P(x1 - t / 2, min(y1, y2)), P(x1 + t / 2, max(y1, y2))], fill=bg)
        if kind == "door2":  # 양개문: 닫힌 문짝 선이 벽 가운데를 지나고, 두 문짝이 열리는 호가 가운데서 만난다
            half = math.dist((x1, y1), (x2, y2)) / 2
            r = half * k
            a, b = P(x1, y1), P(x2, y2)
            d.line([a, b], fill=(60, 60, 60), width=1)
            if horiz:
                d.arc([a[0] - r, a[1] - r, a[0] + r, a[1] + r], 0, 90, fill=(60, 60, 60), width=1)
                d.arc([b[0] - r, b[1] - r, b[0] + r, b[1] + r], 90, 180, fill=(60, 60, 60), width=1)
            else:
                d.arc([a[0] - r, a[1] - r, a[0] + r, a[1] + r], 0, 90, fill=(60, 60, 60), width=1)
                d.arc([b[0] - r, b[1] - r, b[0] + r, b[1] + r], 270, 360, fill=(60, 60, 60), width=1)
        elif kind == "window":
            for off in (-60, 0, 60):
                if horiz:
                    d.line([P(x1, y1 + off), P(x2, y2 + off)], fill=(60, 60, 60), width=1)
                else:
                    d.line([P(x1 + off, y1), P(x2 + off, y2)], fill=(60, 60, 60), width=1)
        else:
            r = math.dist((x1, y1), (x2, y2)) * k
            c = P(x1, y1)
            if horiz:
                d.line([c, (c[0], c[1] + r)], fill=(90, 90, 90), width=2)
                d.arc([c[0] - r, c[1] - r, c[0] + r, c[1] + r], 0, 90, fill=(120, 120, 120))
            else:
                d.line([c, (c[0] + r, c[1])], fill=(90, 90, 90), width=2)
                d.arc([c[0] - r, c[1] - r, c[0] + r, c[1] + r], 0, 90, fill=(120, 120, 120))

    if spec.get("counter"):  # 벽에 붙은 회색 주방 상판. 벽만큼 어둡고 무채색이라 벽 띠와 붙어 보인다
        (cx, cy0), (_, cy1) = spec["counter"]
        d.rectangle([P(cx + INNER_T / 2, cy0), P(cx + 400, cy1)], fill=(150, 135, 120))
        for s in (cy0 + 150, (cy0 + cy1) / 2 + 100):
            d.rectangle([P(cx + 120, s), P(cx + 340, s + 450)], fill="white")

    if furniture:  # 가는 선 가구와, 벽만큼 두꺼운 짧은 주방 상판 테두리
        d.rectangle([P(600, 600), P(2400, 2600)], outline=(80, 80, 80), width=1)
        d.rectangle([P(W / 2 - 1500, 300), P(W / 2 + 1500, 900)], outline=(60, 60, 60), width=2)
        d.ellipse([P(W / 2 - 400, H / 2 - 400), P(W / 2 + 400, H / 2 + 400)], outline=(90, 90, 90), width=2)

    if stairs:  # 집도면 계단처럼: 벽 색 가는 선, 가운데 난간 자리만 살짝 끊긴다
        x0, x1, mid = STAIRS["x"][0], STAIRS["x"][1], sum(STAIRS["x"]) / 2
        for y in range(STAIRS["y"][0], STAIRS["y"][1] + 1, STAIRS["step"]):
            for a, b in ((x0, mid - 40), (mid + 40, x1)):
                d.line([P(a, y), P(b, y)], fill=wall_fill if wall != "hatch" else (30, 30, 30), width=max(1, round(40 * k)))

    fr = _font(max(9, int(240 * k)))
    for label, x, y in spec["rooms"]:
        d.text(P(x, y), label, fill=(60, 60, 60), font=fr, anchor="mm")

    f = _font(max(8, int(200 * k)))
    col = (40, 40, 40)
    written = {}
    for side, rows in spec["dims"].items():
        for ri, ticks in enumerate(rows):
            gap = 1000 + 700 * ri
            pos = -gap if side in ("top", "left") else (H + gap if side == "bottom" else W + gap)
            vals = []
            for j, (a, b) in enumerate(zip(ticks, ticks[1:])):
                v = labels.get((side, ri, j), b - a)
                vals.append(v)
                txt = f"{v:,}"
                if side in ("top", "bottom"):
                    d.line([P(a, pos), P(b, pos)], fill=col, width=1)
                    d.text(P((a + b) / 2, pos - 120), txt, fill=col, font=f, anchor="mb")
                else:
                    d.line([P(pos, a), P(pos, b)], fill=col, width=1)
                    t = Image.new("RGBA", (int(len(txt) * 200 * k * 0.8) + 10, int(260 * k) + 4), (255, 255, 255, 0))
                    ImageDraw.Draw(t).text((t.width / 2, t.height / 2), txt, fill=col, font=f, anchor="mm")
                    t = t.rotate(90, expand=True)
                    cx, cy = P(pos - 200, (a + b) / 2)
                    img.paste(t, (int(cx - t.width / 2), int(cy - t.height / 2)), t)
            for p in ticks:
                if side in ("top", "bottom"):
                    d.line([P(p, pos - 120), P(p, pos + 120)], fill=col, width=1)
                else:
                    d.line([P(pos - 120, p), P(pos + 120, p)], fill=col, width=1)
            written.setdefault(side, []).append(vals)

    if watermark:
        wm = Image.new("RGBA", img.size, (255, 255, 255, 0))
        ImageDraw.Draw(wm).text((img.width / 2, img.height / 2), "SAMPLE PLATFORM", fill=(255, 255, 255, 140),
                                font=_font(max(12, int(600 * k))), anchor="mm")
        img = Image.alpha_composite(img.convert("RGBA"), wm).convert("RGB")
    if rotate_deg:
        img = img.rotate(rotate_deg, resample=Image.BICUBIC, expand=True, fillcolor="white")
    if scale_out != 1.0:
        img = img.resize((max(1, int(img.width * scale_out)), max(1, int(img.height * scale_out))), Image.LANCZOS)

    out = io.BytesIO()
    if jpeg:
        img.save(out, "JPEG", quality=jpeg)
    else:
        img.save(out, "PNG")
    truth = dict(
        W=W, H=H, k=k * scale_out, pad=PAD,
        walls=[dict(x1=a[0], y1=a[1], x2=b[0], y2=b[1], exterior=ext) for a, b, _, ext in walls],
        xs=sorted({c for side in ("top", "bottom") for row in spec["dims"][side] for c in row}),
        ys=sorted({c for side in ("left", "right") for row in spec["dims"][side] for c in row}),
        values=written,  # 변마다 줄마다 적힌 숫자 (AI가 읽어야 할 것)
        dims=spec["dims"],  # 변마다 줄마다 눈금 자리 (mm)
        openings=spec["openings"],
    )
    return out.getvalue(), truth
