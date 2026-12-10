"""01 요구사항 정의서 그림: 유스케이스 다이어그램 3장"""
from pathlib import Path

from figlib import Fig

OUT = Path(__file__).resolve().parent.parent

UW, UH = 200, 50  # 유스케이스 타원
L, R = (0, 0.5), (1, 0.5)  # 타원 왼쪽·오른쪽 가운데


def uc(f, sid, x, y, name, w=UW):
    return f.add(sid, "usecase", x, y, w, UH, f"{name}\n{sid}", fs=12)


def sysactor(f, sid, x, y, name, w=130, h=46):
    return f.add(sid, "rect", x, y, w, h, f"«외부 시스템»\n{name}", fs=11, fill="#f4f4f4")


def overall():
    f = Fig("01_유스케이스_전체", 1300, 930)
    f.add("sys", "frame", 230, 15, 790, 900, "LG HouseTwin", fs=14)
    # 사람 액터
    f.add("cust", "actor", 128, 280, 34, 62, "고객", fs=13, bold=True)
    f.add("link", "actor", 30, 120, 28, 52, "링크 고객", fs=11)
    f.add("member", "actor", 30, 430, 28, 52, "회원 고객", fs=11)
    f.add("tech", "actor", 128, 655, 34, 62, "기사", fs=13, bold=True)
    f.add("admin", "actor", 128, 800, 34, 62, "관리자", fs=13, bold=True)
    f.edge("link", "cust", "gen")
    f.edge("member", "cust", "gen")
    # 유스케이스 1열
    col = 270
    uc(f, "HT_008", col, 40, "제품 찾기")
    uc(f, "HT_009", col, 120, "제품 놓기·옮기기")
    uc(f, "HT_011", col, 200, "하우니에게 추천받기")
    uc(f, "HT_017", col, 280, "저장·불러오기")
    uc(f, "HT_019", col, 360, "구매·설치 신청")
    uc(f, "HT_006", col, 440, "방문 스캔 신청")
    uc(f, "HT_002", col, 520, "집 만들기")
    uc(f, "HT_001", col, 600, "회원가입·로그인")
    uc(f, "HT_007", col, 700, "스캔 등록·실측 보정")
    uc(f, "HT_021", col, 805, "기사 승인 관리")
    # 2열
    c2 = 650
    uc(f, "HT_022", c2, 35, "AI 비서로 집 다루기")
    uc(f, "HT_010", c2, 135, "설치 판정 보기")
    uc(f, "HT_005", c2, 520, "벽 확인·고치기")
    # 외부 시스템
    sx = 1100
    sysactor(f, "mcp", sx, 37, "AI 비서 (MCP)")
    sysactor(f, "ai", sx, 300, "AI 서비스")
    sysactor(f, "sheet", sx, 400, "할인 정보")
    sysactor(f, "lge", sx, 480, "LGE.COM")
    sysactor(f, "google", sx, 640, "구글 로그인")
    # 연관
    for u in ("HT_008", "HT_009", "HT_011", "HT_017", "HT_019", "HT_006", "HT_002", "HT_001"):
        f.edge("cust", u, pb=L)
    for u in ("HT_001", "HT_002", "HT_007"):
        f.edge("tech", u, pb=L)
    f.edge("admin", "HT_021", pb=L)
    f.edge("mcp", "HT_022", pa=L, pb=R)
    f.edge("ai", "HT_011", pa=L, pb=R)
    f.edge("ai", "HT_002", pa=L, pb=R)
    f.edge("sheet", "HT_019", pa=L, pb=R)
    f.edge("lge", "HT_019", pa=L, pb=R)
    f.edge("google", "HT_001", pa=L, pb=R)
    # 포함·확장
    f.edge("HT_009", "HT_010", "dashopen", "«include»")
    f.edge("HT_022", "HT_010", "dashopen", "«include»")
    f.edge("HT_005", "HT_002", "dashopen", "«extend»\n도면으로 만들 때")
    f.text(240, 885, 770, 22, "선: 연관   ─▷: 일반화   - - >: 포함(include)·확장(extend)   편집기 유스케이스 전체는 상세 그림 2",
           fs=11, color="#555555")
    return f


