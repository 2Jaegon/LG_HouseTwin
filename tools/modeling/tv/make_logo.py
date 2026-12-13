"""화면 아래 턱 오른쪽 로고 데칼 텍스처(투명 PNG)를 로고 종류마다 만든다.

사용: python tools/modeling/tv/make_logo.py <FAMILY> <textures 폴더>
- 크기: geometry-spec sizes.<size>.logo (w×h mm), 해상도 build-config logos.px_per_mm. 글자는 오른쪽 정렬.
- 로고 종류·글자는 build-config logos (사진 근거). 글꼴은 Windows Arial Bold 근사이며 실제 LG 로고 원본 파일이 아니다.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from family import Family  # noqa: E402

F = Family(sys.argv[1])
OUT = Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
LG = F.cfg["logos"]
k = LG["px_per_mm"]
rgb = tuple(LG["rgb"])
FONT = "C:/Windows/Fonts/arialbd.ttf"
done = []
for size in sorted({o["size"] for o in F.outputs}):
    lp = F.size(size)["logo"]
    W, H = int(lp["w"] * k), int(lp["h"] * k)
    for kind in sorted({F.sku_cfg(s)["logo"] for s in F.skus}):
        L = LG[kind]
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        th = int((7 if L["mark"] else 5) * k)  # 글자 높이: NU850 약 7 mm(마크 포함), QNED 약 5 mm (m04 확대)
        font = ImageFont.truetype(FONT, int(th * 1.0))
        bb = d.textbbox((0, 0), L["text"], font=font)
        tw = bb[2] - bb[0]
        x = W - tw - int(0.5 * k)
        y = (H - (bb[3] - bb[1])) // 2 - bb[1]
        d.text((x, y), L["text"], font=font, fill=rgb + (255,))
        if L["mark"]:  # 얼굴 마크: 원 안에 점과 L 자 (단순화)
            r = th // 2
            cx, cy = x - int(1.2 * k) - r, H // 2
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=rgb + (255,))
            d.ellipse((cx - r * 0.45 - r * 0.18, cy - r * 0.45 - r * 0.18, cx - r * 0.45 + r * 0.18, cy - r * 0.45 + r * 0.18), fill=(0, 0, 0, 0))
            d.rectangle((cx - r * 0.12, cy - r * 0.7, cx + r * 0.05, cy + r * 0.35), fill=(0, 0, 0, 0))
            d.rectangle((cx - r * 0.12, cy + r * 0.2, cx + r * 0.55, cy + r * 0.37), fill=(0, 0, 0, 0))
        p = OUT / f"{F.id}_{size}_{kind}.png"
        im.save(p)
        done.append(p.name)
print("logo", done)
