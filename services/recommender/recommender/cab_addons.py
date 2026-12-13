"""기존 맞춤장에 추가 부품·검사 공간을 붙인다 (팀원 키트 hauni-module-kit v0.1, 1단계).

장을 통째로 바꾸지 않는다. 장 설정(cab)에 기록(addons)을 두고, 그 기록에서 부재(addon_parts)와 검사 공간(reserved_volumes)을 다시 만든다.
- 치수는 전부 키트의 표본(데모)이다. 장에 맞춰 늘이거나 줄이지 않고, 설치 가능·제작 가능이라고 판정하지 않는다 (review는 늘 '확인 필요').
- 좌표는 여기서 한 번만 바꾼다. 키트: mm, X 오른쪽, Y 뒤(앞면 Y=0), Z 위 → 장: mm, x 가운데 0, y 바닥 0에서 위로, z 앞면이 +D/2.
- 검사 공간은 빈 자리다. 가구도 구매 품목도 아니다 (purchasable False). 통풍 경로는 판재로 만들지 않는다.
웹은 cabinet.js layout()이 addon_parts를 그대로 그린다. 데이터는 data/rules/cab_addons.json.
"""
from __future__ import annotations

import json
import uuid
from functools import lru_cache
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parents[3] / "data" / "rules" / "cab_addons.json"
VOLUME_ROLE = {"airflow": "requiredInstallationVoid", "heat_steam": "requiredInstallationVoid", "cutout_template": "requiredInstallationVoid",
               "appliance_opening": "bodyEnvelope", "operation": "operationEnvelope", "mechanism": "operationEnvelope",
               "utility": "utilityEnvelope", "service": "serviceEnvelope", "structure": "cabinetSolidParts"}
MOVES_WITH = {"04_drawer_box": ["drawer1", "drawer1_handle"]}  # 같이 움직이는 기존 부재 (앞판·손잡이를 새로 만들지 않는다)
OUT_KEYS = ("addons", "addon_parts", "reserved_volumes", "addon_motions", "addon_notes")


@lru_cache(maxsize=1)
def _doc() -> dict:
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


def defs() -> dict[str, dict]:
    return {a["id"]: a for a in _doc()["addons"]}


def catalog() -> list[dict]:
    """화면 목록용: 부품 이름·붙일 수 있는 장·움직임 유무. 치수는 싣지 않는다."""
    d = _doc()
    return [{"id": a["id"], "title": a["title"], "hosts": list(a["hosts"]), "extension": a["extension"], "moves": bool(a.get("motion")),
             "needs": list(a.get("needs") or []), "dimension_status": d["dimension_status"]} for a in d["addons"]]


def for_kind(kind: str) -> list[str]:
    return [a["id"] for a in _doc()["addons"] if kind in a["hosts"]]


def _n(v: float):
    v = round(float(v), 3)
    return int(v) if v == int(v) else v


def attach(cab: dict, addon_id: str, *, host_id: str, mirror: bool = False) -> dict:
    """장에 붙일 기록 하나. 붙일 수 없는 장이거나 이미 붙였으면 ValueError."""
    d = defs().get(addon_id)
    if d is None:
        raise ValueError(f"없는 추가 부품: {addon_id}")
    if cab.get("kind") not in d["hosts"]:
        raise ValueError(f"{d['title']}은(는) 이 장에 붙일 수 없어요")
    if any(r.get("addon") == addon_id for r in cab.get("addons") or []):
        raise ValueError(f"{d['title']}은(는) 이미 붙어 있어요")
    src = _doc()["source"]
    return {"id": f"ad_{uuid.uuid4().hex[:8]}", "addon": addon_id, "host_id": host_id,
            "source": {"profile": f"{src['package']}/{addon_id}", "revision": src["version"]},
            "role": d["extension"], "origin_mm": [0, 0, 0], "mirror": bool(mirror), "dimension_status": _doc()["dimension_status"]}


def validated(records, kind: str) -> list[dict]:
    """저장된 기록을 검사한다. 깨진 기록·붙일 수 없는 장이면 ValueError."""
    if not isinstance(records, list):
        raise ValueError("추가 부품 기록은 목록이어야 해요")
    out, seen = [], set()
    for r in records:
        d = defs().get(r.get("addon")) if isinstance(r, dict) else None
        if d is None:
            raise ValueError("없는 추가 부품 기록이에요")
        o = r.get("origin_mm")
        if (not isinstance(r.get("id"), str) or not r["id"] or not isinstance(r.get("host_id"), str) or not isinstance(r.get("mirror"), bool)
                or not isinstance(o, list) or len(o) != 3 or any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in o)):
            raise ValueError("추가 부품 기록에 id·host_id·mirror·origin_mm이 필요해요")
        if kind not in d["hosts"]:
            raise ValueError(f"{d['title']}은(는) 이 장에 붙일 수 없어요")
        if r["addon"] in seen or r["id"] in {x["id"] for x in out}:
            raise ValueError(f"{d['title']}이(가) 두 번 들어 있어요")
        seen.add(r["addon"])
        src = _doc()["source"]
        out.append({"id": r["id"], "addon": r["addon"], "host_id": r["host_id"],
                    "source": {"profile": f"{src['package']}/{r['addon']}", "revision": src["version"]},
                    "role": d["extension"], "origin_mm": [_n(v) for v in o], "mirror": r["mirror"], "dimension_status": _doc()["dimension_status"]})
    return out


