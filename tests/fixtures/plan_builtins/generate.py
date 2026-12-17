"""합성 검수 도면과 고정 OCR 응답을 만든다. 실제 AI/OCR 검증 자료가 아니다.

실행: uv run --no-sync python tests/fixtures/plan_builtins/generate.py [--font FONT]
Windows 기본 한글 글꼴을 사용한다. 다른 운영체제에서는 --font로 한글 글꼴 경로를 준다.
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def generate(font_path):
    root = Path(__file__).parent
    font = ImageFont.truetype(str(font_path), 16)
    small = ImageFont.truetype(str(font_path), 12)
    walls = [dict(x1=0, y1=0, x2=5000, y2=0), dict(x1=5000, y1=0, x2=5000, y2=4000),
             dict(x1=5000, y1=4000, x2=0, y2=4000), dict(x1=0, y1=4000, x2=0, y2=0)]
    for name, label in (("explicit", "붙박이 장"), ("label_only", "붙박이장"), ("generic", "수납장")):
        image = Image.new("RGB", (680, 580), "white")
        draw = ImageDraw.Draw(image)
        draw.text((25, 12), "SYNTHETIC TEST PLAN / 합성 검수 도면", font=font, fill="black")
        draw.text((280, 45), "5,000 mm", font=font, fill="black")
        draw.text((590, 270), "4,000", font=small, fill="black")
        draw.line([(80, 80), (580, 80), (580, 480), (80, 480), (80, 80)], fill="black", width=20)
        draw.text((285, 280), "침실", font=font, fill="black")
        draw.rectangle((400, 90, 570, 150), outline="#555555", width=2)
        draw.text((420, 110), "일반 하부 수납장", font=small, fill="#333333")
        outlined = name != "label_only"
        if outlined:
            draw.rectangle((90, 90, 270, 150), outline="black", width=2)
            draw.line([(90, 150), (270, 150)], fill="#2d5c88", width=3)
            for x in (135, 180, 225):
                draw.line([(x, 90), (x, 150)], fill="#777777", width=1)
            draw.text((110, 160), "1,800 × 600 mm", font=small, fill="black")
        draw.text((132, 112), label, font=small, fill="black")
        draw.text((25, 515), "높이 미기재 · 실제 도면/실제 OCR 결과 아님", font=font, fill="black")
        draw.text((25, 540), "파란 선 = 문 전면선 · 오른쪽 = 일반 수납장", font=small, fill="black")
        image.save(root / f"{name}.png")
        item = {"label": label, "anchor_mm": [1000, 400], "height_mm": None, "door_count": 4 if outlined else None}
        if outlined:
            item.update(outline_mm=[[100, 100], [1900, 100], [1900, 700], [100, 700]],
                        frontline_mm=[[100, 700], [1900, 700]])
        symbols = [dict(kind="counter", x1=3200, y1=100, x2=4900, y2=700)]
        if name == "generic":
            symbols.append(dict(kind="counter", x1=100, y1=100, x2=1900, y2=700))
        reading = dict(readable=True, scale_from="dimensions", exact=True, walls=walls, openings=[],
                       spaces=[dict(names=["침실"], x_mm=2500, y_mm=2000)], symbols=symbols, builtins=[item])
        (root / f"{name}.read.json").write_text(json.dumps(reading, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--font", type=Path, default=Path("C:/Windows/Fonts/malgun.ttf"))
    generate(parser.parse_args().font)
