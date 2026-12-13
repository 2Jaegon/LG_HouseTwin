"""BEF3ASML-E(BEF3ASMLE·BEF3ASMLOE, 매트라인 와이드존) 검은 유리(575×515) 위 인쇄 배치. make_print.py 가 draw(c) 를 부른다.

prints/BEI3ASML-OE.py 를 복사해 두 곳을 바꿨다 (공식 사진 BEF3ASMLE large-m01 = BEF3ASMLOE large-m01, 2026-12-03.
geometry-spec.json burner_marks·control_print.positions_print_mm.wide_icon):
- 화구 표시: 와이드존. 왼쪽 WIDE 구역 경계 가로선 3줄 + 전면·후면 + 표시, 오른쪽 직경 18 cm 버너 표시
  (공식 크기 M910 #topic_17: WIDE 후면·전면 22 cm × 18 cm, 우측 직경 18 cm. 표시 방식은 prints/BEF3ANHL-E.py)
- 조작부: 첫 선택 상자 왼쪽(17.0 mm)에 WIDE 선택 아이콘(상자 + 왼쪽 위·아래 점 2개 + 'WIDE' 글자 + 빨간 표시등)
나머지 조작부·끓음 알림 블록·잔열 경고는 BEI3ASMLOE 사진과 영역별 상호상관 이동 0.25 mm 이하라 BEI3ASML-OE 값 그대로다.
- 검은 유리라 글자·선은 회색, 7세그먼트 숫자·표시등은 사진처럼 켜진 빨강.
- 유리 제작사 마크(SCHOTT CERAN)는 BEI3ASML-OE 처럼 넣지 않았다 (geometry-spec.json maker_mark).
좌표는 mm, x = 유리 왼쪽 끝에서, y = 유리 뒤쪽 끝에서. 모두 사진 추정값(basis=photo_estimate).
"""
# 글자·선 회색: 매트라인 사진 m01 은 인쇄 대비(인쇄 − 주변 유리)가 선 약 38·글자 약 37 로 미라듀어(AMBLOE 66~75)의 절반쯤이라
# (무광 표면에서 인쇄가 흐리게 보임) BEI3AMBL-OE(120·126)보다 더 낮춘 추정값이다. 렌더에서 인쇄 자체 반사(약 0.04)가 더해지므로 위 렌더 대비가 사진(약 38)에 맞도록 고름 (build-config color_measure.print_contrast)
TEXT = (60, 60, 62, 255)
MARK = (60, 60, 62, 255)
LOGO = (63, 63, 65, 255)
RED = (185, 50, 56, 255)


def burner(c, xc, y, length, w=0.6, half=6.3, gap=1.3):
    c.line(xc - length / 2, y, xc + length / 2, y, w, MARK)
    c.line(xc, y - half, xc, y - gap, w, MARK)
    c.line(xc, y + gap, xc, y + half, w, MARK)


def led(c, x, y, d=1.9):
    c.dot(x - d / 2, y - d / 2, x + d / 2, y + d / 2, RED)


