"""맞춤장 부재를 Fusion 애드인(HouseTwinCab)에 보내 치수 기준을 확인한다.

    uv run python tools/fusion/cab_jobs.py --preset base_drawer3 [--w 800] [--set parts.band=1] [--out 폴더]

1. 프리셋(또는 --cab JSON)을 cabinet.normalize로 정리하고 worker.cabinet_parts.cabinet_layout으로 부재 상자를 만든다
   (웹 cabinet.js와 같은 local-mm 부재).
2. 작업 폴더에 <id>.job.json을 쓰고 Fusion이 <id>.result.json을 남길 때까지 기다린다.
3. Fusion에서 다시 잰 부재 상자와 코드 값의 차이, 부재끼리 겹친 부피를 보고한다. 0.01 mm 넘게 다르거나 겹치면 실패.

Fusion 쪽은 `tools/fusion/HouseTwinCab` 애드인을 Fusion에서 켜 둬야 한다 (README.md).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

TOL_MM = 0.01
JOBS = Path(os.environ.get("HOUSETWIN_FUSION_JOBS", Path.home() / "Documents" / "HouseTwinFusionJobs"))


def cab_from_args(args) -> dict:
    from recommender.cabinet import normalize
    from recommender.runs import preset_cfg
    cab = json.loads(Path(args.cab).read_text(encoding="utf-8")) if args.cab else preset_cfg(args.preset)
    if args.w:
        cab = {**cab, "outer_mm": {**cab["outer_mm"], "w": args.w}}
    for item in args.set or []:
        key, value = item.split("=", 1)
        node, *path = key.split(".")
        target = cab.setdefault(node, {})
        for k in path[:-1]:
            target = target.setdefault(k, {})
        target[path[-1]] = json.loads(value)
    return normalize(cab)


def job_for(cab: dict, job_id: str, out: Path) -> dict:
    from worker.cabinet_parts import cabinet_layout
    layout = cabinet_layout(cab)
    if layout is None:
        raise SystemExit(f"{cab.get('kind')}: cabinet_layout이 지원하지 않는 종류")
    o = cab["outer_mm"]
    params = {"W": o["w"], "H": o["h"], "D": o["d"]}
    params.update({f"P_{k}": v for k, v in (cab.get("parts") or {}).items() if isinstance(v, (int, float)) and not isinstance(v, bool)})
    return {"job_id": job_id, "label": cab.get("kind"), "params": params,
            "parts": [{"name": p["name"], "role": p.get("role", "body"), "box": [round(float(v), 3) for v in p["box"]]}
                      for p in layout["parts"]],
            "export": {"f3d": str(out / f"{job_id}.f3d"), "step": str(out / f"{job_id}.step"),
                       "png": str(out / f"{job_id}.png")}}


def wait_result(job_id: str, timeout: float) -> dict:
    path = JOBS / f"{job_id}.result.json"
    end = time.time() + timeout
    while time.time() < end:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        time.sleep(1.0)
    raise SystemExit(f"{timeout:.0f}초 안에 Fusion 결과가 없어요. Fusion에서 HouseTwinCab 애드인이 켜져 있는지 확인하세요 ({JOBS})")


def check(job: dict, result: dict) -> list[str]:
    issues = []
    if not result.get("ok"):
        return ["Fusion 오류: " + str(result.get("error"))[-800:]]
    if result.get("bodies") != len(job["parts"]):
        issues.append(f"바디 수 {result.get('bodies')} ≠ 부재 수 {len(job['parts'])}")
    for p in result["parts"]:
        if p["max_diff_mm"] is None or p["max_diff_mm"] > TOL_MM:
            issues.append(f"{p['role']}/{p['name']} 치수 차이 {p['max_diff_mm']} mm")
    for i in result.get("interferences") or []:
        if i["volume_mm3"] > 1.0:
            issues.append(f"겹침 {i['a']} × {i['b']} {i['volume_mm3']} mm³")
    return issues


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset")
    ap.add_argument("--cab", help="normalize 전 장 설정 JSON 파일")
    ap.add_argument("--w", type=float)
    ap.add_argument("--set", action="append", help="parts.band=1 처럼 값 덮어쓰기 (JSON 값)")
    ap.add_argument("--id")
    ap.add_argument("--out", default=str(JOBS / "out"))
    ap.add_argument("--timeout", type=float, default=180)
    args = ap.parse_args(argv)
    if not args.preset and not args.cab:
        ap.error("--preset 또는 --cab")
    cab = cab_from_args(args)
    job_id = args.id or f"{args.preset or Path(args.cab).stem}_w{int(cab['outer_mm']['w'])}"
    out = Path(args.out)
    JOBS.mkdir(parents=True, exist_ok=True)
    job = job_for(cab, job_id, out)
    (JOBS / f"{job_id}.result.json").unlink(missing_ok=True)
    tmp = JOBS / f"{job_id}.job.json.tmp"
    tmp.write_text(json.dumps(job, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, JOBS / f"{job_id}.job.json")
    result = wait_result(job_id, args.timeout)
    issues = check(job, result)
    summary = {"job_id": job_id, "kind": cab["kind"], "outer_mm": cab["outer_mm"], "parts": len(job["parts"]),
               "fusion_overall_mm": result.get("overall_mm"), "z_up": result.get("z_up"),
               "exports": result.get("exports"), "issues": issues}
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    (JOBS / f"{job_id}.job.json").replace(JOBS / f"{job_id}.done.json")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
