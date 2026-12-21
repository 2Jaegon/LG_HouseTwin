"""배치안 엔진 평가표 (docs/hauni-flow/LAYOUT_PLAN.md 0단계).

샘플 집 × 요청을 돌려 네 가지를 잰다: 적용할 안이 나왔는지, 처음에 몇 개를 보여 주는지,
앞 3개가 서로 다른 안인지, 사례마다 기대한 것이 지켜졌는지. 그리고 응답 시간.
집은 도면 읽기(AI) 없이 벽·문·창을 직접 넣어 만든다. LLM을 부르지 않는다.

    uv run python scripts/layout_eval.py            # 표를 화면에
    uv run python scripts/layout_eval.py --md 파일   # 마크다운 표를 파일로

사례 번호(CASE..)는 팀원 규칙집 hauni-kitchen-rules v0.2의 사례 번호다.
"""
from __future__ import annotations

import math
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("CATALOG_INCLUDE_DEMO", "1")
os.environ.setdefault("CATALOG_LINEUP", "all")
os.environ.setdefault("SHARE_GATE", "0")
for _k in ("DATABASE_URL", "DATABASE_PASSWORD", "DB_BACKEND"):
    os.environ[_k] = ""

# The positive layout cases need exact models with verified door-motion paths.
F, K, DW, COOK = "G646GBB341", "Z330MEEF11", "DUB61TBE", "BEI3HRBLE"
APPLIANCE_ROLES = ("tall", "sink", "dishwasher", "cooktop")


def homes():
    from worker.plan_room import PlanOpening, PlanRead, PlanWall

    def rect(w, d, ops):
        walls = [PlanWall(x1=0, y1=0, x2=w, y2=0, exterior=True), PlanWall(x1=w, y1=0, x2=w, y2=d, exterior=True),
                 PlanWall(x1=w, y1=d, x2=0, y2=d, exterior=True), PlanWall(x1=0, y1=d, x2=0, y2=0, exterior=True)]
        return PlanRead(readable=True, scale_from="dimensions", walls=walls, openings=[PlanOpening(**o) for o in ops])
    door = lambda wall, off: {"type": "door", "wall": wall, "offset_mm": off, "width_mm": 900}  # noqa: E731
    return {"narrow": rect(4500, 2000, [door(3, 500)]), "tiny": rect(2800, 1800, [door(3, 450)]),
            "mid": rect(3800, 3000, [door(2, 200)]), "square": rect(3200, 3200, [door(2, 1150)]),
            "wide": rect(6000, 4500, [door(3, 300), {"type": "window", "wall": 0, "offset_mm": 2000, "width_mm": 1500}])}


# ---- 후보가 서로 다른 안인지 (벽 역할·가전 순서·아일랜드 유무) ----
def arrangement(c: dict) -> tuple:
    walls = []
    for w in c.get("walls") or []:
        order = tuple((m["role"], m.get("sku")) for m in w.get("modules") or [] if m.get("tier") == "base" and m["role"] in APPLIANCE_ROLES)
        if order:
            walls.append((w["wall_id"], order))
    spec = c.get("spec") or {}
    return (tuple(sorted(walls)), bool(c.get("island")), spec.get("island_function"), c.get("layout") == "peninsula")


def shown(r: dict) -> list[dict]:
    """처음에 펼쳐 보이는 안. 새 응답은 top_count, 예전 응답은 후보 전부."""
    cands = r.get("candidates") or []
    return cands[:r["top_count"]] if "top_count" in r else cands


