"""01 요구사항 정의서 그림: 유스케이스 다이어그램 3장"""
from pathlib import Path

from figlib import Fig

OUT = Path(__file__).resolve().parent.parent

UW, UH = 200, 50  # 유스케이스 타원
L, R = (0, 0.5), (1, 0.5)  # 타원 왼쪽·오른쪽 가운데
LU, RU, RD = (0.1, 0.2), (0.9, 0.2), (0.9, 0.8)  # 타원 왼쪽 위·오른쪽 위·오른쪽 아래


def uc(f, sid, x, y, name, w=UW, **kw):
    return f.add(sid, "usecase", x, y, w, UH, f"{name}\n{sid}", fs=12, **kw)


def sysactor(f, sid, x, y, name, w=130, h=46):
    return f.add(sid, "rect", x, y, w, h, f"«외부 시스템»\n{name}", fs=11, fill="#f4f4f4")


def overall():
    f = Fig("01_유스케이스_전체", 1300, 870)
    f.add("sys", "frame", 230, 15, 790, 840, "LG HouseTwin", fs=14)
    # 사람 액터
    f.add("cust", "actor", 128, 280, 34, 62, "고객", fs=13, bold=True)
    f.add("link", "actor", 30, 120, 28, 52, "링크 고객", fs=11)
    f.add("member", "actor", 30, 430, 28, 52, "회원 고객", fs=11)
    f.add("tech", "actor", 128, 610, 34, 62, "기사", fs=13, bold=True)
    f.add("admin", "actor", 128, 735, 34, 62, "관리자", fs=13, bold=True)
    f.edge("link", "cust", "gen")
    f.edge("member", "cust", "gen")
    # 유스케이스 1열
    col = 270
    uc(f, "HT_008", col, 40, "제품 찾기")
    uc(f, "HT_009", col, 120, "가전·가구 놓기·옮기기·없애기", w=220)
    uc(f, "HT_011", col, 200, "하우니에게 추천받기")
    uc(f, "HT_017", col, 280, "저장하기")
    uc(f, "HT_019", col, 360, "구매·설치 신청")
    uc(f, "HT_020", col, 440, "집 불러오기·공유")
    uc(f, "HT_002", col, 520, "집 만들기")
    uc(f, "HT_001", col, 600, "회원가입·로그인")
    uc(f, "HT_021", col, 740, "기사 승인 관리")
    # 2열
    c2 = 650
    uc(f, "HT_022", c2, 35, "AI 비서로 집 다루기")
    uc(f, "HT_010", c2, 135, "설치 판정 보기")
    uc(f, "HT_025", c2, 280, "가전 자리 실측", dashed=True)
    uc(f, "HT_007", c2, 480, "벽 재기 (실측 보정)", dashed=True)
    uc(f, "HT_005", c2, 585, "벽 확인·고치기")
    # 외부 시스템
    sx = 1100
    sysactor(f, "mcp", sx, 37, "AI 비서 (MCP)")
    sysactor(f, "ai", sx, 202, "AI 서비스")
    sysactor(f, "sheet", sx, 400, "할인 정보")
    sysactor(f, "lge", sx, 480, "LGE.COM")
    sysactor(f, "google", sx, 660, "구글 로그인")
    # 연관
    for u in ("HT_008", "HT_009", "HT_011", "HT_017", "HT_019", "HT_020", "HT_002", "HT_001"):
        f.edge("cust", u, pb=L)
    f.edge("tech", "HT_001", pb=L)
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
    f.edge("HT_025", "HT_010", "dashopen", "«include»", lpos=0.75)
    f.edge("HT_025", "HT_009", "dashopen", "«extend»\n실측 대상일 때", pa=LU, pb=RD, lpos=0.6)
    f.edge("HT_019", "HT_025", "dashopen", "«include»", pa=R, pb=L)
    f.edge("HT_007", "HT_002", "dashopen", "«extend»\n스캔만 있을 때", pa=L, pb=RU, lpos=0.42)
    f.edge("HT_005", "HT_002", "dashopen", "«extend»\n도면이 있을 때", pa=L, pb=RD, lpos=0.42)
    f.text(240, 825, 770, 22, "선: 연관   ─▷: 일반화   - - >: 포함(include)·확장(extend)   점선 타원: 핵심 단계가 예정인 유스케이스",
           fs=11, color="#555555")
    return f


