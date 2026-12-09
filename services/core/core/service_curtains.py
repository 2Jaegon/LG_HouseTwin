"""이중 커튼(속 시어 + 겉 웨이브) 1세트를 창에 단다. 창에만, 창마다 한 세트, 저장할 때마다 다시 계산.

판정·치수는 recommender.curtain이 계산하고, 여기서는 입력 확인·저장·다시 연결만 한다.
설계: docs/curtain-double-2026-12-09.design.md
"""
from __future__ import annotations

import copy
import json
import math
import secrets
from functools import lru_cache

from recommender.curtain import CurtainTargetError, frame_from_opening, frame_from_placement, solve
from recommender.pose import replaced_openings

from . import config
from .kitchen_area import near_or_in

PLACE_KEYS = {"model", "target", "mount", "outer_color", "replace", "dry_run"}
PATCH_KEYS = {"inner_open", "outer_open", "outer_color", "mount", "target", "dry_run"}
MOUNTS = ("ceiling", "wall_top")
MAX_CURTAINS = 20
NOT_WINDOW = "창문을 골라 주세요"


def _invalid(message):
    from .service import Invalid
    return Invalid(message)


@lru_cache(maxsize=1)
def curtain_specs() -> tuple:
    return tuple(json.loads(p.read_text(encoding="utf-8")) for p in sorted((config.ROOT / "data/curtains").glob("*.json")))


def _spec(key):
    spec = next((x for x in curtain_specs() if x["key"] == key), None)
    if spec is None:
        raise _invalid("모르는 커튼 모델이에요")
    return spec


def _target(t):
    if not isinstance(t, dict) or set(t) - {"kind", "id"} or t.get("kind") not in ("opening", "placement") \
            or not isinstance(t.get("id"), str) or not t["id"]:
        raise _invalid(NOT_WINDOW)
    return {"kind": t["kind"], "id": t["id"]}


