"""빌트인 설계안 모듈 편집 (docs/builtin-layout/PLAN.md Phase 4): 폭 바꾸기 · 종류 바꾸기 · 지우기 · 잠금 · 전체 색 · 되돌리기.

- 편집 하나는 한 번에 적용된다(트랜잭션): 사본에서 바꿔 보고 막힘(불가)이 생기면 저장하지 않고 까닭을 돌려준다.
- 폭을 바꾸면 같은 줄의 가변 장(잠그지 않은 것)이 그만큼 줄거나 늘어 빈틈·겹침이 생기지 않게 한다. 맞출 수 없으면 바꾸지 않는다.
- 가전 장 폭은 여기서 바꾸지 않는다 (가전 교체 = assembly_swap, 모델 공식 기준).
- 상판·걸레받이·틈막이판·천장 마감은 세트를 다시 놓을 때 같이 다시 계산된다 (_run_apply → _asm_refresh).
- 설계안을 바꾸는 작업(자동 채움·조합 적용·가전 교체·모듈 편집·전체 색)은 바꾸기 전 장면을 쌓아 두어 되돌리기·다시 하기를 한다 (10번).
"""
from __future__ import annotations

import copy
from collections import Counter

from recommender import cabinet, design_profile, kitchen_palette
from recommender.assembly import doors_for, new_assembly, rule
from recommender.cabinet import KINDS, forget_finish_tints
from recommender.runs import TIERS, layout, presets
from recommender.autofill import UPPER_PRESET_H

HIST_MAX = 10
KITCHEN_MANUAL_KINDS = frozenset({
    "fridge", "dishwasher", "sink", "drawer", "base", "wall", "pantry", "glass_wall",
    "glass_tall", "corner", "oven_tall", "cooktop_base", "hood_cab",
    "tall", "appliance_tall", "filler",  # 하우니가 주방 벽에 놓는 키큰장·가전장·틈막이판
})
PROFILE_FINISH_SLOTS = {
    "base_front_id": ("panel", "lower", "lower", ("front", "body"), "벽 하부장"),
    "base_top_id": ("top", "lower", "counter", ("top",), "벽 상판"),
    "island_front_id": ("panel", "island", "island", ("front", "body"), "아일랜드 하부장"),
    "island_top_id": ("top", "island", "island_counter", ("top",), "아일랜드 상판"),
}
STATE_KEYS = ("placements", "cab_runs", "kitchen_assembly", "kitchen")
# 하우니 설계안(service_design)은 벽지·바닥도 바꾼다. 그 적용을 되돌릴 때만 마감까지 되돌린다
# (패널에서 장만 고친 것을 되돌릴 때 그 사이 따로 바꾼 벽지까지 돌아가지 않게). 집 스타일(project.style)도 이때만
FINISH_KEYS = ("finish_ids", "materials", "wall_colors", "room_finishes", "room_floors")
# 하우니 '지금 것 고치기'는 집 정보의 가족 수도 바꾼다: 그 고치기를 되돌릴 때만 집 정보까지
EXTRA_KEYS = {"_finishes": FINISH_KEYS, "_home": ("home",), "_groups": ("groups",)}
# 하우니가 '적용한 안' 표시: 되돌리면 적용 전 표시로 (남아 있으면 다음 말을 '지금 것 고치기'로 읽는다)
APPLIED = ("hauni_design", "hauni_kitchen")
HIDDEN = "hidden_objects"


