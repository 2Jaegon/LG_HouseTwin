"""BEI3AMB4-E(BEI3AMB4E, 미라듀어 + 금속 프레임) 검은 유리 위 인쇄 배치. make_print.py 가 draw(c) 를 부른다.

인쇄 구성은 prints/BEI3AMBL-OE.py 와 같다 (공식 사진 BEI3AMB4E large-m01 과 BEI3AMBLOE large-m01 조작부·화구 표시·경고 문구를
같은 축척으로 겹쳐 보니 요소가 하나하나 같음, 2026-12-03). 그래서 그 draw(c) 를 그대로 부르고 좌표만 이 SKU 사진에 맞춘다:
- 사진(제품 바깥 = 프레임 바깥 575×515 기준)과 BEI3AMBL-OE 인쇄 텍스처를 영역 10곳(화구 표시 3·경고 문구·LG 로고·전원/선택·끓음 알림·눈금·오른쪽 키·ThinQ)에서
  상호상관으로 맞춰 1차 맞춤: x' = 0.9894·x + 2.97, y' = 0.9903·y + 2.58 (잔차 x 0.26·y 0.46 mm 이하).
  BEI3AMBLOE 사진도 같은 방법으로 0.990배(x 0.9899·y 0.9893)라 미라듀어 사진 두 장의 배치가 같다 (geometry-spec.json control_print.transform).
- 회색과 화구 선 굵기는 위 렌더와 이 SKU 사진을 같은 축척(1.06 px/mm)으로 줄여 대비를 맞췄다 (아래 MARK·TEXT·LOGO).
- 유리 제작사 마크(SCHOTT / CERAN® / 필기체 Miradur)를 넣었다: SKU 하나뿐인 모델이라 SKU마다 다를 걱정이 없고 사진에 또렷하다.
  글꼴은 Arial(글자 간격 벌림)·Freestyle Script(필기체 대용)라 실제 로고 모양과 다르다. 위치·크기는 사진에서 잰 값(변환 없이).
좌표는 mm, x = 제품(프레임) 왼쪽 끝에서, y = 제품 뒤쪽 끝에서. 모두 사진 추정값(basis=photo_estimate).
"""
import importlib.util
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ARIAL = "C:/Windows/Fonts/segoeuil.ttf"  # 사진 마크처럼 가는 글자 (Segoe UI Light, 대문자 높이 0.7 em)
SCRIPT = "C:/Windows/Fonts/FREESCPT.TTF"  # 필기체 Miradur 대용 (Freestyle Script), 사진 상자에 맞춰 늘린다

SX, BX, SY, BY = 0.9894, 2.97, 0.9903, 2.58  # 사진 맞춤 (geometry-spec.json control_print.transform)
S = (SX + SY) / 2  # 글자·숫자 크기 배율

_spec = importlib.util.spec_from_file_location("ambl_print", Path(__file__).with_name("BEI3AMBL-OE.py"))
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)
# 회색·선 굵기: 위 렌더(1.06 px/mm)와 사진을 같은 축척으로 줄여 비교하면 BEI3AMBL-OE 값(선 0.6 mm·회색 120, 글자 135)이
# 화구 선 약 2.6배·글자 약 1.4배 강해 낮췄다 (build-config color_measure.print_contrast.same_scale). 사진 선 폭은 흐림 포함 0.6~0.9 mm
base.MARK = (75, 75, 77, 255)
base.TEXT = (100, 100, 102, 255)
base.LOGO = (132, 132, 134, 255)
MAKER = (72, 72, 74, 255)
_burner = base.burner


def _thin_burner(c, xc, y, length, w=0.4, half=6.3, gap=1.3):
    _burner(c, xc, y, length, w, half, gap)


base.burner = _thin_burner


def tx(x):
    return SX * x + BX


def ty(y):
    return SY * y + BY


