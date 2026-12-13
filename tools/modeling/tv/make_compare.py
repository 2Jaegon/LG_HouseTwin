"""공식 사진과 최종 GLB 렌더를 나란히 붙인 비교 이미지와 contact sheet 한 장을 만든다.

사용: python tools/modeling/tv/make_compare.py <FAMILY>
- 비교: _local/work/<FAMILY>/qa_compare/<SKU>-<view>-compare.jpg (SKU × front·side·back·oblique). 사진은 build-config skus[].photo_model 의 m번호.
- contact sheet(_local/work/<FAMILY>/contact-sheet.jpg): 출력마다 첫 SKU 의 4구도 + 모든 SKU 의 로고 확대(사진·렌더).
  공식 사진이 들어가므로 레포에 커밋하지 않는다 (_local/ 과 전달 ZIP 에만).
- 사진과 렌더는 같은 px/mm 구도라 겹쳐 보면 크기 차이가 보인다. 오른쪽 위에 두 실루엣 차이(XOR) 비율을 적는다.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from family import ROOT, Family, glb_frame  # noqa: E402

F = Family(sys.argv[1])
REN = F.dir / "qa" / "renders"
GAL = ROOT / "_local" / "lge" / "tv" / "gallery"
OUT = ROOT / "_local" / "work" / F.id / "qa_compare"
OUT.mkdir(parents=True, exist_ok=True)
PH = F.cfg["photos"]
VIEWS = ["front", "side", "back", "oblique"]
S = 600


def render_on_white(p):
    rd = Image.open(p).convert("RGBA")
    bg = Image.new("RGBA", rd.size, (255, 255, 255, 255))
    bg.alpha_composite(rd)
    return bg.convert("RGB")


def xor(a, b):
    ma = np.asarray(a.convert("L").resize((300, 300))) < 235
    mb = np.asarray(b.convert("L").resize((300, 300))) < 235
    return round(float((ma ^ mb).sum()) / max(1, (ma | mb).sum()) * 100, 1)


rows = {}
for O in F.outputs:
    for sku in O["skus"]:
        sc = F.sku_cfg(sku)
        for v in VIEWS:
            ph = Image.open(GAL / f"{sc['photo_model']}_large-{PH[v]}.jpg").convert("RGB").resize((S, S))
            rd = render_on_white(REN / f"{sku}-{v}.png").resize((S, S))
            x = xor(ph, rd)
            c = Image.new("RGB", (2 * S, S + 30), "white")
            c.paste(ph, (0, 30))
            c.paste(rd, (S, 30))
            ImageDraw.Draw(c).text((8, 8), f"{sku} {v} | left: LG photo {sc['photo_model']} {PH[v]} | right: final GLB render | silhouette XOR {x}%", fill=(0, 0, 0))
            c.save(OUT / f"{sku}-{v}-compare.jpg", quality=88)
            rows[(sku, v)] = x

# contact sheet
tiles = []
for O in F.outputs:
    s0 = O["skus"][0]
    for v in VIEWS:
        tiles.append((Image.open(OUT / f"{s0}-{v}-compare.jpg"), f"{O['id']} {v}"))
for O in F.outputs:
    for sku in O["skus"]:
        # 로고 사진: 보통 photo_model·출력 크기, 사진이 다른 크기 것이면 build-config skus[].logo_photo_model·logo_photo_size
        lm, ls = F.logo_photo(sku, O["size"])
        LP = F.size(ls)
        lfr, _ = F.photo_view(ls)
        same_out = next((o for o in F.outputs if o["size"] == ls and o["install"] == O["install"]), O)
        l_lift = glb_frame(LP, same_out["install"])[1]
        ph = Image.open(GAL / f"{lm}_large-{PH['front']}.jpg").convert("RGB")
        k = lfr["ortho_front_back_px_per_mm"]
        ctr = lfr["stand_center" if same_out["install"] == "stand" else "wall_center"]
        lgp = LP["logo"]

        # 로고 주변 (x_right-88 ~ x_right+17 mm, 턱 높이 ±25 mm) 을 사진·렌더 같은 자리에서 잘라 확대 (75형: 740~845)
        def crop(im):
            cx, cy = im.size[0] / 2, im.size[1] / 2
            y_mm = lgp["center_h_b"] + l_lift
            x0, x1 = cx + (lgp["x_right"] - 88) * k, cx + (lgp["x_right"] + 17) * k
            yc = cy - (y_mm - ctr["y"]) * k
            return im.crop((int(x0), int(yc - 25 * k), int(x1), int(yc + 25 * k))).resize((450, 214))
        rd = render_on_white(REN / f"{sku}-logo.png").resize((450, 214))
        t = Image.new("RGB", (900, 244), "white")
        t.paste(crop(ph), (0, 30))
        t.paste(rd, (450, 30))
        ImageDraw.Draw(t).text((8, 8), f"{sku} logo | left photo {lm}" + (f" ({ls})" if ls != str(O["size"]) else "") + " | right render", fill=(0, 0, 0))
        tiles.append((t, sku))
sheet = Image.new("RGB", (900, ((len(tiles) + 1) // 2) * 240), "white")
for i, (im, _) in enumerate(tiles):
    sheet.paste(im.resize((450, 236)), ((i % 2) * 450, (i // 2) * 240))
sheet.save(ROOT / "_local" / "work" / F.id / "contact-sheet.jpg", quality=82)
(ROOT / "_local" / "work" / F.id / "compare-xor.json").write_text(
    __import__("json").dumps({f"{s}-{v}": x for (s, v), x in rows.items()}, indent=1), encoding="utf-8")
print(f"compare {len(rows)} images, contact sheet {sheet.size}, xor% " + ", ".join(f"{s}-{v}:{x}" for (s, v), x in rows.items() if s in [o['skus'][0] for o in F.outputs]))