def making():
    f = Fig("01_유스케이스_집만들기", 1240, 760)
    f.add("sys", "frame", 210, 15, 790, 730, "LG HouseTwin: 집 만들기와 계정", fs=14)
    f.add("cust", "actor", 110, 150, 34, 62, "고객", fs=13, bold=True)
    f.add("tech", "actor", 110, 450, 34, 62, "기사", fs=13, bold=True)
    f.add("admin", "actor", 110, 640, 34, 62, "관리자", fs=13, bold=True)
    uc(f, "HT_006", 240, 45, "방문 스캔 신청")
    uc(f, "HT_002", 560, 150, "집 만들기")
    uc(f, "HT_003", 470, 290, "스캔으로 집 만들기")
    uc(f, "HT_004", 760, 290, "도면으로 집 만들기")
    uc(f, "HT_005", 760, 420, "벽 확인·고치기")
    uc(f, "HT_023", 780, 45, "우리 집 정보 입력")
    uc(f, "HT_001", 240, 340, "회원가입·로그인")
    uc(f, "HT_007", 240, 500, "스캔 등록·실측 보정")
    uc(f, "HT_021", 240, 650, "기사 승인 관리")
    f.add("ai", "rect", 1070, 292, 140, 46, "«외부 시스템»\nAI 서비스", fs=11, fill="#f4f4f4")
    f.add("google", "rect", 1070, 600, 140, 46, "«외부 시스템»\n구글 로그인", fs=11, fill="#f4f4f4")
    for u in ("HT_006", "HT_002", "HT_001"):
        f.edge("cust", u, pb=L)
    for u in ("HT_007", "HT_001"):
        f.edge("tech", u, pb=L)
    f.edge("admin", "HT_021", pb=L)
    f.edge("HT_003", "HT_002", "gen")
    f.edge("HT_004", "HT_002", "gen")
    f.edge("HT_004", "HT_005", "dashopen", "«include»")
    f.edge("HT_023", "HT_002", "dashopen", "«extend»\n만든 뒤 설문", lpos=0.45)
    f.edge("HT_007", "HT_003", "dashopen", "«include»")
    f.edge("ai", "HT_004", pa=L, pb=R)
    f.edge("google", "HT_001", pa=L, pb=R)
    f.text(220, 718, 770, 20, "기사는 HT_007에서 스캔을 올려 집을 만든다 (HT_003 포함). 선행: HT_007은 HT_006 신청 뒤, HT_021은 기사의 HT_001 가입 뒤",
           fs=11, color="#555555")
    return f


def editor():
    f = Fig("01_유스케이스_편집기", 1280, 900)
    f.add("sys", "frame", 210, 15, 820, 870, "LG HouseTwin: 편집기에서 꾸미고 판정받기", fs=14)
    f.add("cust", "actor", 100, 400, 34, 62, "고객", fs=13, bold=True)
    c1, c2 = 250, 600
    ys = {}
    for i, (sid, name) in enumerate((("HT_008", "제품 찾기"), ("HT_009", "제품 놓기·옮기기"), ("HT_013", "맞춤가구·주방 설계"),
                                     ("HT_011", "하우니에게 추천받기"), ("HT_012", "벽지·바닥 꾸미기"), ("HT_014", "살아 보기"),
                                     ("HT_015", "실사로 보기"), ("HT_016", "도면과 실측 비교"), ("HT_023", "우리 집 정보 입력"),
                                     ("HT_017", "저장·불러오기"), ("HT_019", "구매·설치 신청"), ("HT_020", "집 공유·내 집 목록"))):
        ys[sid] = 45 + i * 68
        uc(f, sid, c1, ys[sid], name)
    uc(f, "HT_010", c2, 150, "설치 판정 보기")
    uc(f, "HT_022", c2 + 160, 40, "AI 비서로 집 다루기", w=190)
    uc(f, "HT_018", c2 + 120, 800, "할인 혜택 보기", w=180)
    sx = 1110
    f.add("mcp", "rect", sx, 42, 140, 46, "«외부 시스템»\nAI 비서 (MCP)", fs=11, fill="#f4f4f4")
    f.add("ai", "rect", sx, 360, 140, 46, "«외부 시스템»\nAI 서비스", fs=11, fill="#f4f4f4")
    f.add("lge", "rect", sx, 700, 140, 46, "«외부 시스템»\nLGE.COM", fs=11, fill="#f4f4f4")
    f.add("sheet", "rect", sx, 802, 140, 46, "«외부 시스템»\n할인 정보", fs=11, fill="#f4f4f4")
    for u in ys:
        f.edge("cust", u, pb=L)
    f.edge("HT_009", "HT_010", "dashopen", "«include»", pa=R, lpos=0.5)
    f.edge("HT_013", "HT_010", "dashopen", "«include»", pa=R, lpos=0.5)
    f.edge("HT_022", "HT_010", "dashopen", "«include»")
    y11, y12 = ys["HT_011"] + UH / 2, ys["HT_012"] + UH / 2
    f.edge("HT_012", "HT_011", "dashopen", "«extend»\n말이 꾸미기일 때", pa=R, pb=R,
           pts=[(500, y12), (500, y11)], lpos=0.5)
    f.edge("HT_018", "HT_019", "dashopen", "«extend»\n할인이 있을 때", pb=R)
    f.edge("mcp", "HT_022", pa=L, pb=R)
    f.edge("ai", "HT_011", pa=L, pb=R)
    f.edge("ai", "HT_012", pa=L, pb=R)
    f.edge("ai", "HT_015", pa=L, pb=R)
    f.edge("lge", "HT_019", pa=L, pb=R)
    f.edge("sheet", "HT_018", pa=L, pb=R)
    return f


if __name__ == "__main__":
    for fig in (overall(), making(), editor()):
        print(fig.save(OUT))