def making():
    f = Fig("01_유스케이스_집만들기", 1240, 760)
    f.add("sys", "frame", 210, 15, 810, 730, "LG HouseTwin: 집 만들기와 계정", fs=14)
    f.add("cust", "actor", 110, 230, 34, 62, "고객", fs=13, bold=True)
    f.add("tech", "actor", 110, 500, 34, 62, "기사", fs=13, bold=True)
    f.add("admin", "actor", 110, 632, 34, 62, "관리자", fs=13, bold=True)
    uc(f, "HT_020", 240, 60, "집 불러오기·공유")
    uc(f, "HT_002", 240, 260, "집 만들기")
    uc(f, "HT_001", 240, 500, "회원가입·로그인")
    uc(f, "HT_021", 240, 640, "기사 승인 관리")
    uc(f, "HT_023", 530, 50, "우리 집 정보 입력")
    uc(f, "HT_003", 530, 160, "스캔으로 집 만들기")
    uc(f, "HT_004", 530, 260, "도면으로 집 만들기")
    uc(f, "HT_024", 530, 370, "스캔과 도면으로 집 만들기")
    uc(f, "HT_007", 810, 160, "벽 재기 (실측 보정)", dashed=True)
    uc(f, "HT_005", 810, 230, "벽 확인·고치기")
    f.add("ai", "rect", 1080, 400, 140, 46, "«외부 시스템»\nAI 서비스", fs=11, fill="#f4f4f4")
    f.add("google", "rect", 1080, 502, 140, 46, "«외부 시스템»\n구글 로그인", fs=11, fill="#f4f4f4")
    for u in ("HT_020", "HT_002", "HT_001"):
        f.edge("cust", u, pb=L)
    f.edge("tech", "HT_001", pb=L)
    f.edge("admin", "HT_021", pb=L)
    for u, at in (("HT_003", RU), ("HT_004", R), ("HT_024", RD)):
        f.edge(u, "HT_002", "gen", pa=L, pb=at)
    f.edge("HT_002", "HT_023", "dashopen", "«include»", pa=(0.5, 0), pb=L, lpos=0.6)
    f.edge("HT_003", "HT_007", "dashopen", "«include»", pa=R, pb=L)
    f.edge("HT_004", "HT_005", "dashopen", "«include»", pa=R, pb=L)
    f.edge("HT_024", "HT_005", "dashopen", "«include»", pa=RU, lpos=0.3)
    f.edge("ai", "HT_004", pa=L, pb=R)
    f.edge("ai", "HT_024", pa=L, pb=R)
    f.edge("google", "HT_001", pa=L, pb=R)
    f.text(220, 698, 790, 18, "점선 타원: 핵심 단계가 예정인 유스케이스 (만드는 흐름 안의 벽 재기 화면)", fs=11, color="#555555")
    f.text(220, 718, 790, 18, "순서: 파일 등록 → 정보 입력(HT_023) → 벽 재기(HT_007, 스캔만 있을 때) → 3D. 도면이 있으면 정보 입력 전에 벽 확인(HT_005)",
           fs=11, color="#555555")
    return f


