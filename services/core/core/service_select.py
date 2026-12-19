"""드래그로 고른 여러 개를 한 묶음으로 옮기기·돌리기·지우기 (docs/specs/collide.md '선택 묶음 편집').

화면의 Ctrl+클릭·드래그 선택(임시 묶음)이 쓴다. 저장형 그룹(scene_state.groups)은 만들지 않는다.
- 옮기기·돌리기: 고른 것(+ 같이 따라가는 장 속 가전·위에 올린 것·같이 놓은 하부장)을 같은 만큼.
  구성원끼리는 서로 막지 않고(식탁 밑 의자 그대로), 바깥 물체·벽·바닥 경계는 끝 자리와 가는 길 모두 본다.
  하나라도 막히면 아무것도 바꾸지 않는다 (그룹 이동처럼 닿은 자리에서 멈추지도 않는다). 막은 것과 이유를 돌려준다.
  문 앞을 막게 되는 자리(door_blocked no_fit)도 막는다 (화면 한 개 옮기기와 같은 규칙). 설치 조건 '확인 필요'는 막지 않고 warnings로.
- 지우기: 놓은 것은 기존 빼기(_drop_placement)로, 스캔 가구는 숨기기로 (스캔 원본은 그대로). dry_run이면 대상과 같이 바뀌는 것만.
- restore: 되돌리기·다시 하기. 적어 둔 자리로 길 검사 없이 한 번에 (원래 있던 자리다).
저장은 끝에 한 번만: 막히거나 중간에 실패하면 아무것도 저장하지 않는다.
"""
from __future__ import annotations

import copy
import math

from recommender.collide import _corners, _object, body, floors_from, sweep, tucks, turn_sweep

from .decor import is_decor

REASON = {"wall": "벽에 걸려요", "boundary": "도면 바깥으로 나가요"}
WARN_VERDICTS = {"conditional", "no_fit", "unknown"}


