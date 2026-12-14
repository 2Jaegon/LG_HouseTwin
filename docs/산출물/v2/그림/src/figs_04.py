"""v2 DB 요구사항 분석서 그림: E-R 다이어그램 2장 (표준 기호)과 표 모양 간단 ERD 1장.

개체 = 사각형, 관계 = 마름모, 속성 = 타원(기본키 밑줄), 선 끝의 1·N·M = 매핑 카디널리티,
이중선 = 필수 참여, 점선 타원 = 아직 만들지 않은 속성 [예정].
그리는 도구는 v1의 figlib을 그대로 쓴다.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "그림" / "src"))
from figlib import Fig  # noqa: E402

OUT = HERE.parent
EW, EH = 130, 50   # 개체
RW, RH = 116, 62   # 관계
AW, AH = 108, 34   # 속성
ENT = "#eef4fd"
T, B, L, R = (0.5, 0), (0.5, 1), (0, 0.5), (1, 0.5)


def ent(f, sid, x, y, name):
    return f.add(sid, "rect", x, y, EW, EH, name, fs=15, bold=True, fill=ENT)


def rel(f, sid, x, y, name):
    return f.add(sid, "rhombus", x, y, RW, RH, name, fs=13, fill="#fffbe8")


def attr(f, owner, sid, x, y, name, pk=False, w=AW, plan=False):
    f.add(sid, "ellipse", x, y, w, AH, name, fs=12, u=pk, bold=pk, dashed=plan)
    f.edge(owner, sid, "dashline" if plan else "line")


def link(f, e, r, card, total=False, pos=0.25, **kw):
    """개체 e와 관계 r를 잇는다. card는 개체 쪽 끝에 적는다. total=True면 그 개체는 반드시 참여(이중선)."""
    f.edge(e, r, "double" if total else "line", la=card, lapos=pos, loff=13, **kw)


def legend(f, x, y):
    f.add("lg", "rect", x, y, 330, 112, "", fill="#fafafa", stroke="#bbbbbb")
    f.text(x + 6, y + 4, 318, 104,
           "읽는 법\n사각형 개체 · 마름모 관계 · 타원 속성 (밑줄 = 기본키)\n선 끝 1 · N · M = 매핑 카디널리티\n"
           "이중선 = 반드시 참여 (필수), 한 줄 = 선택\n점선 타원 = 아직 만들지 않은 속성 [예정]",
           fs=11, align="left")


def home():
    f = Fig("04_ERD_집과제품", 1240, 780)
    ent(f, "proj", 635, 330, "집")
    ent(f, "site", 635, 50, "자리 실측")
    ent(f, "zone", 120, 330, "영역")
    ent(f, "prod", 1070, 330, "제품")
    ent(f, "wall", 635, 610, "벽")
    ent(f, "open", 310, 610, "문·창")
    ent(f, "fit", 14, 610, "문·커튼")

    rel(f, "r_site", 642, 185, "잰다")
    link(f, "proj", "r_site", "1", pa=T, pb=B)
    link(f, "site", "r_site", "N", total=True, pa=B, pb=T)
    rel(f, "r_zone", 380, 324, "나눈다")
    link(f, "proj", "r_zone", "1", pa=L, pb=R)
    link(f, "zone", "r_zone", "N", total=True, pa=R, pb=L)
    rel(f, "r_pl", 860, 324, "놓는다\n(배치)")
    link(f, "proj", "r_pl", "N", pa=R, pb=L)
    link(f, "prod", "r_pl", "M", pa=L, pb=R)
    rel(f, "r_wall", 642, 465, "이룬다")
    link(f, "proj", "r_wall", "1", total=True, pa=B, pb=T)
    link(f, "wall", "r_wall", "N", total=True, pa=T, pb=B)
    rel(f, "r_open", 478, 604, "난다")
    link(f, "wall", "r_open", "1", pa=L, pb=R)
    link(f, "open", "r_open", "N", pa=R, pb=L)
    rel(f, "r_fit", 168, 604, "단다")
    link(f, "open", "r_fit", "1", pa=L, pb=R)
    link(f, "fit", "r_fit", "N", total=True, pa=R, pb=L, pos=0.4)

    attr(f, "proj", "a_pid", 500, 250, "집번호", pk=True)
    attr(f, "proj", "a_home", 470, 412, "우리 집 정보", w=124)
    attr(f, "proj", "a_case", 770, 250, "집 상황 [예정]", w=130, plan=True)
    attr(f, "site", "a_skey", 470, 18, "뒤·옆 벽", pk=True)
    attr(f, "site", "a_sat", 470, 82, "잰 시각")
    attr(f, "site", "a_swhd", 815, 18, "폭·높이·깊이", w=124)
    attr(f, "site", "a_sby", 815, 82, "잰 사람")
    attr(f, "zone", "a_zid", 20, 248, "영역번호", pk=True)
    attr(f, "zone", "a_pur", 150, 240, "용도")
    attr(f, "zone", "a_poly", 20, 422, "다각형")
    attr(f, "zone", "a_zw", 150, 432, "걸친 벽")
    attr(f, "prod", "a_sku", 975, 245, "SKU", pk=True)
    attr(f, "prod", "a_dims", 1092, 245, "치수·이격", w=124)
    attr(f, "prod", "a_src", 1040, 425, "출처·확인일", w=124)
    attr(f, "r_pl", "a_plid", 760, 455, "배치번호", pk=True)
    attr(f, "r_pl", "a_pose", 835, 512, "위치·방향")
    attr(f, "r_pl", "a_ver", 905, 455, "판정·이유")
    attr(f, "wall", "a_wid", 590, 722, "벽번호", pk=True)
    attr(f, "wall", "a_scan", 705, 700, "스캔 길이·높이", w=124)
    attr(f, "wall", "a_meas", 840, 722, "실측값")
    attr(f, "open", "a_oid", 225, 700, "문·창 번호", pk=True)
    attr(f, "open", "a_otype", 340, 728, "종류")
    attr(f, "open", "a_osize", 455, 700, "폭·높이")
    attr(f, "fit", "a_fid", 8, 530, "설치번호", pk=True)
    attr(f, "fit", "a_fkind", 118, 512, "종류·모델")
    attr(f, "fit", "a_fstate", 20, 700, "열림 상태")
    legend(f, 900, 560)
    return f


def accounts():
    f = Fig("04_ERD_계정과신청", 1110, 700)
    ent(f, "sess", 40, 280, "세션")
    ent(f, "user", 400, 280, "회원")
    ent(f, "proj", 770, 280, "집")
    ent(f, "save", 770, 40, "저장본")
    ent(f, "inst", 770, 540, "설치 신청")
    ent(f, "prod", 400, 540, "제품")
    ent(f, "audit", 40, 540, "기록")

    rel(f, "r_has", 225, 274, "가진다")
    link(f, "user", "r_has", "1", pa=L, pb=R)
    link(f, "sess", "r_has", "N", total=True, pa=R, pb=L)
    rel(f, "r_own", 590, 274, "소유한다")
    link(f, "user", "r_own", "1", pa=R, pb=L)
    link(f, "proj", "r_own", "N", pa=L, pb=R)
    rel(f, "r_save", 777, 150, "저장한다")
    link(f, "proj", "r_save", "1", pa=T, pb=B)
    link(f, "save", "r_save", "N", total=True, pa=B, pb=T)
    rel(f, "r_ask", 777, 410, "신청한다")
    link(f, "proj", "r_ask", "1", pa=B, pb=T)
    link(f, "inst", "r_ask", "N", total=True, pa=T, pb=B)
    rel(f, "r_hold", 590, 534, "담는다")
    link(f, "inst", "r_hold", "N", total=True, pa=L, pb=R)
    link(f, "prod", "r_hold", "M", pa=R, pb=L)
    rel(f, "r_log", 225, 410, "남긴다")
    link(f, "user", "r_log", "1", pa=(0.2, 1), pb=(1, 0.5), pos=0.3)
    link(f, "audit", "r_log", "N", pa=(0.8, 0), pb=(0, 0.5), pos=0.3)

    attr(f, "user", "a_uid", 300, 195, "회원번호", pk=True)
    attr(f, "user", "a_mail", 415, 180, "이메일")
    attr(f, "user", "a_role", 528, 195, "역할·상태")
    attr(f, "user", "a_pw", 480, 350, "비밀번호 해시", w=124)
    attr(f, "sess", "a_tok", 6, 195, "토큰 해시", pk=True)
    attr(f, "sess", "a_exp", 115, 180, "만료 시각")
    attr(f, "proj", "a_pid", 940, 245, "집번호", pk=True)
    attr(f, "proj", "a_share", 950, 300, "공유 토큰")
    attr(f, "proj", "a_ver", 940, 355, "버전")
    attr(f, "save", "a_sid", 610, 20, "저장번호", pk=True)
    attr(f, "save", "a_kind", 620, 80, "종류·이름")
    attr(f, "save", "a_at", 940, 20, "저장 시각")
    attr(f, "save", "a_state", 950, 80, "그때 집 상태", w=124)
    attr(f, "inst", "a_iid", 940, 495, "신청번호", pk=True)
    attr(f, "inst", "a_who", 950, 550, "이름·연락처·주소", w=140)
    attr(f, "inst", "a_ist", 940, 605, "상태·신청일")
    attr(f, "inst", "a_meas", 740, 640, "잰 자리 치수 [예정]", w=160, plan=True)
    attr(f, "r_hold", "a_hold", 568, 628, "판정·확인 항목", w=130)
    attr(f, "prod", "a_sku", 385, 630, "SKU", pk=True)
    attr(f, "audit", "a_aid", 6, 630, "기록번호", pk=True)
    attr(f, "audit", "a_ev", 118, 630, "사건·시각")
    legend(f, 10, 20)
    return f


def table(f, sid, x, y, name, pk, rows):
    """표 모양 개체: 이름 / 기본키와 예시 / 속성 | 자료형"""
    w, left, rh = 250, 136, 24
    f.add(sid, "rect", x, y, w, rh * (len(rows) + 2) + 4, "", sw=1.6)
    f.add(f"{sid}_n", "rect", x, y, w, rh + 4, name, fs=14, bold=True, fill=ENT)
    f.add(f"{sid}_k", "rect", x, y + rh + 4, w, rh, pk, fs=12)
    for i, (col, typ) in enumerate(rows):
        yy = y + 4 + rh * (i + 2)
        f.add(f"{sid}_c{i}", "rect", x, yy, left, rh, col, fs=12, align="left")
        f.add(f"{sid}_t{i}", "rect", x + left, yy, w - left, rh, typ, fs=12, align="left")


def simple():
    f = Fig("04_ERD_간단", 1010, 690)
    f.text(255, 8, 500, 36, "ER Diagram", fs=22, bold=True)
    c1, c2, c3 = 20, 380, 740
    r1, r2, r3 = 60, 290, 520
    table(f, "user", c1, r1, "회원 (USER)", "user_id (PK) : 예) u_001",
          [("email", "String"), ("name", "String"), ("role", "String"), ("status", "String")])
    table(f, "proj", c2, r1, "집 (PROJECT)", "project_id (PK) : 예) p_001",
          [("owner_id", "String (FK)"), ("name", "String"), ("home", "Object"), ("version", "int")])
    table(f, "zone", c3, r1, "영역 (ZONE)", "zone_id (PK) : 예) z_001",
          [("project_id", "String (FK)"), ("purpose", "String"), ("polygon_m", "Array")])
    table(f, "save", c1, r2, "저장본 (SAVE)", "save_id (PK) : 예) s_001",
          [("project_id", "String (FK)"), ("kind", "String"), ("state", "Object"), ("saved_at", "String")])
    table(f, "req", c2, r2, "설치 신청 (INSTALL_REQUEST)", "request_id (PK) : 예) r_001",
          [("project_id", "String (FK)"), ("products", "Array (FK)"), ("preferred_at", "String"), ("status", "String")])
    table(f, "pl", c3, r2, "배치 (PLACEMENT)", "placement_id (PK) : 예) pl_001",
          [("sku", "String (FK)"), ("zone_id", "String (FK)"), ("center_xz", "Array"), ("verdict", "String")])
    table(f, "prod", c3, r3, "제품 (PRODUCT)", "sku (PK) : 예) G646GBB031",
          [("name", "String"), ("category", "String"), ("product_dims_mm", "Object"), ("price_krw", "int")])
    f.edge("proj", "user", "arrow", "주인", pa=L, pb=R)
    f.edge("zone", "proj", "arrow", "속한 집", pa=L, pb=(1, 62 / 148))
    f.edge("save", "proj", "arrow", "저장한 집", pa=(0.8, 0), pb=(0.1, 1))
    f.edge("req", "proj", "arrow", "신청한 집", pa=T, pb=B)
    f.edge("pl", "proj", "arrow", "놓은 집", pa=(0.2, 0), pb=(0.9, 1))
    f.edge("pl", "zone", "arrow", "놓은 영역", pa=(0.6, 0), pb=(0.6, 1))
    f.edge("pl", "prod", "arrow", "놓은 제품", pa=B, pb=T)
    f.edge("req", "prod", "arrow", "담은 제품", pa=(0.8, 1), pb=(0, 0.4))
    return f


if __name__ == "__main__":
    for fn in (home, accounts, simple):
        print(fn().save(OUT))