def editor():
    f = Fig("01_유스케이스_편집기", 1280, 830)
    f.add("sys", "frame", 210, 15, 820, 800, "LG HouseTwin: 편집기에서 꾸미고 판정받기", fs=14)
    f.add("cust", "actor", 100, 350, 34, 62, "고객", fs=13, bold=True)
    c1 = 250
    ys = {}
    for i, (sid, name) in enumerate((("HT_008", "제품 찾기"), ("HT_013", "맞춤가구 설계"),
                                     ("HT_009", "가전·가구 놓기·옮기기·없애기"), ("HT_012", "벽지·바닥 꾸미기"),
                                     ("HT_015", "실사로 보기"), ("HT_011", "하우니에게 추천받기"),
                                     ("HT_014", "걸어 보기·살아 보기"), ("HT_016", "도면과 실측 비교"),
                                     ("HT_017", "저장하기"), ("HT_019", "구매·설치 신청"))):
        ys[sid] = 45 + i * 68
        uc(f, sid, c1, ys[sid], name)
    uc(f, "HT_022", 820, 40, "AI 비서로 집 다루기", w=190)
    uc(f, "HT_010", 580, 100, "설치 판정 보기")
    uc(f, "HT_025", 580, 200, "가전 자리 실측", dashed=True)
    uc(f, "HT_026", 640, 440, "하우니와 맞춤 설계하기")
    uc(f, "HT_018", 720, ys["HT_019"], "할인 혜택 보기", w=180)
    sx = 1110
    f.add("mcp", "rect", sx, 42, 140, 46, "«외부 시스템»\nAI 비서 (MCP)", fs=11, fill="#f4f4f4")
    f.add("ai", "rect", sx, 317, 140, 46, "«외부 시스템»\nAI 서비스", fs=11, fill="#f4f4f4")
    f.add("sheet", "rect", sx, 659, 140, 46, "«외부 시스템»\n할인 정보", fs=11, fill="#f4f4f4")
    f.add("lge", "rect", sx, 755, 140, 46, "«외부 시스템»\nLGE.COM", fs=11, fill="#f4f4f4")
    for u in ys:
        f.edge("cust", u, pb=L)
    f.edge("HT_013", "HT_010", "dashopen", "«include»", pa=R)
    f.edge("HT_009", "HT_010", "dashopen", "«include»", pa=R)
    f.edge("HT_022", "HT_010", "dashopen", "«include»", pa=L, pb=(0.5, 0), pts=[(680, 65)], lpos=0.4)
    f.edge("HT_025", "HT_010", "dashopen", "«include»")
    f.edge("HT_026", "HT_010", "dashopen", "«include»", pa=R, pb=R, pts=[(880, 465), (880, 125)], lpos=0.6)
    f.edge("HT_025", "HT_009", "dashopen", "«extend»\n실측 대상일 때", pa=L, pb=R, lpos=0.45)
    f.edge("HT_019", "HT_025", "dashopen", "«include»\n신청 전 확인", pa=(0.9, 0.2), pb=(0.1, 0.8), pts=[(600, 667)], lpos=0.45)
    y11, y12 = ys["HT_011"] + UH / 2, ys["HT_012"] + UH / 2
    f.edge("HT_012", "HT_011", "dashopen", "«extend»\n말이 꾸미기일 때", pa=R, pb=RU, pts=[(500, y12), (500, y11 - 15)], lpos=0.365)
    f.edge("HT_026", "HT_011", "dashopen", "«extend»\n설계를 말할 때", pa=L, pb=RD, lpos=0.5)
    f.edge("HT_018", "HT_019", "dashopen", "«extend»\n할인이 있을 때", pa=L, pb=R, lpos=0.25)
    f.edge("mcp", "HT_022", pa=L, pb=R)
    for u in ("HT_012", "HT_015", "HT_011"):
        f.edge("ai", u, pa=L, pb=R)
    f.edge("ai", "HT_026", pa=L)
    f.edge("sheet", "HT_018", pa=L, pb=R)
    f.edge("lge", "HT_019", pa=L, pb=RD)
    f.text(220, 788, 800, 20, "점선 타원: 핵심 단계가 예정인 유스케이스 (실측 알림과 신청 전 확인)", fs=11, color="#555555")
    return f


if __name__ == "__main__":
    for fig in (overall(), making(), editor()):
        print(fig.save(OUT))
