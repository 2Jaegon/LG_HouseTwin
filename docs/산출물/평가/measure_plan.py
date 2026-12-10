"""AI-01 도면 읽기 측정.

저장소에 있는 합성 도면(docs/plan-dims/bench/syn_a.png, syn_b.png)만 쓴다. 팀원 집 도면은 외부 AI에 보내지 않는다.
읽는 길 두 가지를 같은 그림에 돌린다.
  pixels: 지금 방식. 벽·눈금은 코드가 그림 픽셀에서 찾고 AI는 치수 숫자만 읽는다 (PLAN_PIXELS 비움)
  old   : 예전 방식. AI가 벽 좌표를 다 읽는다 (PLAN_PIXELS=0)
치수 오차는 docs/plan-dims/bench/bench_dims.py와 같은 방법으로 잰다 (가장 작은 좌표를 0으로 맞춘 뒤 눈금마다 가장 가까운 벽 좌표와의 차).

usage (jaegon 코드 폴더에서):
  uv run --no-sync python <이 파일> --code <jaegon 코드 폴더> --keys <.env.ai 경로> [--runs 3] [--gap 10]

키는 --keys 파일에서 GEMINI_API_KEY 한 줄만 읽어 이 프로세스 환경에 넣는다. 키 값은 화면·파일·로그에 쓰지 않는다.
결과: 평가/results/plan_runs[_tag].jsonl, 평가/results/plan_summary[_tag].json  (--images syn_b --tag retry 처럼 일부만 다시 잴 수 있다)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from measure_hauni import Meter, load_key, stats  # noqa: E402  같은 폴더의 키 읽기·호출 기록을 같이 쓴다

IMAGES = ("syn_a", "syn_b")
MODES = {"pixels": None, "old": "0"}


def errs(vals: list[float], ticks: list[float]) -> list[float]:
    o = min(vals)
    v = [x - o for x in vals]
    return [min(abs(t - x) for x in v) for t in ticks]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", required=True, type=Path)
    ap.add_argument("--keys", required=True, type=Path)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--gap", type=float, default=10.0, help="무료 등급 한도를 넘지 않게 읽기 사이 쉬는 초")
    ap.add_argument("--images", nargs="+", default=list(IMAGES), choices=IMAGES, help="이 도면만 잰다")
    ap.add_argument("--tag", default="", help="결과 파일 이름 뒤에 붙인다 (다시 잴 때 앞 결과를 덮지 않게)")
    a = ap.parse_args()

    sys.path[:0] = [str(a.code / "services" / "core"), str(a.code / "services" / "blender-worker")]
    os.environ["STYLE_AI_PROVIDER"] = "gemini"
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "PLAN_AI_REVIEW", "PLAN_AI_TILES"):
        os.environ.pop(k, None)
    if not load_key(a.keys):
        sys.exit("GEMINI_API_KEY 줄이 없다")

    from core import ai_style, plan_read
    from worker.plan_room import room_from_plan

    bench = a.code / "docs" / "plan-dims" / "bench"
    res_dir = HERE / "results"
    res_dir.mkdir(exist_ok=True)
    commit = os.popen(f'git -C "{a.code}" rev-parse --short HEAD').read().strip()
    meta = {"date": datetime.now().isoformat(timespec="minutes"), "commit": commit, "provider": "gemini",
            "model": plan_read.PLAN_GEMINI_MODEL, "effort": plan_read.PLAN_GEMINI_EFFORT,
            "fallback_model": ai_style.GEMINI_FALLBACK_MODEL, "timeout_s": plan_read.TIMEOUT_S,
            "busy_wait_s": plan_read.BUSY_WAIT_S, "images": a.images, "runs": a.runs}

    cli = ai_style.chat_client("gemini", timeout=plan_read.TIMEOUT_S, max_retries=0)  # read_plan이 스스로 만드는 것과 같은 설정
    meter = Meter(cli._client)
    rows = []
    sfx = f"_{a.tag}" if a.tag else ""
    out_f = (res_dir / f"plan_runs{sfx}.jsonl").open("w", encoding="utf-8")
    for name in a.images:
        img = bench / f"{name}.png"
        truth = json.loads((bench / f"{name}.truth.json").read_text(encoding="utf-8-sig"))
        data = img.read_bytes()
        for mode, env in MODES.items():
            if env is None:
                os.environ.pop("PLAN_PIXELS", None)
            else:
                os.environ["PLAN_PIXELS"] = env
            for run in range(a.runs):
                n0 = len(meter.calls)
                t = time.perf_counter()
                row: dict = {"image": name, "mode": mode, "run": run}
                try:
                    r = plan_read.read_plan(data, "image/png", img.name, client=cli, provider="gemini")
                    room = room_from_plan(r)
                    xs = sorted({c for w in room.walls for c in (w.start[0] * 1000, w.end[0] * 1000)})
                    ys = sorted({c for w in room.walls for c in (w.start[1] * 1000, w.end[1] * 1000)})
                    ex, ey = errs(xs, truth["xs"]), errs(ys, truth["ys"])
                    allv = ex + ey
                    row |= {"ok": True, "exact": bool(r.exact), "scale_from": r.scale_from,
                            "walls": len(room.walls), "openings": len(room.openings),
                            "kinds": {k: sum(o.type == k for o in room.openings) for k in sorted({o.type for o in room.openings})},
                            "spaces": len(r.spaces), "notes": r.notes,
                            "W": round(max(xs) - min(xs)), "H": round(max(ys) - min(ys)), "W_true": truth["W"], "H_true": truth["H"],
                            "ticks": len(allv), "within10": sum(e <= 10 for e in allv), "within100": sum(e <= 100 for e in allv),
                            "tick_err_mean": round(sum(allv) / len(allv), 1), "tick_err_max": round(max(allv))}
                except Exception as e:  # noqa: BLE001 - 실패도 한 번의 결과로 적는다
                    row |= {"ok": False, "error": type(e).__name__, "message": str(e)[:120]}
                row["s"] = round(time.perf_counter() - t, 2)
                row["calls"] = meter.calls[n0:]
                rows.append(row)
                out_f.write(json.dumps(row, ensure_ascii=False) + "\n")
                out_f.flush()
                print(f"{name} {mode} run{run} ok={row['ok']} s={row['s']} "
                      f"within10={row.get('within10')}/{row.get('ticks')} calls={len(row['calls'])}", flush=True)
                time.sleep(a.gap)
    out_f.close()

    summary = {"meta": meta, "groups": []}
    for name in a.images:
        for mode in MODES:
            g = [r for r in rows if r["image"] == name and r["mode"] == mode]
            ok = [r for r in g if r["ok"]]
            calls = [c for r in g for c in r["calls"]]
            good = [c for c in calls if "error" not in c]
            summary["groups"].append({
                "image": name, "mode": mode, "runs": len(g), "ok_runs": len(ok),
                "exact_runs": sum(r.get("exact", False) for r in ok),
                "within10": [f"{r['within10']}/{r['ticks']}" for r in ok],
                "tick_err_mean": [r["tick_err_mean"] for r in ok], "tick_err_max": [r["tick_err_max"] for r in ok],
                "W": [r["W"] for r in ok], "H": [r["H"] for r in ok], "W_true": ok[0]["W_true"] if ok else None,
                "H_true": ok[0]["H_true"] if ok else None,
                "walls": [r["walls"] for r in ok], "openings": [r["openings"] for r in ok], "spaces": [r["spaces"] for r in ok],
                "notes": sorted({n for r in ok for n in r["notes"]}),
                "failures": [{"run": r["run"], "error": r["error"]} for r in g if not r["ok"]],
                "seconds": stats([r["s"] for r in g]),
                "calls_per_read": stats([len(r["calls"]) for r in g]),
                "call_errors": [{k: c.get(k) for k in ("error", "status", "s")} for c in calls if "error" in c],
                "models_answered": sorted({c["model"] for c in good if c.get("model")}),
                "tokens_total_per_read": stats([sum(c.get("total") or 0 for c in r["calls"] if "error" not in c) for r in g]),
                "tokens_prompt_per_read": stats([sum(c.get("prompt") or 0 for c in r["calls"] if "error" not in c) for r in g]),
                "tokens_completion_per_read": stats([sum(c.get("completion") or 0 for c in r["calls"] if "error" not in c) for r in g]),
            })
    (res_dir / f"plan_summary{sfx}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    for g in summary["groups"]:
        print(json.dumps({k: g[k] for k in ("image", "mode", "ok_runs", "exact_runs", "within10", "W", "H", "W_true", "H_true",
                                             "seconds", "tokens_total_per_read", "failures")}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
