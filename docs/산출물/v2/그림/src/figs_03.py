"""v2 시스템 아키텍처 그림 2: 요청 한 건 흐름 (하우니에게 추천받기, AI 비서로 바꾼 것이 웹에 보이기까지).

그림 1(시스템 구성도)은 같은 폴더의 03_시스템구성도.html을 shots_03.js로 찍는다.
그리는 도구는 v1의 figlib을 그대로 쓴다.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "그림" / "src"))
from figlib import Fig, _tw  # noqa: E402

OUT = HERE.parent
GRAY = "#f1f3f6"
BLUE = "#eef4fd"
STEP = 180  # 줄 사이
FS = 14


def flow():
    f = Fig("03_요청흐름", 1140, 925)
    lanes = [("web", "웹 (브라우저)", GRAY), ("api", "API 서버\n(FastAPI)", BLUE), ("svc", "서비스 계층", BLUE),
             ("ai", "AI 서비스\n(외부)", "#f7f3ec"), ("fit", "판정·추천\n(코드)", BLUE), ("db", "카탈로그·저장", "#edf7f0")]
    xs = {}
    for i, (sid, name, fill) in enumerate(lanes):
        x = 30 + i * STEP
        xs[sid] = x + 80
        f.add(sid, "rect", x, 46, 160, 54, name, fs=FS, bold=True, fill=fill)
        f.add(sid + "_l", "rect", x + 79, 100, 2, 530, "", stroke="#a3a9b3", fill="#a3a9b3")
    f.text(30, 8, 700, 28, "가. 하우니에게 추천받기 (HT_014)", fs=16, bold=True, align="left")

    y = [136]

    def msg(a, b, label, dashed=False, dy=46):
        yy = y[0]
        fa = f.add(f"{a}{b}{yy}a", "rect", xs[a] - 0.5, yy, 1, 1, "", stroke="none", fill="none")
        fb = f.add(f"{a}{b}{yy}b", "rect", xs[b] - 0.5, yy, 1, 1, "", stroke="none", fill="none")
        f.edge(fa, fb, "dashopen" if dashed else "arrow")
        lw = _tw(label, FS - 1) + 12
        f.add(f"{a}{b}{yy}t", "rect", (xs[a] + xs[b]) / 2 - lw / 2, yy - 26, lw, 20, label, fs=FS - 1,
              fill="#ffffff", stroke="#ffffff")
        y[0] += dy

    def note(a, label, w=230, dy=46, h=36):
        yy = y[0]
        f.add(f"n{a}{yy}", "rect", xs[a] + 8, yy - 20, w, h, label, fs=FS - 2, fill="#fffbe8", stroke="#c9b458")
        y[0] += dy

    msg("web", "api", "① 고객의 말")
    note("api", "② 고객 링크·로그인 확인")
    msg("api", "svc", "③ 하우니 호출")
    note("svc", "④ 규칙이 먼저 의도를 나눈다\n(제품 찾기·꾸미기·설계)", w=250, h=42, dy=52)
    msg("svc", "ai", "⑤ 문장만 보냄")
    msg("ai", "svc", "⑥ 조건 (종류·가격…)", dashed=True)
    note("svc", "AI가 없거나 실패하면 규칙으로 해석", w=270)
    msg("svc", "fit", "⑦ 조건에 맞는 제품 찾기, 이 집에서 판정")
    msg("fit", "db", "⑧ 제품 치수, 집 구조")
    msg("fit", "svc", "⑨ 제품 3개, 판정과 여유(mm)", dashed=True)
    msg("svc", "web", "⑩ 답 카드: 추천 제품과 판정", dashed=True)

    # 나. AI 비서(MCP)로 바꾼 것이 웹에 보이기까지
    y0 = 690
    f.add("sep", "rect", 30, y0 - 22, 1080, 1, "", stroke="#c3c9d2", fill="#c3c9d2")
    f.text(30, y0 - 10, 700, 28, "나. AI 비서로 바꾼 것이 웹에 보이기까지 (HT_021)", fs=16, bold=True, align="left")
    bw, bh = 170, 50
    f.add("b_agent", "rrect", 40, y0 + 40, bw, bh, "AI 비서\n(Claude Code·Codex)", fs=FS - 1, fill=GRAY)
    f.add("b_mcp", "rrect", 320, y0 + 40, bw, bh, "MCP 서버\n(도구 22개)", fs=FS - 1, fill=GRAY)
    f.add("b_svc", "rrect", 600, y0 + 40, bw, bh, "서비스 계층", fs=FS, bold=True, fill=BLUE)
    f.add("b_db", "cylinder", 890, y0 + 30, 190, 70, "저장\n(집 버전 +1)", fs=FS - 1, fill="#edf7f0")
    f.add("b_web", "rrect", 320, y0 + 140, bw, bh, "웹 편집기", fs=FS - 1, fill=GRAY)
    f.add("b_api", "rrect", 600, y0 + 140, bw, bh, "API 서버", fs=FS - 1, fill=BLUE)
    f.edge("b_agent", "b_mcp", "arrow", "① 도구 호출")
    f.edge("b_mcp", "b_svc", "arrow", "② 같은 계층")
    f.edge("b_svc", "b_db", "arrow", "③ 저장")
    f.edge("b_web", "b_api", "arrow", "④ 2초마다 확인")
    f.edge("b_api", "b_db", "arrow", pa=(1, 0.5), pb=(0.5, 1), pts=[(985, y0 + 165)])
    f.text(600, y0 + 194, 500, 22, "⑤ 집 버전이 바뀌었으면 웹이 집을 다시 읽는다", fs=FS - 1, align="left")
    return f


if __name__ == "__main__":
    print(flow().save(OUT))
