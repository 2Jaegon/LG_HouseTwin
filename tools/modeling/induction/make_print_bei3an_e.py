"""BEI3AN-E 유리 위 인쇄(화구 표시·조작부 글자·경고 문구)를 투명 PNG로 그린다.

사용: python tools/modeling/induction/make_print_bei3an_e.py <out.png>
좌표는 mm, x = 유리 왼쪽 끝에서, y = 유리 뒤쪽 끝에서. 위치는 공식 사진(BEI3ANHLE large-m01, 위에서 본 사진)에서
비율로 잰 추정값이다 (geometry-spec.json basis=photo_estimate). 사진 픽셀을 복사하지 않고 글자·선을 새로 그린다.
"""
import sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W_MM, D_MM, PX = 580, 520, 5  # 5 px/mm
FONT = "C:/Windows/Fonts/malgun.ttf"
FONT_B = "C:/Windows/Fonts/malgunbd.ttf"
GREY = (104, 104, 106, 255)
LIGHT = (160, 160, 162, 255)
MARK = (150, 150, 152, 255)

img = Image.new("RGBA", (W_MM * PX, D_MM * PX), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
P = lambda mm: int(round(mm * PX))


def font(size_mm, bold=False):
    return ImageFont.truetype(FONT_B if bold else FONT, max(6, P(size_mm)))


def text(x, y, s, size, col=GREY, bold=False, anchor="mm"):
    d.text((P(x), P(y)), s, font=font(size, bold), fill=col, anchor=anchor)


def line(x0, y0, x1, y1, w, col=GREY):
    d.line([(P(x0), P(y0)), (P(x1), P(y1))], fill=col, width=max(1, P(w)))


def seg_digit(cx, cy, h, col):
    """7세그먼트 숫자 0 (꺼진 표시처럼 옅게)"""
    w, t = h * 0.5, max(0.35, h * 0.08)
    for x0, y0, x1, y1 in [(-w / 2, -h / 2, w / 2, -h / 2), (-w / 2, h / 2, w / 2, h / 2), (-w / 2, -h / 2, -w / 2, h / 2), (w / 2, -h / 2, w / 2, h / 2)]:
        line(cx + x0, cy + y0, cx + x1, cy + y1, t, col)


def seg_one(cx, cy, h, col):
    line(cx, cy - h / 2, cx, cy + h / 2, max(0.35, h * 0.08), col)


# 화구 표시: 가로선 + 가운데 짧은 세로선 (선 길이 = 사진의 표시 길이)
for xc, y, L in [(424.1, 246.0, 205.4), (126.3, 324.7, 176.6), (126.6, 129.4, 151.1)]:
    line(xc - L / 2, y, xc + L / 2, y, 0.9, MARK)
    line(xc, y - 2.5, xc, y + 2.5, 0.9, MARK)

# 오른쪽 위 잔열 경고 문구
d.polygon([(P(492.5), P(10)), (P(489.5), P(16.5)), (P(495.5), P(16.5))], outline=GREY, width=P(0.35))
text(498, 11.6, "잔열표시 H점등 시 화상의 우려가 있으므로", 2.6, anchor="lm")
text(498, 15.8, "유리 표면에 절대 손이 닿지 않도록 하세요.", 2.6, anchor="lm")

# 조작부 (y 443~520)
d.ellipse([P(19.5), P(487), P(31.5), P(499)], outline=LIGHT, width=P(0.6))
text(41, 493, "LG", 7.5, LIGHT, bold=True)
text(155.9, 484.0, "전원", 3.0)
text(155.9, 488.6, "1초간 누름", 1.9)
line(179.5, 482.1, 363.7, 482.1, 0.35)
line(179.5, 493.5, 363.7, 493.5, 0.35)
for i in range(10):
    text(187.0 + i * 17.0, 488.3, str(i), 3.2)
text(356.6, 488.3, "터보", 3.0)
for xs, xd in [(204.0, 215.8), (232.8, 244.2), (261.2, 273.0)]:
    d.rectangle([P(xs - 3), P(465.4), P(xs + 3), P(471.4)], outline=GREY, width=P(0.35))
    d.ellipse([P(xs - 1.2), P(467.2), P(xs + 1.2), P(469.6)], fill=GREY)
    d.ellipse([P(xs - 0.5), P(459.3), P(xs + 0.5), P(460.3)], fill=LIGHT)
    seg_digit(xd, 468.4, 6.0, LIGHT)
text(319.3, 449.4, "끓음 알림", 2.6)
text(319.3, 453.0, "(뚜껑 열고 사용)", 1.8)
line(296.6, 456.5, 342.4, 456.5, 0.35)
for x, s in [(302.7, "0.5L"), (321.2, "1.0L"), (336.7, "1.5L")]:
    text(x, 468.4, s, 2.8)
seg_one(375.0, 466.0, 6.0, LIGHT)
seg_digit(380.0, 466.0, 6.0, LIGHT)
text(374.5, 488.3, "타이머", 2.8)
text(400.0, 465.0, "자동", 2.8)
text(400.0, 470.7, "감지", 2.8)
text(400.0, 485.0, "일시", 2.8)
text(400.0, 491.6, "낮춤", 2.8)
d.rectangle([P(419.3), P(467.4), P(422.3), P(469.6)], outline=GREY, width=P(0.3))  # 잠금 아이콘
d.arc([P(419.8), P(465.6), P(421.8), P(468.6)], 180, 360, fill=GREY, width=P(0.3))
text(425.0, 467.9, "잠금", 2.8, anchor="lm")
for r in (1.0, 1.9, 2.8):  # Wi-Fi 아이콘
    d.arc([P(421 - r), P(489.3 - r), P(421 + r), P(489.3 + r)], 225, 315, fill=GREY, width=P(0.3))
text(425.0, 488.3, "Wi-Fi", 2.8, anchor="lm")
text(425.0, 496.8, "* 3초간 누름", 1.8, anchor="lm")
text(562.0, 495.8, "ThinQ", 2.4, LIGHT)

# 알파 잘라내기(MASK)에서 가는 글자가 사라지지 않게: 반투명 가장자리를 채우고 1px 굵힌다.
# 투명한 곳의 색도 인쇄 회색으로 채워 텍스처 보간 때 검은 테두리가 생기지 않게 한다.
r, g, b, a = img.split()
a = a.point(lambda v: 255 if v > 40 else 0).filter(ImageFilter.MaxFilter(3))
rgb = Image.new("RGB", img.size, (150, 150, 152))
rgb.paste(img.convert("RGB"), mask=img.split()[3].point(lambda v: 255 if v > 0 else 0))
rgb = rgb.filter(ImageFilter.MaxFilter(1))
out = rgb.copy()
out.putalpha(a)
out.save(sys.argv[1], optimize=True)
print("saved", img.size)
