"""도면 읽기 결과가 치수선 숫자와 얼마나 맞는지 잰다.
usage: uv run python bench_dims.py <image> <truth.json> <runs> [mode]
truth.json: {"xs": [치수선 눈금 x(mm)], "ys": [...], "W": 전체 가로, "H": 전체 세로}
mode: base(지금 방식) | dims(치수선 맞춤)
"""
import json, os, sys, time
from pathlib import Path

HERE = Path.cwd()
ARGS = [str((HERE / a).resolve()) for a in sys.argv[1:3]]
os.chdir("C:/lg-ax-builtin")
sys.path[:0] = ["services/core", "services/blender-worker"]
import core.config  # noqa: F401  .env.ai 읽기
from core import plan_read
from worker.plan_room import room_from_plan

img, truth, runs = Path(ARGS[0]), json.loads(Path(ARGS[1]).read_text(encoding="utf-8-sig")), int(sys.argv[3])
mode = sys.argv[4] if len(sys.argv) > 4 else "base"
ctype = "image/jpeg" if img.suffix.lower() in (".jpg", ".jpeg") else "image/png"


def errs(vals, ticks):
    o = min(vals)
    v = [x - o for x in vals]
    return [min(abs(t - x) for x in v) for t in ticks]


for i in range(runs):
    t = time.time()
    try:
        r = plan_read.read_plan(img.read_bytes(), ctype, img.name, provider="openai")
        room = room_from_plan(r)
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"run": i, "err": str(e)[:200]}, ensure_ascii=False), flush=True)
        continue
    xs = sorted({c for w in room.walls for c in (w.start[0] * 1000, w.end[0] * 1000)})
    ys = sorted({c for w in room.walls for c in (w.start[1] * 1000, w.end[1] * 1000)})
    ex, ey = errs(xs, truth["xs"]), errs(ys, truth["ys"])
    allv = ex + ey
    print(json.dumps({
        "run": i, "mode": mode, "s": round(time.time() - t, 1), "scale": r.scale_from, "walls": len(room.walls),
        "W": round(max(xs) - min(xs)), "H": round(max(ys) - min(ys)), "W_true": truth["W"], "H_true": truth["H"],
        "tick_err_mean": round(sum(allv) / len(allv)), "tick_err_max": round(max(allv)),
        "within10": f"{sum(e <= 10 for e in allv)}/{len(allv)}", "within100": f"{sum(e <= 100 for e in allv)}/{len(allv)}",
        "ex": [round(e) for e in ex], "ey": [round(e) for e in ey],
    }, ensure_ascii=False), flush=True)
    Path(HERE / f"{img.stem}.{mode}.{i}.json").write_text(r.model_dump_json(indent=1), encoding="utf-8")
