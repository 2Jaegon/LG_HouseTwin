"""룸스캔 정보 파일(RoomScan-housetwin.json) 읽기.

룸스캔 앱은 RoomPlan.usdz와 함께 LiDAR로 더 잰 값(가전 앞면, 설치 칸, 상판 높이, 모르는 값, 맞붙은 상자 묶음)을 이 파일로 내보낸다.
형식: format "roomscan.housetwin-sidecar", formatVersion 1, 단위 m, 좌표는 RoomPlan 월드 좌표(y 위) = USDZ와 같다.
물체는 USDZ 메시 이름(Storage3 …)으로 usdzNames에서 RoomPlan UUID를 찾아 잇는다. USDZ customData.UUID는 같은 종류
그룹에 첫 물체 것 하나만 붙어 있어 쓰지 않는다.

변환기는 물체 방향을 정한 뒤, 벽에 대고 집을 돌리기 전(아직 정보 파일과 같은 좌표일 때) attach로 값을 입힌다.
앞면 가로·세로·자리는 상자에 넣고 나머지는 물체 기준 값만 담으니, 그 뒤 돌리고 옮기는 것은 물체와 같이 간다.
`…AboveFloor` 높이는 집 바닥(0) 기준으로 그대로 쓴다 (LiDAR 바닥과 RoomPlan 바닥은 1–2 cm 차이).
파일은 고객이 올린 것이라 형식이 다르거나 값이 이상하면 그 값만 버린다. 정보 파일 때문에 집 만들기가 실패하지 않는다.
"""
from __future__ import annotations

import json
import math
from collections.abc import Sequence

from core.models import JoinedGroup, LidarAxis, LidarFront, LidarNote, LidarSlot, ObjectLidar, RoomObject

from .orient import front_of

FORMAT = "roomscan.housetwin-sidecar"
NAME = "RoomScan-housetwin.json"
MAX_BYTES = 2 * 1024 * 1024
MAX_M = 5.0          # 집 안 물체 길이·높이로 그럴듯한 최대
TEXT_MAX = 300       # 화면에 보일 글 길이
ON_FLOOR_M = 0.05    # 상자 밑이 이 안이면 바닥에 선 가전: 밑은 바닥에 둔다 (앞면은 밑 그릴을 빼고 잰다)
ALONG_MAX_M = 0.3    # 앞면 가운데가 상자 가운데에서 옆으로 이보다 멀면 다른 물체를 잰 것이다
OUT_MAX_M = 0.15     # 앞면이 상자 앞면에서 앞뒤로 이보다 멀면 자리는 그대로 둔다
CERTAINTY = {"measured", "atMost", "atLeast", "range", "estimated"}
BANDS = {"lower", "tall", "upper"}
FIELDS = {"top", "y", "width", "depth"}


def read_sidecar(raw) -> dict | None:
    """정보 파일 내용(bytes·str·dict). 형식이 맞으면 dict, 아니면 None"""
    if raw is None:
        return None
    if isinstance(raw, (bytes, str)):
        if len(raw) > MAX_BYTES:
            return None
        try:
            raw = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            return None
    if not isinstance(raw, dict) or raw.get("format") != FORMAT or raw.get("formatVersion") != 1:
        return None
    return raw


def _num(v, lo: float = 0.0, hi: float = MAX_M) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not lo <= v <= hi:
        return None
    return round(float(v), 4)


def _text(v) -> str | None:
    return v.strip()[:TEXT_MAX] or None if isinstance(v, str) else None


def _list(v) -> list:
    return v if isinstance(v, list) else []


def _uuid(target) -> str | None:
    return target[len("roomplan:"):] if isinstance(target, str) and target.startswith("roomplan:") else None


def _axis(a) -> LidarAxis | None:
    if not isinstance(a, dict) or a.get("certainty") not in CERTAINTY or (v := _num(a.get("value"))) is None:
        return None
    return LidarAxis(value_m=v, certainty=a["certainty"], low_m=_num(a.get("low")), reason=_text(a.get("reason")))


def _slot(s) -> LidarSlot | None:
    if not isinstance(s, dict):
        return None
    slot = LidarSlot(w=_axis(s.get("width")), h=_axis(s.get("height")), d=_axis(s.get("depth")), bottom_m=_num(s.get("bottomAboveFloor")))
    return slot if slot != LidarSlot() else None


def _front(f) -> tuple[LidarFront, tuple[float, float]] | None:
    """앞면 값과 평면 가운데 (x, z). 하나라도 이상하면 None"""
    if not isinstance(f, dict):
        return None
    w, h = _num(f.get("width"), 0.05), _num(f.get("height"), 0.05)
    lo, hi = _num(f.get("bottomAboveFloor"), -0.1), _num(f.get("topAboveFloor"), 0.05)
    c = f.get("center")
    if None in (w, h, lo, hi) or hi <= lo or not isinstance(c, list) or len(c) != 3 or any(_num(v, -1e4, 1e4) is None for v in c):
        return None
    return LidarFront(w_m=w, h_m=h, bottom_m=lo, top_m=hi, method=_text(f.get("method"))), (float(c[0]), float(c[2]))


