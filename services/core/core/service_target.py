"""집 안 요소의 해시번호(core/objhash)와 하우니 '#번호' 고치기.

- elements: 놓은 제품·장·꾸미기 가구, 스캔 가구, 문·창, 벽, 영역, 조명, 커튼, 세트, 가진 가전마다 번호.
- '#번호 + 말': 번호를 실제 id로 풀어 그 대상만 고친다. 놓은 것은 지우기·옮기기·돌리기, 스캔 가구는 치우기·옮기기·돌리기,
  세트(붙이기로 만든 장 등)는 통째로 지우기·옮기기.
  벽(또는 문·창이 달린 벽, 벽 앞 가구가 기댄 벽)에 맞춤장을 말하면 하우니가 그 벽에 짤 맞춤장을 묻고 계산한다(service_cabagent).
  aim: {번호: 누른 점} 포인터로 누른 쪽 (벽 양쪽이 다 공간이면 누른 쪽에 짠다).
  나머지(벽·문·창·영역 등)는 무엇인지만 알려 준다 (말로 고치기는 그 화면에서).
- 놓은 것을 바꾸면 되돌리기 목록(asm_history)에 쌓아 한 번에 되돌린다.
"""
from __future__ import annotations

import copy
import math
import re

from .ai_target import read_target
from .objhash import TOKEN, fnv1a, resolve, shorten, tokens
from .service_groups import OBJECT_KO

KIND_KO = {"placement": "놓은 것", "object": "스캔 가구", "opening": "문·창", "wall": "벽", "zone": "영역", "light": "조명",
           "curtain": "커튼", "group": "세트", "owned": "가진 가전"}
OPENING_KO = {"door": "문", "window": "창", "opening": "트인 곳"}
EDITABLE = ("placement", "object", "group")
BEHIND_M = 0.5  # 맞춤장: 가구 뒷면과 등 뒤 벽 사이가 이 안이면 그 벽에 기댄 것
CLEAR_SCENE = re.compile(
    r"(?:(?:이 집에|집에|현재|지금|기존)\s*)*"
    r"(?:(?:올라와|놓여|배치돼|배치되어)\s*)?(?:있는\s*)?"
    r"(?P<all_before>모든\s*)?"
    r"(?:가구\s*(?:와|랑|하고|및|[·,])\s*가전|가전\s*(?:과|이랑|랑|하고|및|[·,])\s*가구)"
    r"(?:제품)?(?:을|를)?\s*(?P<all_after>다|모두|전부|싹)?\s*"
    r"(?:제거해|삭제해|없애|치워|지워|빼|비워)\s*(?:줘|주세요|줄래|주라)?[.!?]*"
)


