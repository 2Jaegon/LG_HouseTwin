"""공식 사진과 최종 GLB 렌더(같은 카메라)를 나란히 붙인 비교 이미지와 contact sheet 한 장을 만든다.

사용: python tools/modeling/air-purifier/make_compare.py <FAMILY>
- 비교: _local/work/<FAMILY>/qa_compare/<SKU>-<view>-compare.jpg (왼쪽 사진, 가운데 렌더, 오른쪽 실루엣 겹침: 빨강 = 사진만, 파랑 = 렌더만)
- contact sheet: _local/work/<FAMILY>/contact-sheet.jpg (출력마다 첫 SKU 의 모든 구도 + 나머지 SKU 는 정면). Claude 는 이 한 장만 본다.
  공식 사진이 들어가므로 레포에 커밋하지 않는다 (_local/ 과 전달 ZIP 에만).
- 실루엣 차이(XOR) 비율 = (사진만 + 렌더만) / (둘 중 하나라도) × 100, compare-xor.json
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import binary_fill_holes
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from family import GAL, ROOT, Family, photo_file  # noqa: E402

F = Family(sys.argv[1])
REN = F.dir / "qa" / "renders"
WK = ROOT / "_local" / "work" / F.id
OUT = WK / "qa_compare"
OUT.mkdir(parents=True, exist_ok=True)
S = 500
TH = F.cfg["photos"].get("mask_threshold", 250)


def on_white(p):
    rd = Image.open(p).convert("RGBA")
    bg = Image.new("RGBA", rd.size, (255, 255, 255, 255))
    bg.alpha_composite(rd)
    return bg.convert("RGB"), np.asarray(rd)[:, :, 3]


rows, firsts = {}, []
for O in F.outputs:
    for k, sku in enumerate(O["skus"]):
        for view, (pm, m) in F.views(O["id"], sku).items():
            ph = Image.open(photo_file(pm, m)).convert("RGB").resize((S, S), Image.LANCZOS)
            rd, al = on_white(REN / f"{sku}-{view}.png")
            rd = rd.resize((S, S), Image.LANCZOS)
            mp = np.asarray(ph.convert("L")) < TH
            if F.cfg["photos"].get("fill_holes"):  # 밝은 타공 커버처럼 몸체 안쪽이 배경만큼 밝은 사진: 실루엣 안 구멍을 메움
                mp = binary_fill_holes(mp)
            mr = np.asarray(Image.fromarray(al).resize((S, S))) > 128
            x = round(float((mp ^ mr).sum()) / max(1, (mp | mr).sum()) * 100, 1)
            ov = np.full((S, S, 3), 255, np.uint8)
            ov[mp & mr] = (170, 170, 170)
            ov[mp & ~mr] = (220, 40, 40)
            ov[mr & ~mp] = (40, 80, 230)
            c = Image.new("RGB", (3 * S, S + 26), "white")
            c.paste(ph, (0, 26))
            c.paste(rd, (S, 26))
            c.paste(Image.fromarray(ov), (2 * S, 26))
            ImageDraw.Draw(c).text((6, 6), f"{sku} {view} | LG photo {pm} {m} | final GLB render | silhouette XOR {x}% (red photo only, blue render only)", fill=(0, 0, 0))
            p = OUT / f"{sku}-{view}-compare.jpg"
            c.save(p, quality=88)
            rows[f"{sku}-{view}"] = x
            if k == 0 or view == "front":
                firsts.append(p)
tiles = [Image.open(p) for p in firsts]
cols = 2
sheet = Image.new("RGB", (cols * 750, ((len(tiles) + cols - 1) // cols) * 263), "white")
for i, t in enumerate(tiles):
    sheet.paste(t.resize((750, 263)), ((i % cols) * 750, (i // cols) * 263))
sheet.save(WK / "contact-sheet.jpg", quality=85)
(WK / "compare-xor.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
print(f"compare {len(rows)} images, contact sheet {sheet.size}, xor% " + ", ".join(f"{k}:{v}" for k, v in rows.items()))
