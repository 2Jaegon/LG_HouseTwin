"""하우니와 설계하기: 고객 말 읽기 평가. 같은 문장을 규칙(hauni_draft)과 LLM(ai_design)으로 읽어 기대값과 견준다.

    uv run python scripts/hauni_read_eval.py            # 규칙 + (키가 있으면) LLM, 표를 docs/hauni-flow/READ_EVAL.md에 쓴다
    uv run python scripts/hauni_read_eval.py --rules    # 규칙만 (LLM을 부르지 않는다)
    uv run python scripts/hauni_read_eval.py --pause 4  # 문장 사이에 4초 쉰다 (분당 호출 한도에 걸릴 때)

문장은 지어낸 것이다 (고객 정보 없음). 키는 .env·.env.ai에서 읽고, 없으면 LLM 칸은 비운다.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for sub in ("services/core", "services/recommender"):
    sys.path.insert(0, str(ROOT / sub))

from core import config  # noqa: E402,F401 - .env·.env.ai를 읽는다
from core.ai_design import read_patch  # noqa: E402
from core.ai_style import pick_provider  # noqa: E402
from core.hauni_draft import LATER, read_patch as rule_patch  # noqa: E402

# (직전 질문, 고객 말, 기대 patch). 기대에 없는 키는 나오면 안 된다 (finish·budget_krw는 기대에 적은 것만 본다).
CASES = [
    (None, "배관은 건드리기 싫어요", {"construction": "keep"}),
    (None, "수도랑 전기는 손 안 대고 싶어", {"construction": "keep"}),
    (None, "전기 공사는 하기 싫어요", {"construction": "keep"}),
    (None, "싱크대 자리를 옮겨도 괜찮아요. 배관 공사도 생각하고 있어요", {"construction": "utilities"}),
    (None, "콘센트 위치 바꾸는 것도 검토해 주세요", {"construction": "utilities"}),
    (None, "장만 새로 짜고 싶어요", {"construction": "furniture"}),
    (None, "요리할 때 왔다 갔다 하는 게 제일 힘들어", {"priority": "flow"}),
    (None, "동선이 짧았으면 좋겠어요", {"priority": "flow"}),
    (None, "수납은 됐고 움직이기 편한 게 좋아요", {"priority": "flow"}),
    (None, "그릇이 너무 많아서 넣을 데가 없어요", {"priority": "storage"}),
    (None, "냉장고는 됐고 식세기만 넣을래", {"categories": ["dishwasher"]}),
    (None, "김치냉장고는 필요 없고 냉장고랑 인덕션", {"categories": ["refrigerator", "cooktop"]}),
    (None, "식세기는 이미 있어요. 냉장고만 새로 넣을게요", {"categories": ["refrigerator"]}),
    (None, "식기세척기랑 인덕션 넣어 줘", {"categories": ["dishwasher", "cooktop"]}),
    (None, "냉장고 두 대 넣고 싶어요", {"categories": ["refrigerator"]}),
    (None, "부엌 통으로 다 바꾸고 싶어", {"scope": "kitchen"}),
    (None, "창문 있는 쪽 벽만 손보려고요", {"scope": "wall"}),
    ("scope", "전체요", {"scope": "kitchen"}),
    ("construction", "그냥 지금 그대로요", {"construction": "keep"}),
    ("priority", "정리할 공간이 더 필요해요", {"priority": "storage"}),
    ("priority", "둘 다 상관없어요", {"later": True}),
    ("finish", "글쎄 아직 생각 안 해 봤어", {"later": True}),
    ("appliances", "뭐가 좋을지 모르겠어요. 골라 주세요", {"recommend": True}),
    (None, "제가 알아서 고를게요", {"manual": True}),
    (None, "이제 어떻게 놓일지 한번 볼 수 있을까요?", {"preview": True}),
    (None, "아까 한 거 다 지우고 처음부터 다시 할래요", {"reset": True}),
    (None, "벽 한 면만, 수납 위주로, 설비는 그대로 둘게요", {"scope": "wall", "priority": "storage", "construction": "keep"}),
    (None, "주방 전체를 화이트 톤으로, 예산은 500만 원", {"scope": "kitchen", "finish": ["화이트"], "budget_krw": 5_000_000}),
    (None, "좀 넓게 쓰고 싶어", {}),
    (None, "안녕하세요", {}),
]
CORE = ("scope", "categories", "construction", "priority", "preview", "recommend", "reset", "manual", "later")


def view(patch: dict, want: dict) -> dict:
    keys = set(CORE) | set(want)
    out = {k: patch[k] for k in keys if patch.get(k)}
    if "categories" in out:
        out["categories"] = sorted(out["categories"])
    return out


def rules(text: str, asked: str | None) -> dict:
    patch = rule_patch(text)
    if asked and LATER.search(text) and asked not in patch:
        patch["later"] = True  # read_design_turn이 '나중에'를 읽는 방식과 같게
    return patch


def run(use_llm: bool, pause: float = 0.0) -> dict:
    rows, ok_r, ok_l, took = [], 0, 0, []
    for asked, text, want in CASES:
        want_v = view(want, want)
        r = view(rules(text, asked), want)
        ok_r += r == want_v
        llm, engine = None, "rules"
        if use_llm:
            t0 = time.perf_counter()
            patch, engine = read_patch(text, asked)
            took.append(time.perf_counter() - t0)
            time.sleep(pause)
            llm = view(patch, want)
            ok_l += engine != "rules" and llm == want_v
        rows.append({"asked": asked, "text": text, "want": want_v, "rules": r, "llm": llm, "engine": engine})
    return {"rows": rows, "n": len(CASES), "rules_ok": ok_r, "llm_ok": ok_l if use_llm else None,
            "fell_back": sum(r["engine"] == "rules" for r in rows) if use_llm else None,
            "avg_s": round(sum(took) / len(took), 2) if took else None, "max_s": round(max(took), 2) if took else None}


def table(res: dict, provider: str | None) -> str:
    def cell(v):
        return "(없음)" if v == {} else "-" if v is None else ", ".join(f"{k}={v[k]}" for k in sorted(v))
    mark = lambda got, want: "-" if got is None else "O" if got == want else "X"  # noqa: E731
    lines = ["# 하우니와 설계하기: 고객 말 읽기 평가", "",
             f"문장 {res['n']}개를 규칙과 LLM으로 읽어 기대값과 견준 결과다. `uv run python scripts/hauni_read_eval.py`로 다시 만든다.", "",
             "| 읽는 방법 | 맞게 읽은 문장 | 비고 |", "|---|---|---|",
             f"| 규칙 (`hauni_draft.read_patch`) | {res['rules_ok']} / {res['n']} | 키가 없거나 LLM이 실패하면 이 방법으로 읽는다 |"]
    if res["llm_ok"] is not None:
        lines.append(f"| LLM (`ai_design.read_patch`, {provider}) | {res['llm_ok']} / {res['n']} | 한 문장 평균 {res['avg_s']}초, 가장 긴 것 {res['max_s']}초, "
                     f"규칙으로 넘어간 문장 {res['fell_back']}개 |")
    else:
        lines.append("| LLM | 재지 않음 | 키가 없거나 `--rules`로 돌렸다 |")
    lines += ["", "LLM은 돌릴 때마다 한두 문장이 다르게 읽힐 수 있다. 호출 한도(429)에 걸린 문장은 규칙으로 읽고 표에 '(규칙)'으로 적는다.",
              "못 읽은 조건은 틀리게 적히는 것이 아니라 비어 있게 되고, 하우니가 그 질문을 다시 묻는다.",
              "", "| 직전 질문 | 고객 말 | 기대 | 규칙 | | LLM | |", "|---|---|---|---|---|---|---|"]
    for r in res["rows"]:
        lines.append(f"| {r['asked'] or ''} | {r['text']} | {cell(r['want'])} | {cell(r['rules'])} | {mark(r['rules'], r['want'])} | "
                     f"{cell(r['llm'])}{' (규칙)' if r['llm'] is not None and r['engine'] == 'rules' else ''} | {mark(r['llm'], r['want'])} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    provider = pick_provider()
    use_llm = "--rules" not in sys.argv and provider in ("openai", "gemini")
    res = run(use_llm, float(sys.argv[sys.argv.index("--pause") + 1]) if "--pause" in sys.argv else 0.0)
    out = ROOT / "docs" / "hauni-flow" / "READ_EVAL.md"
    out.write_text(table(res, provider), encoding="utf-8")
    print(f"rules {res['rules_ok']}/{res['n']}  llm {res['llm_ok']}/{res['n']}  avg {res['avg_s']}s max {res['max_s']}s  fell_back {res['fell_back']}  → {out}")
