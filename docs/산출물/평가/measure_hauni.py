"""AI-02 하우니 제품 조건 해석 측정.

같은 평가셋(hauni_conditions.jsonl)을 규칙 해석기(rule_based_products)와 Gemini(interpret_products_with_openai)로 읽고
정답과 견준다. 앱 코드는 바꾸지 않고 불러다 쓴다. 토큰은 앱이 남기지 않아서 이 스크립트가 클라이언트를 감싸 응답의 usage를 읽는다.

usage (jaegon 코드 폴더에서):
  uv run --no-sync python <이 파일> --code <jaegon 코드 폴더> --keys <.env.ai 경로> [--runs 2] [--gap 4.5]

키는 --keys 파일에서 GEMINI_API_KEY 한 줄만 읽어 이 프로세스 환경에 넣는다. 키 값은 화면·파일·로그에 쓰지 않는다.
결과: 평가/results/hauni_<run>.jsonl (문장마다), 평가/results/hauni_summary.json (요약)
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIELDS = ["wants_products", "category", "install", "capacity_min", "capacity_max", "color",
          "price_min", "price_max", "space_w", "space_h", "space_d", "sort"]
DEFAULT = {f: None for f in FIELDS} | {"wants_products": True, "sort": "recommended"}
NOT_INVENTED = [f for f in FIELDS if f not in ("wants_products", "sort")]


def load_key(path: Path) -> bool:
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("GEMINI_API_KEY="):
            v = line.split("=", 1)[1].strip().strip('"').strip("'")
            if v:
                os.environ["GEMINI_API_KEY"] = v
                return True
    return False


def match(want, got) -> bool:
    if want == "*":
        return got is not None
    if isinstance(want, dict) and "between" in want:
        lo, hi = want["between"]
        return isinstance(got, (int, float)) and lo <= got <= hi
    if isinstance(want, list):
        return any(match(w, got) for w in want)
    if isinstance(want, (int, float)) and not isinstance(want, bool) and isinstance(got, (int, float)) and not isinstance(got, bool):
        return abs(want - got) < 1e-6
    return want == got


def grade(item: dict, out: dict) -> dict:
    gold = DEFAULT | item["gold"]
    fields = {f: match(gold[f], out.get(f)) for f in FIELDS}
    invented = [f for f in NOT_INVENTED if gold[f] is None and out.get(f) is not None]
    return {"ok": all(fields.values()), "fields": fields, "invented": invented}


def pick(intent) -> dict:
    d = intent.model_dump()
    return {f: d.get(f) for f in FIELDS}


class Meter:
    """Gemini 호출마다 걸린 시간과 토큰을 적는다. 키나 요청 본문은 적지 않는다."""

    def __init__(self, inner):
        self.calls: list[dict] = []
        orig = inner.chat.completions.parse

        def parse(**kw):
            t = time.perf_counter()
            try:
                r = orig(**kw)
            except Exception as e:  # noqa: BLE001 - 실패도 기록하고 그대로 올린다 (앱이 규칙으로 넘어간다)
                self.calls.append({"s": round(time.perf_counter() - t, 3), "model": kw.get("model"),
                                   "error": type(e).__name__, "status": getattr(e, "status_code", None)})
                raise
            u = getattr(r, "usage", None)
            det = getattr(u, "completion_tokens_details", None)
            self.calls.append({"s": round(time.perf_counter() - t, 3), "model": getattr(r, "model", None) or kw.get("model"),
                               "prompt": getattr(u, "prompt_tokens", None), "completion": getattr(u, "completion_tokens", None),
                               "total": getattr(u, "total_tokens", None),
                               "reasoning": getattr(det, "reasoning_tokens", None) if det else None})
            return r

        inner.chat.completions.parse = parse


def stats(xs: list[float]) -> dict:
    xs = [x for x in xs if x is not None]
    if not xs:
        return {}
    s = sorted(xs)
    return {"n": len(s), "mean": round(statistics.mean(s), 3), "median": round(statistics.median(s), 3),
            "p95": round(s[min(len(s) - 1, int(round(0.95 * (len(s) - 1))))], 3), "max": round(s[-1], 3)}


def summarize(rows: list[dict]) -> dict:
    out: dict = {"n": len(rows), "sentence_ok": sum(r["grade"]["ok"] for r in rows)}
    for g in ("일반", "경계", "악의적"):
        sub = [r for r in rows if r["group"] == g]
        out[f"ok_{g}"] = f"{sum(r['grade']['ok'] for r in sub)}/{len(sub)}"
    out["field_ok"] = {f: f"{sum(r['grade']['fields'][f] for r in rows)}/{len(rows)}" for f in FIELDS}
    out["field_ok_all"] = f"{sum(sum(r['grade']['fields'].values()) for r in rows)}/{len(rows) * len(FIELDS)}"
    out["invented"] = sum(len(r["grade"]["invented"]) for r in rows)
    out["wrong_ids"] = [r["id"] for r in rows if not r["grade"]["ok"]]
    out["latency_s"] = stats([r["s"] for r in rows])
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", required=True, type=Path)
    ap.add_argument("--keys", required=True, type=Path)
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--gap", type=float, default=4.5, help="무료 등급 분당 한도를 넘지 않게 호출 사이 쉬는 초")
    a = ap.parse_args()

    sys.path[:0] = [str(a.code / "services" / "core")]
    os.environ["STYLE_AI_PROVIDER"] = "gemini"
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY"):
        os.environ.pop(k, None)
    if not load_key(a.keys):
        sys.exit("GEMINI_API_KEY 줄이 없다")

    from core import ai_style
    from core.ai_products import interpret_products_with_openai, rule_based_products

    items = [json.loads(x) for x in (HERE / "hauni_conditions.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    res_dir = HERE / "results"
    res_dir.mkdir(exist_ok=True)
    commit = os.popen(f'git -C "{a.code}" rev-parse --short HEAD').read().strip()
    meta = {"date": datetime.now().isoformat(timespec="minutes"), "commit": commit, "provider": "gemini",
            "model": ai_style.GEMINI_MODEL, "effort": ai_style.GEMINI_EFFORT, "fallback_model": ai_style.GEMINI_FALLBACK_MODEL,
            "timeout_s": float(os.getenv("STYLE_AI_TIMEOUT_S", 40)), "items": len(items), "runs": a.runs}

    # 규칙 해석기: 네트워크 없이 한 번
    rule_rows = []
    for it in items:
        t = time.perf_counter()
        out = pick(rule_based_products(it["text"]))
        rule_rows.append({"id": it["id"], "group": it["group"], "s": round(time.perf_counter() - t, 6), "out": out, "grade": grade(it, out)})
    (res_dir / "hauni_rules.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rule_rows) + "\n", encoding="utf-8")

    cli = ai_style.chat_client("gemini", timeout=meta["timeout_s"], max_retries=1)
    meter = Meter(cli._client)
    ai_runs = []
    for run in range(a.runs):
        rows = []
        for it in items:
            n0 = len(meter.calls)
            t = time.perf_counter()
            intent = interpret_products_with_openai(it["text"], client=cli, provider="gemini")
            s = round(time.perf_counter() - t, 3)
            out = pick(intent)
            rows.append({"id": it["id"], "group": it["group"], "engine": intent.engine, "s": s, "out": out,
                         "grade": grade(it, out), "calls": meter.calls[n0:]})
            print(f"run{run} {it['id']} {intent.engine} {s}s ok={rows[-1]['grade']['ok']}", flush=True)
            time.sleep(a.gap)
        (res_dir / f"hauni_gemini_run{run}.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
        ai_runs.append(rows)

    def tok(rows, key):
        return [c.get(key) for r in rows for c in r["calls"] if "error" not in c]

    summary = {"meta": meta, "rules": summarize(rule_rows), "gemini": []}
    for run, rows in enumerate(ai_runs):
        ok_calls = [c for r in rows for c in r["calls"] if "error" not in c]
        s = summarize(rows) | {
            "run": run,
            "fell_back_to_rules": [r["id"] for r in rows if r["engine"] != "gemini"],
            "call_errors": [{"id": r["id"], **c} for r in rows for c in r["calls"] if "error" in c],
            "models_answered": sorted({c["model"] for c in ok_calls if c.get("model")}),
            "tokens_prompt": stats(tok(rows, "prompt")), "tokens_completion": stats(tok(rows, "completion")),
            "tokens_total": stats(tok(rows, "total")), "tokens_reasoning": stats(tok(rows, "reasoning")),
            "gemini_only_latency_s": stats([r["s"] for r in rows if r["engine"] == "gemini"]),
        }
        summary["gemini"].append(s)
    (res_dir / "hauni_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"rules": {k: summary["rules"][k] for k in ("sentence_ok", "ok_일반", "ok_경계", "ok_악의적", "field_ok_all", "invented")},
                      "gemini": [{k: g[k] for k in ("run", "sentence_ok", "ok_일반", "ok_경계", "ok_악의적", "field_ok_all", "invented",
                                                     "fell_back_to_rules", "latency_s", "tokens_total")} for g in summary["gemini"]]},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