def _fit_front(o: RoomObject, front: LidarFront, at: tuple[float, float]) -> RoomObject:
    """상자 가로·세로·자리를 LiDAR 앞면에 맞춘다. 깊이는 RoomPlan 그대로 (앞면만 잰다)"""
    u, f = (math.cos(o.yaw_rad), math.sin(o.yaw_rad)), front_of(o.yaw_rad)
    dx, dz = at[0] - o.position[0], at[1] - o.position[2]
    along, out = dx * u[0] + dz * u[1], dx * f[0] + dz * f[1]
    if abs(along) > ALONG_MAX_M:
        return o
    push = out - o.bbox_m.d / 2 if out > 0 and abs(out - o.bbox_m.d / 2) <= OUT_MAX_M else 0.0
    bottom = 0.0 if o.position[1] - o.bbox_m.h / 2 <= ON_FLOOR_M else front.bottom_m
    h = front.top_m - bottom
    if h <= 0.05:
        return o
    return o.model_copy(update={
        "bbox_m": o.bbox_m.model_copy(update={"w": front.w_m, "h": round(h, 4)}),
        "position": (round(o.position[0] + u[0] * along + f[0] * push, 4), round(bottom + h / 2, 4),
                     round(o.position[2] + u[1] * along + f[1] * push, 4)),
    })


def attach(objects: Sequence[RoomObject], names: dict[str, str], side: dict) -> list[RoomObject]:
    """names: object_id → 변환기가 요소로 잡은 메시 이름. RoomPlan UUID와 룸스캔 값을 입힌 물체들"""
    table = side.get("usdzNames") if isinstance(side.get("usdzNames"), dict) else {}
    fronts, slots, counters, notes, estimated = {}, {}, {}, {}, {}
    for a in _list(side.get("appliances")):
        if isinstance(a, dict) and isinstance(uid := a.get("roomPlanID"), str):
            if a.get("sizeSource") == "lidarFront" and (fr := _front(a.get("front"))):
                fronts[uid] = fr
            if sl := _slot(a.get("slot")):
                slots[uid] = sl
    for c in _list(side.get("cabinets")):
        if isinstance(c, dict) and (uid := _uuid(c.get("id"))):
            info = c.get("info") if isinstance(c.get("info"), dict) else {}
            if (ch := _num(info.get("counterHeight"))) is not None:
                counters[uid] = ch
            if sl := _slot(c.get("slot")):
                slots.setdefault(uid, sl)
    for n in _list(side.get("unknowns")):
        if isinstance(n, dict) and (uid := _uuid(n.get("target"))) and (msg := _text(n.get("message"))) and (kind := _text(n.get("kind"))):
            notes.setdefault(uid, []).append(LidarNote(kind=kind, message=msg))
    for a in _list(side.get("adjustments")):
        if isinstance(a, dict) and a.get("source") == "estimated" and a.get("field") in FIELDS and isinstance(uid := a.get("id"), str):
            if a["field"] not in estimated.setdefault(uid, []):
                estimated[uid].append(a["field"])
    out = []
    for o in objects:
        uid = table.get(names.get(o.object_id, ""))
        if not isinstance(uid, str) or not uid:
            out.append(o)
            continue
        front = fronts.get(uid)
        if front:
            o = _fit_front(o, *front)
        lidar = ObjectLidar(front=front[0] if front else None, slot=slots.get(uid), counter_height_m=counters.get(uid),
                            unknowns=notes.get(uid, []), estimated=estimated.get(uid, []))
        out.append(o.model_copy(update={"roomplan_id": uid, "lidar": None if lidar == ObjectLidar() else lidar}))
    return out


def joined_groups(objects: Sequence[RoomObject], side: dict) -> list[JoinedGroup]:
    """정보 파일 joinedGroups를 이 집 물체 id로. 두 개 넘게 남는 묶음만"""
    ids = {o.roomplan_id: o.object_id for o in objects if o.roomplan_id}
    out = []
    for g in _list(side.get("joinedGroups")):
        if not isinstance(g, dict) or g.get("band") not in BANDS:
            continue
        members = list(dict.fromkeys(ids[u] for u in _list(g.get("ids")) if isinstance(u, str) and u in ids))
        if len(members) >= 2:
            out.append(JoinedGroup(band=g["band"], object_ids=members, top_m=_num(g.get("topAboveFloor"))))
    return out


def alignment(side: dict) -> str | None:
    a = side.get("alignment")
    return _text(a.get("verdict"))[:40] if isinstance(a, dict) and _text(a.get("verdict")) else None
