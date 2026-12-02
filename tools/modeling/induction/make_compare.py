"""공식 사진과 최종 GLB 렌더를 나란히 붙인 비교 이미지를 만든다.
사용: python tools/modeling/induction/make_compare.py <renders 폴더> <gallery 폴더> <out 폴더> SKU1,SKU2,... [m01,m03,m04]
공식 사진이 들어가므로 출력은 레포에 커밋하지 않고 _local/ 과 전달 ZIP에만 둔다.
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw

REN, GAL, OUT = map(Path, sys.argv[1:4])
SKUS = sys.argv[4].split(",")
PH = sys.argv[5].split(",") if len(sys.argv) > 5 else ["m01", "m03", "m04"]  # 공식 사진 번호 (상면·사선·측면)
PAIRS = list(zip(("top", "oblique", "side"), PH))
OUT.mkdir(parents=True, exist_ok=True)
for sku in SKUS:
    for view, m in PAIRS:
        ph = Image.open(GAL / f"{sku}_large-{m}.jpg").convert("RGB").resize((600, 600))
        rd = Image.open(REN / f"{sku}-{view}.png").convert("RGBA")
        bg = Image.new("RGBA", rd.size, (255, 255, 255, 255))
        bg.alpha_composite(rd)
        c = Image.new("RGB", (1200, 630), "white")
        c.paste(ph, (0, 30))
        c.paste(bg.convert("RGB").resize((600, 600)), (600, 30))
        ImageDraw.Draw(c).text((10, 8), f"{sku} {view} | left: LG official photo large-{m}.jpg | right: final GLB render", fill=(0, 0, 0))
        c.save(OUT / f"{sku}-{view}-compare.jpg", quality=88)
print("ok")