class Fit:
    """BEI3AMBL-OE draw(c) 의 좌표를 이 SKU 사진 배치로 옮기는 캔버스 대리자"""

    def __init__(self, c):
        self.c = c

    def text(self, x, y, s, size, col, bold=False, anchor="mm"):
        self.c.text(tx(x), ty(y), s, size * S, col, bold=bold, anchor=anchor)

    def line(self, x0, y0, x1, y1, w, col):
        self.c.line(tx(x0), ty(y0), tx(x1), ty(y1), w, col)

    def rect(self, x0, y0, x1, y1, w, col):
        self.c.rect(tx(x0), ty(y0), tx(x1), ty(y1), w, col)

    def dot(self, x0, y0, x1, y1, col):
        self.c.dot(tx(x0), ty(y0), tx(x1), ty(y1), col)

    def ring(self, x0, y0, x1, y1, w, col):
        self.c.ring(tx(x0), ty(y0), tx(x1), ty(y1), w, col)

    def triangle(self, pts, w, col):
        self.c.triangle([(tx(x), ty(y)) for x, y in pts], w, col)

    def seg_digit(self, cx, cy, h, col):
        self.c.seg_digit(tx(cx), ty(cy), h * S, col)

    def seg_one(self, cx, cy, h, col):
        self.c.seg_one(tx(cx), ty(cy), h * S, col)


def spaced(c, x0, x1, baseline, s, cap, col):
    """대문자 글자를 x0~x1 에 고르게 벌려 쓴다 (cap = 대문자 높이 mm)"""
    f = ImageFont.truetype(ARIAL, max(6, c.P(cap / 0.7)))
    ws = [f.getlength(ch) for ch in s]
    gap = (c.P(x1) - c.P(x0) - sum(ws)) / (len(s) - 1)
    x = c.P(x0)
    for ch, w in zip(s, ws):
        c.d.text((x, c.P(baseline)), ch, font=f, fill=col, anchor="ls")
        x += w + gap


def maker_mark(c):
    """유리 제작사 마크 SCHOTT / CERAN® / 필기체 Miradur. 위치·크기는 이 SKU 사진 m01 (geometry-spec.json maker_mark)"""
    spaced(c, 23.25, 44.0, 26.6, "SCHOTT", 3.7, MAKER)
    spaced(c, 23.25, 44.0, 31.0, "CERAN", 3.7, MAKER)
    c.ring(44.7, 27.2, 46.7, 29.2, 0.2, MAKER)
    c.d.text((c.P(45.7), c.P(28.2)), "R", font=ImageFont.truetype(ARIAL, c.P(1.6)), fill=MAKER, anchor="mm")
    f = ImageFont.truetype(SCRIPT, 200)  # 큰 글자로 그린 뒤 사진 상자(x 23.0~44.5·y 32.25~36.5)에 맞춰 늘린다
    l, t, r, b = f.getbbox("Miradur")
    tmp = Image.new("L", (r - l, b - t), 0)
    ImageDraw.Draw(tmp).text((-l, -t), "Miradur", font=f, fill=255)
    tmp = tmp.resize((c.P(21.5), c.P(4.25)), Image.LANCZOS)
    c.img.paste(Image.new("RGBA", tmp.size, MAKER), (c.P(23.0), c.P(32.25)), tmp)


def ring_own_colour(c):
    """print_lib Canvas.save 는 글자·선을 1 px 굵히며 그 테두리를 회색 150 으로 채운다. 이 모델은 인쇄 회색이 그보다 어두워
    테두리가 대비를 좌우하므로, 굵혀질 테두리 칸에 이웃 글자·선의 색을 미리 넣어 둔다(알파 1, save 의 문턱 40 아래라 모양은 그대로)"""
    a = c.img.getchannel("A")
    grow = a.point(lambda v: 255 if v > 40 else 0).filter(ImageFilter.MaxFilter(3))
    empty = a.point(lambda v: 255 if v == 0 else 0)
    mask = ImageChops.multiply(grow, empty)
    rgb = c.img.convert("RGB").filter(ImageFilter.MaxFilter(3))
    rgb.putalpha(1)
    c.img.paste(rgb, (0, 0), mask)


def draw(c):
    base.draw(Fit(c))
    maker_mark(c)
    ring_own_colour(c)
