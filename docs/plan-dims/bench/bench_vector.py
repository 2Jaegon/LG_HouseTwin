"""도면 → 3D 벽이 치수 숫자와 얼마나 맞는지 잰다 (치수 줄마다 따로).

usage: uv run python docs/plan-dims/bench/bench_vector.py <그림> <values.json | ai> [runs]
values.json: {"top": [[5000, 5970, ...], [19860]], "bottom": ..., "left": ..., "right": ...}  (집에 가까운 줄부터)
ai: AI가 숫자를 읽는다 (서버와 같은 경로, .env.ai의 키를 쓴다)

재는 법: 치수 줄마다 눈금 자리(누적 mm)를 놓고, 그 줄과 같은 쪽 절반에 있는 벽 좌표와 가장 잘 겹치게 원점을 옮긴 뒤
눈금마다 가장 가까운 벽까지 거리를 잰다. 줄마다 원점이 따로라 도면 위·아래·왼쪽·오른쪽 치수가 서로 다른 데서 시작해도 된다.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "services" / "core"), str(ROOT / "services" / "blender-worker")]


def side_coords(room, side):
    """그 변의 치수가 가리킬 수 있는 벽 좌표(mm): 위·아래 줄은 세로벽 x, 왼쪽·오른쪽 줄은 가로벽 y. 그 변 쪽 절반만"""
    pts = [(w.start, w.end) for w in room.walls]
    xs = [p[0] for a, b in pts for p in (a, b)]
    ys = [p[1] for a, b in pts for p in (a, b)]
    mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    out = []
    for a, b in pts:
        vertical = abs(a[0] - b[0]) < 1e-6
        if side in ("top", "bottom") and vertical:
            lo, hi = min(a[1], b[1]), max(a[1], b[1])
            if (side == "top" and lo < my) or (side == "bottom" and hi > my):
                out.append(a[0] * 1000)
        if side in ("left", "right") and not vertical and abs(a[1] - b[1]) < 1e-6:
            lo, hi = min(a[0], b[0]), max(a[0], b[0])
            if (side == "left" and lo < mx) or (side == "right" and hi > mx):
                out.append(a[1] * 1000)
    return sorted(set(round(c, 1) for c in out))


def row_errors(coords, vals):
    rel = [0.0]
    for v in vals:
        rel.append(rel[-1] + v)
    best = None
    for c in coords:
        for r in rel:
            o = c - r
            errs = [min(abs(x - (o + q)) for x in coords) for q in rel]
            key = (-sum(e <= 10 for e in errs), sum(errs))
            if best is None or key < best[0]:
                best = (key, errs)
    return best[1] if best else [float("inf")] * len(rel)


def measure(room, values):
    out = {}
    for side, rows in values.items():
        coords = side_coords(room, side)
        out[side] = [[round(e) for e in row_errors(coords, vals)] for vals in rows if vals]
    flat = [e for rows in out.values() for row in rows for e in row]
    return {"within10": f"{sum(e <= 10 for e in flat)}/{len(flat)}", "mean": round(sum(flat) / len(flat), 1),
            "max": max(flat), "rows": out}


def main():
    from PIL import Image

    img_path, src = Path(sys.argv[1]), sys.argv[2]
    runs = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    data = img_path.read_bytes()
    ctype = "image/jpeg" if img_path.suffix.lower() in (".jpg", ".jpeg") else "image/png"
    truth = json.loads(Path(src).read_text(encoding="utf-8")) if src != "ai" else None
    for i in range(runs):
        t = time.time()
        if truth is not None:
            from worker.plan_room import room_from_plan
            from worker.plan_vector import vectorize

            res = vectorize(Image.open(img_path), truth)
            room, warns, values = room_from_plan(res.plan), res.warnings, truth
        else:
            import core.config  # noqa: F401  .env.ai 읽기
            from core import plan_read
            from worker.plan_room import room_from_plan

            read = plan_read.read_plan(data, ctype, img_path.name)
            room, warns, values = room_from_plan(read), read.notes, read.dim_values
        m = measure(room, values)
        print(json.dumps({"run": i, "s": round(time.time() - t, 1), "walls": len(room.walls), "openings": len(room.openings),
                          **m, "warnings": warns, "values": values}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
