"""v2 화면설계서 그림: 메뉴구조도 1장, 서비스 흐름도 2장, 벽 확인 화면 캡처에 쓰는 가상 도면 1장.
그리는 도구는 v1의 figlib을 그대로 쓴다. 화면 캡처는 같은 폴더의 shots_02.js가 찍는다.

    uv run --no-sync python docs/산출물/v2/그림/src/figs_02.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "그림" / "src"))
from figlib import Fig  # noqa: E402

OUT = HERE.parent
MAIN, SOFT, PLAN = "#dfe7f1", "#f4f4f4", "#fff7e0"  # 큰 메뉴, 설명 상자, [예정]
NOTE = dict(fs=11, color="#555555", align="left")


# ---------------- 메뉴구조도 ----------------
def menu():
    f = Fig("02_메뉴구조도", 1420, 450)
    f.add("root", "rect", 610, 16, 200, 44, "LG HouseTwin", fs=14, bold=True, fill="#222222", color="#ffffff")
    tops = [("new", 20, 240, "새 집 만들기\nSCR_NEW_01"), ("edit", 290, 540, "편집기\nSCR_EDIT_01"),
            ("acct", 860, 170, "계정\n로그인·가입 SCR_AUTH_01"), ("tech", 1050, 170, "기사 화면\n(승인된 기사)"),
            ("admin", 1240, 160, "관리자 화면\n(관리자)")]
    for sid, x, w, label in tops:
        f.add(sid, "rect", x, 104, w, 46, label, fs=12, bold=True, fill=MAIN)
        f.edge("root", sid, "line", pa=(0.5, 1), pb=(0.5, 0), pts=[(710, 82), (x + w / 2, 82)])

    def kids(parent, x, w, items, px=0.0, y0=174, h=36, gap=8):
        """px: 부모 상자 폭에서 세로 줄이 내려오는 자리 (0 = 왼쪽 끝)"""
        for i, (sid, label, *plan) in enumerate(items):
            y = y0 + i * (h + gap)
            kw = dict(fill=PLAN, dashed=True) if plan else {}
            f.add(sid, "rect", x + 16, y, w - 16, h, label, fs=10.5, **kw)
            f.edge(parent, sid, "line", pa=(px, 1), pb=(0, 0.5), pts=[(x, y + h / 2)])

    kids("new", 20, 240, [
        ("n1", "스캔 칸 · 도면 칸 (하나만 또는 둘 다)"), ("n2", "샘플 집 3개"), ("n3", "최근에 만든 집"),
        ("n4", "벽 확인 SCR_MAKE_01 (도면이 있을 때)"), ("n5", "우리 집 정보 입력 SCR_MAKE_02\n영역·설비 찍기 → 설문"),
        ("n6", "[예정] 벽 재기 단계 SCR_MAKE_03\n(스캔만 올렸을 때)", True)])
    kids("edit", 290, 262, [
        ("ed1", "저장 막대: 저장 · 불러오기 · 다른 이름으로"), ("ed2", "라이브러리: 전체 · LG 가전 · 가구\n빌트인 · 소품 · 벽지·바닥 SCR_EDIT_05"),
        ("ed3", "제품 카드 → 제품 상세 SCR_EDIT_02"), ("ed4", "하우니와 설계하기 → 맞춤가구 설계\nSCR_EDIT_04 · 맞춤 설계 SCR_EDIT_07"),
        ("ed5", "고른 제품 도구 → 판정 · 대안 추천\n가전 자리 실측 SCR_EDIT_03"), ("ed6", "[예정] 가전 옆 · 하우니 실측 알림", True)])
    kids("edit", 568, 262, [
        ("ed7", "위 도구: 치수 재기 · 벽 고치기\n영역·설비 · 우리 집 정보"), ("ed8", "벽 재기 SCR_MAKE_03 (지금 여는 곳)"),
        ("ed9", "보기: 위에서 · 걸어 보기 · 실사\n살아 보기 SCR_EDIT_08: 채광 · 와이파이 · 동선"), ("ed10", "하우니 SCR_EDIT_06"),
        ("ed11", "구매 및 설치 신청 SCR_EDIT_09\n할인 예상가 · LGE.COM 구매 · 설치 신청"), ("ed12", "[예정] 신청 전 남은 실측 목록", True)], px=(568 - 290) / 540)
    kids("acct", 860, 170, [("a1", "로그인 · 회원가입\n(고객 · 기사 · 구글)"), ("a2", "내 집 SCR_ME_01"), ("a3", "로그아웃")])
    kids("tech", 1050, 170, [("k1", "고객의 설치 신청 목록")])
    kids("admin", 1240, 160, [("m1", "기사 관리 SCR_ADMIN_01\n승인 · 거절 · 이용 중지")])
    f.text(860, 330, 540, 96, "· 화면은 웹 하나다. 고객·기사·관리자가 같은 주소를 쓰고 계정에 따라 메뉴가 달라진다.\n"
           "· 고객은 로그인하지 않아도 집을 만들고 고객 링크로 다시 연다.\n"
           "· 노란 점선 상자는 아직 만들지 않은 [예정] 항목이다.\n"
           "· 파란 상자는 큰 메뉴, 흰 상자는 그 안의 기능과 화면이다.", **NOTE)
    return f


# ---------------- 서비스 흐름도 ----------------
def flow_make():
    f = Fig("02_흐름_집만들기", 1080, 890)
    X = 430  # 가운데 줄의 왼쪽 끝 (폭 220)
    f.add("s", "terminal", X + 20, 16, 180, 40, "시작 (첫 화면 SCR_NEW_01)", fs=11, bold=True)
    f.add("pick", "para", X - 20, 84, 260, 52, "파일 등록\n스캔만 · 도면만 · 둘 다 (또는 샘플 집)", fs=11)
    f.add("conv", "rect", X - 30, 164, 280, 66, "집 만들기\n스캔: 코드가 벽·문·창·가구를 읽는다\n도면: AI가 치수 숫자를 읽고 코드가 벽을 세운다", fs=10.5)
    f.add("q0", "rhombus", X, 258, 220, 76, "만들어졌나?", fs=11)
    f.add("why", "display", 760, 264, 230, 64, "이유 안내\n(도면을 못 읽음 · 스캔에 벽 정보 없음)", fs=10)
    f.add("end0", "terminal", 815, 356, 120, 38, "끝", fs=11, bold=True)
    f.add("q1", "rhombus", X, 370, 220, 76, "도면을 올렸나?", fs=11)
    f.add("wall", "display", 750, 446, 260, 66, "벽 확인 SCR_MAKE_01\n읽은 벽을 도면 위에 겹쳐 보고\n지우기 · 긋기 · 문·창 넣기", fs=10.5)
    f.add("info", "display", X - 20, 520, 260, 66, "우리 집 정보 입력 SCR_MAKE_02\n영역·설비 찍기 → 설문\n(건너뛸 수 있음)", fs=10.5)
    f.add("q2", "rhombus", X, 622, 220, 76, "스캔만 올렸나?", fs=11)
    f.add("meas", "display", 60, 690, 260, 66, "[예정] 벽 재기 단계 SCR_MAKE_03\n벽 하나를 재면 집 전체 크기를 맞춤\n(지금은 편집기 '벽 재기' 버튼)", fs=10, fill=PLAN, dashed=True)
    f.add("ed", "display", X - 10, 760, 240, 52, "3D 편집기 SCR_EDIT_01\n집과 고객 링크가 생긴다", fs=11)
    f.add("end1", "terminal", X + 50, 838, 120, 38, "끝", fs=11, bold=True)
    f.edge("s", "pick", "arrow")
    f.edge("pick", "conv", "arrow")
    f.edge("conv", "q0", "arrow")
    f.edge("q0", "why", "arrow", label="아니오", pa=(1, 0.5), pb=(0, 0.5))
    f.edge("why", "end0", "arrow")
    f.edge("q0", "q1", "arrow", label="예")
    f.edge("q1", "wall", "arrow", label="예 (도면만 · 둘 다)", pa=(1, 0.5), pb=(0, 0.5), pts=[(700, 408), (700, 479)], lpos=0.62)
    f.edge("q1", "info", "arrow", label="아니오", lpos=0.4)
    f.edge("wall", "info", "arrow", pa=(0.5, 1), pb=(1, 0.5), pts=[(880, 553)])
    f.edge("info", "q2", "arrow")
    f.edge("q2", "meas", "arrow", label="예", pa=(0, 0.5), pb=(0.5, 0), pts=[(190, 660)], lpos=0.35)
    f.edge("q2", "ed", "arrow", label="아니오", lpos=0.4)
    f.edge("meas", "ed", "arrow", pa=(0.5, 1), pb=(0, 0.5), pts=[(190, 786)])
    f.edge("ed", "end1", "arrow")
    f.text(20, 16, 330, 110, "기호: 둥근 사각형 시작·끝, 사각형 처리,\n마름모 판단, 평행사변형 입력, 화면 모양 화면.\n"
           "노란 점선은 아직 만들지 않은 [예정] 단계다.", **NOTE)
    f.text(720, 620, 340, 60, "· 둘 다 올리면 벽은 도면, 가구는 스캔으로 맞춘다.", **NOTE)
    return f


def flow_place():
    f = Fig("02_흐름_제품놓기", 1120, 1010)
    X = 440
    f.add("s", "terminal", X + 20, 16, 180, 40, "3D 편집기 SCR_EDIT_01", fs=11, bold=True)
    f.add("find", "para", X - 30, 82, 280, 52, "제품 찾기\n라이브러리 검색·필터 또는 하우니에게 말하기", fs=10.5)
    f.add("place", "rect", X, 160, 220, 46, "놓기 (넣어 보기 → 배치 확정)", fs=11)
    f.add("judge", "rect", X - 20, 232, 260, 56, "코드가 설치 판정\n자리 치수와 제품 치수 + 이격, 배치 검사", fs=10.5)
    f.add("show", "display", X - 20, 314, 260, 52, "판정 표시\n적합 · 조건부 · 불가 · 판정 불가", fs=10.5)
    f.add("q1", "rhombus", X, 392, 220, 76, "들어가나?", fs=11)
    f.add("alt", "display", 800, 398, 240, 64, "대안 추천\n이유와 그 자리에 들어가는\n다른 제품을 보여 준다", fs=10.5)
    f.add("q2", "rhombus", X, 498, 220, 80, "[예정]\n실측 대상인가?", fs=11, fill=PLAN, dashed=True)
    f.add("note", "display", 70, 506, 250, 64, "[예정] 실측 알림\n가전 옆과 하우니가\n잴 곳을 알린다", fs=10.5, fill=PLAN, dashed=True)
    f.add("site", "para", 70, 606, 250, 56, "자리 실측값 입력 SCR_EDIT_03\n가로 · 세로 · 높이 (mm)", fs=10.5)
    f.add("order", "display", X - 20, 610, 260, 52, "구매 및 설치 신청 SCR_EDIT_09\n놓은 제품 · 판정 · 예상가", fs=10.5)
    f.add("q3", "rhombus", X, 690, 220, 80, "[예정]\n남은 실측이 있나?", fs=11, fill=PLAN, dashed=True)
    f.add("req", "para", X - 30, 802, 280, 56, "LGE.COM 구매 링크\n설치 신청 (이름 · 연락처 · 주소 · 희망일)", fs=10.5)
    f.add("tech", "display", X - 10, 886, 240, 46, "신청 번호 · 기사 화면에 보인다", fs=10.5)
    f.add("end", "terminal", X + 50, 956, 120, 38, "끝", fs=11, bold=True)
    f.edge("s", "find", "arrow")
    f.edge("find", "place", "arrow")
    f.edge("place", "judge", "arrow")
    f.edge("judge", "show", "arrow")
    f.edge("show", "q1", "arrow")
    f.edge("q1", "alt", "arrow", label="아니오", pa=(1, 0.5), pb=(0, 0.5))
    f.edge("alt", "place", "arrow", label="다른 제품 · 다른 자리", pa=(0.5, 0), pb=(1, 0.5), pts=[(920, 183)], lpos=0.6)
    f.edge("q1", "q2", "arrow", label="예")
    f.edge("q2", "note", "arrow", label="예", pa=(0, 0.5), pb=(1, 0.5))
    f.edge("note", "site", "arrow")
    f.edge("site", "judge", "arrow", label="여유 5 mm로\n다시 판정", pa=(0, 0.5), pb=(0, 0.5), pts=[(48, 634), (48, 260)], lpos=0.45)
    f.edge("q2", "order", "arrow", label="아니오")
    f.edge("order", "q3", "arrow")
    f.edge("q3", "site", "arrow", label="예", pa=(0, 0.5), pb=(0.5, 1), pts=[(195, 730)], lpos=0.3)
    f.edge("q3", "req", "arrow", label="아니오")
    f.edge("req", "tech", "arrow")
    f.edge("tech", "end", "arrow")
    f.text(760, 16, 350, 96, "· 판정·점수·가격은 코드가 계산한다.\n  AI(하우니)는 말을 찾기 조건으로 바꾸기만 한다.\n"
           "· 노란 점선은 아직 만들지 않은 [예정] 단계다.", **NOTE)
    f.text(760, 600, 350, 110, "· 자리 실측값 입력과 다시 판정은 만들어져 있다.\n  고객이 가전을 골라 직접 연다.\n"
           "· 실측 대상을 찾아 알리는 일과\n  신청을 막는 일이 [예정]이다.", **NOTE)
    return f


# ---------------- 벽 확인 화면에 깔 가상 도면 ----------------
PLAN_K, PLAN_PAD = 100, 80  # 1 m = 100 px, 여백 80 px (shots_02.js가 같은 값을 쓴다)


def virtual_plan(path=HERE / "02_가상도면.png"):
    """샘플 집(거실과 주방이 이어진 집)의 벽·문·창을 그대로 그린 가상 도면.
    기준 서버에는 도면을 읽는 AI 키가 없어, shots_02.js가 벽 확인 화면에 이 그림과 샘플 집 벽을 넣어 찍는다."""
    import json

    from PIL import Image, ImageDraw, ImageFont

    room = json.loads((HERE.parents[4] / "data" / "samples" / "apt_living_kitchen.room.json").read_text(encoding="utf-8"))
    walls = {w["wall_id"]: w for w in room["walls"]}
    xs = [v[0] for w in walls.values() for v in (w["start"], w["end"])]
    ys = [v[1] for w in walls.values() for v in (w["start"], w["end"])]
    x0, y0, w, h = min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)
    k, pad = PLAN_K, PLAN_PAD
    im = Image.new("RGB", (round(w * k) + 2 * pad, round(h * k) + 2 * pad), "#ffffff")
    d = ImageDraw.Draw(im)
    try:
        font, small = ImageFont.truetype("malgun.ttf", 22), ImageFont.truetype("malgun.ttf", 17)
    except OSError:
        font = small = ImageFont.load_default()
    p = lambda x, y: (pad + (x - x0) * k, pad + (y - y0) * k)  # noqa: E731
    for wl in walls.values():
        d.line([p(*wl["start"]), p(*wl["end"])], fill="#222222", width=12)
    for o in room["openings"]:
        wl = walls[o["wall_id"]]
        (ax, ay), (bx, by) = wl["start"], wl["end"]
        n = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
        ux, uy = (bx - ax) / n, (by - ay) / n
        s0 = (ax + ux * o["offset_m"], ay + uy * o["offset_m"])
        s1 = (s0[0] + ux * o["width_m"], s0[1] + uy * o["width_m"])
        d.line([p(*s0), p(*s1)], fill="#ffffff", width=14)
        if o["type"] == "window":
            d.line([p(*s0), p(*s1)], fill="#3a78c2", width=4)
        else:  # 문: 열리는 쪽을 방 안으로 얇은 선으로
            cx, cy = x0 + w / 2, y0 + h / 2
            nx, ny = -uy, ux
            if (cx - s0[0]) * nx + (cy - s0[1]) * ny < 0:
                nx, ny = -nx, -ny
            d.line([p(*s0), p(s0[0] + nx * o["width_m"], s0[1] + ny * o["width_m"])], fill="#888888", width=2)
            d.line([p(s0[0] + nx * o["width_m"], s0[1] + ny * o["width_m"]), p(*s1)], fill="#bbbbbb", width=1)
    d.line([p(x0, y0 - 0.45), p(x0 + w, y0 - 0.45)], fill="#555555", width=1)  # 치수선
    d.text((pad + w * k / 2 - 28, pad - 0.45 * k - 26), f"{round(w * 1000):,}", fill="#333333", font=small)
    d.line([p(x0 - 0.45, y0), p(x0 - 0.45, y0 + h)], fill="#555555", width=1)
    d.text((pad - 76, pad + h * k / 2 - 10), f"{round(h * 1000):,}", fill="#333333", font=small)
    d.text(p(x0 + w * 0.18, y0 + h * 0.22), "주방", fill="#444444", font=font)
    d.text(p(x0 + w * 0.68, y0 + h * 0.48), "거실", fill="#444444", font=font)
    d.text(p(x0 + w * 0.36, y0 + h - 0.42), "가상 도면 (샘플 집) · 단위 mm", fill="#777777", font=small)
    im.save(path)
    return path


if __name__ == "__main__":
    for fig in (menu(), flow_make(), flow_place()):
        print(fig.save(OUT))
    print(virtual_plan())