class TargetMixin:
    target_reader = staticmethod(read_target)  # (text, targets) -> (TargetEdit, engine). 테스트에서 바꿔 끼운다

    def elements(self, pid: str) -> list[dict]:
        """[{kind, id, label, hash}] 이 집에서 번호를 붙이는 모든 요소"""
        room, p = self.get_room(pid), self.get_project(pid)
        ss = p["scene_state"]
        rows = [("placement", x["placement_id"], self._target_label(room, p, x)) for x in ss["placements"]]
        rows += [("object", o.object_id, OBJECT_KO.get(o.category, "기존 가구")) for o in room.objects]
        rows += [("opening", o.opening_id, OPENING_KO.get(o.type, "문·창")) for o in room.openings]
        rows += [("wall", w.wall_id, f"벽 {i}") for i, w in enumerate(room.walls, 1)]  # 맞춤가구 편집기의 벽 번호와 같게
        rows += [("zone", z["zone_id"], z.get("name") or z["purpose"]) for z in self.list_zones(pid)]
        rows += [("light", x["light_id"], "조명") for x in ss.get("ceiling_lights") or []]
        rows += [("curtain", x["curtain_id"], "커튼") for x in ss.get("curtains") or []]
        cabs = {x["placement_id"] for x in ss["placements"] if x.get("cab")}
        rows += [("group", g["group_id"], f"{'맞춤장' if cabs.issuperset(g['ids']) else '가구'} {len(g['ids'])}개") for g in ss.get("groups") or []]
        rows += [("owned", o["id"], "가진 가전") for o in self._home(p).get("owned") or []]
        short = shorten({(k, i): fnv1a(f"{k}:{i}") for k, i, _ in rows})
        return [{"kind": k, "id": i, "label": lab, "hash": short[(k, i)]} for k, i, lab in rows]

    def _target_label(self, room, p: dict, x: dict) -> str:
        cab = x.get("cab")
        if cab:
            from recommender.cabinet import KINDS
            return (KINDS.get(cab.get("kind")) or {}).get("label") or "맞춤장"
        return self._thing(room, p, x["placement_id"])["label"]

    def _clear_scene_turn(self, pid: str, prompt: str, confirmed_version: int | None) -> dict | None:
        """메인 채팅의 전체 치우기. 확인한 장면에서만 한 번에 적용한다."""
        match = CLEAR_SCENE.fullmatch(prompt)
        if not match or not (match["all_before"] or match["all_after"]):
            return None
        return self._clear_current_scene(pid, confirmed_version=confirmed_version)

    def _clear_current_scene(self, pid, *, confirmed_version=None, expected_version=None, main=False,
                             scope="both", zone_id=None):
        from .accounts import Conflict
        from .hauni_scoped_furniture import locked_ids, validate_survivors

        room, before = self.get_room(pid), self.get_project(pid)
        version = before["version"]
        if expected_version is not None and version != expected_version:
            raise Conflict("그 사이 집이 바뀌었어요. 대상을 다시 확인해 주세요")
        state = before["scene_state"]
        owned_ids = set()
        owned_count = 0
        if main:
            from .hauni_main_scene import clear_targets

            rows = clear_targets(self, room, before, scope, zone_id)
            ids = {r["id"] for r in rows if r["kind"] == "placement"}
            objects = [r["id"] for r in rows if r["kind"] == "object"]
            owned_ids = {r["id"] for r in rows if r["kind"] == "owned"}
            owned_count = sum(r["kind"] == "owned" and not r["represents_selected_item"] for r in rows)
            locks = locked_ids(state, keep_owned=scope == "furniture")
            locks.update(cab["placement_id"] for run in (state.get("kitchen_assembly") or {}).get("runs", [])
                         for cab in run.get("cabinets", []) if cab.get("locked") and cab.get("placement_id"))
        else:
            structures = self.FLOOR_STRUCTURES | {"decor:partition"}
            ids = {x["placement_id"] for x in state["placements"] if x.get("sku") not in structures}
            hidden = set(state.get("hidden_objects") or [])
            fixtures = {"stairs", "fireplace", "toilet", "bathtub"}
            objects = [o.object_id for o in room.objects if o.object_id not in hidden and o.category not in fixtures]
            locks = set(state.get("locked") or [])
        count = len(ids) + len(objects) + owned_count
        if not count:
            return {"type": "message", "message": "선택한 범위에 치울 물건이 없어요."
                    if main else "3D 화면에 치울 가구와 가전이 없어요."}
        if (ids | set(objects) | owned_ids) & locks:
            return {"type": "message", "message": "잠긴 물건이 있어요. 잠금을 풀고 다시 요청해 주세요."
                    if main else "고정한 가구나 가전이 있어요. 고정을 풀고 다시 요청해 주세요."}

        if main:
            from .hauni_scoped_furniture import DEPENDENT

            if any(owned["id"] not in owned_ids and (
                    owned.get("placement_id") in ids or owned.get("object_id") in objects
                    or (owned.get("place") or {}).get("host_id") in ids)
                   for owned in self._home(before)["owned"]):
                return {"type": "message", "message": "가진 가전과 연결된 항목이 있어요. 가전 연결 상태를 먼저 확인해 주세요."}
            hosts = ids | set(objects)
            guarded = DEPENDENT if scope != "appliances" else tuple(k for k in DEPENDENT if k != "host_of")
            if any(any(row.get(key) in hosts for key in guarded)
                   and row["placement_id"] not in ids for row in state["placements"]):
                return {"type": "message", "message": "함께 남을 물건이 연결돼 있어요. 연결 상태를 먼저 확인해 주세요."}
        label = "가구와 가전"
        if main:
            kinds = [] if scope == "appliances" else ["가구"]
            if scope in {"appliances", "both"}:
                kinds.append("가전")
            elif any(r["appliance"] for r in rows):
                kinds.append("장에 연결된 가전")
            if any(r.get("fixed_structure") for r in rows):
                kinds.append("고정 구조물")
            label = "·".join(kinds)
        if confirmed_version != version:
            prefix = "그 사이 집이 바뀌었어요. " if confirmed_version is not None else ""
            area = "현재 3D"
            if zone_id:
                area = self.get_zone(pid, zone_id).get("name") or "선택 영역"
            proposal = {"type": "scene_clear", "version": version,
                        "message": f"{prefix}{area}의 {label} {count}개를 치울까요? "
                                   f"{'도면의 ' if main else ''}벽·문·창은 그대로예요."}
            if main:
                proposal["target_ids"] = [(r["kind"], r["id"]) for r in rows if not r.get("represents_selected_item")]
            if owned_ids:
                proposal["message"] += " 보유 가전의 등록 정보는 그대로예요."
            return proposal

        if main:
            after = self._space_cleared(before, rows)
        else:
            after = copy.deepcopy(before)
            after["scene_state"]["placements"] = [x for x in state["placements"] if x["placement_id"] not in ids]
            self._hidden(after).extend(objects)
            self._tidy_groups(after)
        cleared = after["scene_state"]
        if scope == "appliances":
            for row in cleared["placements"]:
                if row.get("host_of") in ids:
                    row.pop("host_of")
        if owned_ids:
            for owned in cleared["home"]["owned"]:
                if owned["id"] in owned_ids:
                    owned["place"] = None
                    owned.pop("placement_id", None)
                    owned.pop("object_id", None)
        if ids and (not main or (zone_id is None and scope == "both")):
            for key in ("cab_runs", "kitchen_assembly", "kitchen"):
                cleared.pop(key, None)
        if not zone_id:
            for key in ("hauni_design", "hauni_kitchen"):
                if cleared.get(key):
                    cleared[key].pop("applied", None)
        self._rejudge_all(room, after)
        if main:
            validate_survivors(before, after, [{"op": "remove", "placement_id": ident} for ident in ids])
        self._asm_remember(before, after, home=bool(owned_ids))
        self._save_project(after, expected_version=expected_version)
        self._rebuild(pid)
        result = {"type": "target_edit", "changed": True, "undo": True,
                  "message": f"{label} {count}개를 치웠어요. 되돌리기로 한 번에 복구할 수 있어요."}
        if main:
            current = self.get_project(pid)
            result.update(version=current["version"], scene_state=current["scene_state"])
        return result

    def _target_turn(self, pid: str, prompt: str, aim: dict | None = None, *, design_zone=None) -> dict | None:
        """'#번호'가 있으면 그 대상 고치기. 없으면 None (예전 하우니 길)"""
        toks = tokens(prompt)
        if not toks:
            return None
        els = self.elements(pid)
        by = {(e["kind"], e["id"]): e for e in els}
        hit, miss = resolve(toks, {k: fnv1a(f"{k[0]}:{k[1]}") for k in by})
        targets = [by[h["key"]] for h in hit]
        notes = [f"#{t}는 {'여럿과 겹쳐요. 번호를 더 길게 적어 주세요' if why == 'ambiguous' else '이 집에서 못 찾았어요'}."
                 for t, why in miss.items()]
        out = {"type": "target_edit", "targets": targets, "changed": False, "undo": False}
        if not targets:
            return {**out, "message": " ".join(notes), "engine": "rules"}
        if (win := self._window_turn(pid, prompt, targets, aim or {})) is not None:
            # 벽·창 + '창 지우고 통창으로': 지울 창·넣을 창을 계산하고 화면 커서가 창·문 모드 API로 고친다 (service_window).
            # '지워'·'바꿔'가 지우기·마감 바꾸기로 읽히기 전에 (지예 12-22)
            return {**win, "message": " ".join([win["message"], *notes])}
        act, engine = self.target_reader(prompt, targets)
        if act.action == "paint" or engine == "rules":
            kind = act.finish_kind or ("wall" if act.action == "paint" else None)
            paint = self._paint_turn(pid, prompt, targets, kind=kind,
                                     temperature=act.finish_temperature, preferred_place=design_zone)
            if paint is not None:
                return {**paint, "engine": engine, "message": " ".join([paint["message"], *notes])}
            if act.action == "paint":
                return {**out, "engine": engine, "message": "마감을 바꿀 벽이나 영역을 다시 골라 주세요."}
        if (space := self._space_turn(pid, prompt, targets)) is not None:  # 벽 + '주방 꾸며 줘': 그 벽 맞춤장·지우기가 아니라 공간 꾸미기 (service_space)
            return {**space, "message": " ".join([space["message"], *notes])}
        out["engine"] = engine
        name = lambda t: f"#{t['hash']} {t['label']}"  # noqa: E731
        if act.action == "cabinet":
            cab = self._target_cabinet(pid, prompt, targets, name, aim or {})
            return {**out, **cab, "message": " ".join([cab["message"], *notes])}
        if act.action == "none":
            what = ", ".join(f"{name(t)}({KIND_KO[t['kind']]})" for t in targets)
            tip = " 지우기·옮기기·돌리기를 말해 주세요. 예) 왼쪽으로 30cm 옮겨 줘" if any(t["kind"] in EDITABLE for t in targets) else ""
            if not tip and any(t["kind"] in ("wall", "opening", "zone") for t in targets):
                tip = " 바꿀 마감을 말해 주세요. 예) 벽 색을 따뜻하게 바꿔줘"
                if not TOKEN.sub("", prompt).strip() and any(t["kind"] in ("wall", "opening") for t in targets):
                    tip += " 맞춤장을 설계할 수도 있어요."
            return {**out, "message": " ".join([f"{what}예요.{tip}", *notes])}
        if act.action == "move" and not (act.right_cm or act.forward_cm):
            return {**out, "message": "어느 쪽으로 몇 cm 옮길까요? 예) 왼쪽으로 30cm 옮겨 줘"}
        before = copy.deepcopy(self.get_project(pid))
        done, said = [], []
        for t in targets:
            if t["kind"] not in EDITABLE:
                said.append(f"{name(t)}은(는) {KIND_KO[t['kind']]}이라 말로는 못 고쳐요. 해당 화면에서 바꿔 주세요.")
                continue
            try:
                said.append(self._target_apply(pid, t, act))
                done.append(t)
            except Exception as e:  # noqa: BLE001 - 막힌 이유를 그대로 말한다 (Invalid·Conflict 등)
                said.append(f"{name(t)}은(는) 못 바꿨어요: {e}")
        if not done:
            return {**out, "message": " ".join(said + notes)}
        after = self.get_project(pid)
        undo = any(t["kind"] in ("placement", "group") for t in done) or act.action == "remove"
        if undo:  # 놓은 것·치운 가구는 되돌리기 한 번에 (스캔 가구 옮기기·돌리기는 그 자리 되돌리기로)
            self._asm_remember(before, after)
            self._save_project(after)
        return {**out, "changed": True, "undo": undo, "message": " ".join(said + notes)}

    def _target_cabinet(self, pid: str, prompt: str, targets: list[dict], name, aim: dict) -> dict:
        """맞춤장 설계: 고른 벽(문·창이면 그 문·창이 달린 벽, 벽 앞 가구면 기댄 벽)에 하우니가 짤 맞춤장을 묻는다.
        누른 쪽: 포인터로 누른 점(aim), 가구는 그 가구 자리. 장은 만들지 않는다 (계산은 cab_plan, 저장은 화면에서)."""
        ops = {o.opening_id: o.wall_id for o in self.get_room(pid).openings}
        at = lambda t: next((v for k, v in aim.items() if t["hash"].startswith(k) or k.startswith(t["hash"])), None)  # noqa: E731
        t = next((t for t in targets if t["kind"] == "wall" or (t["kind"] == "opening" and ops.get(t["id"]))), None)
        if t is not None:
            wall_id = t["id"] if t["kind"] == "wall" else ops[t["id"]]
            return self._cab_agent(pid, wall_id, prompt, at(t), name(t) if t["kind"] == "wall" else f"{name(t)}이 달린 벽")
        # 벽 앞 가구·제품을 누른 경우: 그것이 등을 댄 벽 (벽 앞에 놓인 것을 누르면 포인터가 그것을 집는다)
        for t in targets:
            got = self._wall_behind(pid, t)
            if got is not None:
                return self._cab_agent(pid, got[0], prompt, got[1], f"{name(t)} 뒤 벽")
        return {"message": "맞춤장은 벽에 짜요. 포인터로 벽이나 벽 앞 가구를 골라 주세요."}

    def _wall_behind(self, pid: str, t: dict) -> tuple[str, list[float]] | None:
        """가구·제품·세트가 등을 댄 (벽 id, 그 가구 자리 = 벽의 어느 쪽인지). 등 뒤 벽이 뒷면에서 BEHIND_M 넘게 떨어져 있으면 None"""
        from recommender import geometry as g
        from recommender.site import behind_wall
        room = self.get_room(pid)
        if t["kind"] == "object":
            o = next((o for o in room.objects if o.object_id == t["id"]), None)
            if o is None:
                return None
            # 스캔 가구 정면은 (-sin, cos) (worker/orient.front_of) → 제품과 같은 (cos, sin) 각으로
            at, yaw, depth = (o.position[0], o.position[2]), math.atan2(math.cos(o.yaw_rad), -math.sin(o.yaw_rad)), o.bbox_m.d
        elif t["kind"] in ("placement", "group"):
            p = self.get_project(pid)
            pl_id = next(g_["ids"][0] for g_ in self._groups(p) if g_["group_id"] == t["id"]) if t["kind"] == "group" else t["id"]
            x = self._find_placement(p, pl_id)
            at, yaw, depth = tuple(x["center_xz"]), x["yaw_rad"], (x.get("size_m") or [0, 0, 0.6])[2]
        else:
            return None
        w = behind_wall(room, at, yaw)
        if w is None or g.point_segment_distance(at, tuple(w.start), tuple(w.end)) > depth / 2 + (w.thickness_m or 0) / 2 + BEHIND_M:
            return None
        return w.wall_id, [at[0], at[1]]

    def _target_apply(self, pid: str, t: dict, act) -> str:
        from .service import Invalid  # 순환 import 피하기
        name = f"#{t['hash']} {t['label']}"
        ids = []
        if t["kind"] in ("placement", "group"):
            p = self.get_project(pid)
            if t["kind"] == "group":
                ids = next(g["ids"] for g in self._groups(p) if g["group_id"] == t["id"])
            x = self._find_placement(p, ids[0] if ids else t["id"])  # 세트의 앞·오른쪽은 첫 장 기준
            c, yaw = x["center_xz"], x["yaw_rad"]
            front = (math.cos(yaw), math.sin(yaw))
        else:
            o = next(o for o in self.get_room(pid).objects if o.object_id == t["id"])
            c, yaw = [o.position[0], o.position[2]], o.yaw_rad
            front = (-math.sin(yaw), math.cos(yaw))  # 스캔 가구 정면 (worker/orient.front_of)
        if act.action == "remove":
            if ids:
                self._sel_remove(pid, self.get_room(pid), p, ids, [], False)
                return f"{name}을(를) 뺐어요."
            if t["kind"] == "placement":
                self.delete_placement(pid, t["id"])
                return f"{name}을(를) 뺐어요."
            self.set_object_hidden(pid, t["id"], True)
            return f"{name}을(를) 치웠어요."
        if act.action == "rotate":
            if ids:  # 화면과 같은 규칙: 그룹은 안 돌린다
                raise Invalid("세트는 통째로 돌릴 수 없어요")
            yaw2 = yaw + math.radians(act.turn_deg)
            if t["kind"] == "placement":
                self.move_placement(pid, t["id"], yaw_rad=yaw2)
            else:
                self.move_object(pid, t["id"], c, yaw2)
            return f"{name}을(를) {'시계' if act.turn_deg > 0 else '반시계'} 방향으로 {abs(act.turn_deg):g}° 돌렸어요."
        right = (front[1], -front[0])  # 대상 앞에 서서(정면을 마주 보고) 볼 때 오른쪽
        r, f = act.right_cm / 100, act.forward_cm / 100
        to = [c[0] + right[0] * r + front[0] * f, c[1] + right[1] * r + front[1] * f]
        if ids:
            d = self.move_group(pid, t["id"], [to[0] - c[0], to[1] - c[1]])["moved_xz"]
            got = [c[0] + d[0], c[1] + d[1]]
        elif t["kind"] == "placement":
            self.move_placement(pid, t["id"], center_xz=to, snap=False)
            got = self._find_placement(self.get_project(pid), t["id"])["center_xz"]
        else:
            self.move_object(pid, t["id"], to, yaw)
            got = to
        want, moved = math.hypot(r, f), math.hypot(got[0] - c[0], got[1] - c[1])
        how = " · ".join(w for w, v in (("오른쪽" if r > 0 else "왼쪽", r), ("앞" if f > 0 else "뒤", f)) if v)
        if moved + 0.005 < want:
            return f"{name}을(를) {how}으로 옮기다 막혀서 {moved * 100:.0f} cm만 옮겼어요."
        return f"{name}을(를) {how}으로 {want * 100:g} cm 옮겼어요."
