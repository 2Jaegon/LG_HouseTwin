"""BEF3AMB4-E(BEF3AMB4E, 미라듀어 + 금속 프레임, 와이드존) 검은 유리 위 인쇄 배치. make_print.py 가 draw(c) 를 부른다.

인쇄 구성은 prints/BEF3ASML-E.py(와이드존 화구 표시·WIDE 아이콘·끓음 알림 블록)와 같다. 그 draw(c) 를 그대로 부르고 좌표만 이 SKU 사진에 맞춘다
(prints/BEI3AMB4-E.py 가 BEI3AMBL-OE 배치를 BEI3AMB4E 사진에 맞춘 것과 같은 방법):
- 사진(제품 바깥 = 프레임 바깥 575×515 기준)과 BEF3ASML-E 인쇄 텍스처를 영역 13곳에서 상호상관으로 맞춰 1차 맞춤:
  x' = 0.9901·x + 2.80 (가로 경계선 3곳 제외 10곳, 잔차 0.29 mm 이하), y' = 0.9913·y + 2.10 (13곳, 잔차 0.53 mm 이하)
  (geometry-spec.json control_print.transform). BEI3AMB4-E 변환(0.9894·+2.97, 0.9903·+2.58)과 거의 같다.
- 회색·선 굵기·print_lib 테두리 색 처리·유리 제작사 마크(SCHOTT / CERAN® / 필기체 Miradur)는 BEI3AMB4-E 와 같다:
  같은 축척(1.06 px/mm)에서 이 SKU 사진의 인쇄 대비가 BEI3AMB4E 사진과 같고, 마크 위치도 같다(상호상관 이동 0.03 mm 이하).
  WIDE 구역 경계선도 화구 표시선과 같은 0.4 mm 로 그린다.
좌표는 mm, x = 제품(프레임) 왼쪽 끝에서, y = 제품 뒤쪽 끝에서. 모두 사진 추정값(basis=photo_estimate).
"""
import importlib.util
from pathlib import Path

SX, BX, SY, BY = 0.9901, 2.80, 0.9913, 2.10  # 사진 맞춤 (geometry-spec.json control_print.transform)
S = (SX + SY) / 2  # 글자·숫자 크기 배율


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


base = _load("bef3asml_print", "BEF3ASML-E.py")
amb4 = _load("bei3amb4_print", "BEI3AMB4-E.py")  # 회색·제작사 마크·테두리 색 처리
base.MARK, base.TEXT, base.LOGO = amb4.base.MARK, amb4.base.TEXT, amb4.base.LOGO
LINE_W = 0.4  # 화구 표시·와이드 경계선 굵기 (BEI3AMB4-E 와 같은 축척 비교값)
_burner = base.burner


def _thin_burner(c, xc, y, length, w=LINE_W, half=6.3, gap=1.3):
    _burner(c, xc, y, length, LINE_W, half, gap)


base.burner = _thin_burner


def tx(x):
    return SX * x + BX


def ty(y):
    return SY * y + BY


class Fit:
    """BEF3ASML-E draw(c) 의 좌표를 이 SKU 사진 배치로 옮기는 캔버스 대리자"""

    def __init__(self, c):
        self.c = c

    def text(self, x, y, s, size, col, bold=False, anchor="mm"):
        self.c.text(tx(x), ty(y), s, size * S, col, bold=bold, anchor=anchor)

    def line(self, x0, y0, x1, y1, w, col):
        if col == base.MARK:  # 와이드 경계선(draw 안에서 0.6 으로 직접 그림)도 화구 표시선 굵기로
            w = LINE_W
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


def draw(c):
    base.draw(Fit(c))
    amb4.maker_mark(c)
    amb4.ring_own_colour(c)
