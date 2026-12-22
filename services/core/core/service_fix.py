"""맞추기 (지예, 2026-12-16): 장·가전을 사이에 넣었는데 눈으로는 맞고 판정은 '안 들어가요'일 때.

판정 규칙은 그대로 두고 자리를 바로잡는다. 후보를 가까운 순으로 만들어 실제 판정(_judge·엄격 배치 검사)으로 다시 본다.
  1) 옆 틈: 겹친 만큼·옆 여유(LGE.COM 옆 이격)가 모자란 만큼 폭 축으로 민다 (gaps.slide_fix)
  2) 등 뒤: 벽·장에 파고들었으면 앞으로 뺀다
  3) 늘일 수 있는 장: 양옆이 막혀 틈이 모자라면 폭을 틈에 맞춘다
  4) 그래도 안 되면 30 cm 안에서 여덟 방향으로 조금씩 옮겨 본다 (옮긴 자리에서도 1)을 한 번 더)
옮긴 자리가 옆에 놓인 것을 새로 '안 들어가요'로 만들면 쓰지 않는다.
"""
from __future__ import annotations

import math

from recommender.fit import Verdict
from recommender.gaps import measure as measure_gaps, slide_fix
from recommender.pose import Pose, floats, product_size

from .decor import is_decor, is_flat

NEAR_STEPS_M = (0.005, 0.01, 0.02, 0.03, 0.05)
FAR_STEPS_M = (0.08, 0.12, 0.2, 0.3)
NEIGHBOUR_M = 1.5   # 가운데가 이만큼 안인 것만 옆 것으로 다시 본다
MIN_W_M = 0.1
MIN_W_RATIO = 0.5  # 맞추기로 줄이는 폭은 원래 폭의 반까지만 (그보다 좁은 틈은 모자란 mm로 알려 준다)
SMALL_RESIZE_M = 0.1
# 자리를 옮기면 풀릴 수 있는 까닭. 이 밖의 것(천장 낮음·조리대 필요·치수 없음·설치면 미선택…)은 옮겨 봐야 소용없다 (화면 remodel.js MOVABLE과 같게)
MOVABLE = {"hits_wall", "overlaps_object", "overlaps_placement", "clearance_blocked", "front_blocked", "door_blocked",
           "outside_room", "needs_wall", "not_on_wall", "geometry_overlap", "outside_floor", "surface_overhang", "covers_window"}  # 이만큼 안으로 줄이는 것은 멀리 옮기는 것보다 먼저


def _invalid(message):
    from .service import Invalid
    return Invalid(message)