# ---- 집에 미리 해 둘 것 ----
def wall_point(c, pid, wid, t=0.5, inward=0.35):
    room = c.get(f"/api/projects/{pid}/room").json()
    w = next(x for x in room["walls"] if x["wall_id"] == wid)
    xs = [v for q in room["walls"] for v in (q["start"][0], q["end"][0])]
    zs = [v for q in room["walls"] for v in (q["start"][1], q["end"][1])]
    mid = ((min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2)
    (ax, az), (bx, bz) = w["start"], w["end"]
    px, pz = ax + (bx - ax) * t, az + (bz - az) * t
    L = math.hypot(bx - ax, bz - az)
    nx, nz = -(bz - az) / L, (bx - ax) / L
    if (mid[0] - px) * nx + (mid[1] - pz) * nz < 0:
        nx, nz = -nx, -nz
    return [px + nx * inward, pz + nz * inward], math.atan2(nz, nx)


def keep_fridge(c, pid):
    """냉장고를 벽 2 앞쪽 끝에 놓아 둔다 (설계에 넣지 않고 그 자리 그대로). 출입문(벽 3 시작 쪽) 앞은 피한다."""
    at, yaw = wall_point(c, pid, "w2", 0.22, 0.42)
    r = c.post(f"/api/projects/{pid}/placements", json={"sku": F, "center_xz": at, "yaw_rad": yaw, "snap": False})
    assert r.status_code == 200, r.text


def pins_on_w1(c, pid):
    """벽 1 가운데에 기존 전기·급수·배수, 벽 3 가운데에 신설 후보 (그쪽에 놓는 안은 공사가 필요하다)."""
    for wid, status in (("w1", "existing"), ("w3", "candidate")):
        at, _ = wall_point(c, pid, wid, 0.5, 0.05)
        for kind in ("power", "water", "drain"):
            r = c.post(f"/api/projects/{pid}/pins", json={"kind": kind, "status": status, "source": "user", "xz": at, "wall_id": wid})
            assert r.status_code == 200, r.text


# ---- 사례마다 기대하는 것. 돌려줌: (지켜졌는지, 본 것) ----
def few(r):
    n = len(shown(r))
    return 1 <= n <= 3, f"처음에 {n}개"


def roles_named(r):
    got = [(c.get("pick") or {}).get("role") for c in shown(r)]
    return bool(got) and got[0] == "main" and all(got), f"역할 {got}"


def has_candidate(r):
    return bool(r.get("candidates")), f"후보 {len(r.get('candidates') or [])}개"


def explains_conflict(r):
    k = r.get("conflicts") or {}
    return not r.get("candidates") and len(k.get("conditions") or []) >= 2 and bool(k.get("relax")), \
        f"부딪치는 조건 {len(k.get('conditions') or [])}개, 풀 방법 {len(k.get('relax') or [])}개"


def fridge_in_flow(r):
    top = shown(r)[:1]
    pts = ((top[0].get("assessment") or {}).get("movement") or {}).get("work_points") or {} if top else {}
    return "fridge" in pts, f"작업 지점 {sorted(pts)}"


def no_work_in_top(r):
    bad = [c["id"] for c in shown(r) if any(n.startswith("별도 공사 검토안") for n in c.get("notes") or [])]
    return bool(shown(r)) and not bad, f"앞쪽 공사안 {len(bad)}개, 공사 검토안 {len(r.get('work_plans') or [])}개"


def work_allowed(r):
    n = sum(any(x.startswith("별도 공사 검토안") for x in c.get("notes") or []) for c in r.get("candidates") or [])
    return n > 0 and not r.get("work_plans"), f"후보 안 공사안 {n}개"


def _metric(c, key):
    return ((c.get("facts") or {}).get(key) or {}).get("value")


def storage_first(r):
    cs = [c for c in r.get("candidates") or [] if _metric(c, "storage_l") is not None]
    top = shown(r)[:1]
    if not cs or not top:
        return False, "수납량을 못 읽음"
    best = max(_metric(c, "storage_l") for c in cs)
    return _metric(top[0], "storage_l") >= best - 50, f"주 추천 수납 {_metric(top[0], 'storage_l')} L, 최대 {best} L"


def flow_first(r):
    cs = [c for c in r.get("candidates") or [] if _metric(c, "walk_m") is not None]
    top = shown(r)[:1]
    if not cs or not top:
        return False, "걷는 거리를 못 읽음"
    same = [c for c in cs if (c["assessment"]["rank_key"][:3] == top[0]["assessment"]["rank_key"][:3])]
    best = min(_metric(c, "walk_m") for c in same)
    return _metric(top[0], "walk_m") <= best + 1.0, f"주 추천 걷는 거리 {_metric(top[0], 'walk_m')} m, 최소 {best} m"


def storage_split(r):
    n = sum(bool((c.get("spec") or {}).get("storage_split")) for c in r.get("candidates") or [])
    return n > 0, f"보관 분리안 {n}개"


def dw_both_sides(r):
    n = sum(any(w.get("dw_first") for w in (c.get("spec") or {}).get("walls") or []) for c in r.get("candidates") or [])
    return n > 0, f"식세기 반대쪽 안 {n}개"


def changes_listed(r):
    top = shown(r)[:1]
    ch = (top[0].get("changes") or {}) if top else {}
    return set(ch) >= {"moved", "new", "furniture", "utilities"}, f"바뀌는 것 {sorted(ch)}"


KITCHEN = {"scope": "kitchen", "reuse_ids": []}
SCENARIOS = [
    # (번호, 사례, 집, 미리 할 일, 요청, 기대)
    ("E01", "CASE01·48", "mid", None, {**KITCHEN, "skus": [F, DW, COOK]}, [few, roles_named]),
    ("E02", "CASE03", "mid", None, {**KITCHEN, "skus": [F, K, DW, COOK]}, [few, has_candidate]),
    ("E03", "CASE08·09", "wide", None, {**KITCHEN, "skus": [F, DW, COOK]}, [few, roles_named]),
    ("E04", "CASE03·24", "wide", None, {**KITCHEN, "skus": [F, K, DW, COOK]}, [few, storage_split]),
    ("E05", "CASE06", "square", None, {**KITCHEN, "skus": [F, DW, COOK]}, [few, has_candidate]),
    ("E06", "CASE02", "square", None, {**KITCHEN, "skus": [F, K, DW, COOK]}, [has_candidate, storage_split]),
    ("E07", "CASE07·34", "narrow", None, {**KITCHEN, "skus": [F, DW, COOK]}, [explains_conflict]),
    ("E08", "CASE01", "narrow", None, {**KITCHEN, "skus": [DW]}, [few]),
    ("E09", "CASE34", "tiny", None, {**KITCHEN, "skus": [F, DW, COOK]}, [explains_conflict]),
    ("E10", "CASE01", "mid", None, {"scope": "wall", "wall_id": "w1", "skus": [F], "reuse_ids": []}, [few, has_candidate]),
    ("E11", "CASE23", "wide", None, {"scope": "wall", "wall_id": "w3", "skus": [F, K], "reuse_ids": []}, [few, has_candidate]),
    ("E12", "CASE19·35", "mid", keep_fridge, {**KITCHEN, "skus": [DW, COOK]}, [has_candidate, fridge_in_flow]),
    ("E13", "CASE04·35", "mid", pins_on_w1, {**KITCHEN, "skus": [DW], "construction": "keep"}, [no_work_in_top]),
    ("E14", "CASE10", "mid", pins_on_w1, {**KITCHEN, "skus": [DW], "construction": "utilities"}, [work_allowed]),
    ("E15", "N03", "wide", None, {**KITCHEN, "skus": [F, DW, COOK], "priority": "storage"}, [few, storage_first]),
    ("E16", "N03", "wide", None, {**KITCHEN, "skus": [F, DW, COOK], "priority": "flow"}, [few, flow_first]),
    ("E17", "CASE05", "mid", None, {**KITCHEN, "skus": [F, DW, COOK]}, [dw_both_sides]),
    ("E18", "N10", "mid", None, {**KITCHEN, "skus": [F, DW, COOK]}, [changes_listed]),
]


def run(only: set[str] | None = None) -> list[dict]:
    from api import main
    from core.service import Service
    from fastapi.testclient import TestClient
    rows, plans = [], homes()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        svc = Service(storage=Path(tmp) / "st")
        main.app.dependency_overrides[main.get_service] = lambda: svc
        try:
            c = TestClient(main.app)
            for sid, case, home, setup, body, expects in SCENARIOS:
                if only and sid not in only:
                    continue
                pid = svc.create_project_from_plan(b"\x89PNG\r\n\x1a\n", f"{home}.png", name=home, reader=lambda *a, plan=plans[home]: plan)["project_id"]
                if setup:
                    setup(c, pid)
                if body["scope"] == "kitchen":
                    room = c.get(f"/api/projects/{pid}/room").json()
                    xs = [v for w in room["walls"] for v in (w["start"][0], w["end"][0])]
                    zs = [v for w in room["walls"] for v in (w["start"][1], w["end"][1])]
                    zone = c.post(f"/api/projects/{pid}/zones", json={"purpose": "kitchen", "polygon_m": [
                        [min(xs), min(zs)], [max(xs), min(zs)], [max(xs), max(zs)], [min(xs), max(zs)]]}).json()
                    body = {**body, "zone_id": zone["zone_id"]}
                t = time.perf_counter()
                res = c.post(f"/api/projects/{pid}/assembly/plans", json=body)
                secs = time.perf_counter() - t
                if res.status_code != 200:  # 아직 서버가 모르는 조건(공사 범위·우선)을 보낸 경우 등
                    rows.append({"id": sid, "case": case, "home": home, "candidates": 0, "shown": 0, "distinct": None,
                                 "expect": [(f.__name__, False, f"HTTP {res.status_code}") for f in expects], "secs": round(secs, 1)})
                    continue
                r = res.json()
                top = shown(r)[:3]
                keys = [arrangement(x) for x in top]
                rows.append({"id": sid, "case": case, "home": home, "candidates": len(r.get("candidates") or []), "shown": len(shown(r)),
                             "distinct": len(set(keys)) == len(keys) if top else None,
                             "expect": [(f.__name__, *f(r)) for f in expects], "secs": round(secs, 1)})
        finally:
            main.app.dependency_overrides.clear()
    return rows


def summary(rows: list[dict]) -> dict:
    exp = [ok for r in rows for _, ok, _ in r["expect"]]
    dist = [r["distinct"] for r in rows if r["distinct"] is not None]
    return {"scenarios": len(rows), "expect_ok": sum(exp), "expect_all": len(exp),
            "shown_le3": sum(r["shown"] <= 3 for r in rows), "distinct_ok": sum(dist), "distinct_all": len(dist),
            "secs_total": round(sum(r["secs"] for r in rows), 1), "secs_max": max((r["secs"] for r in rows), default=0)}


def markdown(rows: list[dict]) -> str:
    s = summary(rows)
    out = ["| 번호 | 사례 | 집 | 후보 | 처음 보이는 수 | 앞 3개가 서로 다름 | 기대 | 본 것 | 시간(초) |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        ok = "모두 지킴" if all(o for _, o, _ in r["expect"]) else "못 지킴: " + ", ".join(n for n, o, _ in r["expect"] if not o)
        seen = "; ".join(d for _, _, d in r["expect"])
        out.append(f"| {r['id']} | {r['case']} | {r['home']} | {r['candidates']} | {r['shown']} | "
                   f"{'-' if r['distinct'] is None else '예' if r['distinct'] else '아니오'} | {ok} | {seen} | {r['secs']} |")
    out += ["", f"- 기대를 지킨 항목: {s['expect_ok']} / {s['expect_all']}",
            f"- 처음에 3개 이하만 보인 사례: {s['shown_le3']} / {s['scenarios']}",
            f"- 앞 3개가 서로 다른 사례: {s['distinct_ok']} / {s['distinct_all']}",
            f"- 시간: 합계 {s['secs_total']}초, 가장 긴 사례 {s['secs_max']}초"]
    return "\n".join(out)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    table = markdown(run())
    if "--md" in sys.argv:
        Path(sys.argv[sys.argv.index("--md") + 1]).write_text(table + "\n", encoding="utf-8")
    print(table)