class AsmEditMixin:
    # ---- 되돌리기 ----
    @staticmethod
    def _asm_keys(flags) -> tuple:
        return STATE_KEYS + tuple(k for f in flags for k in EXTRA_KEYS[f])

    @classmethod
    def _asm_snap(cls, p: dict, finishes: bool = False, home: bool = False) -> dict:
        ss = p["scene_state"]
        flags = [f for f, on in (("_finishes", finishes), ("_home", home)) if on]
        snap = copy.deepcopy({k: ss.get(k) for k in cls._asm_keys(flags)})
        snap.update(dict.fromkeys(flags, True))
        snap["_applied"] = {k: (ss.get(k) or {}).get("applied") for k in APPLIED}
        if finishes:
            snap["_style"] = copy.deepcopy(p.get("style"))
        return snap

    def _asm_remember(self, p_before: dict, p_after: dict, finishes: bool = False, home: bool = False,
                      *, replace_lights: bool = False) -> None:
        """설계안 작업을 저장할 때: 바꾸기 전 장면을 되돌리기 목록에 쌓고 다시 하기 목록은 비운다.
        숨긴 가구는 이 작업이 숨기거나 꺼낸 것만 적어 둔다 (그 뒤 따로 치운 가구는 되돌려도 그대로)."""
        h = copy.deepcopy(p_before["scene_state"].get("asm_history") or {"past": [], "future": []})
        snap = self._asm_snap(p_before, finishes, home)
        was, now = (set(q["scene_state"].get(HIDDEN) or []) for q in (p_before, p_after))
        if was != now:
            snap["_hidden"] = {"hid": sorted(now - was), "shown": sorted(was - now)}
        was_poses, now_poses = (q["scene_state"].get("object_poses") or {} for q in (p_before, p_after))
        touched = {i: copy.deepcopy(was_poses.get(i)) for i in was_poses.keys() | now_poses.keys()
                   if was_poses.get(i) != now_poses.get(i)}
        if touched:
            snap["_object_poses"] = touched
        old_groups, new_groups = (q["scene_state"].get("groups") for q in (p_before, p_after))
        if old_groups != new_groups:
            snap["_groups"] = True
            snap["groups"] = copy.deepcopy(old_groups)
        old_lights, new_lights = ({x["light_id"]: x for x in q["scene_state"].get("ceiling_lights") or []}
                                  for q in (p_before, p_after))
        removed = [i for i, x in new_lights.items() if i not in old_lights or
                   (replace_lights and old_lights.get(i) != x)]
        restored = [copy.deepcopy(x) for i, x in old_lights.items()
                    if replace_lights and new_lights.get(i) != x]
        if removed or restored:
            snap["_lights"] = {"remove": removed, "add": restored}
        h["past"] = (h["past"] + [snap])[-HIST_MAX:]
        h["future"] = []
        p_after["scene_state"]["asm_history"] = h

    def assembly_undo(self, pid: str, redo: bool = False, *, expected_version=None) -> dict:
        room, p = self.get_room(pid), self.get_project(pid)
        if expected_version is not None and p["version"] != expected_version:
            from .accounts import Conflict

            raise Conflict("그 사이 집이 바뀌었어요. 되돌릴 작업을 다시 확인해 주세요")
        ss = p["scene_state"]
        h = ss.get("asm_history") or {"past": [], "future": []}
        src, dst = ("future", "past") if redo else ("past", "future")
        if not h[src]:
            raise self._invalid("다시 할 것이 없어요" if redo else "되돌릴 것이 없어요")
        snap = h[src].pop()
        back = self._asm_snap(p, bool(snap.get("_finishes")), bool(snap.get("_home")))
        if snap.get("_groups"):
            back["_groups"] = True
            back["groups"] = copy.deepcopy(ss.get("groups"))
        if snap.get("_hidden"):
            back["_hidden"] = {"hid": snap["_hidden"]["shown"], "shown": snap["_hidden"]["hid"]}
        if lights := snap.get("_lights"):
            remove = set(lights["remove"])
            existing = ss.get("ceiling_lights") or []
            back["_lights"] = {"remove": [x["light_id"] for x in lights["add"]],
                               "add": [copy.deepcopy(x) for x in existing if x["light_id"] in remove]}
            ss["ceiling_lights"] = [x for x in existing if x["light_id"] not in remove] + copy.deepcopy(lights["add"])
        h[dst] = (h[dst] + [back])[-HIST_MAX:]
        for k in self._asm_keys(f for f in EXTRA_KEYS if snap.get(f)):
            if snap.get(k) is None:
                ss.pop(k, None)
            else:
                ss[k] = snap[k]
        if snap.get("_hidden"):  # 이 작업이 숨긴 것은 꺼내고 꺼낸 것은 다시 숨긴다
            hs = [i for i in ss.get(HIDDEN) or [] if i not in snap["_hidden"]["hid"]]
            hs += [i for i in snap["_hidden"]["shown"] if i not in hs]
            if hs:
                ss[HIDDEN] = hs
            else:
                ss.pop(HIDDEN, None)
        changes = snap.get("_object_poses") or {}
        if changes:
            poses = ss.setdefault("object_poses", {})
            back["_object_poses"] = {i: copy.deepcopy(poses.get(i)) for i in changes}
            for i, old in changes.items():
                if old is None:
                    poses.pop(i, None)
                else:
                    poses[i] = old
            if not poses:
                ss.pop("object_poses", None)
            # get_room reads persisted poses. Rebuild from the unchanged scan
            # with the restored poses before recomputing installation verdicts.
            room = self._door_room(p, self._load_room(pid))
        for k, v in (snap.get("_applied") or {}).items():
            if v is not None:
                ss.setdefault(k, {})["applied"] = v
            elif ss.get(k):
                ss[k].pop("applied", None)
        if snap.get("_style") is not None:
            p["style"] = snap["_style"]
        ss["asm_history"] = h
        self._rejudge_all(room, p)
        self._save_project(p, expected_version=expected_version)
        out = self._rebuild(pid)
        out["history"] = {"undo": len(h["past"]), "redo": len(h["future"])}
        return out

    # ---- 새 규칙으로 다시 맞추기 ----
    def assembly_refit(self, pid: str, commit: bool) -> dict:
        """저장된 설계안을 지금 규칙으로 벽마다 다시 채운다 (저장한 가전·키큰장 쪽·벽 역할·코너 그대로, 저장 순서대로).
        잠근 장이 있는 벽, 다시 채울 수 없는 벽은 그대로 두고 까닭을 돌려준다. 미리보기는 아무것도 저장하지 않는다."""
        room, p0 = self.get_room(pid), self.get_project(pid)
        p = copy.deepcopy(p0)
        asm = self._asm(p)
        if not asm or not asm.get("runs"):
            raise self._invalid("저장된 설계안이 없어요")
        zone_id = asm.get("zone_id") or next(((r.get("fill_spec") or {}).get("zone_id") for r in asm["runs"]
                                              if (r.get("fill_spec") or {}).get("zone_id")), None)
        selected = self._selected_kitchen_zone(p, zone_id) if zone_id else None
        if selected and any((r.get("fill_spec") or {}).get("zone_id") not in (None,zone_id) for r in asm["runs"]):
            raise self._invalid("설계안의 주방 영역이 서로 달라요. 사용할 한 영역으로 배치안을 다시 생성해 주세요")
        changed, kept = [], []
        for old in copy.deepcopy(asm["runs"]):
            keep = {"wall_id": old["wall_id"], "run_id": old["run_id"]}
            if any(c.get("locked") for c in old["cabinets"]):
                kept.append({**keep, "reason": "고정한 장이 있어 그대로 뒀어요"})
                continue
            trial = copy.deepcopy(p)
            out = self._asm_fill(room, trial, old["wall_id"], old.get("apps"), old.get("tall_side"), commit, old.get("fill_spec"))
            if not out["ok"]:
                issues = out["plan"].get("issues", [])
            else:
                issues = self._refit_issues(room,p,trial,old,selected,out)
            if not out["ok"] or issues:
                why = [i["label"] for i in issues if i.get("label")]
                kept.append({**keep, "reason": ", ".join(why) or "지금 규칙으로 다시 채울 수 없어요", "issues":copy.deepcopy(issues)})
                continue
            p = trial  # 검증을 통과한 사본만 다음 벽과 저장 결과에 반영한다.
            new = next(r for r in self._asm(p)["runs"] if r["wall_id"] == old["wall_id"])
            what = self._refit_notes(old, new)
            if what:
                changed.append({"wall_id": old["wall_id"], "what": what})
        if selected:
            self._asm(p)["zone_id"] = selected["zone_id"]
            self._asm(p)["zone_polygon_m"] = copy.deepcopy(selected["polygon_m"])
        res = {"ok": True, "preview": not commit, "changed": changed, "kept": kept}
        if not commit:
            return {**res, "scene_state": p["scene_state"]}
        self._asm_remember(p0, p)  # 다시 맞추기도 되돌릴 수 있게
        p0["scene_state"] = p["scene_state"]
        self._save_project(p0)
        return {**self._rebuild(pid), **res}

    def _refit_issues(self, room, before: dict, after: dict, old: dict, selected: dict | None, out: dict) -> list[dict]:
        """다시 채운 벽과 그 설계의 아일랜드만 현재 영역·설비로 판정한다. 다른 영역의 가구는 소유 대상이 아니다."""
        spec = {"zone_id":selected["zone_id"] if selected else None,"walls":[{"wall_id":old["wall_id"]}]}
        def owned_in(project):
            island = (self._asm(project) or {}).get("island") or {}
            ids = {i for i in island.get("placement_ids") or [island.get("placement_id")] if i}
            ids.update(x["placement_id"] for x in project["scene_state"]["placements"]
                       if ((x.get("cab") or {}).get("run") or {}).get("id") == old["run_id"])
            return [x for x in project["scene_state"]["placements"] if x["placement_id"] in ids or x.get("in_cab") in ids]
        owned = owned_in(after)
        issues = [i for i in out.get("run",{}).get("issues",[]) if i.get("level") == "no"]
        issues += [{"code":"cabinet_fit","level":"no","id":f.get("id"),"rule_id":f.get("rule_id"),
                    "label":f"{f['label']}: {f['summary']}"}
                   for f in out.get("run",{}).get("fit",[]) if f.get("verdict") == "no_fit"]
        if selected:
            from .kitchen_area import foot_inside
            if any(not foot_inside(x,[selected["polygon_m"]],required_front_m=(.6 if (x.get("base_m") or 0)<1.4 and not x.get("in_cab") else 0))
                   for x in owned if x.get("size_m") and x.get("center_xz")):
                issues.append({"code":"out_of_area","level":"no","label":"지금 주방 영역 안에 장·가전 본체와 필수 앞 사용 공간을 모두 확보할 수 없어요"})
        was = Counter(x["sku"] for x in owned_in(before) if not x.get("cab"))
        now = Counter(x["sku"] for x in owned if not x.get("cab"))
        if was != now:
            issues.append({"code":"selection_mismatch","level":"no","label":"선택한 가전 모델과 수량을 유지할 수 없어 기존 배치를 그대로 뒀어요"})
        review = self._kitchen_install_review(room,after,spec,placements=owned)
        issues += [{"code":"installation_blocked","level":"no","label":reason} for reason in review["blocked_reasons"]]
        return issues

    @staticmethod
    def _refit_notes(old: dict, new: dict) -> list[str]:
        """한 벽의 예전·새 장 목록 비교 → 짧은 변경 설명 (높이·장 수·천장 마감판)."""
        def mm(v: float) -> str:
            return f"{round(v):,}"

        notes = []
        before = {c["module_id"]: c for c in old["cabinets"]}
        for c in new["cabinets"]:
            o = before.get(c["module_id"])
            if o and o["kind"] == c["kind"] and round(o["h"]) != round(c["h"]):
                label = KINDS.get(c["kind"], {}).get("label", c["kind"])
                notes.append(f"{label} 높이 {mm(o['h'])}→{mm(c['h'])} mm")
        moved = [c for c in new["cabinets"] if (o := before.get(c["module_id"])) and abs(o.get("s0", 0) - c.get("s0", 0)) > 0.5]
        if moved:  # 주방 영역을 고쳤거나 가전 폭이 바뀌면 장 자리가 옮겨진다
            notes.append(f"장 {len(moved)}개 자리 옮김")
        if len(old["cabinets"]) != len(new["cabinets"]):
            notes.append(f"장 수 {len(old['cabinets'])}→{len(new['cabinets'])}개")
        tops = [len((r.get("finishes") or {}).get("ceiling_fills") or []) for r in (old, new)]
        if tops[0] != tops[1]:
            notes.append("천장 마감판 추가" if tops[1] > tops[0] else "천장 마감판 뺌")
        return list(dict.fromkeys(notes))  # 같은 설명(상부장 여러 칸)은 한 번만

    # ---- 모듈 편집 ----
    def _asm_run(self, p: dict, run_id: str) -> tuple[dict, dict]:
        asm = self._asm(p)
        ar = next((r for r in (asm or {}).get("runs", []) if r["run_id"] == run_id), None)
        run = next((r for r in self._runs(p) if r["run_id"] == run_id), None)
        if ar is None or run is None:
            raise self._invalid(f"설계안에 없는 벽면 세트: {run_id}")
        return ar, run

    def assembly_module(self, pid: str, body: dict, commit: bool) -> dict:
        """body: {run_id, placement_id, action: resize|replace|delete|lock|unlock, w?, preset?, mode?: gap|expand|storage}"""
        room, p0 = self.get_room(pid), self.get_project(pid)
        p = copy.deepcopy(p0)
        ar, run = self._asm_run(p, body["run_id"])
        act, mid = body["action"], body["placement_id"]
        cab = next((c for c in ar["cabinets"] if c["placement_id"] == mid), None)
        if cab is None:
            raise self._invalid("설계안에 없는 장이에요")
        if act in ("lock", "unlock"):
            cab["locked"] = act == "lock"
            return self._asm_commit(pid, room, p0, p, ar, commit, [f"{'잠갔어요' if act == 'lock' else '잠금을 풀었어요'}"])
        if cab.get("locked"):
            raise self._invalid("잠근 장이에요. 잠금을 풀고 고쳐 주세요")
        by = {x["placement_id"]: x for x in p["scene_state"]["placements"]}
        wall = self._wall_info(room, run["wall_id"], p)
        cfgs = {r["id"]: by[r["id"]]["cab"] for t in TIERS for r in run["rows"][t]}
        lay = layout(wall, run, cfgs)
        mods = {m["id"]: m for m in lay["modules"]}
        tier = mods[mid]["tier"]
        rows = run["rows"][tier]
        widths = {r["id"]: cfgs[r["id"]]["outer_mm"]["w"] for r in rows}
        pos = {r["id"]: mods[r["id"]]["s0"] for r in rows}
        notes = []
        info = {c["placement_id"]: c for c in ar["cabinets"]}
        host = bool(KINDS[cfgs[mid]["kind"]].get("host"))
        if act == "resize":
            if host:
                raise self._invalid("가전 장 폭은 가전 모델 기준으로 정해져요. 가전을 바꿔 주세요")
            want = float(body["w"])
            lo, hi = (rule("storage_min_w"), rule("storage_max_w")) if cab.get("variable") else (want, want)
            if not lo - 0.5 <= want <= hi + 0.5:
                raise self._invalid(f"이 장은 {round(lo):,}~{round(hi):,} mm로만 만들 수 있어요")
            delta = want - widths[mid]
            take = self._absorb(rows, mid, -delta, widths, pos, info)
            if take is None:
                raise self._invalid("옆 장이 모두 잠겼거나 더 줄일·늘릴 수 없어 폭을 바꾸지 않았어요")
            widths[mid] = want
            for k, v in take.items():
                widths[k] += v
            notes.append(f"폭을 {round(want):,} mm로 바꾸고 옆 장 {len(take)}개를 맞췄어요")
        elif act == "replace":
            pre = presets()["by_id"].get(body.get("preset") or "")
            if pre is None:
                raise self._invalid("없는 장 종류예요")
            band = KINDS[pre["kind"]].get("band") or "base"
            if (band == "wall") != (tier == "wall") or KINDS[pre["kind"]].get("host") or host:
                raise self._invalid("같은 줄에 둘 수 있는 수납장 종류로만 바꿀 수 있어요")
            for r in rows:
                if r["id"] == mid:
                    r["_preset"] = pre["id"]
            notes.append(f"{pre['label']}(으)로 바꿨어요")
        elif act == "delete":
            mode = body.get("mode") or "gap"
            if mode == "storage":
                for r in rows:
                    if r["id"] == mid:
                        r["_preset"] = "wall_door" if tier == "wall" else "base_door"
                notes.append("그 자리를 수납장으로 바꿨어요")
            else:
                w = widths.pop(mid)
                rows[:] = [r for r in rows if r["id"] != mid]
                if mode == "expand":
                    take = self._absorb(rows, mid, w, widths, pos, info, removed=pos[mid])
                    if take is None:
                        raise self._invalid("옆 장을 넓혀 채울 수 없어요 (최대 폭·잠금). 비워 두거나 수납장으로 바꿔 주세요")
                    for k, v in take.items():
                        widths[k] += v
                    notes.append("옆 장을 넓혀 채웠어요")
                else:
                    notes.append("그 자리를 비워 뒀어요")
        else:
            raise self._invalid("모르는 편집이에요")
        # 같은 줄 장 자리를 다시 늘어놓는다: 원래 왼쪽 끝부터 폭 순서대로 (비워 둔 자리는 그대로 비운다)
        order = sorted(rows, key=lambda r: pos[r["id"]])
        if act == "delete" and (body.get("mode") or "gap") == "gap":
            new_pos = {r["id"]: pos[r["id"]] for r in order}
        else:
            x, new_pos = (min(pos[r["id"]] for r in order) if order else 0), {}
            if act == "delete" and order and pos[mid] < min(pos[r["id"]] for r in order):
                x = pos[mid]
            for r in order:
                new_pos[r["id"]] = x
                x += widths[r["id"]]
        spec_rows = {t: [] for t in TIERS}
        for t in TIERS:
            for r in sorted(run["rows"][t] if t != tier else order, key=lambda r: (new_pos.get(r["id"]) if t == tier else mods[r["id"]]["s0"])):
                row = {"id": r["id"], "s_mm": new_pos[r["id"]] if t == tier else mods[r["id"]]["s0"], "fill": r.get("fill", True), "gap_mm": 0}
                if t == tier and r["id"] in widths and abs(widths[r["id"]] - cfgs[r["id"]]["outer_mm"]["w"]) > 0.5:
                    row["outer_mm"] = {"w": widths[r["id"]]}
                    if "doors" in cfgs[r["id"]]["parts"] and not KINDS[cfgs[r["id"]]["kind"]].get("host"):
                        row["parts"] = {"doors": doors_for(widths[r["id"]])}
                if r.get("_preset"):
                    row["preset"] = r["_preset"]
                    row["outer_mm"] = {"w": widths.get(r["id"], cfgs[r["id"]]["outer_mm"]["w"])}
                    if (KINDS[cfgs[r["id"]]["kind"]].get("band") or "base") == "tall":  # 키큰장끼리 바꾸면 앞면(깊이)·윗면(높이)은 그대로
                        row["outer_mm"]["d"] = cfgs[r["id"]]["outer_mm"]["d"]
                        row["outer_mm"]["h"] = cfgs[r["id"]]["outer_mm"]["h"]
                spec_rows[t].append(row)
        rep = self._run_apply(room, p, {"run_id": run["run_id"], "wall_id": run["wall_id"], "absolute": True, "rows": spec_rows}, True)
        bad = [i["label"] for i in rep["issues"] if i["level"] == "no"]
        if bad:
            return {"ok": False, "kept": True, "issues": bad}
        return self._asm_commit(pid, room, p0, p, ar, commit, notes)

    @staticmethod
    def _absorb(rows: list[dict], mid: str, need: float, widths: dict, pos: dict, info: dict, removed: float | None = None) -> dict | None:
        """같은 줄 가변 장들이 need(mm, +면 넓힘·−면 좁힘)를 나눠 가진다. 가까운 장부터, 잠근 장·가전 장은 빼고. 못 하면 None."""
        if abs(need) < 0.5:
            return {}
        at = pos.get(mid, removed or 0)
        cands = sorted((r["id"] for r in rows if r["id"] != mid and info.get(r["id"], {}).get("variable") and not info.get(r["id"], {}).get("locked")),
                       key=lambda i: abs(pos[i] - at))
        out, left = {}, need
        for i in cands:
            lo, hi = info[i].get("min_w", rule("storage_min_w")), info[i].get("max_w", rule("storage_max_w"))
            room_ = (hi - widths[i]) if left > 0 else (lo - widths[i])
            step = min(left, room_) if left > 0 else max(left, room_)
            if abs(step) > 0.5:
                out[i] = step
                left -= step
            if abs(left) < 0.5:
                return out
        return None

    def _asm_commit(self, pid: str, room, p0: dict, p: dict, ar: dict, commit: bool, notes: list[str]) -> dict:
        self._asm_refresh(room, p)
        if not commit:
            return {"ok": True, "preview": True, "notes": notes, "scene_state": p["scene_state"]}
        self._asm_remember(p0, p)
        p0["scene_state"] = p["scene_state"]
        self._save_project(p0)
        out = self._rebuild(pid)
        out["assembly_result"] = {"ok": True, "notes": notes}
        return out

    # ---- 천장 높이 확인 뒤 ----
    def _asm_fit_ceiling(self, room, p: dict) -> None:
        """천장 높이를 확인하면: 설계안 상부장(가변)을 min(최대 높이, 천장 − 밑면)으로 키우고, 남는 곳은 천장 마감판(_fills)이 채운다."""
        asm = self._asm(p)
        if not asm:
            return
        by = {x["placement_id"]: x for x in p["scene_state"]["placements"]}
        for ar in asm["runs"]:
            members = next(((x.get("cab") or {}).get("run", {}).get("wall_ids") for x in by.values()
                            if (x.get("cab") or {}).get("run", {}).get("id") == ar.get("run_id")), None)
            ceiling = self._ceiling(room, p, ar["wall_id"], members)
            ceil = ceiling.get("mm") if ceiling.get("ok") else None
            for cb in ar["cabinets"]:
                x = by.get(cb.get("placement_id"))
                if not x or cb.get("type") != "upper" or cb.get("locked") or not x.get("cab"):
                    continue
                base = x["cab"].get("base_mm") or rule("upper_base_mm")
                h = min(rule("upper_h_max"), ceil - base) if ceil else UPPER_PRESET_H
                if h < rule("storage_min_w") or abs(h - x["cab"]["outer_mm"]["h"]) < 0.5:
                    continue
                cur = {**x["cab"], "outer_mm": {**x["cab"]["outer_mm"], "h": h}}
                cfg = self._cab_cfg(cur)
                for k in ("run", "asm", "preset", "dims_by"):
                    if k in x["cab"]:
                        cfg[k] = x["cab"][k]
                x["cab"] = cfg
                x["size_m"] = [cfg["outer_mm"][a] / 1000 for a in "whd"]
        self._runs_sync(room, p)

    # ---- 전체 색 ----
    def assembly_finish(self, pid: str, finish: dict) -> dict:
        """설계안의 모든 장(아일랜드 포함) 마감을 한 번에: front·body·top·handle 중 준 것만. 장 하나씩 고를 필요가 없다."""
        room, p0 = self.get_room(pid), self.get_project(pid)
        p = copy.deepcopy(p0)
        n = self._asm_set_finish(p, finish)
        return self._asm_commit(pid, room, p0, p, self._asm(p), True, [f"장 {n}개 마감을 바꿨어요"])

    # ---- 마감 조합(팔레트) ----
    @staticmethod
    def kitchen_palettes() -> dict:
        """마감 조합 목록 (사진에서 본 부위별 마감·관찰 상태·배색 해석). 배치 레퍼런스와 따로 고른다."""
        return {"palettes": copy.deepcopy(kitchen_palette.palettes())}

    def _design_profile(self, profile_id):
        profile = next((p for p in design_profile.profiles() if p["profile_id"] == profile_id), None)
        if profile is None:
            raise self._invalid("없는 디자인 프로필이에요")
        if profile.get("ready_for_preview") is False:
            raise self._invalid("근거 확인이 필요한 디자인 프로필이에요")
        return profile

    def _profile_members(self, p, zone):
        """선택한 영역 안에 본체 전체가 있는 편집 가능한 주방장."""
        from .kitchen_area import foot_inside
        asm = self._asm(p) or {}
        members = {g: [] for g in kitchen_palette.CAB_GROUPS}
        hidden = set(p["scene_state"].get("hidden_objects") or [])
        by = {x["placement_id"]: x for x in p["scene_state"]["placements"]
              if x.get("cab") and x["placement_id"] not in hidden}
        island = asm.get("island") or {}
        ids = set(island.get("placement_ids") or [island.get("placement_id")])
        def inside(i):
            return i in by and foot_inside(by[i], [zone["polygon_m"]])
        members["island"] = [i for i in ids if inside(i)]
        assigned = set(ids)
        for run in asm.get("runs", []):
            assigned.update(cb.get("placement_id") for cb in run.get("cabinets", []))
            # An explicitly linked run from another draft must never leak into this area's finish.
            linked = run.get("planning_zone_id") or (run.get("fill_spec") or {}).get("zone_id")
            if linked and linked != zone["zone_id"]:
                continue
            for cb in run.get("cabinets", []):
                i = cb.get("placement_id")
                if i not in ids and inside(i):
                    cab = by[i]["cab"]
                    members[kitchen_palette.group_of(cab["kind"], cb.get("tier"), cab["outer_mm"]["h"])].append(i)
        for i, x in by.items():
            cab = x["cab"]
            if (i in assigned or cab["kind"] not in KITCHEN_MANUAL_KINDS or not inside(i)
                    or x.get("planning_zone_id") not in (None, zone["zone_id"])):
                continue
            kind = cab["kind"]
            group = kitchen_palette.group_of(kind, KINDS[kind].get("band"), cab["outer_mm"]["h"])
            members[group].append(i)
        return members

    @staticmethod
    def _profile_scope(profile, members):
        constraints = profile.get("scope_constraints") or {}
        all_of = constraints.get("requires_visible_groups") or []
        any_of = constraints.get("requires_any_visible_groups") or []
        return all(members.get(g) for g in all_of) and (not any_of or any(members.get(g) for g in any_of))

    def design_profiles(self, pid, zone_id, words):
        p = self.get_project(pid)
        zone = self._selected_kitchen_zone(p, zone_id)
        if zone is None:
            raise self._invalid("디자인 프로필을 적용할 주방 영역을 선택해 주세요")
        members = self._profile_members(p, zone)
        ranked = design_profile.rank(words, limit=len(design_profile.profiles()))
        rows = []
        for row in ranked:
            profile = self._design_profile(row["profile_id"])
            if any(members.values()) and not self._profile_scope(profile, members):
                continue
            # rank() is the public DTO; never add the raw profile/evidence/reference item.
            rows.append(copy.deepcopy(row))
            if len(rows) == 3:
                break
        visible = [group for group, ids in members.items() if ids]
        return {"zone_id": zone_id, "profiles": rows, "visible_groups": visible,
                "scope_status": "checked" if visible else "check",
                "notes": [] if any(members.values()) else ["배치안을 고르면 실제 장 구성에 맞는 마감인지 다시 확인해요"]}

    def _asm_apply_profile(self, p, profile_id, zone, placement_ids=None, preserve_finishes=None,
                           source_project=None, *, preview=False, finish_ids=None):
        profile = self._design_profile(profile_id)
        members = self._profile_members(p, zone)
        if placement_ids is not None:
            members = {g: [i for i in ids if i in placement_ids] for g, ids in members.items()}
        ids = {i for values in members.values() for i in values}
        if not ids:
            raise self._invalid("선택한 영역 안에 마감을 적용할 빌트인 장이 없어요")
        if not self._profile_scope(profile, members):
            raise self._invalid("이 프로필에 필요한 아일랜드·키큰장 구성이 선택한 영역에 없어요")
        pal = {"groups": copy.deepcopy(design_profile.groups(profile)), "palette_id": profile.get("palette_id")}
        if finish_ids:
            for key, (category, member, group, slots, label) in PROFILE_FINISH_SLOTS.items():
                finish_id = finish_ids.get(key)
                if not finish_id:
                    continue
                if not any(row["id"] == finish_id for row in cabinet.palette()[category]):
                    raise self._invalid(f"{label}에 적용할 수 있는 등록 마감을 선택해 주세요")
                if members[member]:
                    pal["groups"].setdefault(group, {}).update(dict.fromkeys(slots, finish_id))
                    pal["palette_id"] = None
        # Moulded fronts support only projecting hardware. Preserve that validated selection.
        kept = {x["placement_id"]: x["cab"]["finish"].get("handle") for x in p["scene_state"]["placements"]
                if x["placement_id"] in ids and (x.get("cab", {}).get("parts") or {}).get("door_profile") == "shaker"}
        preserved = self._profile_preserved_finishes(p, source_project or p, zone, ids, preserve_finishes)
        if self._asm(p) is None:
            p["scene_state"]["kitchen_assembly"] = new_assembly("asm_new" if preview else self.db.next_id("asm"))
        counts = self._asm_apply_palette(p, pal, preserve_handles=kept, profile_members=members)
        for placement_id, finish in preserved.items():
            self._cab_set_finish(p, [placement_id], finish)
        if finish_ids and finish_ids.get("photo_finish_samples"):
            self._apply_profile_photo_samples(p, members, finish_ids["photo_finish_samples"], preserve_finishes or ())
        asm = self._asm(p)
        asm["preserve_finishes"] = list(preserve_finishes or [])
        asm["design_profile_id"] = profile_id
        asm["design_profile_zone_id"] = zone["zone_id"]
        asm.setdefault("design_profiles_by_zone", {})[zone["zone_id"]] = profile_id
        asm.get("generated_designs_by_zone", {}).pop(zone["zone_id"], None)
        return counts, ids

    def _apply_profile_photo_samples(self, project, members, samples, preserve):
        from recommender.style_ref import nearest_finish

        slots = {
            "upper": ("upper", "front"), "upper_side": ("upper", "side"),
            "lower": ("lower", "front"), "lower_side": ("lower", "side"), "counter": ("lower", "top"),
            "tall": ("tall", "front"), "tall_side": ("tall", "side"),
            "island": ("island", "front"), "island_side": ("island", "side"), "island_counter": ("island", "top"),
        }
        by_id = {p["placement_id"]: p["cab"] for p in project["scene_state"]["placements"] if p.get("cab")}
        palette = cabinet.palette()
        for sample in {s["surface"]: s for s in samples}.values():
            group, slot = slots[sample["surface"]]
            if ("countertop" if slot == "top" else "cabinet") in preserve or not members[group]:
                continue
            family = "panel" if slot == "front" else slot
            kind = {"steel": "metal", "glass": "gloss", "mirror": "gloss", "tile": "stone"}.get(sample["kind"], sample["kind"])
            options = palette[family]
            finish = None if kind == "unknown" else nearest_finish(sample["hex"], options, kind)
            for ident in members[group]:
                cab = by_id[ident]
                own = finish or next((row for row in options if row["id"] == cab["finish"].get(slot)), None)
                if own is None:
                    continue
                slots_to_paint = [slot, "body"] if slot == "front" else [slot]
                self._cab_set_finish(project, [ident], dict.fromkeys(slots_to_paint, own["id"]))
                render_color = sample.get("albedo_hex") if sample["kind"] == "steel" and own["kind"] == "metal" else None
                tint = {"id": own["id"], "hex": (render_color or sample["hex"]).upper()}
                if own["kind"] in ("wood", "stone_veined", "metal"):
                    tint.update({key: sample[key] for key in ("grain", "pattern", "detail_hex") if sample.get(key)})
                cab.setdefault("finish_tints", {}).update({name: dict(tint) for name in slots_to_paint})

    def _profile_preserved_finishes(self, p, source, zone, ids, preserve):
        """Keep actual registered materials. Never invent the color of an unmeasured surface."""
        preserve = set(preserve or [])
        if preserve - {"countertop", "wall", "floor", "cabinet"}:
            raise self._invalid("유지할 마감의 종류를 확인해 주세요")
        keys = ({"top"} if "countertop" in preserve else set()) | (
            {"front", "body", "handle", "glass", "accent"} if "cabinet" in preserve else set())
        if not keys:
            return {}
        old_ids = {i for rows in self._profile_members(source, zone).values() for i in rows}
        old = [x for x in source["scene_state"]["placements"] if x["placement_id"] in old_ids and x.get("cab")]
        if not old:
            raise self._invalid("유지할 기존 장·상판 마감 정보가 없어요. 실제 마감을 먼저 확인해 주세요")
        out = {}
        for item in p["scene_state"]["placements"]:
            if item["placement_id"] not in ids:
                continue
            same = next((x for x in old if x["placement_id"] == item["placement_id"]), None)
            if same is None:
                same = next((x for x in old if x.get("center_xz") == item.get("center_xz") and
                             x.get("yaw_rad") == item.get("yaw_rad") and x.get("size_m") == item.get("size_m")), None)
            finish = {}
            for key in keys:
                values = {x["cab"]["finish"].get(key) for x in old if x["cab"]["finish"].get(key) is not None}
                if same is not None:
                    value = same["cab"]["finish"].get(key)
                elif len(values) <= 1:
                    value = next(iter(values), None)
                else:
                    raise self._invalid("기존 마감이 여러 종류예요. 새 장에서 유지할 마감을 먼저 선택해 주세요")
                if value is not None:
                    finish[key] = value
            if finish:
                out[item["placement_id"]] = finish
        return out

    @staticmethod
    def _profile_geometry(p):
        return {x["placement_id"]: {k: copy.deepcopy(x.get(k)) for k in
                ("sku", "center_xz", "yaw_rad", "size_m", "in_cab", "base_m")} |
                {"outer": copy.deepcopy((x.get("cab") or {}).get("outer_mm")),
                 "parts": copy.deepcopy((x.get("cab") or {}).get("parts"))}
                for x in p["scene_state"]["placements"]}

    def _profile_assessment(self, room, p, zone):
        members = self._profile_members(p, zone)
        ids = {i for values in members.values() for i in values}
        runs = [r for r in self._runs(p) if any(row["id"] in ids for t in TIERS for row in r["rows"][t])]
        reports = [self._run_report(room, p, r, self._wall_info(room, r["wall_id"], p), []) for r in runs]
        spec = {"walls": [{"wall_id": r["wall_id"]} for r in runs], "island": bool(members["island"]),
                "zone_id": zone["zone_id"], "area": [zone["polygon_m"]], "scope": "kitchen"}
        owned = [x for x in p["scene_state"]["placements"] if x["placement_id"] in ids or x.get("in_cab") in ids]
        return self._candidate_assessment(room, p, spec, {"reports": reports, "blocking": []}, placements=owned)

    def _profile_rejudge(self, room, before, p, zone, ids, *, movement_advisory=False, generated_visuals=False):
        """Recompute handle envelopes before the existing collision, door and walking-path checks."""
        baseline = copy.deepcopy(before)
        # _rejudge_all judges in placement order: every other object's envelope must already
        # describe its new hardware, including an obstacle visited before the changed cabinet.
        for scene in (baseline, p):
            for x in scene["scene_state"]["placements"]:
                envelope = self._env_m(x)
                if envelope:
                    x["env_m"] = envelope
                else:
                    x.pop("env_m", None)
        self._rejudge_all(room, baseline)
        was = self._profile_assessment(room, baseline, zone)
        self._rejudge_all(room, p)
        current_geometry, old_geometry = self._profile_geometry(p), self._profile_geometry(before)
        if generated_visuals:
            # Only validated appearance switches may differ; structural parts, poses and SKUs remain immutable.
            for geometry in (current_geometry, old_geometry):
                for ident in ids:
                    parts = (geometry.get(ident) or {}).get("parts")
                    if parts is not None:
                        for key in ("door_profile", "internal_light", "display"):
                            parts.pop(key, None)
        if current_geometry != old_geometry:
            raise self._invalid("장 위치·치수가 바뀌어 마감 적용을 보류했어요. 배치안을 다시 확인해 주세요")
        from .kitchen_area import foot_inside
        if any(not foot_inside(x, [zone["polygon_m"]]) for x in p["scene_state"]["placements"]
               if x["placement_id"] in ids):
            raise self._invalid("손잡이·마감 부재가 선택한 영역 밖으로 나가요")
        now = self._profile_assessment(room, p, zone)
        old_bad = set(was["installation"]["blocked_reasons"])
        newly_blocked = [s for s in now["installation"]["blocked_reasons"] if s not in old_bad]
        old = {x["placement_id"]: x for x in baseline["scene_state"]["placements"]}
        for x in p["scene_state"]["placements"]:
            if self.space_verdict(x) == "no_fit" and (self.space_verdict(old.get(x["placement_id"], {})) != "no_fit" or
                    x.get("reasons") != old.get(x["placement_id"], {}).get("reasons")):
                newly_blocked.extend(r.get("label", "설치 공간 충돌") for r in x.get("reasons", []))
        movement_keys = ("unreachable", "operation_unreachable", "narrow_count", "operation_narrow_count")
        if not movement_advisory and any(now["movement"].get(key, 0) > was["movement"].get(key, 0) for key in movement_keys):
            newly_blocked.append("손잡이 변경으로 통로·문 열림·작업 지점의 이동 공간이 줄어요")
        # Installed doors use the continuous Leaf/handle sweep, separately from floor/aisle
        # judgement. Check it before _save_project could silently clamp a saved open state.
        self._sync_doors(baseline, room)
        self._sync_doors(p, room)
        old_doors = {d["install_id"]: d for d in baseline["scene_state"].get("doors") or []}
        for door in p["scene_state"].get("doors") or []:
            old_door = old_doors.get(door["install_id"], {})
            old_limit, new_limit = old_door.get("limit") or {}, door.get("limit") or {}
            if old_door.get("status") == "installed" and (door.get("status") != "installed" or
                    new_limit.get("value", -1) < old_limit.get("value", 0) - .01):
                newly_blocked.append("손잡이 변경으로 기존 문 열림 경로·유효 통과 폭이 줄어요")
        if newly_blocked:
            raise self._invalid("마감 적용 불가: " + "; ".join(dict.fromkeys(newly_blocked)))
        # Rejudging may refresh unrelated assembly bookkeeping. It is not this edit's state.
        unchanged = {x["placement_id"]: x for x in before["scene_state"]["placements"]}
        for i, x in enumerate(p["scene_state"]["placements"]):
            if x["placement_id"] not in ids and x.get("in_cab") not in ids:
                p["scene_state"]["placements"][i] = copy.deepcopy(unchanged[x["placement_id"]])
        return now

    def assembly_palette(self, pid: str, palette_id: str | None = None, *, profile_id=None, zone_id=None,
                         expected_version=None, preserve_finishes=None, finish_ids=None) -> dict:
        """마감 조합을 설계안에 한 번에 입힌다. 장 위치·치수·부재·판정은 그대로, 마감만 바뀐다 (되돌리기 가능)."""
        if bool(palette_id) == bool(profile_id):
            raise self._invalid("마감 조합 또는 디자인 프로필 하나만 선택해 주세요")
        if profile_id:
            if not zone_id:
                raise self._invalid("마감을 바꿀 주방 영역을 선택해 주세요")
            room, p0 = self.get_room(pid), self.get_project(pid)
            if expected_version is not None and expected_version != p0.get("version"):
                raise self._invalid("프로젝트 조건이 바뀌었어요. 새로 확인해 주세요")
            zone = self._selected_kitchen_zone(p0, zone_id)
            if zone is None:
                raise self._invalid("마감을 바꿀 주방 영역을 선택해 주세요")
            p = copy.deepcopy(p0)
            counts, ids = self._asm_apply_profile(p, profile_id, zone, preserve_finishes=preserve_finishes,
                                                 finish_ids=finish_ids)
            assessment = self._profile_rejudge(room, p0, p, zone, ids)
            latest = self.get_project(pid)
            if (latest["version"] != p0["version"] or
                    self._selected_kitchen_zone(latest, zone_id) != zone or self.get_room(pid) != room):
                raise self._invalid("영역·집 조건이 바뀌었어요. 새로 확인해 주세요")
            notes = ["선택한 영역의 장 마감을 바꿨어요"]
            if assessment["installation"]["status"] == "check":
                notes.append("설치 확인 필요 항목은 그대로 남아 있어요")
            out = self._asm_commit(pid, room, p0, p, self._asm(p), True, notes)
            out["assembly_result"].update(design_profile_id=profile_id, assessment=assessment)
            out["palette_counts"] = counts
            return out
        if any((finish_ids or {}).get(k) for k in PROFILE_FINISH_SLOTS):
            raise self._invalid("부위별 마감을 적용할 디자인 프로필을 선택해 주세요")
        if preserve_finishes:
            raise self._invalid("부분 마감 유지는 선택 영역의 디자인 프로필에서 적용해 주세요")
        try:
            pal = kitchen_palette.get(palette_id)
        except ValueError as e:
            raise self._invalid(str(e)) from None
        room, p0 = self.get_room(pid), self.get_project(pid)
        p = copy.deepcopy(p0)
        counts = self._asm_apply_palette(p, pal)
        out = self._asm_commit(pid, room, p0, p, self._asm(p), True, [f"마감 조합 '{pal['label']}'을 입혔어요"])
        out["palette_counts"] = counts
        return out

    def _asm_apply_palette(self, p: dict, pal: dict, placement_ids=None, preserve_handles=None, profile_members=None) -> dict[str, int]:
        """그룹별로 마감을 입힌다: 상부·하부·키큰장은 설계안 줄의 장, 섬은 asm.island 장. 그룹에 장이 없으면 0으로 건너뛴다.
        counter는 하부장 상판, island_counter는 섬 상판으로 간다. 프로필은 명시한 마감만 바꾼다.
        placement_ids: 이 장들만 (레퍼런스가 벽 하나만 다시 만들 때). 돌려줌: 그룹별 바꾼 장 수."""
        asm = self._asm(p)
        if not asm:
            raise self._invalid("빌트인 설계안이 없어요")
        by = {x["placement_id"]: x for x in p["scene_state"]["placements"] if x.get("cab")}
        island = set(asm["island"].get("placement_ids") or [asm["island"]["placement_id"]]) if asm.get("island") else set()
        members = {g: [] for g in kitchen_palette.CAB_GROUPS}
        members["island"] = [i for i in island if i in by]
        for r in asm["runs"]:
            for cb in r["cabinets"]:
                i = cb.get("placement_id")
                if i in by and i not in island:
                    cab = by[i]["cab"]
                    members[kitchen_palette.group_of(cab["kind"], cb.get("tier"), cab["outer_mm"]["h"])].append(i)
        if placement_ids is not None:
            members = {g: [i for i in ids if i in placement_ids] for g, ids in members.items()}
        if profile_members is not None:
            members = profile_members
        groups = pal["groups"]
        tops = {"lower": groups.get("counter"), "island": groups.get("island_counter")}
        counts = {}
        for g in kitchen_palette.CAB_GROUPS:
            fin = {**(groups.get(g) or {}), **(tops.get(g) or {})}
            counts[g] = 0
            for i in members[g] if fin else []:
                selected = {**fin, "handle": preserve_handles[i]} if preserve_handles and i in preserve_handles else fin
                counts[g] += self._cab_set_finish(p, [i], selected, drop=() if profile_members is not None else ("accent",))
        glass = (groups.get("glass") or {}).get("glass")
        counts["glass"] = 0
        if glass:
            ids = {i for g in members.values() for i in g}
            for i in ids:
                if "glass" in by[i]["cab"]:
                    by[i]["cab"]["glass"] = glass
                    counts["glass"] += 1
        if pal.get("palette_id"):
            asm["palette_id"] = pal["palette_id"]
        else:
            asm.pop("palette_id", None)
        asm.pop("design_profile_id", None)
        asm.pop("design_profile_zone_id", None)
        if preserve_handles is None:
            asm.pop("design_profiles_by_zone", None)
        return counts

    def _cab_set_finish(self, p: dict, ids, finish: dict, drop: tuple = ()) -> int:
        """고른 장(설계안 밖 맞춤장 포함)에 마감을 입힌다. 자리·크기는 그대로. 돌려줌: 바꾼 장 수."""
        n = 0
        for x in p["scene_state"]["placements"]:
            if x["placement_id"] in ids and x.get("cab"):
                kept = {k: v for k, v in x["cab"]["finish"].items() if k not in drop}
                cur = {**x["cab"], "finish": {**kept, **finish}}
                try:
                    cfg = self._cab_cfg(cur)
                except Exception as e:
                    raise self._invalid(str(e)) from None
                # Apply only the validated finish. Keep generated parts and their exact geometry.
                x["cab"]["finish"] = cfg["finish"]
                forget_finish_tints(x["cab"], (*finish, *drop))
                n += 1
        return n

    def _asm_set_finish(self, p: dict, finish: dict, placement_ids=None, drop: tuple = ()) -> int:
        """설계안 장 전부(아일랜드 포함)에 마감을 입힌다. drop: 입히기 전에 지울 마감 부위(예: accent). 돌려줌: 바꾼 장 수."""
        asm = self._asm(p)
        if not asm:
            raise self._invalid("빌트인 설계안이 없어요")
        ids = {c["placement_id"] for r in asm["runs"] for c in r["cabinets"] if c.get("placement_id")}
        if asm.get("island"):
            ids.update(asm["island"].get("placement_ids") or [asm["island"]["placement_id"]])
        if placement_ids is not None:
            ids.intersection_update(placement_ids)
        n = self._cab_set_finish(p, ids, finish, drop)
        if placement_ids is None:
            asm["style"] = {**(asm.get("style") or {}), **finish}
        return n
