"""유리 위 인쇄 텍스처를 그리는 공용 도구. 모델별 배치는 prints/<FAMILY>.py 에 `draw(c)` 로 쓴다.

좌표는 mm, x = 유리 왼쪽 끝에서, y = 유리 뒤쪽 끝에서. 사진 픽셀을 복사하지 않고 글자·선을 새로 그린다.
"""
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT = "C:/Windows/Fonts/malgun.ttf"
FONT_B = "C:/Windows/Fonts/malgunbd.ttf"
GREY = (104, 104, 106, 255)
LIGHT = (160, 160, 162, 255)
MARK = (150, 150, 152, 255)


class Canvas:
    def __init__(self, w_mm, d_mm, px=5):
        self.px = px
        self.img = Image.new("RGBA", (int(w_mm * px), int(d_mm * px)), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def P(self, mm):
        return int(round(mm * self.px))

    def font(self, size_mm, bold=False):
        return ImageFont.truetype(FONT_B if bold else FONT, max(6, self.P(size_mm)))

    def text(self, x, y, s, size, col=GREY, bold=False, anchor="mm"):
        self.d.text((self.P(x), self.P(y)), s, font=self.font(size, bold), fill=col, anchor=anchor)

    def line(self, x0, y0, x1, y1, w, col=GREY):
        self.d.line([(self.P(x0), self.P(y0)), (self.P(x1), self.P(y1))], fill=col, width=max(1, self.P(w)))

    def rect(self, x0, y0, x1, y1, w, col=GREY):
        self.d.rectangle([self.P(x0), self.P(y0), self.P(x1), self.P(y1)], outline=col, width=self.P(w))

    def dot(self, x0, y0, x1, y1, col=GREY):
        self.d.ellipse([self.P(x0), self.P(y0), self.P(x1), self.P(y1)], fill=col)

    def ring(self, x0, y0, x1, y1, w, col=GREY):
        self.d.ellipse([self.P(x0), self.P(y0), self.P(x1), self.P(y1)], outline=col, width=self.P(w))

    def arc(self, x0, y0, x1, y1, a0, a1, w, col=GREY):
        self.d.arc([self.P(x0), self.P(y0), self.P(x1), self.P(y1)], a0, a1, fill=col, width=self.P(w))

    def triangle(self, pts, w, col=GREY):
        self.d.polygon([(self.P(x), self.P(y)) for x, y in pts], outline=col, width=self.P(w))

    def burner_mark(self, xc, y, length, w=0.9, tick=2.5, col=MARK):
        """화구 표시: 가로선 + 가운데 짧은 세로선"""
        self.line(xc - length / 2, y, xc + length / 2, y, w, col)
        self.line(xc, y - tick, xc, y + tick, w, col)

    def seg_digit(self, cx, cy, h, col=LIGHT):
        """7세그먼트 숫자 0 (꺼진 표시처럼 옅게)"""
        w, t = h * 0.5, max(0.35, h * 0.08)
        for x0, y0, x1, y1 in [(-w / 2, -h / 2, w / 2, -h / 2), (-w / 2, h / 2, w / 2, h / 2), (-w / 2, -h / 2, -w / 2, h / 2), (w / 2, -h / 2, w / 2, h / 2)]:
            self.line(cx + x0, cy + y0, cx + x1, cy + y1, t, col)

    def seg_one(self, cx, cy, h, col=LIGHT):
        self.line(cx, cy - h / 2, cx, cy + h / 2, max(0.35, h * 0.08), col)

    def lock_icon(self, x, y, col=GREY):
        """잠금 아이콘. (x, y) = 몸통 왼쪽 위"""
        self.rect(x, y, x + 3.0, y + 2.2, 0.3, col)
        self.arc(x + 0.5, y - 1.8, x + 2.5, y + 1.2, 180, 360, 0.3, col)

    def wifi_icon(self, cx, cy, col=GREY):
        for r in (1.0, 1.9, 2.8):
            self.arc(cx - r, cy - r, cx + r, cy + r, 225, 315, 0.3, col)

    def save(self, path):
        """알파 잘라내기(MASK)에서 가는 글자가 사라지지 않게 반투명 가장자리를 채우고 1px 굵힌다.
        투명한 곳의 색도 인쇄 회색으로 채워 텍스처 보간 때 검은 테두리가 생기지 않게 한다."""
        img = self.img
        a = img.split()[3].point(lambda v: 255 if v > 40 else 0).filter(ImageFilter.MaxFilter(3))
        rgb = Image.new("RGB", img.size, (150, 150, 152))
        rgb.paste(img.convert("RGB"), mask=img.split()[3].point(lambda v: 255 if v > 0 else 0))
        rgb = rgb.filter(ImageFilter.MaxFilter(1))
        out = rgb.copy()
        out.putalpha(a)
        out.save(path, optimize=True)
        return img.size