class FixMixin:
    def _fix_judge(self, room, p, x: dict):
        """놓인 것 하나를 지금 자리 값(x) 그대로 판정한다 (_rejudge_all과 같은 길)."""
        prod = self._item(x["sku"], x.get("size_m"))
        if x.get("catalog_strict"):
            return self._catalog_pose_result(room, p, prod, x["center_xz"], x["yaw_rad"], x.get("base_m"),
                                             x.get("installation_surface"), x.get("placement_id"))
        up = floats(prod) and (x.get("hung") or x.get("float"))
        return self._judge(room, p, prod, Pose(tuple(x["center_xz"]), x["yaw_rad"], x.get("wall_id")), x.get("placement_id"),
                           base_m=x.get("base_m") if up else None)

    def _fix_breaks_others(self, room, p, me: dict, pid_self: str | None) -> bool:
        """me 자리로 옮기면 옆에 놓인 것 가운데 지금 놓을 수 있는 것이 '안 들어가요'가 되는지."""
        q = self._scratch(p)
        pls = [y for y in q["scene_state"]["placements"] if y.get("placement_id") != pid_self]
        mine = {**me, "placement_id": pid_self or "__fix__"}
        env = self._env_m(mine)
        if env:
            mine["env_m"] = env
        q["scene_state"]["placements"] = pls + [mine]
        for y in pls:
            if (self.space_verdict(y) == "no_fit" or not y.get("size_m") or is_flat(y.get("sku"))
                    or (pid_self and pid_self in (y.get("on"), y.get("in_cab"), y.get("host_of"), y.get("stack_on")))
                    or math.dist(y["center_xz"], me["center_xz"]) > NEIGHBOUR_M):
                continue
            try:
                if self._fix_judge(room, q, y).verdict == Verdict.NO_FIT:
                    return True
            except KeyError:
                continue
        return False

    def _fix_search(self, room, p, x: dict, stretch: bool) -> dict:
        """x(놓인 것이나 미리보기)를 놓을 수 있는 가장 가까운 자리. 저장하지 않는다."""
        pid_self = x.get("placement_id")
        prod = self._item(x["sku"], x.get("size_m"))
        size = product_size(prod)
        if size is None:
            raise _invalid("치수 정보가 없어 맞출 수 없어요")
        stretch = stretch and is_decor(x["sku"]) and not is_flat(x["sku"])
        first = self._fix_judge(room, p, x)
        w, yaw = size[0], x["yaw_rad"]
        u = (math.cos(yaw - math.pi / 2), math.sin(yaw - math.pi / 2))
        v = (math.cos(yaw), math.sin(yaw))  # 앞
        c0 = tuple(x["center_xz"])
        base = float(first.base_m or 0.0)

        def gaps_at(c):
            return self._gaps(room, p, prod, Pose(c, yaw, x.get("wall_id")), pid_self, base)

        def at(c, du, dv):
            return (c[0] + u[0] * du + v[0] * dv, c[1] + u[1] * du + v[1] * dv)

        def refined(c):
            """c에서 옆 틈(과 등 뒤)을 맞춘 자리와 폭. 못 맞추면 None과 까닭."""
            gp = gaps_at(c)
            s = slide_fix(gp, w, stretch=stretch, min_w=max(MIN_W_M, w * MIN_W_RATIO))
            back = gp.get("back") or {}
            dv = 0.0
            if back.get("raw_m") is not None and -size[2] / 2 < back["raw_m"] < (back.get("need_mm") or 0) / 1000:
                dv = (back.get("need_mm") or 0) / 1000 - back["raw_m"]
            if s["short_mm"] is not None or s["blocked"]:
                return None, s
            return (at(c, s["shift_u"], dv), s["w"]), s

        tried, cands = set(), []

        def add(c, new_w=None):
            key = (round(c[0], 7), round(c[1], 7), None if new_w is None else round(new_w, 6))
            if key not in tried:
                tried.add(key)
                cands.append((c, new_w))

        if first.verdict != Verdict.NO_FIT and not self._fix_breaks_others(room, p, x, pid_self):
            return {"found": True, "already": True, "center_xz": list(c0), "size_m": list(x.get("size_m") or size),
                    "moved_mm": 0.0, "resized": False, "result": first}
        bad = [r for r in first.reasons if r.get("verdict") == "no_fit"]
        stuck = next((r for r in bad if r.get("code") not in MOVABLE), None)
        if stuck:
            return {"found": False, "why": f"{stuck['label']} · 자리를 옮겨서는 해결되지 않아요", "short_mm": None, "result": first}
        best, short = refined(c0)
        if best:
            add(*best)
        for r in NEAR_STEPS_M + FAR_STEPS_M:
            for a in range(8):
                du, dv = r * math.cos(a * math.pi / 4), r * math.sin(a * math.pi / 4)
                c = at(c0, du, dv)
                add(c)
                if (rb := refined(c)[0]) and math.dist(rb[0], c0) <= FAR_STEPS_M[-1] + 0.05:
                    add(*rb)
        squeezed = short["short_mm"] is not None
        near = FAR_STEPS_M[0] - 1e-9
        def order(k):  # 5 cm 안 옮기기 → 조금 줄이기 → 30 cm 안 옮기기 → 많이 줄이기
            far = math.dist(k[0], c0) > near
            rank = (3 if abs(w - k[1]) > SMALL_RESIZE_M else 1) if k[1] is not None else (2 if far else 0)
            return rank, math.dist(k[0], c0)

        for c, new_w in sorted(cands, key=order):
            if squeezed and math.dist(c, c0) > near:
                break  # 사이에 넣으려던 것을 틈 밖으로 멀리 빼내지 않는다: 모자란 mm를 알려 준다
            me = {**x, "center_xz": list(c)}
            if new_w is not None:
                me["size_m"] = [new_w, *(x.get("size_m") or size)[1:]]
            try:
                res = self._fix_judge(room, p, me)
            except Exception:  # 잘못된 크기 등은 그 후보만 버린다
                continue
            if res.verdict == Verdict.NO_FIT or self._fix_breaks_others(room, p, me, pid_self):
                continue
            return {"found": True, "already": False, "center_xz": list(c), "size_m": list(me.get("size_m") or size),
                    "moved_mm": round(math.dist(c, c0) * 1000, 2), "resized": new_w is not None, "result": res}
        if squeezed:
            why = f"틈이 {short['slot_mm']:.0f} mm라 {w * 1000:.0f} mm 폭이 {short['short_mm']:.0f} mm 모자라요"
            if not is_decor(x["sku"]):
                why += " (LG 공식 옆 여유 포함)"
        else:
            bad = bad[0]["label"] if bad else None
            why = f"{bad + ' · ' if bad else ''}30 cm 안에는 놓을 자리가 없어요. 빈 곳으로 끌어 옮겨 주세요"
        return {"found": False, "why": why, "short_mm": short["short_mm"], "result": first}

    @staticmethod
    def _fix_out(r: dict) -> dict:
        out = {k: v for k, v in r.items() if k != "result"}
        res = r["result"]
        out["verdict"], out["reasons"] = res.verdict.value, res.reasons
        return out

    def fix_spot(self, pid: str, sku: str, center_xz, yaw_rad: float, size_m=None, placement_id: str | None = None,
                 base_m: float | None = None, stretch: bool = False, strict: bool = False, installation_surface: dict | None = None) -> dict:
        """미리보기의 '맞추기': 저장하지 않고 놓을 수 있는 가장 가까운 자리(와 폭)를 돌려준다."""
        room, p = self.get_room(pid), self.get_project(pid)
        x = {"placement_id": placement_id, "sku": sku, "center_xz": [float(center_xz[0]), float(center_xz[1])], "yaw_rad": float(yaw_rad),
             "size_m": list(size_m) if size_m else None, "base_m": base_m, "catalog_strict": strict,
             "installation_surface": installation_surface}
        if x["size_m"] is None:
            sz = product_size(self._item(sku))
            x["size_m"] = list(sz) if sz else None
        r = self._fix_search(room, p, x, stretch)
        out = self._fix_out(r)
        if r["found"]:
            out["pose"] = {"center_xz": r["center_xz"], "yaw_rad": x["yaw_rad"]}
        return out

    def fix_placement(self, pid: str, placement_id: str, stretch: bool = False) -> dict:
        """놓인 것의 '맞추기': 가장 가까운 놓을 수 있는 자리로 옮긴다(늘일 수 있는 장은 폭도). 없으면 까닭 한 줄로 거절."""
        room, p = self.get_room(pid), self.get_project(pid)
        x = self._find_placement(p, placement_id)
        if any(placement_id in g.get("ids", []) for g in p["scene_state"].get("groups") or []):
            raise _invalid("그룹으로 묶은 것은 혼자 옮기지 않아요. 그룹을 풀고 맞춰 주세요")
        if x.get("in_cab") or (x.get("cab") or {}).get("run") or x.get("stack_on") or self._laundry_linked(p, placement_id):
            raise _invalid("맞춤장·벽면 세트·적층에 들어간 것은 맞추기로 옮기지 않아요. 장이나 세트를 옮겨 주세요")
        r = self._fix_search(room, p, x, stretch and not x.get("cab"))  # 맞춤장 폭은 부재 치수로 정해져 맞추기로 바꾸지 않는다
        if not r["found"]:
            raise _invalid(r["why"])
        info = self._fix_out(r)
        if r["already"]:
            out = self._rebuild(pid)
            out["placement"] = x
        else:
            out = self.move_placement(pid, placement_id, r["center_xz"], x["yaw_rad"], snap=False, slot=False, check=False,
                                      size_m=r["size_m"] if r["resized"] else None)
        out["fix"] = {k: info[k] for k in ("moved_mm", "resized", "already", "size_m")}
        return out
