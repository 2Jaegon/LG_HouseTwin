"""v2 AI 기능 구현 명세서 그림: 도면 읽기 흐름, 하우니 흐름. 그리는 도구는 v1의 figlib을 그대로 쓴다.

회색 상자가 AI를 부르는 단계이고 흰 상자는 코드다. 기준 코드 661d11b2의 core/plan_read.py, core/service_combos.py,
core/service_design.py, core/hauni_intent.py를 읽고 그렸다.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "그림" / "src"))
from figlib import Fig  # noqa: E402

OUT = HERE.parent
AI = dict(fill="#e3e3e3")
T, B, L, R = (0.5, 0), (0.5, 1), (0, 0.5), (1, 0.5)


def legend(f, x, y):
    f.add("lg1", "rect", x, y, 26, 18, "")
    f.text(x + 30, y - 1, 120, 20, "코드가 하는 일", fs=11, align="left")
    f.add("lg2", "rect", x, y + 26, 26, 18, "", **AI)
    f.text(x + 30, y + 25, 150, 20, "AI를 부르는 단계", fs=11, align="left")


def plan_flow():
    f = Fig("05_도면읽기_흐름", 970, 860)
    X, W = 140, 320
    f.add("s", "terminal", X + 40, 20, W - 80, 44, "도면 그림 올리기", fs=12, bold=True)
    f.add("c1", "rect", X, 90, W, 50, "그림을 바로 세우고\n벽·치수줄·눈금을 찾는다", fs=11)
    f.add("c2", "rect", X, 164, W, 50, "치수줄마다 잘라\n읽을 줄만 빨갛게 칠한다", fs=11)
    f.add("a1", "rect", X, 238, W, 50, "AI ① 줄마다 치수 숫자만 적는다", fs=11, bold=True, **AI)
    f.add("q1", "rhombus", X, 312, W, 84, "숫자가 눈금과\n맞나?", fs=11)
    f.add("c3", "rect", X, 430, W, 50, "숫자를 눈금에 맞춰\n벽을 mm 좌표로 세운다", fs=11)
    f.add("c4", "rect", X, 504, W, 50, "벽으로 닫힌 칸마다 잘라\n테두리를 빨갛게 칠한다", fs=11)
    f.add("a2", "rect", X, 578, W, 50, "AI ② 칸마다 방 이름만 적는다", fs=11, bold=True, **AI)
    f.add("c5", "rect", X, 652, W, 50, "방·문·창을 정리해 3D 집을 만든다", fs=11)
    f.add("v", "display", X + 20, 730, W - 40, 60, "벽 확인 화면에서\n고객이 보고 고친다", fs=11)
    f.add("g", "group", 600, 296, 320, 200, "숫자를 못 맞췄을 때 (차례로)", fs=11)
    f.add("a3", "rect", 620, 329, 280, 50, "AI: 도면 전체에서\n치수 숫자를 다시 읽는다", fs=11, **AI)
    f.add("a4", "rect", 620, 422, 280, 56, "AI: 벽 좌표를 읽고, 거기서\n집 가로·세로만 빌린다 (화면에 알림)", fs=11, **AI)
    f.add("a5", "rect", 620, 540, 280, 56, "예전 길: AI가 벽·문·창\n좌표를 다 읽는다", fs=11, **AI)
    f.add("fail", "display", 650, 730, 260, 60, "집을 만들지 않고\n이유를 한 문장으로 알린다", fs=11)
    for a, b in (("s", "c1"), ("c1", "c2"), ("c2", "a1"), ("a1", "q1"), ("c3", "c4"), ("c4", "a2"), ("a2", "c5"), ("c5", "v")):
        f.edge(a, b, "arrow", pa=B, pb=T)
    f.edge("q1", "c3", "arrow", label="맞음", pa=B, pb=T)
    f.edge("q1", "g", "arrow", label="안 맞음", pa=R, pb=(0, 0.29))
    f.edge("g", "c3", "arrow", label="맞으면", pa=(0, 0.795), pb=R)
    f.edge("a3", "a4", "arrow", label="안 맞음", pa=B, pb=T)
    f.edge("a4", "a5", "arrow", label="안 맞음", pa=B, pb=T)
    f.edge("a5", "c5", "arrow", label="읽음", pa=(0.3, 1), pb=R, pts=[(704, 677)], lpos=0.6)
    f.edge("a5", "fail", "arrow", label="못 읽음", pa=(0.75, 1), pb=(0.69, 0))
    f.edge("c1", "a5", "arrow", label="치수줄을 못 찾음 · PDF", pa=R, pb=R, pts=[(940, 115), (940, 568)], lpos=0.25)
    legend(f, 620, 20)
    f.text(20, 806, 930, 44, "AI는 잘라 낸 그림에서 숫자와 방 이름만 읽는다. 어느 줄·어느 칸인지, 벽이 어디인지는 코드가 안다.\n"
           "문·창은 코드가 그림에서 찾는다. 예전 길로 가면 문·창도 AI가 읽어서 빠지는 것이 생긴다.", fs=11, align="left", color="#555555")
    return f


def hauni_flow():
    f = Fig("05_하우니_흐름", 960, 900)
    X, W, SX, SW = 110, 320, 560, 340
    f.add("in", "para", X + 20, 20, W - 40, 44, "하우니에 말하기 (사진 붙이기 선택)", fs=11)
    f.add("q0", "rhombus", X, 88, W, 84, "'하우니와 설계하기'가 열려 있거나\n설계해 달라고 말했나?", fs=11)
    f.add("r1", "rect", X, 204, W, 50, "규칙이 먼저 의도를 나눈다 (AI 없음)", fs=11, bold=True)
    f.add("q1", "rhombus", X, 284, W, 84, "설계안·고치기·\n모델 고르기 말인가?", fs=11)
    f.add("q2", "rhombus", X, 400, W, 84, "가전을 둘 이상\n말했나?", fs=11)
    f.add("q3", "rhombus", X, 516, W, 84, "생활 이야기인가?\n(가족 수, 맞벌이 등)", fs=11)
    f.add("a2", "rect", X, 632, W, 56, "AI-02 제품 조건 해석\n문장 → 종류·용량·색·가격 칸", fs=11, bold=True, **AI)
    f.add("c", "rect", X, 720, W, 56, "값 범위 검사 → 카탈로그에서 찾기\n→ 이 집에 들어가는지 판정", fs=11)
    f.add("out", "display", X + 10, 808, W - 20, 60, "답: 가장 잘 맞는 제품 1개\n+ 비교할 제품 2개", fs=11)
    f.add("d1", "rect", SX, 105, SW, 50, "맞춤 설계 문장 해석 (AI, 실패하면 규칙)\n→ 코드가 배치안을 만든다", fs=11, **AI)
    f.add("s1", "rect", SX, 301, SW, 50, "코드가 설계안을 만들거나 지금 것을 고친다\n(모르면 되묻는다)", fs=11)
    f.add("s2", "rect", SX, 417, SW, 50, "조합 추천: 종류·예산은 규칙이 읽고\nAI는 조합 컨셉만 만든다", fs=11, **AI)
    f.add("s3", "rect", SX, 533, SW, 50, "생활 이야기 해석 (AI는 사실만)\n→ 코드가 용량을 계산해 제품을 고른다", fs=11, **AI)
    f.add("s4", "rect", SX, 635, SW, 50, "꾸미기 말·사진이 있거나 종류가 없으면\n조합 추천으로 간다", fs=11, **AI)
    for a, b in (("in", "q0"), ("r1", "q1"), ("a2", "c"), ("c", "out")):
        f.edge(a, b, "arrow", pa=B, pb=T)
    f.edge("q0", "r1", "arrow", label="아니오", pa=B, pb=T)
    f.edge("q1", "q2", "arrow", label="아니오", pa=B, pb=T)
    f.edge("q2", "q3", "arrow", label="아니오", pa=B, pb=T)
    f.edge("q3", "a2", "arrow", label="아니오", pa=B, pb=T)
    for a, b in (("q0", "d1"), ("q1", "s1"), ("q2", "s2"), ("q3", "s3")):
        f.edge(a, b, "arrow", label="예", pa=R, pb=L)
    f.edge("a2", "s4", "arrow", pa=R, pb=L)
    legend(f, 720, 20)
    f.text(480, 730, 460, 150, "평가셋 50문장을 기준 코드의 규칙에 넣어 본 결과\n(AI는 부르지 않음, 새 집 기준):\n"
           "· AI-02까지 가는 문장 37개\n· 설계안으로 가는 문장 9개\n· 가전 둘 이상 조합 2개\n· 생활 이야기 2개",
           fs=11, align="left", valign="top", color="#555555")
    return f


if __name__ == "__main__":
    for fig in (plan_flow(), hauni_flow()):
        print(fig.save(OUT))