def _openness(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 <= v <= 1:
        raise _invalid("열림 정도는 0~1 사이 숫자예요")
    return float(v)


class CurtainMixin:
    def curtain_models(self):
        return {"models": copy.deepcopy(list(curtain_specs()))}

    # ---------- 창 ----------
    @staticmethod
    def _gone_openings(scene, room):
        """화면에 없는 스캔 창: 숨긴 창, 허문 벽의 창, 새로 단 문·창·세운 벽이 차지한 창 (웹·3D와 같은 replaced_openings 규칙)"""
        hw = set(scene.get("hidden_walls") or [])
        return (set(scene.get("hidden_openings") or []) | {o.opening_id for o in room.openings if o.wall_id in hw}
                | replaced_openings(room, scene.get("placements") or []))

    def _curtain_frame(self, p, room, target):
        scene = p["scene_state"]
        hidden_walls = scene.get("hidden_walls") or []
        if target["kind"] == "opening":
            return frame_from_opening(room, target["id"], hidden_walls, self._gone_openings(scene, room), scene.get("placements") or [])
        pl = next((x for x in scene.get("placements") or [] if x.get("placement_id") == target["id"]), None)
        if pl is None:
            raise CurtainTargetError("window_missing", "연결한 창이 없어졌어요. 다시 연결해 주세요")
        return frame_from_placement(room, pl, hidden_walls, scene.get("placements") or [])

    def curtain_windows(self, pid):
        p = self.get_project(pid)
        room = self._standing(self._load_room(pid), p)
        on = {(c["target"]["kind"], c["target"]["id"]): c["curtain_id"] for c in p["scene_state"].get("curtains") or []}
        gone = self._gone_openings(p["scene_state"], room)
        rows = [{"kind": "opening", "id": o.opening_id, "label": f"창 {o.width_m:.1f} m", "width_mm": round(o.width_m * 1000),
                 "wall_id": o.wall_id, "curtain_id": on.get(("opening", o.opening_id))}
                for o in room.openings if o.type == "window" and o.opening_id not in gone]
        rows += [{"kind": "placement", "id": x["placement_id"], "label": f"직접 넣은 창 {x['size_m'][0]:.1f} m",
                  "width_mm": round(x["size_m"][0] * 1000), "wall_id": x.get("wall_id"),
                  "curtain_id": on.get(("placement", x["placement_id"]))}
                 for x in p["scene_state"].get("placements") or [] if x.get("sku") == "decor:window" and x.get("size_m")]
        return {"windows": rows}

    # ---------- 계산 ----------
    def _curtain_ceiling(self, p, room, xz):
        data = self._ceiling_data(p, room)
        for z in data.get("zones") or []:
            if z.get("kind") == "ceiling" and z.get("height_mm") and near_or_in(tuple(xz), z["polygon_m"], 1e-6):
                return {"mm": z["height_mm"], "ok": True, "confirmed": bool(z.get("confirmed")), "src": z.get("source") or "zone"}
        return dict(data["base"])

    def _solve_curtain(self, p, room, C):
        try:
            frame = self._curtain_frame(p, room, C["target"])
        except CurtainTargetError as e:
            C.update(geometry_state="relink", installation_state="unverified", open_limited=False, rail=None, panels=None,
                     drop_mm=None, coverage_open_mm=None,
                     issues=[{"code": "window_missing", "level": "no", "label": "연결한 창이 없어졌어요. 다시 연결해 주세요",
                              "detail": e.code}])
            return
        probe = (frame.center[0] + frame.n[0] * 0.1, frame.center[1] + frame.n[1] * 0.1)  # 벽 면 바로 앞 천장
        env = self._light_env(p, room)  # 가구·보·조명 상자와 문 열림 공간(스캔 문, 가전 문 앞)
        res = solve(_spec(C["model"]), frame, {"mount": C["mount"]}, self._curtain_ceiling(p, room, probe),
                    env["boxes"] + env.get("door_sweeps", []))
        C.update(res)

    def _sync_curtains(self, p):
        if not (p.get("scene_state") or {}).get("curtains") or not p.get("scan"):
            return
        room = self._load_room(p["project_id"])
        for C in p["scene_state"]["curtains"]:
            if C.get("model") and C.get("target"):
                self._solve_curtain(p, room, C)

    def _curtain_result(self, p, C, dry_run):
        if dry_run:
            return {"applied": False, "curtain": C, "scene_state": copy.deepcopy(p["scene_state"])}
        saved = self._save_project(p)
        fresh = next(x for x in saved["scene_state"]["curtains"] if x["curtain_id"] == C["curtain_id"])
        return {"applied": True, "curtain": fresh, "scene_state": copy.deepcopy(saved["scene_state"]), "project": saved}

    # ---------- 바꾸기 ----------
    def place_curtain(self, pid, body):
        if not isinstance(body, dict) or set(body) - PLACE_KEYS:
            raise _invalid("모르는 커튼 입력 항목이에요")
        spec = _spec(body.get("model"))
        target = _target(body.get("target"))
        mount = body.get("mount") or "ceiling"
        if mount not in MOUNTS:
            raise _invalid("레일은 천장형이나 벽 상단형만 골라 주세요")
        color = body.get("outer_color") or spec["default_color"]
        if color not in {c["id"] for c in spec["colors"]}:
            raise _invalid("이 커튼에 없는 색이에요")
        p = self.get_project(pid)
        room = self._load_room(pid)
        try:
            self._curtain_frame(p, room, target)
        except CurtainTargetError as e:
            raise _invalid(e.label) from None
        curtains = p["scene_state"].setdefault("curtains", [])
        old = next((c for c in curtains if c.get("target") == target), None)
        if old is not None and body.get("replace") is not True:
            return {"applied": False, "conflict": {"curtain_id": old["curtain_id"]}, "curtain": None,
                    "scene_state": copy.deepcopy(p["scene_state"])}
        if old is None and len(curtains) >= MAX_CURTAINS:
            raise _invalid("커튼은 20개까지 달 수 있어요")
        C = {"curtain_id": "ct_" + secrets.token_hex(5), "model": spec["key"], "target": target, "mount": mount,
             "inner_open": 0.0, "outer_open": 0.0, "outer_color": color}
        self._solve_curtain(p, room, C)
        p["scene_state"]["curtains"] = [c for c in curtains if c is not old] + [C]
        return self._curtain_result(p, C, body.get("dry_run") is True)

    def update_curtain(self, pid, cid, body):
        if not isinstance(body, dict) or set(body) - PATCH_KEYS:
            raise _invalid("모르는 커튼 입력 항목이에요")
        p = self.get_project(pid)
        C = next((c for c in p["scene_state"].get("curtains") or [] if c["curtain_id"] == cid), None)
        if C is None:
            raise _invalid("커튼을 찾을 수 없어요")
        spec = _spec(C["model"])
        for key in ("inner_open", "outer_open"):
            if key in body:
                C[key] = _openness(body[key])
        if "outer_color" in body:
            if body["outer_color"] not in {c["id"] for c in spec["colors"]}:
                raise _invalid("이 커튼에 없는 색이에요")
            C["outer_color"] = body["outer_color"]
        if "mount" in body:
            if body["mount"] not in MOUNTS:
                raise _invalid("레일은 천장형이나 벽 상단형만 골라 주세요")
            C["mount"] = body["mount"]
        room = self._load_room(pid)
        if "target" in body:
            target = _target(body["target"])
            try:
                self._curtain_frame(p, room, target)
            except CurtainTargetError as e:
                raise _invalid(e.label) from None
            if any(c is not C and c.get("target") == target for c in p["scene_state"]["curtains"]):
                raise _invalid("그 창에는 이미 커튼이 있어요. 그 커튼을 지우거나 바꿔 주세요")
            C["target"] = target
        self._solve_curtain(p, room, C)
        return self._curtain_result(p, C, body.get("dry_run") is True)

    def delete_curtain(self, pid, cid):
        p = self.get_project(pid)
        if not any(c["curtain_id"] == cid for c in p["scene_state"].get("curtains") or []):
            raise _invalid("커튼을 찾을 수 없어요")
        p["scene_state"]["curtains"] = [c for c in p["scene_state"]["curtains"] if c["curtain_id"] != cid]
        saved = self._save_project(p)
        return {"applied": True, "scene_state": copy.deepcopy(saved["scene_state"]), "project": saved}
