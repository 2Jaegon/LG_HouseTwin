"""v2 요구사항 정의서 그림: 유스케이스 다이어그램 2장. 그리는 도구는 v1의 figlib을 그대로 쓴다."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "그림" / "src"))
from figlib import Fig  # noqa: E402

OUT = HERE.parent

UW, UH = 200, 50  # 유스케이스 타원
L, R = (0, 0.5), (1, 0.5)  # 타원 왼쪽·오른쪽 가운데
RU, RD = (0.9, 0.2), (0.9, 0.8)  # 타원 오른쪽 위·아래
NOTE = dict(fs=11, color="#555555")


def uc(f, sid, x, y, name, w=UW, **kw):
    return f.add(sid, "usecase", x, y, w, UH, f"{name}\n{sid}", fs=12, **kw)


def sysactor(f, sid, x, y, name):
    return f.add(sid, "rect", x, y, 140, 46, f"«외부 시스템»\n{name}", fs=11, fill="#f4f4f4")


def making():
    f = Fig("01_유스케이스_집만들기", 1180, 600)
    f.add("sys", "frame", 210, 15, 740, 570, "LG HouseTwin: 집 만들기와 계정", fs=14)
    f.add("cust", "actor", 110, 190, 34, 62, "고객", fs=13, bold=True)
    f.add("tech", "actor", 110, 355, 34, 62, "기사", fs=13, bold=True)
    f.add("admin", "actor", 110, 480, 34, 62, "관리자", fs=13, bold=True)
    uc(f, "HT_006", 250, 50, "집 불러오기·공유")
    uc(f, "HT_002", 250, 210, "집 만들기")
    uc(f, "HT_001", 250, 370, "회원가입·로그인")
    uc(f, "HT_007", 250, 468, "기사 승인 관리")
    uc(f, "HT_003", 620, 90, "우리 집 정보 입력", dashed=True)
    uc(f, "HT_004", 620, 210, "벽 재기 (실측 보정)", dashed=True)
    uc(f, "HT_005", 620, 330, "벽 확인·고치기")
    sysactor(f, "ai", 1020, 152, "AI 서비스")
    sysactor(f, "google", 1020, 372, "구글 로그인")
    for u in ("HT_006", "HT_002", "HT_001"):
        f.edge("cust", u, pb=L)
    f.edge("tech", "HT_001", pb=L)
    f.edge("admin", "HT_007", pb=L)
    f.edge("HT_002", "HT_003", "dashopen", "«include»", pa=RU, pb=L)
    f.edge("HT_004", "HT_002", "dashopen", "«extend»\n스캔만 올렸을 때", pa=L, pb=R)
    f.edge("HT_005", "HT_002", "dashopen", "«extend»\n도면을 올렸을 때", pa=L, pb=RD)
    f.edge("ai", "HT_002", pa=L, pb=(0.75, 0.07))
    f.edge("google", "HT_001", pa=L, pb=R)
    f.text(220, 538, 720, 18, "집 만들기는 스캔만, 도면만, 스캔과 도면 둘 다 올리는 세 방식이 있다", **NOTE)
    f.text(220, 558, 720, 18, "점선 타원: 아직 만들지 않은 단계가 있는 유스케이스", **NOTE)
    return f


def editor():
    f = Fig("01_유스케이스_편집기", 1280, 770)
    f.add("sys", "frame", 210, 15, 820, 740, "LG HouseTwin: 편집기에서 꾸미고 판정받기", fs=14)
    f.add("cust", "actor", 100, 320, 34, 62, "고객", fs=13, bold=True)
    f.add("tech", "actor", 100, 640, 34, 62, "기사", fs=13, bold=True)
    ys = {}
    for i, (sid, name) in enumerate((("HT_008", "제품 찾기"), ("HT_012", "맞춤가구 설계"),
                                     ("HT_009", "가전·가구 놓기·옮기기·없애기"), ("HT_013", "벽지·바닥 꾸미기"),
                                     ("HT_016", "실사로 보기"), ("HT_014", "하우니에게 추천받기"),
                                     ("HT_017", "걸어 보기·살아 보기"), ("HT_018", "저장하기"),
                                     ("HT_019", "구매·설치 신청"))):
        ys[sid] = 45 + i * 68
        uc(f, sid, 250, ys[sid], name)
    uc(f, "HT_021", 820, 40, "AI 비서로 집 다루기", w=190)
    uc(f, "HT_010", 580, 100, "설치 판정 보기")
    uc(f, "HT_011", 580, 200, "가전 자리 실측", dashed=True)
    uc(f, "HT_015", 640, 440, "하우니와 맞춤 설계하기")
    uc(f, "HT_020", 720, ys["HT_019"], "할인 혜택 보기", w=180)
    sx = 1110
    sysactor(f, "mcp", sx, 42, "AI 비서 (MCP)")
    sysactor(f, "ai", sx, 317, "AI 서비스")
    sysactor(f, "sheet", sx, ys["HT_019"] + 2, "할인 정보")
    sysactor(f, "lge", sx, 690, "LGE.COM")
    for u in ys:
        f.edge("cust", u, pb=L)
    f.edge("tech", "HT_019", pb=(0.1, 0.8))
    f.edge("HT_012", "HT_010", "dashopen", "«include»", pa=R)
    f.edge("HT_009", "HT_010", "dashopen", "«include»", pa=R)
    f.edge("HT_021", "HT_010", "dashopen", "«include»", pa=L, pb=(0.5, 0), pts=[(680, 65)], lpos=0.4)
    f.edge("HT_011", "HT_010", "dashopen", "«include»")
    f.edge("HT_015", "HT_010", "dashopen", "«include»", pa=R, pb=R, pts=[(880, 465), (880, 125)], lpos=0.6)
    f.edge("HT_011", "HT_009", "dashopen", "«extend»\n실측 대상일 때", pa=L, pb=R, lpos=0.45)
    f.edge("HT_019", "HT_011", "dashopen", "«include»\n신청 전 확인", pa=RU, pb=(0.1, 0.8),
           pts=[(600, ys["HT_019"] + 10)], lpos=0.45)
    y14, y13 = ys["HT_014"] + UH / 2, ys["HT_013"] + UH / 2
    f.edge("HT_013", "HT_014", "dashopen", "«extend»\n말이 꾸미기일 때", pa=R, pb=RU,
           pts=[(500, y13), (500, y14 - 15)], lpos=0.365)
    f.edge("HT_015", "HT_014", "dashopen", "«extend»\n설계를 말할 때", pa=L, pb=RD, lpos=0.5)
    f.edge("HT_020", "HT_019", "dashopen", "«extend»\n할인이 있을 때", pa=L, pb=R, lpos=0.25)
    f.edge("mcp", "HT_021", pa=L, pb=R)
    for u in ("HT_013", "HT_016", "HT_014"):
        f.edge("ai", u, pa=L, pb=R)
    f.edge("ai", "HT_015", pa=L)
    f.edge("sheet", "HT_020", pa=L, pb=R)
    f.edge("lge", "HT_019", pa=L, pb=RD)
    f.text(420, 722, 600, 18, "점선 타원: 아직 만들지 않은 단계가 있는 유스케이스 (실측 알림과 신청 전 확인)", **NOTE)
    return f


if __name__ == "__main__":
    for fig in (making(), editor()):
        print(fig.save(OUT))
