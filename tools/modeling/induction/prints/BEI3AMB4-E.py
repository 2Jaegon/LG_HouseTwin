"""BEI3AMB4-E(BEI3AMB4E, 미라듀어 + 금속 프레임) 검은 유리 위 인쇄 배치. make_print.py 가 draw(c) 를 부른다.

인쇄 구성은 prints/BEI3AMBL-OE.py 와 같다 (공식 사진 BEI3AMB4E large-m01 과 BEI3AMBLOE large-m01 조작부·화구 표시·경고 문구를
같은 축척으로 겹쳐 보니 요소가 하나하나 같음, 2026-12-03). 그래서 그 draw(c) 를 그대로 부르고 좌표만 이 SKU 사진에 맞춘다:
- 사진(제품 바깥 = 프레임 바깥 575×515 기준)과 BEI3AMBL-OE 인쇄 텍스처를 영역 10곳(화구 표시 3·경고 문구·LG 로고·전원/선택·끓음 알림·눈금·오른쪽 키·ThinQ)에서
  상호상관으로 맞춰 1차 맞춤: x' = 0.9894·x + 2.97, y' = 0.9903·y + 2.58 (잔차 x 0.26·y 0.46 mm 이하).
  BEI3AMBLOE 사진도 같은 방법으로 0.990배(x 0.9899·y 0.9893)라 미라듀어 사진 두 장의 배치가 같다 (geometry-spec.json control_print.transform).
- 글자 회색만 이 SKU 사진의 글자 대비(BEI3AMBLOE 의 약 1.1배)에 맞춰 올렸다. 선 회색은 그대로 120.
- 유리 제작사 마크(SCHOTT CERAN + 필기체 Miradur)는 BEI3AMBL-OE 처럼 넣지 않았다.
좌표는 mm, x = 제품(프레임) 왼쪽 끝에서, y = 제품 뒤쪽 끝에서. 모두 사진 추정값(basis=photo_estimate).
"""
import importlib.util
from pathlib import Path

SX, BX, SY, BY = 0.9894, 2.97, 0.9903, 2.58  # 사진 맞춤 (geometry-spec.json control_print.transform)
S = (SX + SY) / 2  # 글자·숫자 크기 배율

_spec = importlib.util.spec_from_file_location("ambl_print", Path(__file__).with_name("BEI3AMBL-OE.py"))
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)
# 글자 회색: AMBLOE 사진 글자 대비 약 75 / 이 SKU 사진 약 84 (build-config color_measure.print_contrast). 선(MARK)은 그대로
base.TEXT = (135, 135, 137, 255)
base.LOGO = (140, 140, 142, 255)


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


def draw(c):
    base.draw(Fit(c))
