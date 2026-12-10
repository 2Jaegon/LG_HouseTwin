"""04 DB 요구사항 분석서 그림: Chen 표기 E-R 다이어그램 2장
개체 = 사각형, 관계 = 마름모, 속성 = 타원(기본키 밑줄), 필수 참여 = 이중선, 끝의 1·N·M = 매핑 카디널리티
"""
from pathlib import Path

from figlib import Fig

OUT = Path(__file__).resolve().parent.parent
EW, EH = 130, 50   # 개체
RW, RH = 110, 60   # 관계
AW, AH = 104, 34   # 속성


def ent(f, sid, x, y, name):
    return f.add(sid, "rect", x, y, EW, EH, name, fs=13, bold=True)


def rel(f, sid, x, y, name):
    return f.add(sid, "rhombus", x, y, RW, RH, name, fs=11)


def attr(f, owner, sid, x, y, name, pk=False, w=AW):
    f.add(sid, "ellipse", x, y, w, AH, name, fs=10, u=pk, bold=pk)
    f.edge(owner, sid, "line")


def link(f, e, r, card, total=False, pos=0.2, **kw):
    """개체 e와 관계 r를 잇는다. card는 개체 쪽 끝에 적는다. total=True면 그 개체는 반드시 참여(이중선)."""
    f.edge(e, r, "double" if total else "line", la=card, lapos=pos, loff=12, **kw)


def legend(f, x, y):
    f.add("lg", "rect", x, y, 300, 96, "", fill="#fafafa", stroke="#bbbbbb")
    f.text(x + 4, y + 4, 292, 88,
           "읽는 법\n사각형 개체 · 마름모 관계 · 타원 속성 (밑줄 = 기본키)\n선 끝 1 · N · M = 매핑 카디널리티\n이중선 = 그 개체는 반드시 참여 (필수), 한 줄 = 선택",
           fs=10, align="left")


def accounts():
    f = Fig("04_ERD_계정과신청", 1300, 860)
    ent(f, "user", 520, 360, "회원")
    ent(f, "sess", 90, 140, "세션")
    ent(f, "audit", 90, 640, "감사 기록")
    ent(f, "visit", 520, 60, "방문 신청")
    ent(f, "proj", 960, 360, "집")
    ent(f, "inst", 960, 590, "설치 신청")
    ent(f, "prod", 960, 780, "제품")

    rel(f, "r_has", 300, 230, "가진다")
    link(f, "user", "r_has", "1")
    link(f, "sess", "r_has", "N", total=True)
    rel(f, "r_log", 290, 440, "남긴다")
    link(f, "user", "r_log", "1")
    link(f, "audit", "r_log", "N")
    rel(f, "r_req", 530, 205, "신청한다")
    link(f, "user", "r_req", "1", pa=(0.5, 0), pb=(0.5, 1))
    link(f, "visit", "r_req", "N", pa=(0.5, 1), pb=(0.5, 0))
    rel(f, "r_make", 970, 140, "만든다")
    link(f, "visit", "r_make", "1", pa=(1, 0.5), pb=(0, 0.5), pts=[(800, 85), (800, 170)])
    link(f, "proj", "r_make", "1", pa=(0.5, 0), pb=(0.5, 1))
    rel(f, "r_own", 745, 300, "소유한다")
    link(f, "user", "r_own", "1", pa=(1, 0.2), pb=(0, 0.5))
    link(f, "proj", "r_own", "N", pa=(0, 0.2), pb=(1, 0.5))
    rel(f, "r_tech", 745, 410, "맡는다")
    link(f, "user", "r_tech", "1 (기사)", pa=(1, 0.8), pb=(0, 0.5), pos=0.3)
    link(f, "proj", "r_tech", "N", pa=(0, 0.8), pb=(1, 0.5))
    rel(f, "r_ask", 970, 470, "신청한다")
    link(f, "proj", "r_ask", "1", pa=(0.5, 1), pb=(0.5, 0))
    link(f, "inst", "r_ask", "N", total=True, pa=(0.5, 0), pb=(0.5, 1))
    rel(f, "r_hold", 1150, 680, "담는다")
    link(f, "inst", "r_hold", "N", total=True, pa=(1, 0.5), pb=(0.5, 0), pts=[(1205, 615)])
    link(f, "prod", "r_hold", "M", pa=(1, 0.5), pb=(0.5, 1), pts=[(1205, 805)])

    attr(f, "user", "a_uid", 380, 500, "회원번호", pk=True)
    attr(f, "user", "a_mail", 480, 540, "이메일")
    attr(f, "user", "a_pw", 580, 575, "비밀번호 해시", w=120)
    attr(f, "user", "a_role", 715, 548, "역할")
    attr(f, "user", "a_stat", 810, 500, "상태")
    attr(f, "sess", "a_tok", 40, 60, "토큰 해시", pk=True)
    attr(f, "sess", "a_exp", 170, 60, "만료 시각")
    attr(f, "audit", "a_aid", 40, 740, "기록번호", pk=True)
    attr(f, "audit", "a_ts", 160, 760, "시각")
    attr(f, "audit", "a_ev", 260, 720, "사건")
    attr(f, "visit", "a_rid", 360, 20, "신청번호", pk=True)
    attr(f, "visit", "a_addr", 680, 20, "주소")
    attr(f, "visit", "a_vst", 360, 100, "상태")
    attr(f, "proj", "a_pid", 1150, 300, "집번호", pk=True)
    attr(f, "proj", "a_share", 1160, 360, "공유 토큰")
    attr(f, "proj", "a_ver", 1150, 420, "버전")
    attr(f, "inst", "a_iid", 810, 660, "신청번호", pk=True)
    attr(f, "inst", "a_sum", 840, 715, "요약")
    attr(f, "prod", "a_sku", 790, 790, "SKU", pk=True)
    legend(f, 20, 300)
    return f