def _frame(cab: dict, d: dict, rec: dict):
    """키트 좌표 점 → 장 좌표 점 함수. 늘이지 않는다: 표본 장 폭의 가운데를 장 가운데에 둔다."""
    out, parts = cab["outer_mm"], cab.get("parts") or {}
    base = {"floor": 0, "interior": parts.get("toe_kick") or 0, "top": out["h"]}[d["anchor"]["z"]] + d["anchor"]["lift_mm"]
    ox, oy, oz = rec["origin_mm"]
    sign = -1 if rec["mirror"] else 1

    def pt(p):
        return [sign * (p[0] - d["host_w_mm"] / 2) + ox, base + p[2] + oy, out["d"] / 2 - p[1] + oz]
    return pt, sign


def _box(pt, lo, hi) -> list:
    a, b = pt(lo), pt(hi)
    return [_n(min(a[i], b[i])) for i in range(3)] + [_n(max(a[i], b[i])) for i in range(3)]


def _shape(pt, s: dict) -> dict:
    if s["shape"] == "box":
        return {"box": _box(pt, s["lo"], s["hi"])}
    a, b, r = pt(s["a"]), pt(s["b"]), s["radius"]
    length = sum((b[i] - a[i]) ** 2 for i in range(3)) ** 0.5 or 1.0
    pad = [r * max(0.0, 1 - ((b[i] - a[i]) / length) ** 2) ** 0.5 for i in range(3)]  # 관을 감싸는 상자: 축 방향으로는 반지름을 더하지 않는다
    return {"box": [_n(min(a[i], b[i]) - pad[i]) for i in range(3)] + [_n(max(a[i], b[i]) + pad[i]) for i in range(3)],
            "cyl": {"a": [_n(v) for v in a], "b": [_n(v) for v in b], "r": r, "inner_r": s.get("inner_radius") or 0}}


def _motion(pt, sign: int, d: dict, rec: dict) -> dict | None:
    m = d.get("motion")
    if not m:
        return None
    ax = m["axis"]
    axis = [sign * ax[0], ax[2], -ax[1]]  # 방향만 바꾼다 (자리 옮김 없음)
    out = {"addon_id": rec["id"], "group": m["group"], "type": m["type"], "axis": [_n(v) for v in axis], "with": list(MOVES_WITH.get(d["id"], []))}
    if m["type"] == "translation":
        out["travel_mm"] = m["travel_mm"]
    else:
        out["pivot_mm"] = [_n(v) for v in pt(m["pivot_mm"])]
        out["angle_deg"] = sign * m["angle_deg"]  # 좌우를 뒤집으면 도는 방향도 뒤집힌다
    return out


def build(cab: dict) -> dict:
    """기록 → {parts, volumes, motions, notes} (장 좌표 mm). 기록이 없으면 전부 빈 목록."""
    parts, volumes, motions, notes = [], [], [], []
    w, depth = cab["outer_mm"]["w"], cab["outer_mm"]["d"]
    for rec in cab.get("addons") or []:
        d = defs()[rec["addon"]]
        pt, sign = _frame(cab, d, rec)
        mine = [{"name": f"{rec['id']}:{s['name']}", "role": "addon", "material": s["material"], "group": s["group"], "addon_id": rec["id"],
                 **_shape(pt, s)} for s in d["parts"]]
        parts += mine
        volumes += [{"id": f"{rec['id']}:{v['name']}", "addon_id": rec["id"], "name": v["name"], "kind": v["kind"], "role": VOLUME_ROLE[v["kind"]],
                     "purchasable": False, **{k: v[k] for k in ("route", "port") if v.get(k)}, **_shape(pt, v)} for v in d["volumes"]]
        if (m := _motion(pt, sign, d, rec)):
            motions.append(m)
        x0, x1 = min(p["box"][0] for p in mine), max(p["box"][3] for p in mine)
        if x0 < -w / 2 - 1 or x1 > w / 2 + 1:
            notes.append(f"{d['title']}: 표본(데모) 치수가 장보다 커요 (부품 폭 {_n(x1 - x0)} mm, 장 폭 {_n(w)} mm). 실제 제품 치수가 있어야 맞출 수 있어요")
        elif min(p["box"][2] for p in mine) < -depth / 2 - 1:
            notes.append(f"{d['title']}: 표본(데모) 치수가 장 깊이 {_n(depth)} mm보다 깊어요. 실제 제품 치수가 있어야 맞출 수 있어요")
    return {"parts": parts, "volumes": volumes, "motions": motions, "notes": notes}


def apply(cab: dict, records) -> dict:
    """normalize가 부른다: 기록을 검사해 장 설정에 넣고 부재·검사 공간을 다시 만든다. 기록이 없으면 관련 키를 모두 뺀다."""
    for k in OUT_KEYS:
        cab.pop(k, None)
    recs = validated(records or [], cab["kind"])
    if not recs:
        return cab
    cab["addons"] = recs
    b = build(cab)
    cab.update(addon_parts=b["parts"], reserved_volumes=b["volumes"], addon_motions=b["motions"], addon_notes=b["notes"])
    return cab


def review(cab: dict) -> dict:
    """표본 치수로는 설치 가능을 말하지 않는다: 부품이 있으면 늘 '확인 필요'."""
    recs = cab.get("addons") or []
    if not recs:
        return {"status": None, "checks": []}
    checks = [{"label": defs()[r["addon"]]["title"], "reason": "표본(데모) 치수예요. 실제 제품과 설치 치수를 확인해야 해요"} for r in recs]
    checks += [{"label": "추가 부품", "reason": n} for n in cab.get("addon_notes") or []]
    return {"status": "check", "checks": checks}