class SelectionMixin:
    SEL_MAX = 60

    # ---- 고를 수 있는지 ----
    def _sel_units(self, room, p, ids, objects):
        """고른 것을 검사하고 정리한다. 장 속 가전은 그 장으로 바꾼다. 못 고르는 것이 있으면 Invalid (이유 포함)."""
        from .service import Invalid, NotFound
        ss = p["scene_state"]
        pls = {x["placement_id"]: x for x in ss["placements"]}
        locked, hidden = set(ss.get("locked") or []), set(ss.get("hidden_objects") or [])
        known = {o.object_id for o in room.objects}
        if len(ids) + len(objects) > self.SEL_MAX:
            raise Invalid(f"한 번에 {self.SEL_MAX}개까지 고를 수 있어요")
        chosen, out = set(ids), []
        for i in dict.fromkeys(ids):
            x = pls.get(i)
            if x is None:
                raise NotFound(f"없는 가구: {i}")
            if x.get("in_cab") and x["in_cab"] in pls:  # 장 속 가전은 장과 한 묶음
                i, x = x["in_cab"], pls[x["in_cab"]]
            label = self._thing(room, p, i)["label"]
            why = self._sel_refuse(p, x, chosen)
            if why:
                raise Invalid(f"{label}: {why}")
            if i in locked:
                raise Invalid(f"{label}: 고정한 물건이에요. 고정을 풀어야 같이 옮길 수 있어요")
            if i not in out:
                out.append(i)
        objs = []
        for o in dict.fromkeys(objects):
            if o not in known:
                raise NotFound(f"가구 없음: {o}")
            if o in hidden:
                raise Invalid("치운 가구는 고를 수 없어요")
            if o in locked:
                raise Invalid("고정한 가구예요. 고정을 풀어야 같이 옮길 수 있어요")
            objs.append(o)
        if not out and not objs:
            raise Invalid("고른 것이 없어요")
        return out, objs

    def _sel_refuse(self, p, x, chosen: set) -> str | None:
        """따로 옮기면 연결이 끊기거나 이 편집이 다루지 않는 것 (화면 boxselect.refuseReason과 같은 규칙)."""
        sku = x.get("sku") or ""
        if sku in self.FLOOR_STRUCTURES or sku in ("decor:wall", "decor:partition"):
            return "벽·기둥은 여러 개 편집에서 빠져요"
        if (x.get("cab") or {}).get("run"):
            return "벽면 맞춤가구 세트는 세트 편집에서 옮겨 주세요"
        if x.get("zone_id"):
            return "주방 영역에 넣은 제품은 영역에서 바꿔 주세요"
        if (x.get("hung") and not x.get("cab")) or x.get("float"):  # 상부장은 여러 개 골라 줄을 맞춘다 (지예 12-19)
            return "벽에 걸거나 매단 물건은 하나씩 옮겨 주세요"
        if x.get("stack_on") or self._laundry_linked(p, x["placement_id"]):
            return "적층 세탁·건조기는 하나씩 옮겨 주세요"
        if x.get("on") and x["on"] not in chosen:
            return "위에 올린 물건은 아래 가구와 같이 골라 주세요"
        return None

    # ---- 모양 ----
    def _sel_members(self, room, p, ids, objects):
        """같이 움직이는 것: 놓은 것(따라가는 것 포함), 스캔 가구, 그 상자들."""
        together = self._moving_members(p, ids) if ids else []
        objs = [o for o in room.objects if o.object_id in set(objects)]
        bodies = [body(x) for x in together if x.get("sku") not in self.FLOOR_STRUCTURES] + [_object(o.model_dump()) for o in objs]
        return together, objs, bodies

    @staticmethod
    def _sel_pivot(bodies) -> list[float]:
        """고른 것 전체 바닥 외곽(돌린 사각형 꼭짓점)을 감싸는 사각형의 가운데 (화면 boxselect.pivotOf와 같다)."""
        pts = [q for m in bodies for q in _corners(m)]
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        return [(min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2]

    def _sel_blocked(self, room, p, together, objs, bodies, delta=None, angle=None, pivot=None):
        """구성원마다 처음 막은 것. 한 묶음으로 같이 움직이니 각자 따로 봐도 같다 (구성원끼리는 안 막는다)."""
        floors = floors_from(room)
        cat = {o.object_id: o.category for o in room.objects}
        movers = {x["placement_id"] for x in together}
        chosen = {o.object_id for o in objs}
        base = [o for o in self._obstacles(room, p, list(movers)) if o["id"] not in chosen]
        out = []
        for m in bodies:
            mc = cat.get(m["id"])
            obs = [o for o in base if not (mc and tucks(mc, cat.get(o["id"])))]  # 식탁·의자는 서로 지나간다 (스캔 가구 규칙)
            if delta is not None:
                hit = sweep([m], delta, obs, floors=floors)["hit"]
            else:
                hits = turn_sweep([m], pivot, angle, obs, floors=floors)["hits"]
                hit = hits[0]["hit"] if hits else None
            if hit:
                thing = self._thing(room, p, hit)
                out.append({**self._thing(room, p, m["id"]), "hit": thing,
                            "reason": REASON.get(thing["kind"]) or f"{thing['label']}에 걸려요"})
        return out

    # ---- 바꾸기 ----
    @staticmethod
    def _sel_before(p, together, objs) -> dict:
        poses = p["scene_state"].get("object_poses") or {}
        return {"placements": {x["placement_id"]: {"center_xz": list(x["center_xz"]), "yaw_rad": x["yaw_rad"]} for x in together},
                "objects": {o.object_id: copy.deepcopy(poses.get(o.object_id)) for o in objs}}

    @staticmethod
    def _sel_apply(p, together_ids, objs, delta=None, angle=None, pivot=None) -> None:
        c, s = (math.cos(angle), math.sin(angle)) if angle is not None else (1.0, 0.0)
        turn = angle or 0.0

        def place(xz):
            if delta is not None:
                return [xz[0] + delta[0], xz[1] + delta[1]]
            dx, dy = xz[0] - pivot[0], xz[1] - pivot[1]
            return [pivot[0] + dx * c - dy * s, pivot[1] + dx * s + dy * c]
        for x in p["scene_state"]["placements"]:
            if x["placement_id"] in together_ids:
                x["center_xz"] = place(x["center_xz"])
                x["yaw_rad"] = x["yaw_rad"] + turn
                x["wall_id"] = None  # 붙어 있던 벽에서 떨어졌을 수 있다
        poses = p["scene_state"].setdefault("object_poses", {})
        for o in objs:
            old = poses.get(o.object_id) or {}
            poses[o.object_id] = {"center_xz": place([o.position[0], o.position[2]]), "yaw_rad": float(o.yaw_rad or 0.0) + turn,
                                  **({"size_m": old["size_m"]} if old.get("size_m") else {})}

    def _sel_door_and_warn(self, room, p_old, p_new, ids):
        """새로 문 앞을 막는 것(막음)과 설치 조건이 '확인 필요'로 바뀐 것(알림, 막지 않음)."""
        old = {x["placement_id"]: x for x in p_old["scene_state"]["placements"]}
        shut = lambda y: any(r.get("code") == "door_blocked" and r.get("verdict") == "no_fit" for r in y.get("reasons") or [])  # noqa: E731
        blocked, warns = [], []
        for x in p_new["scene_state"]["placements"]:
            if x["placement_id"] not in ids:
                continue
            was = old.get(x["placement_id"]) or {}
            if shut(x) and not shut(was):
                blocked.append({**self._thing(room, p_new, x["placement_id"]), "hit": {"id": None, "kind": "door", "label": "문"},
                                "reason": "여기 두면 문을 열 수 없어요"})
            elif not is_decor(x.get("sku")) and x.get("verdict") in WARN_VERDICTS and x.get("verdict") != was.get("verdict"):
                warns.append({**self._thing(room, p_new, x["placement_id"]), "reason": "설치 조건 확인 필요"})
        return blocked, warns

    def edit_selection(self, pid: str, op: str, ids=(), objects=(), delta_xz=None, turn_rad=None, poses=None, dry_run: bool = False) -> dict:
        from .service import Invalid
        if op == "restore":
            return self._sel_restore(pid, poses or {})
        room, p = self.get_room(pid), self.get_project(pid)
        ids, objects = self._sel_units(room, p, list(ids or []), list(objects or []))
        if op == "remove":
            return self._sel_remove(pid, room, p, ids, objects, dry_run)
        if op == "move":
            if not delta_xz or len(delta_xz) != 2:
                raise Invalid("delta_xz [x, y]가 필요해요")
            delta, angle = (float(delta_xz[0]), float(delta_xz[1])), None
        elif op == "turn":
            if turn_rad is None:
                raise Invalid("turn_rad가 필요해요")
            if any(self._find_placement(p, i).get("hung") for i in ids):
                raise Invalid("벽에 건 장은 같이 돌릴 수 없어요. 벽에 건 장을 빼고 돌려 주세요")
            delta, angle = None, float(turn_rad)
        else:
            raise Invalid(f"모르는 op: {op}")
        together, objs, bodies = self._sel_members(room, p, ids, objects)
        moved = {x["placement_id"] for x in together}
        pivot = self._sel_pivot(bodies)
        blocked = self._sel_blocked(room, p, together, objs, bodies, delta=delta, angle=angle, pivot=pivot)
        before = self._sel_before(p, together, objs)
        warnings = []
        if not blocked and moved:  # 문 앞 막기·설치 조건은 옮긴 모습을 다시 판정해서 본다 (저장하지 않는 사본)
            trial = copy.deepcopy(p)
            self._sel_apply(trial, moved, objs, delta, angle, pivot)
            self._rejudge_all(room, trial)
            more, warnings = self._sel_door_and_warn(room, p, trial, moved)
            blocked += more
        head = {"ok": not blocked, "blocked": blocked, "warnings": warnings, "pivot": pivot, "before": before}
        if blocked or dry_run:
            return {**head, "applied": False}
        self._sel_apply(p, moved, objs, delta, angle, pivot)
        self._save_project(p)
        self._rejudge_all(self.get_room(pid), p)  # 옮긴 스캔 가구 자리까지 반영한 집으로 다시 판정
        self._save_project(p)
        return {**self._rebuild(pid), **head, "applied": True}

    def _sel_remove(self, pid, room, p, ids, objects, dry_run):
        ss = p["scene_state"]
        targets = [self._thing(room, p, i) for i in ids] + [self._thing(room, p, o) for o in objects]
        gone = set(ids)
        affected = []
        for y in ss["placements"]:
            yid = y["placement_id"]
            if yid in gone:
                continue
            if y.get("host_of") in gone or (y.get("in_cab") in gone and y.get("cab_made", True)):
                affected.append({**self._thing(room, p, yid), "how": "같이 빠져요"})
            elif y.get("in_cab") in gone:
                affected.append({**self._thing(room, p, yid), "how": "장에서 꺼내 처음 자리로 돌아가요"})
            elif y.get("on") in gone:
                affected.append({**self._thing(room, p, yid), "how": "바닥으로 내려와요 (받치던 가구가 빠져요)"})
        hosts = gone | set(objects)
        for L in ss.get("ceiling_lights") or []:
            if L.get("table_id") in hosts or L.get("support_id") in hosts:
                affected.append({"id": L.get("light_id"), "kind": "light", "label": "식탁 위 조명", "how": "연결한 식탁이 없어져요"})
        if dry_run:
            return {"ok": True, "applied": False, "targets": targets, "affected": affected}
        for i in ids:
            if any(x["placement_id"] == i for x in ss["placements"]):  # 장과 같이 이미 빠졌을 수 있다
                self._drop_placement(p, i)
        hs = self._hidden(p)
        hs.extend(o for o in objects if o not in hs)
        self._tidy_groups(p)
        self._rejudge_all(room, p)
        self._save_project(p)
        return {**self._rebuild(pid), "ok": True, "applied": True, "targets": targets, "affected": affected,
                "removed": {"placements": ids, "objects": objects}}

    def _sel_restore(self, pid: str, poses: dict) -> dict:
        """적어 둔 자리로 한 번에 (되돌리기·다시 하기). 그사이 없어진 것은 건너뛴다. 돌려주는 before는 반대로 갈 자리."""
        from .service import Invalid
        room, p = self.get_room(pid), self.get_project(pid)
        ss = p["scene_state"]
        pls = {x["placement_id"]: x for x in ss["placements"]}
        known = {o.object_id for o in room.objects}
        want_p, want_o = poses.get("placements") or {}, poses.get("objects") or {}
        if not want_p and not want_o:
            raise Invalid("되돌릴 자리가 없어요")
        back = {"placements": {}, "objects": {}}
        for i, q in want_p.items():
            x = pls.get(i)
            if x is None:
                continue
            back["placements"][i] = {"center_xz": list(x["center_xz"]), "yaw_rad": x["yaw_rad"]}
            x["center_xz"], x["yaw_rad"], x["wall_id"] = [float(q["center_xz"][0]), float(q["center_xz"][1])], float(q["yaw_rad"]), None
        op = ss.setdefault("object_poses", {})
        for o, q in want_o.items():
            if o not in known:
                continue
            back["objects"][o] = copy.deepcopy(op.get(o))
            if q is None:
                op.pop(o, None)
            else:
                op[o] = {"center_xz": [float(q["center_xz"][0]), float(q["center_xz"][1])], "yaw_rad": float(q["yaw_rad"]),
                         **({"size_m": q["size_m"]} if q.get("size_m") else {})}
        self._save_project(p)
        self._rejudge_all(self.get_room(pid), p)
        self._save_project(p)
        return {**self._rebuild(pid), "ok": True, "applied": True, "before": back}