def home():
    f = Fig("04_ERD_집과제품", 1480, 980)
    ent(f, "proj", 630, 430, "집")
    ent(f, "obj", 630, 110, "스캔 가구")
    ent(f, "save", 180, 120, "저장본")
    ent(f, "fin", 1080, 120, "마감재")
    ent(f, "zone", 180, 430, "영역")
    ent(f, "prod", 1180, 430, "제품")
    ent(f, "wall", 630, 780, "벽")
    ent(f, "open", 990, 780, "문·창")

    rel(f, "r_obj", 640, 270, "있다")
    link(f, "proj", "r_obj", "1", pa=(0.5, 0), pb=(0.5, 1))
    link(f, "obj", "r_obj", "N", total=True, pa=(0.5, 1), pb=(0.5, 0))
    rel(f, "r_save", 400, 270, "저장한다")
    link(f, "proj", "r_save", "1")
    link(f, "save", "r_save", "N", total=True)
    rel(f, "r_fin", 860, 270, "바른다")
    link(f, "proj", "r_fin", "N")
    link(f, "fin", "r_fin", "M")
    rel(f, "r_zone", 420, 425, "나눈다")
    link(f, "proj", "r_zone", "1", pa=(0, 0.5), pb=(1, 0.5))
    link(f, "zone", "r_zone", "N", total=True, pa=(1, 0.5), pb=(0, 0.5))
    rel(f, "r_pl", 900, 425, "놓는다\n(배치)")
    link(f, "proj", "r_pl", "N", pa=(1, 0.5), pb=(0, 0.5))
    link(f, "prod", "r_pl", "M", pa=(0, 0.5), pb=(1, 0.5))
    rel(f, "r_wall", 640, 610, "이룬다")
    link(f, "proj", "r_wall", "1", total=True, pa=(0.5, 1), pb=(0.5, 0))
    link(f, "wall", "r_wall", "N", total=True, pa=(0.5, 0), pb=(0.5, 1))
    rel(f, "r_open", 820, 775, "난다")
    link(f, "wall", "r_open", "1", pa=(1, 0.5), pb=(0, 0.5))
    link(f, "open", "r_open", "N", pa=(0, 0.5), pb=(1, 0.5))
    rel(f, "r_span", 400, 610, "걸친다")
    link(f, "zone", "r_span", "N", pa=(0.5, 1), pb=(0, 0.5), pts=[(245, 640)], pos=0.15)
    link(f, "wall", "r_span", "M", pa=(0, 0.5), pb=(0.5, 1), pts=[(455, 805)], pos=0.15)

    attr(f, "obj", "a_obid", 470, 40, "가구번호", pk=True)
    attr(f, "obj", "a_cat", 643, 20, "종류")
    attr(f, "obj", "a_box", 800, 40, "크기·위치")
    attr(f, "save", "a_sid", 30, 40, "저장번호", pk=True)
    attr(f, "save", "a_kind", 160, 26, "종류")
    attr(f, "save", "a_at", 290, 50, "저장 시각")
    attr(f, "fin", "a_fid", 960, 40, "마감 ID", pk=True)
    attr(f, "fin", "a_fname", 1100, 26, "이름")
    attr(f, "fin", "a_fkind", 1240, 60, "종류")
    attr(f, "zone", "a_zid", 30, 350, "영역번호", pk=True)
    attr(f, "zone", "a_pur", 30, 520, "용도")
    attr(f, "zone", "a_poly", 120, 570, "다각형")
    attr(f, "proj", "a_pid", 500, 520, "집번호", pk=True)
    attr(f, "proj", "a_ver", 520, 580, "버전")
    attr(f, "r_pl", "a_plid", 840, 515, "배치번호", pk=True)
    attr(f, "r_pl", "a_pose", 920, 575, "위치·방향")
    attr(f, "r_pl", "a_ver2", 1040, 540, "판정")
    attr(f, "prod", "a_sku", 1350, 360, "SKU", pk=True)
    attr(f, "prod", "a_src", 1360, 430, "출처 주소")
    attr(f, "prod", "a_dims", 1350, 500, "치수")
    attr(f, "prod", "a_clr", 1200, 540, "이격")
    attr(f, "wall", "a_wid", 520, 880, "벽번호", pk=True)
    attr(f, "wall", "a_scan", 650, 910, "스캔 길이·높이", w=120)
    attr(f, "wall", "a_meas", 800, 880, "실측값")
    attr(f, "open", "a_oid", 930, 880, "문·창 번호", pk=True)
    attr(f, "open", "a_otype", 1070, 900, "종류")
    attr(f, "open", "a_osize", 1190, 860, "폭·높이")
    legend(f, 20, 840)
    return f


if __name__ == "__main__":
    for fn in (accounts, home):
        print(fn().save(OUT))
