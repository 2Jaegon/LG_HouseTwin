"""이중 커튼 레일 간격·모인 천 뭉치 부피를 Fusion(HouseTwinCab 애드인)에서 다시 잰다.

    uv run python tools/furniture/curtain_ref/fusion_job.py --out <OUT>/fusion

좌표는 GLB와 같다: 원점 = 창 가운데 바닥의 벽 실내 면, +X = 실내에서 본 오른쪽, +Y 위, +Z 실내 쪽. 단위 mm.
기준 레일 3,000 mm·윗면 2,300 mm에서 벽·두 레일·양쪽 모인 천 뭉치(속·겉)를 상자로 보내고, 서로 겹치지 않는지 본다.
애드인이 꺼져 있으면(작업 폴더에 addin_status.json 없음) 결과 폴더에 STATUS.txt를 남기고 끝낸다.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(ROOT / "tools/fusion"))

from curtain_ref import designs  # noqa: E402

RAIL_W_MM = 28  # 레일 몸체 깊이 (설계 추정)


def job_for_spec(spec: dict, job_id: str, out: Path) -> dict:
    r, L = spec["rail"], spec["ref"]["rail_len_mm"]
    top, bottom = spec["ref"]["rail_top_mm"], spec["ref"]["rail_top_mm"] - r["h_mm"]
    counts = designs.ref_counts(spec)
    parts = [{"name": "wall", "role": "wall", "box": [-L / 2 - 200, 0, -100, L / 2 + 200, top, 0]}]
    for k in ("inner", "outer"):
        z = r[f"{k}_z_mm"]
        parts.append({"name": f"rail_{k}", "role": "rail", "box": [-L / 2, bottom, z - RAIL_W_MM / 2, L / 2, top, z + RAIL_W_MM / 2]})
    for k in ("inner", "outer"):
        z, amp = r[f"{k}_z_mm"], spec["layers"][k]["amp_stack_mm"]
        stack = counts[k] * spec["layers"][k]["pitch_stack_mm"]
        x0 = -L / 2 + r["cap_mm"]
        parts.append({"name": f"stack_{k}_L", "role": "stack", "box": [x0, spec["floor_gap_mm"], z - amp, x0 + stack, bottom, z + amp]})
        parts.append({"name": f"stack_{k}_R", "role": "stack", "box": [-x0 - stack, spec["floor_gap_mm"], z - amp, -x0, bottom, z + amp]})
    for p in parts:
        p["box"] = [round(float(v), 3) for v in p["box"]]
    return {"job_id": job_id, "label": f"curtain {spec['key']}",
            "params": {"RAIL_LEN": L, "RAIL_TOP": top, "INNER_Z": r["inner_z_mm"], "OUTER_Z": r["outer_z_mm"]},
            "parts": parts,
            "export": {"f3d": str(out / f"{job_id}.f3d"), "step": str(out / f"{job_id}.step"), "png": str(out / f"{job_id}.png")}}


def box_overlaps(parts: list[dict]) -> list[tuple[str, str, float]]:
    """양의 부피로 겹치는 부품 쌍 (맞닿음은 겹침 아님)."""
    out = []
    for i, a in enumerate(parts):
        for b in parts[i + 1:]:
            d = [min(a["box"][k + 3], b["box"][k + 3]) - max(a["box"][k], b["box"][k]) for k in range(3)]
            if all(v > 1e-6 for v in d):
                out.append((a["name"], b["name"], round(d[0] * d[1] * d[2], 3)))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--timeout", type=float, default=180)
    args = ap.parse_args(argv)
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    import cab_jobs
    job = job_for_spec(designs.spec(), "curtain_double_wave", out)
    for stale in ("STATUS.txt", "result-summary.json"):  # 앞선 실행 결과는 지우고 이번 결과만 남긴다
        (out / stale).unlink(missing_ok=True)
    pre = box_overlaps(job["parts"])
    if pre:
        print(json.dumps({"issues": [f"겹침 {a} × {b} {v} mm³" for a, b, v in pre]}, ensure_ascii=False))
        return 1
    if not (cab_jobs.JOBS / "addin_status.json").exists():
        (out / "STATUS.txt").write_text("Fusion 미검수(애드인 꺼짐)\n작업 파일은 job.json, 사전 점검(상자 겹침)은 통과.\n", encoding="utf-8")
        (out / "job.json").write_text(json.dumps(job, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"Fusion 미검수(애드인 꺼짐): {cab_jobs.JOBS / 'addin_status.json'} 없음")
        return 2
    jid = job["job_id"]
    (cab_jobs.JOBS / f"{jid}.result.json").unlink(missing_ok=True)
    tmp = cab_jobs.JOBS / f"{jid}.job.json.tmp"
    tmp.write_text(json.dumps(job, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, cab_jobs.JOBS / f"{jid}.job.json")
    result = cab_jobs.wait_result(jid, args.timeout)
    issues = cab_jobs.check(job, result)
    summary = {"job_id": jid, "fusion_version": result.get("fusion_version"), "bodies": result.get("bodies"),
               "fusion_overall_mm": result.get("overall_mm"), "exports": result.get("exports"), "issues": issues}
    (out / "result-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    (cab_jobs.JOBS / f"{jid}.job.json").replace(cab_jobs.JOBS / f"{jid}.done.json")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
