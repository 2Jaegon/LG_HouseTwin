"""BEI3QK-OE 유리 위 인쇄(화구 표시·조작부 글자·경고 문구) 배치. make_print.py 가 draw(c) 를 부른다.

BEI3AN-E 배치(prints/BEI3AN-E.py)를 복사해 한 곳만 바꿨다 (공식 사진 BEI3QKBLOE·QKHLOE large-m01 비교, targets.json):
- 끓음 알림 블록(끓음 알림·0.5L·1.0L·1.5L) 없음
화구 표시선·글자·눈금·로고 위치는 AN-E 와 같다. 위치는 사진에서 비율로 잰 추정값이다 (geometry-spec.json basis=photo_estimate).
"""
from print_lib import LIGHT


def draw(c):
    # 화구 표시 (선 길이 = 사진의 표시 길이)
    for xc, y, L in [(424.1, 246.0, 205.4), (126.3, 324.7, 176.6), (126.6, 129.4, 151.1)]:
        c.burner_mark(xc, y, L)

    # 오른쪽 위 잔열 경고 문구
    c.triangle([(492.5, 10), (489.5, 16.5), (495.5, 16.5)], 0.35)
    c.text(498, 11.6, "잔열표시 H점등 시 화상의 우려가 있으므로", 2.6, anchor="lm")
    c.text(498, 15.8, "유리 표면에 절대 손이 닿지 않도록 하세요.", 2.6, anchor="lm")

    # 조작부 (y 443~520)
    c.ring(19.5, 487, 31.5, 499, 0.6, LIGHT)
    c.text(41, 493, "LG", 7.5, LIGHT, bold=True)
    c.text(155.9, 484.0, "전원", 3.0)
    c.text(155.9, 488.6, "1초간 누름", 1.9)
    c.line(179.5, 482.1, 363.7, 482.1, 0.35)
    c.line(179.5, 493.5, 363.7, 493.5, 0.35)
    for i in range(10):
        c.text(187.0 + i * 17.0, 488.3, str(i), 3.2)
    c.text(356.6, 488.3, "터보", 3.0)
    for xs, xd in [(204.0, 215.8), (232.8, 244.2), (261.2, 273.0)]:
        c.rect(xs - 3, 465.4, xs + 3, 471.4, 0.35)
        c.dot(xs - 1.2, 467.2, xs + 1.2, 469.6)
        c.dot(xs - 0.5, 459.3, xs + 0.5, 460.3, LIGHT)
        c.seg_digit(xd, 468.4, 6.0)
    c.seg_one(375.0, 466.0, 6.0)
    c.seg_digit(380.0, 466.0, 6.0)
    c.text(374.5, 488.3, "타이머", 2.8)
    c.text(400.0, 465.0, "자동", 2.8)
    c.text(400.0, 470.7, "감지", 2.8)
    c.text(400.0, 485.0, "일시", 2.8)
    c.text(400.0, 491.6, "낮춤", 2.8)
    c.lock_icon(419.3, 467.4)
    c.text(425.0, 467.9, "잠금", 2.8, anchor="lm")
    c.wifi_icon(421, 489.3)
    c.text(425.0, 488.3, "Wi-Fi", 2.8, anchor="lm")
    c.text(425.0, 496.8, "* 3초간 누름", 1.8, anchor="lm")
    c.text(562.0, 495.8, "ThinQ", 2.4, LIGHT)