def draw(c):
    # 화구 표시 (선 길이 = 사진의 표시 길이)
    for y in (37.3, 214.9, 392.5):  # WIDE 구역 경계선 (가운데 세로선 없음)
        c.line(33.5, y, 249.5, y, 0.6, MARK)
    for y in (123.0, 306.9):  # WIDE 후면·전면 + 표시
        burner(c, 141.6, y, 13.2)
    burner(c, 433.0, 214.9, 180.0)  # 우측 버너 (직경 18 cm)

    # 오른쪽 위 잔열 경고 문구 (삼각형 + 2줄)
    c.triangle([(480.8, 21.2), (477.75, 27.2), (483.85, 27.2)], 0.35, TEXT)
    c.line(480.8, 23.0, 480.8, 25.4, 0.35, TEXT)
    c.dot(480.55, 26.0, 481.05, 26.5, TEXT)
    c.text(487.35, 22.1, "잔열표시 H점등 시 화상의 우려가 있으므로", 3.45, TEXT, anchor="lm")
    c.text(487.35, 26.65, "유리 표면에 절대 손이 닿지 않도록 하세요.", 3.45, TEXT, anchor="lm")

    # LG 로고 (원 안 얼굴 모양 단순화 + LG 글자)
    cx, cy = 27.2, 487.2
    c.ring(cx - 7.0, cy - 7.0, cx + 7.0, cy + 7.0, 1.5, LOGO)
    c.dot(cx - 4.0, cy - 3.9, cx - 2.2, cy - 2.1, LOGO)
    c.line(cx - 0.6, cy - 5.0, cx - 0.6, cy + 3.6, 1.3, LOGO)
    c.line(cx - 0.6, cy + 3.6, cx + 2.6, cy + 3.6, 1.3, LOGO)
    c.line(cx + 1.2, cy + 0.3, cx + 5.8, cy + 0.3, 1.3, LOGO)
    c.text(44.8, 487.3, "LG", 11.8, LOGO, bold=True)

    # 전원
    led(c, 155.2, 463.7)
    c.text(155.6, 471.4, "전원", 3.95, TEXT)
    c.text(155.3, 477.0, "1초간 누름", 2.45, TEXT)

    # WIDE 선택 아이콘 (첫 선택 상자보다 17.0 mm 왼쪽, 상자 안 왼쪽 위·아래 점 2개, 아래 'WIDE')
    xw = 185.2
    c.rect(xw - 3.5, 448.5, xw + 3.5, 455.5, 0.4, TEXT)
    for dy in (450.4, 453.6):
        c.dot(183.75 - 1.15, dy - 1.15, 183.75 + 1.15, dy + 1.15, TEXT)
    led(c, xw - 0.3, 444.0)
    c.text(185.2, 458.0, "WIDE", 2.7, TEXT)

    # 화구 선택 상자 3개(화구 위치 점) + 표시등 + 빨간 7세그먼트 '0'
    for xb, (dx, dy), xd in [(202.2, (200.6, 450.5), 214.1), (230.8, (229.2, 453.6), 242.6), (259.1, (260.5, 452.2), 271.3)]:
        c.rect(xb - 3.5, 448.5, xb + 3.5, 455.5, 0.4, TEXT)
        c.dot(dx - 1.15, dy - 1.15, dx + 1.15, dy + 1.15, TEXT)
        led(c, xb - 0.3, 444.0)
        c.seg_digit(xd, 450.1, 9.8, RED)

    # 끓음 알림 블록 (제목·부제·가로선·표시등 3개·용량). 글자 y 는 맑은 고딕 anchor 'mm' 보정 후 사진 위치에 맞춘 값
    c.text(317.5, 433.3, "끓음 알림", 3.4, TEXT)
    c.text(317.45, 437.25, "(뚜껑 열고 사용)", 2.4, TEXT)
    c.line(294.8, 440.1, 339.8, 440.1, 0.4, TEXT)
    for x in (300.3, 317.3, 334.3):
        led(c, x, 444.0)
    for x, s in [(300.3, "0.5L"), (317.2, "1.0L"), (334.5, "1.5L")]:
        c.text(x, 451.6, s, 4.7, TEXT)

    # 눈금 0~9·터보 (위·아래 가로선)
    c.line(178.9, 465.7, 361.7, 465.7, 0.4, TEXT)
    c.line(178.9, 477.4, 361.7, 477.4, 0.4, TEXT)
    for i in range(10):
        c.text(184.9 + i * 17.02, 471.6, str(i), 4.7, TEXT)
    c.text(354.8, 471.6, "터보", 3.75, TEXT)

    # 타이머 (빨간 '10')
    c.seg_one(373.1, 450.1, 9.8, RED)
    c.seg_digit(379.2, 450.1, 9.8, RED)
    c.text(374.9, 471.4, "타이머", 3.9, TEXT)

    # 자동 감지·일시 낮춤·잠금·Wi-Fi (각 표시등)
    for x, y in [(398.2, 444.0), (421.5, 444.0), (398.2, 463.7), (421.5, 463.7)]:
        led(c, x, y)
    c.text(398.45, 449.4, "자동", 4.2, TEXT)
    c.text(398.45, 455.05, "감지", 4.2, TEXT)
    c.text(398.45, 469.4, "일시", 4.2, TEXT)
    c.text(398.45, 474.55, "낮춤", 4.2, TEXT)
    c.text(420.55, 451.65, "*잠금", 4.2, TEXT)
    c.text(420.45, 471.4, "*Wi-Fi", 5.4, TEXT)
    c.text(420.2, 481.0, "* 3초간 누름", 2.55, TEXT)

    c.text(547.25, 491.5, "ThinQ", 5.5, LOGO)
