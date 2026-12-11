"""기존 문/트인 곳에 다는 문. 원본 벽/개구부와 가구 카탈로그는 바꾸지 않는다.

모든 저장/상태 변경에서 최신 공간으로 Python 판정한다. 브라우저가 보내는
limit는 예전 클라이언트 호환용 입력이며 설치 근거로 사용하거나 저장하지 않는다.
"""
from __future__ import annotations

import copy
import json
import math
import secrets
from functools import lru_cache

from . import config
from .door_fit import door_shapes, evaluate
from .models import Room

DOORS_JSON = config.ROOT / "data" / "doors" / "doors.json"
MAX_DOORS = 40
FACES, ENDS = ("left", "right"), ("start", "end")
POCKET_BY = ("technician", "customer", "floorplan", "builder")


@lru_cache(maxsize=1)
def door_catalog():
    return json.loads(DOORS_JSON.read_text(encoding="utf-8"))


def _err(message, missing=False):
    from .service import Invalid, NotFound
    return (NotFound if missing else Invalid)(message)


def _now():
    from .service import now
    return now()


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


class DoorMixin:
    def door_models(self):
        return copy.deepcopy(door_catalog())

    @staticmethod
    def _door_model(door_id):
        model = next((m for m in door_catalog()["models"] if m["id"] == door_id), None)
        if model is None:
            raise _err("모르는 문 모델이에요")
        return model

    @staticmethod
    def _doors(p):
        return p["scene_state"].setdefault("doors", [])

    @staticmethod
    def _pocket_clean(pocket):
        if not pocket:
            return None
        allowed = {"confirmed", "length_mm", "depth_mm", "structure_ok", "services_ok", "by", "evidence"}
        if not isinstance(pocket, dict) or set(pocket) - allowed:
            raise _err("모르는 포켓 확인 항목이에요")
        clean = {}
        for key, low, high in (("length_mm", 100, 6000), ("depth_mm", 10, 400)):
            v = pocket.get(key)
            if v is not None and (not _number(v) or not low <= v <= high):
                raise _err("포켓 길이·안쪽 폭은 유효한 mm 숫자로 입력해 주세요")
            clean[key] = round(v, 1) if v is not None else None
        for key in ("structure_ok", "services_ok"):
            v = pocket.get(key, False)
            if not isinstance(v, bool):
                raise _err("포켓 구조·설비 확인은 확인 여부로 입력해 주세요")
            clean[key] = v
        by = pocket.get("by")
        if by is not None and by not in POCKET_BY:
            raise _err("포켓을 확인한 사람을 선택해 주세요")
        clean["by"] = by
        evidence = pocket.get("evidence")
        if evidence is not None and not isinstance(evidence, str):
            raise _err("포켓 확인 근거를 글로 입력해 주세요")
        clean["evidence"] = (evidence or "").strip()[:800] or None
        clean["confirmed"] = bool(clean["length_mm"] and clean["depth_mm"] and clean["structure_ok"] and clean["services_ok"] and by and clean["evidence"])
        return clean

    def _door_room(self, p, room=None):
        """저장 대기 중인 object_poses/site_measures도 반영. DB의 옛 상태로 판정하지 않는다."""
        if room is None:
            path = self.root / p["scan"]["room_json"]
            room = Room.model_validate_json(path.read_text(encoding="utf-8"))
        room = self._with_sites(room, p)
        poses = p["scene_state"].get("object_poses") or {}
        return room.model_copy(update={"objects": [o.posed(poses.get(o.object_id)) for o in room.objects]})

    def _door_scene(self, p, room, skip_id=None):
        ss = p["scene_state"]
        ceiling = self._ceiling_data(p, room)
        base = (ceiling.get("base") or {}).get("mm")
        visible = [d for d in self._doors(p) if d.get("opening_id") not in (ss.get("hidden_openings") or [])
                   and d.get("wall_id") not in (ss.get("hidden_walls") or [])]
        return {"placements": ss.get("placements") or [],
                "hidden": [*(ss.get("hidden_objects") or []), *(ss.get("hidden_walls") or [])],
                "hiddenOpenings": ss.get("hidden_openings") or [],
                "ceiling": {"height_m": base / 1000 if base else None,
                            "zones": [{**z, "height_m": z["height_mm"] / 1000} for z in ceiling.get("zones") or [] if z.get("height_mm")]},
                "doorShapes": door_shapes(visible, door_catalog()["models"], room.model_dump(), skip_id)}

    def _solve_door(self, p, d, room):
        model = self._door_model(d["door_id"])
        return evaluate(model, d, room.model_dump(), self._door_scene(p, room, d.get("install_id")))

    @staticmethod
    def _door_limit(result):
        hit = result.get("hit")
        return {"value": result["limit"], "unit": result["unit"], "design": result["design"], "status": result["status"],
                "blocked_by": f"{hit['part']} · {hit['label']} ({hit['id']})" if hit else None,
                "hit": copy.deepcopy(hit), "clear_mm": result["clear"], "basis": result["basis"],
                "rail_length_mm": result.get("railLen")}

    def _update_door(self, p, d, room):
        old = copy.deepcopy(d)
        op = next((o for o in room.openings if o.opening_id == d.get("opening_id")), None)
        ss = p["scene_state"]
        if op is None or op.type not in ("door", "opening"):
            d.update(status="orphaned", limit=None, hold_reason="원래 개구부가 없거나 창으로 바뀌었어요. 다른 개구부에는 붙이지 않아요.")
            return d != old
        if op.opening_id in (ss.get("hidden_openings") or []) or op.wall_id in (ss.get("hidden_walls") or []):
            d.update(status="hidden", limit=None, hold_reason="개구부 또는 벽이 숨겨져 문도 숨겼어요")
            return d != old
        d["wall_id"] = op.wall_id
        model = self._door_model(d["door_id"])
        if d["operation"] == "pocket":
            d["pocket"] = self._pocket_clean(d.get("pocket"))
        result = self._solve_door(p, d, room)
        if result["status"] == "invalid":
            d.update(status="invalid", limit=None, hold_reason=result["reason"], state={"value": 0, "unit": result["unit"]})
            return d != old
        needs_evidence = not (model.get("operation_confirmed") or {}).get(d["operation"])
        if needs_evidence and not d.get("operation_evidence"):
            d.update(status="hold", limit=None, hold_reason="포켓 공간 확인 필요" if d["operation"] == "pocket" else "작동 방식 확인 근거 필요",
                     state={"value": 0, "unit": "mm" if d["operation"] != "swing" else "deg"})
            return d != old
        d["notes"], d["warnings"] = result.get("notes", []), result.get("warns", [])
        if result["status"] in ("hold", "invalid"):
            d.update(status=result["status"], limit=None, hold_reason=result["reason"], state={"value": 0, "unit": result["unit"]})
        else:
            requested = float((d.get("state") or {}).get("value") or 0)
            value = min(max(0, requested), result["limit"])
            d.update(status="installed", leaf_mm=result["leaf_mm"], limit=self._door_limit(result), state={"value": round(value, 1), "unit": result["unit"]})
            d.pop("hold_reason", None)
            if value < requested - 1e-6:
                d["adjustment_reason"] = ("개구부 또는 주변 가구 조건이 바뀌어 "
                                          f"열림 {requested:g}{result['unit']}를 가능한 {value:g}{result['unit']}로 줄였어요")
        return d != old

    def _sync_doors(self, p, room=None):
        """모든 가구 이동/회전/삭제·벽 편집·저장 복원 경로의 공통 저장 훅."""
        if not (p.get("scene_state") or {}).get("doors") or not p.get("scan"):
            return False
        room = self._door_room(p, room)
        changed = False
        # 고정 순서에서 다른 문의 현재 상태도 장애물로 검사한다. 클램핑은 줄이기만 한다.
        for d in self._doors(p):
            if self._update_door(p, d, room):
                d["updated_at"] = _now()
                changed = True
        return changed

    @staticmethod
    def _find_door(p, install_id):
        d = next((d for d in p["scene_state"].get("doors") or [] if d["install_id"] == install_id), None)
        if d is None:
            raise _err("문을 찾을 수 없어요", True)
        return d

    def put_door(self, pid, opening_id, door_id, face, operation, open_to=None, hinge=None,
                 pocket=None, limit=None, state=None, dry_run=False, operation_evidence=None):
        p = self.get_project(pid)
        room = self._door_room(p, self._load_room(pid))
        op = next((o for o in room.openings if o.opening_id == opening_id), None)
        if op is None:
            raise _err("개구부를 찾을 수 없어요", True)
        if op.type not in ("door", "opening"):
            raise _err("문은 기존 문·트인 곳에만 달 수 있어요. 창 자리는 안 돼요")
        if opening_id in (p["scene_state"].get("hidden_openings") or []) or op.wall_id in (p["scene_state"].get("hidden_walls") or []):
            raise _err("숨긴 벽·개구부에는 문을 달 수 없어요")
        if not op.wall_id or not any(w.wall_id == op.wall_id for w in room.walls):
            raise _err("개구부가 걸린 벽을 찾을 수 없어요")
        model = self._door_model(door_id)
        if operation not in model["operations"] or face not in FACES:
            raise _err("문 모델의 작동 방식과 설치 면을 확인해 주세요")
        if operation == "swing":
            if hinge not in ENDS:
                raise _err("경첩이 달리는 쪽을 선택해 주세요")
            open_to = None
        else:
            if open_to not in ENDS:
                raise _err("문이 열리는 쪽을 선택해 주세요")
            hinge = None
        if operation_evidence is not None and not isinstance(operation_evidence, str):
            raise _err("작동 방식 확인 근거를 글로 입력해 주세요")
        evidence = (operation_evidence or "").strip()[:800] or None
        confirmed = (model.get("operation_confirmed") or {}).get(operation)
        if not confirmed and not evidence and operation != "pocket":
            raise _err("이 모델의 작동 방식을 확인한 근거를 입력해 주세요")
        value = (state or {}).get("value", 0)
        if not _number(value) or value < 0:
            raise _err("열림 상태는 0 이상의 유한한 숫자여야 해요")
        doors = self._doors(p)
        prev = next((d for d in doors if d["opening_id"] == opening_id), None)
        if prev is None and len(doors) >= MAX_DOORS:
            raise _err(f"문은 {MAX_DOORS}개까지 달 수 있어요")
        d = {"install_id": prev["install_id"] if prev else "door_" + secrets.token_hex(4), "door_id": door_id,
             "opening_id": opening_id, "wall_id": op.wall_id, "face": face, "operation": operation,
             "operation_source": confirmed or "user_selected", "operation_evidence": evidence,
             "open_to": open_to, "hinge": hinge, "pocket": self._pocket_clean(pocket) if operation == "pocket" else None,
             "state": {"value": value, "unit": "deg" if operation == "swing" else "mm"}, "status": "installed", "updated_at": _now()}
        self._update_door(p, d, room)
        if d["status"] == "invalid":
            raise _err(d["hold_reason"])
        if dry_run:
            return {"applied": False, "door": d}
        p["scene_state"]["doors"] = [x for x in doors if x["opening_id"] != opening_id] + [d]
        saved = self._save_project(p)
        return {"applied": True, "door": self._find_door(saved, d["install_id"]), "project": saved}

    def set_door_state(self, pid, install_id, value, limit=None):
        if not _number(value) or value < 0:
            raise _err("열림 상태는 0 이상의 유한한 숫자여야 해요")
        p = self.get_project(pid)
        d = self._find_door(p, install_id)
        self._sync_doors(p)
        if d["status"] != "installed":
            raise _err("설치 보류·숨김·개구부 미확인 상태의 문은 열 수 없어요")
        d["state"]["value"] = value
        d.pop("adjustment_reason", None)
        d["updated_at"] = _now()
        saved = self._save_project(p)
        return {"door": self._find_door(saved, install_id), "project": saved}

    def delete_door(self, pid, install_id):
        p = self.get_project(pid)
        self._find_door(p, install_id)
        p["scene_state"]["doors"] = [d for d in self._doors(p) if d["install_id"] != install_id]
        return self._save_project(p)
