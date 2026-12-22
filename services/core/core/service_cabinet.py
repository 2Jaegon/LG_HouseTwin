"""빌트인 주방 맞춤장: 장 배치·부재 수정·가전 넣기·마감 (docs/specs/builtin-kitchen.md).

장은 꾸미기 가구 배치(decor:cab_<종류>)이고, 외경은 size_m, 부재·모드·실측·마감은 배치의 cab에 둔다.
장에 넣은 LG 가전은 보통 배치와 같지만 in_cab에 장 id를 적는다. 자리는 장 안쪽 빈 공간에서 계산하고(장을 옮기면 같이 간다),
판정은 장 안쪽 치수와 LGE.COM 공식 설치 기준(recommender.cabinet_fit)으로 한다. 가전 모델 크기는 바꾸지 않는다.
"""
from __future__ import annotations

import copy
import math
import os

from recommender import bay, cab_addons, cab_inner
from recommender.cabinet import (
    KINDS, PART_RANGE, UPPER_BAYS, cavity_floor_mm, forget_finish_tints, interior, kinds_list,
    leg_lift_mm, normalize, palette, suggest, with_inside,
)
from recommender.cabinet_fit import AXES, _need, borrow_need, hold_bay, judge, load_rules, size_bay
from recommender.fronts import door_front_z, handles
from recommender.door_clearance import door_front_context, wall_solid_obstacles
from recommender.collide import span, body, penetration, EPS_M

from .service_groups import _gid
from recommender.pose import rect

from .decor import PREFIX, cab_kind
from .service_runs import app_out

SIDE_TOUCH_M = 0.012   # 옆 장과 이만큼 안이면 붙어 있다고 본다 (좌우 고정면·싱크 옆 안내)
SAME_YAW_RAD = math.radians(5)
SINKS = frozenset({"decor:cab_sink", "decor:sink"})
BAY_SIDE_M = 0.15      # 가전 장 옆으로 이 안의 장은 문 열림·앞면 판정에서 옆 장으로 본다
BAY_WALL_M = 1.0       # 옆 벽은 이 안까지만 찾는다
BAY_FRONT_M = 1.2      # 문 앞 물건은 이 안까지만 찾는다
REFLOW_TOUCH_M = 0.005  # 옆 장으로 보는 틈 (세트 안 장 폭을 바꿀 때 같이 비킬 장)


def _uf(yaw: float):
    """폭 축(정면에서 봤을 때 오른쪽)과 정면 방향."""
    return (math.cos(yaw - math.pi / 2), math.sin(yaw - math.pi / 2)), (math.cos(yaw), math.sin(yaw))


class CabinetMixin:
    _rules = None

    @property
    def cab_rules(self):
        if CabinetMixin._rules is None:
            CabinetMixin._rules = load_rules()
        return CabinetMixin._rules

    def cabinet_kinds(self) -> dict:
        """장 종류·마감 목록·공식 기준이 있는 모델."""
        rules = [{"id": r["id"], "title": r["title"], "skus": r["applies_to"], "source_url": r["source_url"], "bay": bay.is_bay_rule(r),
                  "recommend_mm": bay.propose_inner(r) if bay.is_bay_rule(r) else {a: r["axes"][a]["recommend"] for a in "whd"}}
                 for r in self.cab_rules.all()]
        return {"kinds": kinds_list(), "finishes": palette(), "rules": rules}

    # ---- 장 안 가전 자리 ----
    def _bay_rule(self, cab: dict, sku: str | None) -> dict | None:
        """가전 기준 맞춤장 규칙 (schema 2). 이 모델·이 장 종류에 맞는 것만."""
        r = self.cab_rules.get(sku) if sku else None
        if not bay.is_bay_rule(r) or cab["cab"]["kind"] not in ("fridge", "dishwasher"):
            return None
        return r if {"fridge": "refrigerator", "dishwasher": "dishwasher"}[cab["cab"]["kind"]] == r["category"] else None

    def _cab_slot(self, cab: dict, size_m, sku: str | None = None, off_mm: float = 0) -> tuple[list[float], float]:
        """장 안쪽 빈 공간 안의 가전 가운데 (바닥 기준). off_mm: 장은 두고 가전만 옆으로 옮긴 거리 (+ 오른쪽).
        가전 기준 규칙이 있는 모델은 bay.geometry 값 그대로 (판정 그림과 3D가 같은 수): 칸 가운데, 문 앞면을 기준 줄에.
        그 밖에는 옆은 좌우 부재 사이 가운데, 등은 안쪽 뒷면에 붙인다."""
        c = cab["cab"]
        p, o = c["parts"], c["outer_mm"]
        rule = self._bay_rule(cab, sku)
        if rule is not None:
            g = bay.geometry(rule, c, off_mm)
            du, df = g["x_mm"] / 1000, (o["d"] / 2 + g["app_center_z_mm"]) / 1000
        else:
            left = p.get("side_l", 0) + p.get("filler_l", 0) + p.get("end_l", 0)
            right = p.get("side_r", 0) + p.get("filler_r", 0) + p.get("end_r", 0)
            if c["kind"] == "tvwall":  # TV 칸은 좌우 키큰 수납 사이 가운데
                left = right = p.get("side_w", 0)
            du = (left - right) / 2 / 1000 + off_mm / 1000
            if sku and c["kind"] != "tvwall":  # 좌우 설치 여유가 다른 제품(스타일러 30·40)은 넓은 쪽을 더 비운다 (지예 12-19)
                cl = self.catalog.get(sku).clearance_mm
                skew = ((cl.lateral("left") or 0) - (cl.lateral("right") or 0)) / 2
                slack = max(0.0, (o["w"] - left - right) / 2 - size_m[0] * 500)
                du += max(-slack, min(slack, skew)) / 1000
            df = (-o["d"] / 2 + p.get("back", 0)) / 1000 + size_m[2] / 2
            if c["kind"] in ("appliance_tall", "furniture", "oven_tall", "dishwasher") and sku:  # 등 뒤 설치 여유만큼 띄운다 (지예 12-17)
                df += self._cab_back_gap(self.catalog.get(sku), o["d"] - p.get("back", 0) - size_m[2] * 1000) / 1000
            if c["kind"] == "fridge" and sku:
                prod = self.catalog.get(sku)
                if prod.install_type == "freestanding":
                    from recommender.pose import _clear
                    df += _clear(prod)[1]  # 실제 본체도 후면 설치 여유를 남긴다
                elif c["mode"] == "new" and prod.clearance_mm.back is not None:
                    df += prod.clearance_mm.back / 1000  # 빌트인 룩도 모델별 후면 설치 여유는 필요하다
            if c["kind"] == "cooktop_base":
                from recommender.cooktop_install import rules_for
                rule = rules_for(sku)
                clearance = ((rule or {}).get("clearances") or {}).get("front_side_back_from_wall_min") or {}
                back = max(p.get("back",0),clearance.get("value") or 0)
                df=(-o["d"]/2+back)/1000+size_m[2]/2
        u, f = _uf(cab["yaw_rad"])
        x, z = cab["center_xz"]
        return [x + u[0] * du + f[0] * df, z + u[1] * du + f[1] * df], cab["yaw_rad"]

    @staticmethod
    def _local(cab: dict, xz) -> tuple[float, float]:
        """세계 (x, z) m → 장 기준 (오른쪽 mm, 앞 mm), 장 가운데 0."""
        u, f = _uf(cab["yaw_rad"])
        dx, dz = xz[0] - cab["center_xz"][0], xz[1] - cab["center_xz"][1]
        return (dx * u[0] + dz * u[1]) * 1000, (dx * f[0] + dz * f[1]) * 1000

    def _bay_ctx(self, p: dict, cab: dict, rule: dict, room=None) -> dict:
        """가전 기준 판정에 넣을 주변: 좌우 옆 장(문 앞면·손잡이·측판), 옆 벽, 문 앞 물건, 이어지는 걸레받이, 조합 설치."""
        c = cab["cab"]
        W, D = c["outer_mm"]["w"], c["outer_mm"]["d"]
        line = bay.geometry(rule, c)["line_mm"]
        pls = p["scene_state"]["placements"]
        nbs, pair, front = {}, False, []
        mine = {cab["placement_id"]} | {y["placement_id"] for y in pls if y.get("in_cab") == cab["placement_id"]}
        for y in pls:
            if y["placement_id"] in mine or not y.get("size_m") or y.get("in_cab"):
                continue
            du, df = self._local(cab, y["center_xz"])
            same = abs(((y["yaw_rad"] - cab["yaw_rad"] + math.pi) % (2 * math.pi)) - math.pi) <= SAME_YAW_RAD
            yw, yd = y["size_m"][0] * 1000, y["size_m"][2] * 1000
            gap = abs(du) - (yw + W) / 2
            if same and y.get("cab") and not y.get("hung") and -12 <= gap <= BAY_SIDE_M * 1000 and abs(df) < (yd + D) / 2:
                s = "r" if du > 0 else "l"
                if s in nbs and nbs[s]["_gap"] <= gap:
                    continue
                yc = y["cab"]
                fz = df + door_front_z(yc) - D / 2 - line       # 옆 장 문 앞면 − 가전 기준 줄 (+ 옆 장이 더 나옴)
                hs = handles(yc)
                near = (lambda h: h["x0"] + yw / 2) if s == "r" else (lambda h: yw / 2 - h["x1"])
                lab = self._cab_label(yc)
                kick = yc["parts"].get("toe_kick") if "toe_kick" in yc["parts"] and KINDS[yc["kind"]].get("band") == "base" else None
                nbs[s] = {"kind": yc["kind"], "label": lab, "band": KINDS[yc["kind"]].get("band"), "mode": yc.get("mode", "new"), "_gap": gap,
                          "front_mm": round(fz), "handles_known": hs["known"],
                          "handles_mm": [{"from_edge": round(max(0.0, gap) + near(h)), "out": h["out"]} for h in hs["handles"]],
                          "has_side": yc["parts"].get("side_l" if s == "r" else "side_r", 0) > 0 or yc["kind"] in ("filler", "end_panel"),
                          "toe": None if kick is None else {"h": kick, "recess": yc["parts"].get("toe_recess", 50),
                                                             "src": "measured" if yc.get("mode") == "existing" else "designed"}}
                if yc["kind"] == "fridge" and any(z.get("in_cab") == y["placement_id"] for z in pls):
                    pair = True
                continue
            if (y.get("base_m") or 0) > 1.0 or y.get("sku") in ("decor:rug", "decor:window"):
                continue
            # 문 앞 물건: 장 폭 안에 걸치고 장 앞면보다 앞에 있는 것 (회전한 상자의 네 모서리로 본다)
            yaw = y["yaw_rad"]
            uu, ff = _uf(yaw)
            pts = [self._local(cab, (y["center_xz"][0] + (uu[0] * a + ff[0] * b) / 1000, y["center_xz"][1] + (uu[1] * a + ff[1] * b) / 1000))
                   for a in (-yw / 2, yw / 2) for b in (-yd / 2, yd / 2)]
            xs, zs = [q[0] for q in pts], [q[1] - D / 2 for q in pts]
            if max(xs) < -W / 2 or min(xs) > W / 2 or min(zs) < 0 or min(zs) > BAY_FRONT_M * 1000:
                continue
            front.append({"label": self._thing_label(y), "dist_mm": round(min(zs) - line, 1), "id": y["placement_id"]})
        walls = self._bay_walls(room, p, cab) if room is not None else {"l": None, "r": None}
        toe = None
        if c["kind"] == "dishwasher":
            toe = next((nbs[s]["toe"] for s in ("l", "r") if s in nbs and nbs[s]["toe"]), None)
        for v in nbs.values():
            v.pop("_gap", None)
        return {"neighbours": nbs, "walls": walls, "front": front, "toe": toe, "pair": pair}

    def _bay_walls(self, room, p: dict, cab: dict) -> dict:
        """장 바깥 가장자리에서 옆 벽 면까지 (mm). 문이 열리는 높이·앞면 바로 앞에서 옆으로 잰다. 없으면 None."""
        from recommender.pose import _thick
        gone = set(p["scene_state"].get("hidden_walls") or [])
        u, f = _uf(cab["yaw_rad"])
        W, D = cab["cab"]["outer_mm"]["w"], cab["cab"]["outer_mm"]["d"]
        out = {}
        for s, sign in (("l", -1), ("r", 1)):
            best = None
            for zoff in (30, 300):  # 문 앞면 바로 앞과 문이 열린 자리
                ox, oz = self._world(cab, sign * W / 2, D / 2 + zoff)
                d = (sign * u[0], sign * u[1])
                for w in room.walls:
                    if w.wall_id in gone:
                        continue
                    t = _ray_seg((ox, oz), d, tuple(w.start), tuple(w.end))
                    if t is None or t > BAY_WALL_M:
                        continue
                    t = max(0.0, t - _thick(w) / 2)
                    best = t if best is None else min(best, t)
            out[s] = None if best is None else round(best * 1000, 1)
        return out

    @staticmethod
    def _world(cab: dict, a: float, b: float) -> tuple[float, float]:
        u, f = _uf(cab["yaw_rad"])
        return cab["center_xz"][0] + (u[0] * a + f[0] * b) / 1000, cab["center_xz"][1] + (u[1] * a + f[1] * b) / 1000

    def _cab_label(self, c: dict) -> str:
        from recommender.runs import presets
        return presets()["by_id"].get(c.get("preset"), {}).get("label") or KINDS[c["kind"]]["label"]

    def _thing_label(self, y: dict) -> str:
        if y.get("cab"):
            return "아일랜드" if y["cab"]["kind"] == "island_storage" else self._cab_label(y["cab"])
        if y.get("sku") in ("decor:island", "decor:islandtable"):
            return "아일랜드"
        try:
            return self._item(y["sku"], y.get("size_m")).name
        except Exception:
            return "가구"

    def _cab_neighbours(self, p: dict, cab: dict) -> dict:
        u, f = _uf(cab["yaw_rad"])
        out = {"left": False, "right": False, "sink": False}
        for y in p["scene_state"]["placements"]:
            if y is cab or not y.get("size_m") or not str(y.get("sku", "")).startswith(PREFIX) or y.get("in_cab"):
                continue
            if abs(((y["yaw_rad"] - cab["yaw_rad"] + math.pi) % (2 * math.pi)) - math.pi) > SAME_YAW_RAD:
                continue
            dx, dz = y["center_xz"][0] - cab["center_xz"][0], y["center_xz"][1] - cab["center_xz"][1]
            du, df = dx * u[0] + dz * u[1], dx * f[0] + dz * f[1]
            gap = abs(du) - (y["size_m"][0] + cab["size_m"][0]) / 2
            if gap > SIDE_TOUCH_M or abs(df) > (y["size_m"][2] + cab["size_m"][2]) / 2 or (y.get("base_m") or 0) > 0.3:
                continue
            out["right" if du > 0 else "left"] = True
            if y["sku"] in SINKS:
                out["sink"] = True
        return out

    def _cab_judge(self, p: dict, cab: dict, room=None) -> dict | None:
        c = cab["cab"]
        app = next((y for y in p["scene_state"]["placements"] if y.get("in_cab") == cab["placement_id"]), None)
        if app is None:
            return None
        prod = self.catalog.get(app["sku"])
        rule = self._bay_rule(cab, prod.sku)
        if rule is not None:  # 가전 기준 맞춤장 (docs/specs/appliance-bay.md)
            ctx = {**self._bay_ctx(p, cab, rule, room), "offset_mm": app.get("cab_off_mm") or 0}
            return bay.as_check(bay.review(rule, prod, c, ctx), prod)
        neighbours = self._cab_neighbours(p, cab)
        if prod.category == "dishwasher":
            neighbours.update(self._cab_front_context(p, cab, app, room))
            neighbours["leg_lift_mm"] = max(0, ((app.get("base_m") or 0)-(cab.get("base_m") or 0))*1000-cavity_floor_mm(c))
        result = judge(prod, c, self.cab_rules.get(prod.sku), neighbours)
        if room is not None and prod.install_type == "freestanding" and c["kind"] == "fridge":
            from recommender.motion_space import check_motion_space
            from recommender.pose import Pose
            shut = set(p["scene_state"].get("hidden_openings") or [])
            check_room = room.model_copy(update={"openings": [o for o in room.openings if o.opening_id not in shut]}) if shut else room
            extra = check_motion_space(check_room, prod, Pose(tuple(app["center_xz"]), app["yaw_rad"]),
                                       others=self._others(p, app["placement_id"])+self._cab_gap_parts(p, app["placement_id"]),
                                       hidden=self._blocked_off(p), base=app.get("base_m") or 0)
            for item in extra:
                result["checks"].append({"code": item["code"], "label": "개방 공간",
                                         "status": "blocked" if item["verdict"] == "no_fit" else "check",
                                         "detail": item["label"], "ref": item.get("ref")})
            blocked = next((item for item in extra if item["verdict"] == "no_fit"), None)
            if blocked:
                result.update(verdict="no_fit", verdict_ko="불가", summary=blocked["label"])
        return result

    def _cab_front_context(self, p: dict, cab: dict, app: dict, room=None) -> dict:
        """실제 제품 전면에서 현재 scene의 벽 solid·배치·scan까지 계산한다."""
        from .kitchen_area import foot
        scene, obstacles = p["scene_state"], []
        for x in scene.get("placements") or []:
            if x.get("placement_id") in (cab["placement_id"], app["placement_id"]) or x.get("sku") in ("decor:rug", "decor:window"):
                continue
            if not x.get("center_xz") or not x.get("size_m"):
                obstacles.append({"id": x.get("placement_id")})
                continue
            y0, y1 = span(x, outer=True)
            obstacles.append({"id": x.get("placement_id"), "label": self._thing_label(x), "poly": foot(x), "y0": y0, "y1": y1})
        if room is None:
            obstacles.append({"id": "room_geometry_unknown"})
        else:
            obstacles += wall_solid_obstacles(room, scene.get("hidden_walls") or [], scene.get("hidden_openings") or [])
            hidden = set(scene.get("hidden_objects") or [])
            for obj in room.objects:
                if obj.object_id in hidden:
                    continue
                b, pos = obj.bbox_m, obj.position
                obstacles.append({"id": obj.object_id, "label": "스캔한 가구", "poly": rect((pos[0], pos[2]), obj.yaw_rad, b.w, b.d),
                                  "y0": pos[1]-b.h/2, "y1": pos[1]+b.h/2})
        return door_front_context(app, obstacles, exclude_ids={cab["placement_id"], app["placement_id"]})

    def _cabinets_sync(self, p: dict, room=None) -> None:
        """장 안 가전을 장 자리로 옮기고 장 판정을 다시 한다. 장이 없어진 가전은 끈을 푼다."""
        pls = p["scene_state"]["placements"]
        for x in pls:  # 목록에서 그냥 놓은 장(되돌리기·MCP)도 그 종류의 기본 부재로 장이 된다
            k = cab_kind(x.get("sku"))
            if k in KINDS and KINDS[k]["stage"] == 1 and not x.get("cab") and x.get("size_m"):
                x["cab"] = normalize({"kind": k, "outer_mm": {a: round(v * 1000) for a, v in zip("whd", x["size_m"])}, **({"base_mm": round(x["base_m"] * 1000)} if x.get("hung") else {})})
        cabs = {x["placement_id"]: x for x in pls if x.get("cab")}
        for y in pls:
            host = cabs.get(y.get("in_cab"))
            if y.get("in_cab") and host is None:
                app_out(y)
                continue
            if host is not None:
                y["center_xz"], y["yaw_rad"] = self._cab_slot(host, y["size_m"], y["sku"], y.get("cab_off_mm") or 0)
                # 오븐 칸·TV 칸은 그 칸 밑에, 식기세척기는 공식 범위 안에서 다리만 올린다 (본체 치수는 그대로)
                lift = leg_lift_mm(host["cab"], self.cab_rules.get(y.get("sku")))
                y["base_m"] = round((host.get("base_m") or 0) + (cavity_floor_mm(host["cab"]) + lift) / 1000, 3)
                if lift:
                    y["leg_lift_mm"] = lift
                else:
                    y.pop("leg_lift_mm", None)
                y["on"], y["wall_id"], y["zone_id"] = None, None, None
                y.pop("slot", None)
        for cab in cabs.values():
            r = self._cab_judge(p, cab, room)
            cab["cab"].pop("appliance", None)
            if r is None:
                cab.pop("cab_check", None)
                continue
            cab["cab_check"] = r
            app = next(y for y in pls if y.get("in_cab") == cab["placement_id"])
            cab["cab"]["appliance"] = app["placement_id"]
            # 장 안 가전의 판정은 장 판정(공식 기준). 3D 문 열림 근사는 화면이 따로 본다
            app["verdict"] = r["verdict"]
            app["reasons"] = [{"code": "cabinet", "label": r["summary"], "ref": cab["placement_id"], "verdict": r["verdict"]}]

    def _cab_others_skip(self, p: dict, exclude: str | None) -> set[str]:
        """겹침을 볼 때 빼는 것: 장과 그 안 가전은 서로 겹쳐도 된다."""
        if not exclude:
            return set()
        me = next((x for x in p["scene_state"]["placements"] if x.get("placement_id") == exclude), None)
        skip = {x["placement_id"] for x in p["scene_state"]["placements"] if x.get("in_cab") == exclude}
        if me and me.get("in_cab"):
            skip.add(me["in_cab"])
        return skip

    def _cab_gap_parts(self, p: dict, exclude: str | None) -> list[dict]:
        """장 속 빈 공간을 외경 상자로 막지 않고 3D와 같은 실제 부재를 이격 검사에 쓴다."""
        from worker.cabinet_parts import cabinet_layout
        pls = p["scene_state"]["placements"]
        app = next((x for x in pls if x.get("placement_id") == exclude), None)
        host = next((x for x in pls if app and x.get("placement_id") == app.get("in_cab") and x.get("cab")), None)
        if host is None:
            return []
        layout = cabinet_layout(host["cab"])
        if layout is None:
            return []
        u, f = _uf(host["yaw_rad"])
        cx, cz = host["center_xz"]
        out = []
        for part in layout["parts"]:
            if part["role"] == "addon":
                continue
            x0,y0,z0,x1,y1,z1 = part["box"]
            if min(x1-x0, y1-y0, z1-z0) <= 0:
                continue
            x,z = (x0+x1)/2000, (z0+z1)/2000
            out.append({"placement_id": host["placement_id"], "sku": host["sku"], "part": part["name"],
                        "center_xz": [cx+u[0]*x+f[0]*z, cz+u[1]*x+f[1]*z], "yaw_rad": host["yaw_rad"],
                        "size_m": [(x1-x0)/1000,(y1-y0)/1000,(z1-z0)/1000],
                        "base_m": (host.get("base_m") or 0)+y0/1000})
        return out

    # ---- 장 놓기·고치기 ----
    def _cab_category_ok(self, kind: str, sku: str):
        prod = self.catalog.get(sku)
        if prod.category not in KINDS[kind].get("host", ()):
            raise self._invalid(f"{KINDS[kind]['label']}에는 {prod.name}을 넣을 수 없어요")
        return prod

    @staticmethod
    def _cab_resized(x: dict, cfg: dict) -> None:
        """장 설정·크기를 바꾼다. 깊이가 바뀌어도 뒷면은 그 자리에 (벽에 붙은 장이 벽에서 떨어지거나 벽을 뚫지 않게)."""
        old_d = (x.get("size_m") or [0, 0, 0])[2]
        x["cab"], x["size_m"] = cfg, [cfg["outer_mm"][a] / 1000 for a in "whd"]
        dd = (x["size_m"][2] - old_d) / 2
        if old_d and dd:
            _, f = _uf(x["yaw_rad"])
            x["center_xz"] = [x["center_xz"][0] + f[0] * dd, x["center_xz"][1] + f[1] * dd]

    def _cab_fit(self, kind: str, sku: str, cfg: dict) -> dict:
        """고른 가전에 맞춘 새 장: 공식 기준이 있으면 안쪽 권장 치수로, 없으면 몸체 + 설치가이드 여유로."""
        prod = self.catalog.get(sku)
        return suggest(kind, self.cab_rules.get(sku), cfg) or size_bay(cfg, prod, borrow_need(prod, self.catalog.products))

    def _cab_held(self, cfg: dict, sku: str | None) -> dict:
        """제품이 든 새 장이 그 제품 설치 규격보다 작아지지(식기세척기는 커지지도) 않게 한 설정 (지예 12-19).
        벽면 세트는 줄 전체를 다시 나누는 규칙이 따로 있고, 기존 장은 잰 값이라 건드리지 않는다."""
        if not sku or cfg.get("run") or KINDS[cfg["kind"]].get("fixed"):  # 일반 가구장은 고른 크기 그대로 (판정이 알린다)
            return cfg
        prod, rule = self.catalog.get(sku), self.cab_rules.get(sku)
        return hold_bay(cfg, prod, rule, None if rule else borrow_need(prod, self.catalog.products))

    def _cab_beside(self, p: dict, cab: dict) -> dict:
        """옆 장 {"l"|"r": 배치}: 같은 방향으로 선 가장 가까운 바닥 장 (_bay_ctx가 옆 장으로 보는 범위)."""
        out: dict = {}
        for y in p["scene_state"]["placements"]:
            if y is cab or not y.get("cab") or not y.get("size_m") or y.get("hung") \
                    or abs(math.remainder(y["yaw_rad"] - cab["yaw_rad"], math.tau)) > SAME_YAW_RAD:
                continue
            du, df = self._local(cab, y["center_xz"])
            gap = abs(du) / 1000 - (y["size_m"][0] + cab["size_m"][0]) / 2
            if not -0.012 <= gap <= BAY_SIDE_M or abs(df) / 1000 >= (y["size_m"][2] + cab["size_m"][2]) / 2:
                continue
            s = "r" if du > 0 else "l"
            if s not in out or gap < out[s][0]:
                out[s] = (gap, y)
        return {s: y for s, (_gap, y) in out.items()}

    def _cab_mate_rules(self, room, p: dict, wall: bool = False) -> None:
        """나란히 선 장끼리 제품 설치 규칙을 맞춘다 (지예 12-19). 새로 설계하는 장만 고친다 (기존 장·벽면 세트는 그대로).
        - 식기세척기 옆 하부장: 걸레받이를 그 모델이 받는 높이로 (DU 121~150, DE 100 이하). 이어진 하부장도 같이.
        - 문을 110° 여는 냉장고 옆 장: 손잡이를 먼 쪽으로(경첩 바꾸기), 안 되면 손잡이 없는 문으로.
        - wall: 옆 벽에 문이 걸리면 벽 쪽에 틈막이판을 넣는다 (가전 칸은 그대로). 제품을 넣을 때만."""
        pls = p["scene_state"]["placements"]
        free = lambda y: y["cab"].get("mode", "new") == "new" and not y["cab"].get("run")  # noqa: E731
        for app in [y for y in pls if y.get("in_cab")]:
            cab = next((x for x in pls if x["placement_id"] == app["in_cab"] and x.get("cab")), None)
            if cab is None or cab["cab"].get("run"):
                continue
            rule = self.cab_rules.get(app["sku"])
            if rule and cab["cab"]["kind"] == "dishwasher":
                kick = rule.get("toe_kick_mm") or {"nominal": rule["product"]["toe_type_mm"]["v"], "over": 120}
                bad = lambda t: t > kick["nominal"] or t <= kick.get("over", 0)  # noqa: E731
                row = [cab]
                while row:
                    for y in self._cab_beside(p, row.pop()).values():
                        c = y["cab"]
                        if (free(y) and KINDS[c["kind"]].get("band") == "base" and c["kind"] != "dishwasher" and c["parts"].get("toe_kick")
                                and bad(c["parts"]["toe_kick"]) and c["outer_mm"]["h"] > kick["nominal"] + 200):
                            y["cab"] = self._cab_cfg({**c, "parts": {**c["parts"], "toe_kick": kick["nominal"]}})
                            row.append(y)
            if self._bay_rule(cab, app["sku"]) is None or rule["category"] != "refrigerator":
                continue

            def short(s):  # 그쪽 문이 110°까지 못 열리면 모자란 mm
                r = bay.review(rule, self.catalog.get(app["sku"]), cab["cab"], {**self._bay_ctx(p, cab, rule, room), "offset_mm": app.get("cab_off_mm") or 0})
                it = next((i for gr in r["groups"] for i in gr["items"] if i["code"] == f"door_{s}" and i["verdict"] == "no_fit"), None)
                return it["need_mm"] - it["have_mm"] if it else 0

            near = self._cab_beside(p, cab)
            for s, y in near.items():
                was = y["cab"]
                if not free(y) or not short(s):
                    continue
                if "hinge" in was["parts"]:
                    y["cab"] = self._cab_cfg({**was, "parts": {**was["parts"], "hinge": "l" if s == "r" else "r"}})
                if short(s) and was["parts"].get("door_profile") != "shaker":
                    y["cab"] = self._cab_cfg({**was, "finish": {**was["finish"], "handle": "push"}})
                if short(s):
                    y["cab"] = was
            for s, sign in (("l", -1), ("r", 1)):
                more = math.ceil(short(s)) if wall and s not in near and free(cab) else 0
                parts = cab["cab"]["parts"]
                if not more or parts.get(f"filler_{s}", 0) + more > 200:
                    continue
                old = copy.deepcopy(pls)
                c0, w0 = list(cab["center_xz"]), cab["size_m"][0]
                o = cab["cab"]["outer_mm"]
                self._cab_resized(cab, self._cab_cfg({**cab["cab"], "outer_mm": {**o, "w": o["w"] + more},
                                                      "parts": {**parts, f"filler_{s}": parts.get(f"filler_{s}", 0) + more}}))
                u, _f = _uf(cab["yaw_rad"])
                cab["center_xz"] = [c0[i] - sign * u[i] * more / 2000 for i in (0, 1)]  # 벽 쪽 끝은 그 자리
                self._cab_reflow(room, p, cab, c0, w0, fixed=True)
                if self._cab_bumps(room, p, old):  # 반대쪽이 막혀 있으면 넣지 않는다 (판정이 이유를 알린다)
                    for x, q in zip(pls, old):
                        x.clear()
                        x.update(q)

    def _cab_bumps(self, room, p: dict, old: list[dict]) -> bool:
        """old에서 자리·크기가 바뀐 장이 다른 것과 새로 겹치는지."""
        was = {q["placement_id"]: q for q in old}
        pls = p["scene_state"]["placements"]
        moved = [x for x in pls if x.get("cab") and (x["center_xz"] != was[x["placement_id"]]["center_xz"] or x["size_m"] != was[x["placement_id"]]["size_m"])]
        ids = {x["placement_id"] for x in moved}
        obs = self._obstacles(room, p, [*ids, *(y["placement_id"] for y in pls if y.get("in_cab") in ids)])
        return any(penetration(body(x), o)[0] > max(0.0, penetration(body(was[x["placement_id"]]), o)[0]) + EPS_M for x in moved for o in obs)

    def _cab_back_gap(self, prod, room_mm: float) -> float:
        """장 안 가전 등 뒤에 남길 여유(mm): 설치 공간 깊이 - 몸체 깊이 (값이 없으면 빌려 온 값), 장 안쪽을 넘지 않게."""
        need = borrow_need(prod, self.catalog.products) or _need(prod)[0]
        if need.get("d") is None or prod.product_dims_mm.d is None:
            return 0.0
        return max(0.0, min(need["d"] - prod.product_dims_mm.d, room_mm))

    def cabinet_fit_size(self, kind: str, sku: str, parts: dict | None = None) -> dict:
        """놓기 전 미리보기: 이 가전을 넣어 새로 만들 장의 외경 (add_cabinet과 같은 계산)."""
        if kind not in KINDS or KINDS[kind]["stage"] != 1 or not KINDS[kind].get("host"):
            raise self._invalid(f"가전을 넣는 장이 아니에요: {kind}")
        self._cab_category_ok(kind, sku)
        cfg = self._cab_fit(kind, sku, self._cab_cfg({"kind": kind, "mode": "new", "parts": parts or {}}))
        return {"kind": kind, "sku": sku, "outer_mm": cfg["outer_mm"], "inside_mm": {a: v for a, v in interior(cfg).items() if a in "whd"}}

    @staticmethod
    def _invalid(msg: str):
        from .service import Invalid
        return Invalid(msg)

    def _cab_cfg(self, cfg: dict) -> dict:
        try:
            return normalize(cfg)
        except ValueError as e:
            raise self._invalid(str(e)) from None

    def add_cabinet(self, pid: str, kind: str, mode: str = "new", sku: str | None = None, center_xz=None, yaw_rad: float = 0.0,
                    outer_mm: dict | None = None, measured_mm: dict | None = None, parts: dict | None = None,
                    finish: dict | None = None, glass: str | None = None, snap: bool = True, base_mm: float | None = None,
                    join: str | None = None) -> dict:
        """맞춤장을 놓는다. 새 장 설계에 공식 기준이 있는 가전을 고르면 안쪽 권장 치수에 맞춰 외경을 정한다.
        base_mm: 거는 장의 밑면 높이 (정면도에서 높이를 정해 놓을 때). 바닥에 서는 장은 받지 않는다.
        join: 이 맞춤장이 든 세트에 같이 넣는다. 만들기와 같은 저장에서 묶는다 (따로 묶으면 가끔 빠졌다).
        거는 장을 세트에 넣을 때 밑면 높이를 안 주면 위 끝을 세트에서 가장 높은 장 위 끝에 맞춘다."""
        if kind not in KINDS or KINDS[kind]["stage"] != 1:
            raise self._invalid(f"놓을 수 없는 장: {kind}")
        if base_mm is not None and not KINDS[kind].get("hang"):
            raise self._invalid("밑면 높이는 벽에 거는 장만 정할 수 있어요")
        if sku:
            self._cab_category_ok(kind, sku)
        if mode == "new" and kind == "dishwasher" and sku and "toe_kick" not in (parts or {}):
            rule = self.cab_rules.get(sku)
            if rule and rule.get("dishwasher_site"):
                parts = {**(parts or {}), "toe_kick": rule["toe_kick_mm"]["nominal"]}
        mates = []
        if join:
            p0 = self.get_project(pid)
            if not self._find_placement(p0, join).get("cab"):
                raise self._invalid("세트에 넣을 기준이 맞춤장이 아니에요")
            g = next((g for g in self._groups(p0) if join in g["ids"]), None)
            mates = g["ids"] if g else [join]
            if base_mm is None and KINDS[kind].get("hang"):
                h = (outer_mm or {}).get("h") or KINDS[kind]["outer"][1]
                tops = [((q.get("base_m") or 0) + q["size_m"][1]) * 1000 for q in p0["scene_state"]["placements"] if q["placement_id"] in mates]
                if tops and max(tops) - h >= KINDS[kind]["hang"]:
                    base_mm = round(max(tops) - h)
        base = {"kind": kind, "mode": mode, "parts": parts or {}, "finish": finish or {}}
        if base_mm is not None:
            base["base_mm"] = base_mm
        if outer_mm:
            base["outer_mm"] = outer_mm
        if measured_mm is not None:
            base["measured_mm"] = measured_mm
        if glass:
            base["glass"] = glass
        cfg = self._cab_cfg(base)
        if mode == "new" and sku and not KINDS[kind].get("fixed"):
            # 옆에 붙이기·정면도처럼 겉 크기를 받아도 부재(위 수납장·가전 칸 높이)는 제품 규격으로 잡는다 (지예 12-19: 붙인 장이 설치 불가)
            fit = self._cab_fit(kind, sku, cfg)
            if outer_mm:
                parts_ = dict(fit["parts"])
                if kind in UPPER_BAYS:  # 받은 겉 높이와의 차이는 위 수납장이 가진다
                    parts_["upper_h"] = max(0, min(PART_RANGE["upper_h"][1], parts_["upper_h"] + cfg["outer_mm"]["h"] - fit["outer_mm"]["h"]))
                fit = self._cab_cfg(self._cab_held({**fit, "outer_mm": {**fit["outer_mm"], **cfg["outer_mm"]}, "parts": parts_}, sku))
                if join and center_xz is not None:  # 키운 만큼 기준 장 반대쪽·앞으로 (붙은 옆면·뒷면은 그대로. 리허설 12-21: 오븐장이 김치냉장고장과 겹침)
                    host = self._find_placement(p0, join)
                    u, f = _uf(yaw_rad)
                    side = 1 if sum((center_xz[i] - host["center_xz"][i]) * u[i] for i in (0, 1)) >= 0 else -1
                    dw, dd = ((fit["outer_mm"][a] - cfg["outer_mm"][a]) / 2000 for a in "wd")
                    center_xz = [center_xz[i] + u[i] * side * dw + f[i] * dd for i in (0, 1)]
            cfg = fit
        size = [cfg["outer_mm"][a] / 1000 for a in "whd"]
        sku_cab = f"{PREFIX}cab_{kind}"
        # 거는 장의 높이를 안 정했으면 비워 둔다: place_at이 옆 장 줄(없으면 기본 높이)에 건다
        base_m = cfg["base_mm"] / 1000 if "base_mm" in cfg and (base_mm is not None or not KINDS[kind].get("hang")) else None
        if center_xz is None:
            out = self.auto_place(pid, sku_cab, size_m=size)
        else:
            out = self.place_at(pid, sku_cab, center_xz, yaw_rad, snap=snap, size_m=size, base_m=base_m, slot=False)
        cab_id = out["placement"]["placement_id"]
        p = self.get_project(pid)
        x = self._find_placement(p, cab_id)
        x["cab"] = cfg
        if KINDS[kind].get("hang"):
            cfg["base_mm"] = round(x["base_m"] * 1000)
        if kind == "counter" and base_m is not None:
            x["base_m"], x["float"] = base_m, True
        if mates:  # create_group과 같은 규칙: 다른 세트에서는 빼고 새 세트 하나로
            ids = list(dict.fromkeys([*mates, cab_id]))
            rest = [{**g, "ids": [i for i in g["ids"] if i not in ids]} for g in self._groups(p)]
            old = next((g for g in self._groups(p) if join in g["ids"]), None)
            p["scene_state"]["groups"] = [g for g in rest if len(g["ids"]) >= 2] + [{"group_id": old["group_id"] if old else _gid(), "ids": ids}]
        if sku:
            self._save_project(p)
            return self.set_cabinet_appliance(pid, cab_id, sku, resize=False)
        room = self.get_room(pid)
        self._cab_mate_rules(room, p)
        self._rejudge_all(room, p)
        self._save_project(p)
        return self._cab_done(pid, cab_id)

    def set_cabinet(self, pid: str, placement_id: str, patch: dict) -> dict:
        """부재·외경·모드·실측·마감·유리를 바꾼다. 새 장은 안쪽을 다시 계산하고, 기존 장은 실측값을 그대로 쓴다."""
        room, p = self.get_room(pid), self.get_project(pid)
        x = self._find_placement(p, placement_id)
        if not x.get("cab"):
            raise self._invalid("맞춤장이 아니에요")
        cur = copy.deepcopy(x["cab"])
        for k in ("outer_mm", "parts", "measured_mm", "finish"):
            if patch.get(k) is not None:
                cur[k] = cab_inner.merge_parts(cur.get(k), patch[k]) if k == "parts" else {**(cur.get(k) or {}), **patch[k]}
        new = patch.get("parts") or {}
        forget_finish_tints(cur, patch.get("finish") or {})
        for k in ("mode", "glass", "base_mm"):
            if patch.get(k) is not None:
                cur[k] = patch[k]
        if cur.get("mode") == "existing" and "measured_mm" not in cur:
            cur["measured_mm"] = {a: None for a in "whd"}  # 기존 장으로 바꾸면 실측을 새로 넣는다
        if cur.get("mode") == "new":
            cur.pop("measured_mm", None)
        if patch.get("inside_mm"):  # 가전 칸 안쪽을 직접 (지예 12-17). 겉 크기·칸 높이는 그만큼 따라간다
            if cur.get("mode") != "new":
                raise self._invalid("기존 장은 안쪽 실측값을 넣어 주세요")
            want = {a: v for a, v in patch["inside_mm"].items() if v is not None}
            cur = with_inside(cur, want)
            got = interior(cur)
            if any(abs(got[a] - v) > 0.5 for a, v in want.items()):
                raise self._invalid("안쪽은 겉 크기 안에서만 바꿀 수 있어요")
        app = next((y for y in p["scene_state"]["placements"] if y.get("in_cab") == placement_id), None)
        want = self._cab_cfg(cur)
        if new.get("inner") and not patch.get("outer_mm"):  # 방금 넣은 칸 치수는 장 안에 그대로 들어가야 한다 (되돌리기는 겉 크기를 같이 보낸다)
            try:
                had = x["cab"]["parts"].get("inner") or {}
                cab_inner.check(want, [k for k, v in (want["parts"].get("inner") or {}).items() if v != had.get(k)])
            except ValueError as e:
                raise self._invalid(str(e)) from None
        # 안쪽 크기가 바뀔 때만 본다: 문짝·마감만 바꾸는데 예전 장 크기가 달라지지 않게
        cfg = self._cab_cfg(self._cab_held(want, app["sku"])) if app and interior(want) != interior(x["cab"]) else want
        was = (list(x["center_xz"]), x["size_m"][0])
        size0 = list(x["size_m"])
        self._cab_resized(x, cfg)
        if patch.get("center_xz") is not None:  # 3D에서 끝을 끌어 늘인 장: 잡지 않은 끝이 그대로 있게 화면이 계산한 가운데
            c = [float(v) for v in patch["center_xz"]]
            for axis, a, n in zip(_uf(x["yaw_rad"]), "wd", (0, 2)):  # 설치 규격 때문에 덜 바뀐 만큼은 끈 쪽 끝에서만 되돌린다
                ask, got = want["outer_mm"][a] / 1000, cfg["outer_mm"][a] / 1000
                by = sum((c[i] - was[0][i]) * axis[i] for i in (0, 1))
                pulled = 1 if abs(by + (ask - size0[n]) / 2) >= abs(by - (ask - size0[n]) / 2) else -1
                c = [c[i] + axis[i] * pulled * (got - ask) / 2 for i in (0, 1)]
            x["center_xz"] = c
        self._cab_reflow(room, p, x, *was, fixed=patch.get("center_xz") is not None)
        if app is not None:  # 장 안 가전도 새 장 자리에
            app["center_xz"], app["yaw_rad"] = self._cab_slot(x, app["size_m"], app["sku"], app.get("cab_off_mm") or 0)
        if "base_mm" in cfg and x.get("hung"):
            x["base_m"] = cfg["base_mm"] / 1000
        self._cab_mate_rules(room, p)
        self._rejudge_all(room, p)
        self._save_project(p)
        out = self._cab_done(pid, placement_id)
        out["held"] = (self._cab_held_note(app, want, cfg) if app else None) or self._cab_mate_note(cfg, out["placement"]["cab"])
        return out

    def _cab_held_note(self, app: dict, want: dict, got: dict) -> str | None:
        """바꾸려던 크기를 설치 규격에서 멈췄으면 화면에 알릴 한 줄."""
        a0, a1 = interior(want), interior(got)
        cut = [f"{AXES[a]} {a1[a]:,} mm" for a in "whd" if a0[a] != a1[a]]
        return f"{self._label(app)} 설치 규격에 맞게 안쪽 {'·'.join(cut)}를 지켰어요" if cut else None

    @staticmethod
    def _cab_mate_note(asked: dict, now: dict) -> str | None:
        """고친 값이 옆 제품 설치 규칙(_cab_mate_rules) 때문에 달라졌으면 알릴 한 줄."""
        what = [ko for ko, a, b in (("걸레받이 높이", asked["parts"].get("toe_kick"), now["parts"].get("toe_kick")),
                                    ("문 여는 쪽", asked["parts"].get("hinge"), now["parts"].get("hinge")),
                                    ("손잡이", asked["finish"]["handle"], now["finish"]["handle"])) if a != b]
        return f"옆 제품 설치 규칙에 맞게 정했어요: {'·'.join(what)}" if what else None

    def _cab_reflow(self, room, p: dict, x: dict, c0, w0: float, fixed: bool = False) -> None:
        """세트 안 장의 폭이 바뀌면 같은 줄(같은 방향·높이가 겹치는) 옆 장을 그만큼 비켜 세운다 (지예 12-17).
        가운데 장은 제자리에서 양쪽으로 반씩. 한쪽이 벽 등에 막히면 다른 쪽이 다 받는다. 둘 다 막히면 거절."""
        g = next((g for g in self._groups(p) if x["placement_id"] in g["ids"]), None)
        dw = x["size_m"][0] - w0
        if g is None or abs(dw) < 1e-9 or (x.get("cab") or {}).get("run"):
            return
        u, f = _uf(x["yaw_rad"])
        pls = p["scene_state"]["placements"]
        along = lambda c: sum((c[i] - c0[i]) * u[i] for i in (0, 1))  # noqa: E731
        lo, hi = span(x, outer=True)
        sides = {-1: [], 1: []}
        for q in pls:
            if q["placement_id"] not in g["ids"] or q is x or not q.get("size_m") or abs(math.remainder(q["yaw_rad"] - x["yaw_rad"], math.tau)) > 1e-3:
                continue
            ql, qh = span(q, outer=True)
            a = along(q["center_xz"])
            if abs(sum((q["center_xz"][i] - c0[i]) * f[i] for i in (0, 1))) > 1.0 or ql >= hi - 1e-6 or qh <= lo + 1e-6:
                continue
            if a - q["size_m"][0] / 2 >= w0 / 2 - REFLOW_TOUCH_M:
                sides[1].append(q)
            elif a + q["size_m"][0] / 2 <= -w0 / 2 + REFLOW_TOUCH_M:
                sides[-1].append(q)
        movers = [x, *sides[-1], *sides[1]]
        ride = {y["placement_id"]: y for y in pls if y.get("in_cab") in {m["placement_id"] for m in movers}}
        obs = self._obstacles(room, p, [m["placement_id"] for m in movers] + list(ride))
        olds = {m["placement_id"]: body({**m, "center_xz": c0, "size_m": [w0, *m["size_m"][1:]]} if m is x else m) for m in movers}
        new_c = along(x["center_xz"])  # 화면이 정한 가운데 (끝 끌기) 또는 제자리
        plans = [new_c] if fixed else [0.0, dw / 2, -dw / 2]  # 양쪽 반씩, 오른쪽만, 왼쪽만
        for cx in plans:
            gl, gr = dw / 2 - cx, dw / 2 + cx  # 왼쪽·오른쪽으로 는 만큼
            moved = {x["placement_id"]: [c0[i] + u[i] * cx for i in (0, 1)]}
            for sgn, grow in ((-1, gl), (1, gr)):
                for q in sides[sgn]:
                    moved[q["placement_id"]] = [q["center_xz"][i] + u[i] * sgn * grow for i in (0, 1)]
            ok = all(penetration(body({**m, "center_xz": moved[m["placement_id"]]}), o)[0] <= max(0.0, penetration(olds[m["placement_id"]], o)[0]) + EPS_M
                     for m in movers for o in obs)
            if ok or fixed:
                for m in movers:
                    m["center_xz"] = moved[m["placement_id"]]
                return
        raise self._invalid("양옆이 막혀 이 장을 넓힐 자리가 없어요")

    def even_cabinets(self, pid: str, ids: list[str], what: str) -> dict:
        """고른 맞춤장 맞추기 (지예 12-17, Ctrl+클릭으로 여럿 고른 뒤).
        w: 양옆 가장 가까운 장(없으면 고른 것 양 끝) 사이를 같은 너비로 나눠 빈틈없이 채운다.
        h: 바닥에 서는 낮은 장(하부장·싱크·식기세척기…)은 그중 가장 높은 장 높이로 (서로 붙어 있어야 한다).
           벽에 거는 장은 크기는 그대로 두고 위 끝을 가장 높은 장 위 끝에 (지예 12-19). 키큰장·냉장고장은 빠진다.
        d: 가장 깊은 장 깊이로, 뒷면은 벽에 가장 가까운 장에 맞춰 앞면을 한 줄로 (지예 12-19: 상·하부장 깊이)."""
        room, p = self.get_room(pid), self.get_project(pid)
        ids = list(dict.fromkeys(ids))
        xs = [self._find_placement(p, i) for i in ids]
        if any(not x.get("cab") for x in xs):
            raise self._invalid("맞춤장만 골라 주세요")
        x0, o = xs[0], list(xs[0]["center_xz"])  # 기준점은 옮기기 전 자리로 고정
        u, f = _uf(x0["yaw_rad"])
        along = lambda q: sum((q["center_xz"][i] - o[i]) * u[i] for i in (0, 1))  # noqa: E731
        row = lambda q: (q.get("cab") and abs(math.remainder(q["yaw_rad"] - x0["yaw_rad"], math.tau)) < 1e-3  # noqa: E731
                         and abs(sum((q["center_xz"][i] - o[i]) * f[i] for i in (0, 1))) < 1.0)
        if not all(row(x) for x in xs):
            raise self._invalid("같은 벽 한 줄에 선 장끼리만 맞춰요")
        pls = p["scene_state"]["placements"]
        app_of = lambda x: next((y for y in pls if y.get("in_cab") == x["placement_id"]), None)  # noqa: E731
        was = {x["placement_id"]: (copy.deepcopy(x["cab"]), list(x["center_xz"]), list(x["size_m"]), self.space_verdict(app_of(x) or {}), x.get("base_m"), self.space_verdict(x)) for x in xs}
        picked, hung = xs, []
        if what == "h":
            hung = [x for x in xs if x.get("hung")]
            xs = [x for x in xs if KINDS.get(x["cab"]["kind"], {}).get("band") == "base" and not x.get("hung")]
            hung, xs = hung if len(hung) > 1 else [], xs if len(xs) > 1 else []
        if len(xs) < 2 and not hung:
            raise self._invalid("높이를 맞출 상부장끼리 또는 낮은 장(하부장·싱크·식기세척기)끼리 두 개 이상 골라 주세요" if what == "h" else "맞출 장을 두 개 이상 골라 주세요")
        xs.sort(key=along)
        edges = [(along(x) - x["size_m"][0] / 2, along(x) + x["size_m"][0] / 2) for x in xs]
        if what == "h":
            if any(abs(edges[k + 1][0] - edges[k][1]) > REFLOW_TOUCH_M for k in range(len(xs) - 1)):
                raise self._invalid("서로 붙어 있는 장끼리만 높이를 맞춰요")
            top = max((x["cab"]["outer_mm"]["h"] for x in xs), default=0)
            for x in xs:
                self._cab_resized(x, self._cab_cfg({**x["cab"], "outer_mm": {**x["cab"]["outer_mm"], "h": top}}))
            line = max((x["base_m"] + x["size_m"][1] for x in hung), default=0)
            for x in hung:
                x["base_m"] = round(line - x["size_m"][1], 3)
                x["cab"] = {**x["cab"], "base_mm": round(x["base_m"] * 1000)}
        elif what == "d":
            depth = lambda q: sum((q["center_xz"][i] - o[i]) * f[i] for i in (0, 1)) - q["size_m"][2] / 2  # noqa: E731
            wall, d = min(map(depth, xs)), max(x["cab"]["outer_mm"]["d"] for x in xs)
            for x in xs:
                self._cab_resized(x, self._cab_cfg({**x["cab"], "outer_mm": {**x["cab"]["outer_mm"], "d": d}}))
                gap = wall - depth(x)
                x["center_xz"] = [x["center_xz"][i] + f[i] * gap for i in (0, 1)]
        else:
            lo = min(span(x, outer=True)[0] for x in xs)
            hi = max(span(x, outer=True)[1] for x in xs)
            chosen = {x["placement_id"] for x in xs}
            ls, rs = [], []  # 고른 줄 양옆에서 높이가 겹치는 장의 맞닿는 끝 (1 m 안)
            for q in p["scene_state"]["placements"]:
                if q["placement_id"] in chosen or not row(q):
                    continue
                ql, qh = span(q, outer=True)
                if ql >= hi - 1e-6 or qh <= lo + 1e-6:
                    continue
                a, hw = along(q), q["size_m"][0] / 2
                if edges[0][0] - 1.0 < a + hw <= edges[0][0] + REFLOW_TOUCH_M:
                    ls.append(a + hw)
                if edges[-1][1] - REFLOW_TOUCH_M <= a - hw < edges[-1][1] + 1.0:
                    rs.append(a - hw)
            left, right = max(ls, default=edges[0][0]), min(rs, default=edges[-1][1])  # 가장 가까운 장까지 채운다
            # 제품이 든 장은 설치 규격 폭을 벗어나면 그 폭을 지키고, 남은 폭을 다른 장이 똑같이 나눈다 (지예 12-19)
            wide = lambda x, mm: self._cab_held({**x["cab"], "outer_mm": {**x["cab"]["outer_mm"], "w": mm}}, (app_of(x) or {}).get("sku"))["outer_mm"]["w"]  # noqa: E731
            lock: dict = {}
            while True:
                free = [x for x in xs if x["placement_id"] not in lock]
                if not free:
                    break
                w = (right - left - sum(lock.values())) / len(free)
                more = {x["placement_id"]: wide(x, x["cab"]["outer_mm"]["w"]) / 1000 for x in free if abs(wide(x, w * 1000) - w * 1000) > 0.5}
                if not more:
                    break
                lock.update(more)
            if (not free and abs(right - left - sum(lock.values())) > 2e-3) or (free and w < 0.1):
                raise self._invalid("제품 설치 규격을 지키면 같은 너비로 채울 수 없어요. 양옆 장을 옮기거나 고른 장을 바꿔 주세요")
            at = left
            for x in xs:
                xw = lock.get(x["placement_id"], w)
                self._cab_resized(x, self._cab_cfg({**x["cab"], "outer_mm": {**x["cab"]["outer_mm"], "w": round(xw * 1000)}}))
                d = at + xw / 2 - along(x)
                at += xw
                x["center_xz"] = [x["center_xz"][i] + u[i] * d for i in (0, 1)]
            self._cab_mate_rules(room, p)
        self._rejudge_all(room, p)
        # 장 안 가전 설치 규격을 깨는 장은 맞추지 않는다 (지예 12-17: 장은 제품 설치 규격을 따른다)
        broke = [x for x in picked if (a := app_of(x)) and self.space_verdict(a) == "no_fit" and was[x["placement_id"]][3] != "no_fit"]
        if broke and what == "w":
            raise self._invalid(f"{self._label(app_of(broke[0]))} 설치 규격에 안 맞는 너비가 돼요. 양옆 장을 옮기거나 고른 장을 바꿔 주세요")
        # 올리거나 깊게 해서 벽·다른 가구와 겹치게 된 장도 그대로 둔다
        broke += [x for x in (xs if what == "d" else hung) if x not in broke and self.space_verdict(x) == "no_fit" and was[x["placement_id"]][5] != "no_fit"]
        for x in broke:
            x["cab"], x["center_xz"], x["size_m"] = was[x["placement_id"]][:3]
            x["base_m"] = was[x["placement_id"]][4]
        if broke:
            self._rejudge_all(room, p)
        self._save_project(p)
        out = self._rebuild(pid)
        out["kept"] = [x["placement_id"] for x in broke] if what != "w" else list(lock)  # 설치 규격이나 겹침 때문에 그대로 둔 장
        return out

    def add_cabinet_beside(self, pid: str, host_id: str, kind: str, side: int = 1, parts: dict | None = None,
                           sku: str | None = None) -> dict:
        """맞춤장 옆에 장을 붙여 한 세트로 묶는다 (지예 12-17: 냉장고 장 + 서랍장·키큰장…).
        같은 방향, 옆면을 딱 붙이고 뒷면을 맞춘다. 깊이도 기준 장을 따르고(상부장 포함, 거는 장 옆 바닥 장은 제외), 키큰장끼리는 높이도 맞춘다. 마감은 옆 장 그대로.
        이미 세트(그룹)면 그 세트에 넣는다."""
        if kind not in KINDS or KINDS[kind]["stage"] != 1 or KINDS[kind].get("shape"):
            raise self._invalid(f"옆에 붙일 수 없는 장: {kind}")
        p = self.get_project(pid)
        host = self._find_placement(p, host_id)
        if not host.get("cab"):
            raise self._invalid("맞춤장이 아니에요")
        hk = KINDS.get(host["cab"]["kind"], {})
        o = dict(zip("whd", KINDS[kind]["outer"]))
        if not (hk.get("hang") and not KINDS[kind].get("hang")):  # 붙인 장은 상부장도 기준 장 깊이(앞면)를 따른다. 거는 장 옆 바닥 장만 제 깊이
            o["d"] = host["cab"]["outer_mm"]["d"]
        if KINDS[kind].get("band") == "tall" and hk.get("band") == "tall":
            o["h"] = host["cab"]["outer_mm"]["h"]
        if sku:  # 가전 장은 넣을 제품의 설치 규격 크기 (깊이도 그 제품 기준)
            self._cab_category_ok(kind, sku)
            o = dict(self._cab_fit(kind, sku, self._cab_cfg({"kind": kind, "mode": "new", "parts": parts or {}, "finish": {}}))["outer_mm"])
        u, f = _uf(host["yaw_rad"])
        sgn = 1 if side >= 0 else -1
        along = sgn * (host["size_m"][0] + o["w"] / 1000) / 2
        back = (o["d"] / 1000 - host["size_m"][2]) / 2  # 뒷면을 맞춘다
        # 그쪽에 이미 붙은 장(같은 방향, 높이가 겹치는 장)이 있으면 그 다음으로 (지예 12-17: 같은 쪽에 두 번 붙이면 겹쳤다)
        lo = (KINDS[kind].get("hang") or 0) / 1000
        hi = lo + o["h"] / 1000
        rows = [(sum((q["center_xz"][i] - host["center_xz"][i]) * u[i] for i in (0, 1)), q["size_m"][0], q.get("base_m") or 0.0, q["size_m"][1])
                for q in p["scene_state"]["placements"] if q.get("cab") and q["placement_id"] != host_id
                and abs(math.remainder(q["yaw_rad"] - host["yaw_rad"], math.tau)) < 1e-3
                and abs(sum((q["center_xz"][i] - host["center_xz"][i]) * f[i] for i in (0, 1))) < 1.0]
        for _ in range(len(rows)):
            hit = next((r for r in rows if r[2] < hi - 1e-3 and r[2] + r[3] > lo + 1e-3
                        and abs(r[0] - along) < (r[1] + o["w"] / 1000) / 2 - 1e-3), None)
            if not hit:
                break
            along = hit[0] + sgn * (hit[1] + o["w"] / 1000) / 2
        c = [host["center_xz"][i] + u[i] * along + f[i] * back for i in (0, 1)]
        # shortcut: 막힌 쪽이어도 그 자리에 놓고 판정(빨간색)으로 알린다. 반대쪽 자동 시도는 요청이 오면
        out = self.add_cabinet(pid, kind, "new", sku, c, host["yaw_rad"], o, None, parts,
                               dict(host["cab"].get("finish") or {}), None, snap=False, join=host_id)
        return self._cab_done(pid, out["placement"]["placement_id"])

    def _cabinet_appliance_candidate(self, room, p, cab, sku, resize, new_id):
        placement_id = cab["placement_id"]
        kind = cab["cab"]["kind"]
        pls = p["scene_state"]["placements"]
        old = next((y for y in pls if y.get("in_cab") == placement_id), None)
        if old is not None:
            pls.remove(old)
        if not sku:
            return None
        prod = self._cab_category_ok(kind, sku)
        if resize and cab["cab"]["mode"] == "new" and not KINDS[kind].get("fixed"):  # 일반 가구장은 안 키운다 (지예 12-22)
            cfg = self._cab_fit(kind, sku, cab["cab"])
            if cfg:
                was = (list(cab["center_xz"]), cab["size_m"][0])
                self._cab_resized(cab, cfg)
                self._cab_reflow(room, p, cab, *was)
        d = prod.product_dims_mm
        if d.w is None or d.h is None or d.d is None:
            raise self._invalid("제품 치수 정보가 없어 넣을 수 없어요")
        opt = self._color_option(prod, None)
        size = [d.w / 1000, d.h / 1000, d.d / 1000]
        center, yaw = self._cab_slot(cab, size, sku)
        candidate = {"placement_id": old["placement_id"] if old else new_id(), "sku": sku, "zone_id": None,
                     "center_xz": center, "yaw_rad": yaw, "size_m": size, "wall_id": None,
                     "color": opt.color if opt else None, "hex": opt.hex_approx if opt else None,
                     "verdict": "unknown", "reasons": [], "base_m": 0.0, "on": None, "tabletop": False, "in_cab": placement_id}
        pls.append(candidate)
        self._cab_mate_rules(room, p, wall=True)
        return candidate

    def _cabinet_pose_preview(self, room, p, prod, cabinet_id, selected_id=None):
        """같은 장 넣기 규칙으로 사본을 검사한다. 기존 장도 진단을 보며 넣을 수 있다."""
        from recommender.fit import Verdict
        from recommender.pose import Pose, PoseResult

        shadow = copy.deepcopy(p)
        cab = self._find_placement(shadow, cabinet_id)
        if not cab.get("cab"):
            raise self._invalid("맞춤장이 아니에요")
        app = next((x for x in shadow["scene_state"]["placements"]
                    if x.get("in_cab") == cabinet_id and x["placement_id"] == selected_id and x["sku"] == prod.sku), None)

        def judged(app):
            pose = Pose(tuple(app["center_xz"]), app["yaw_rad"])
            result = PoseResult(Verdict(app["verdict"]), pose, app["reasons"], size_m=app["size_m"], base_m=app["base_m"])
            return pose, self._appliance_site_pose(room, shadow, prod, result, app["placement_id"])

        fresh = app is None
        if fresh:
            app = self._cabinet_appliance_candidate(room, shadow, cab, prod.sku, False, lambda: "__cabinet_preview__")
        self._cabinets_sync(shadow, room)
        pose, result = judged(app)
        # 새 장은 장 판정만이 아니라 LGE.COM 설치 여유(광파오븐 옆 100 mm 등)가 모자라도 제품 규격대로 키운다 (넣기 화면 putInCab과 같은 규칙)
        if fresh and cab["cab"]["mode"] == "new" and not KINDS[cab["cab"]["kind"]].get("fixed") and Verdict.NO_FIT in (Verdict(cab["cab_check"]["verdict"]), result.verdict):
            app = self._cabinet_appliance_candidate(room, shadow, cab, prod.sku, True, lambda: "__cabinet_preview__")
            self._cabinets_sync(shadow, room)
            pose, result = judged(app)
        report = cab["cab_check"]
        gaps = self._gaps(room, shadow, prod, pose, app["placement_id"], app["base_m"], cabinet_id=cabinet_id)
        checks = self._placement_checks(room, shadow, prod, result, app["placement_id"])
        checks.extend({
            **axis, "code": f"cabinet_{axis['axis']}",
            "status": "blocked" if axis["verdict"] == "no_fit" else "check", "detail": axis.get("note", ""),
        } for axis in report.get("axes", []) if axis.get("verdict") != "fit")
        geometry = {item["code"]: item for group in (report.get("review") or {}).get("groups", [])
                    for item in group["items"]}
        for item in report.get("checks", []):
            if item.get("status") in ("ok", "na"):
                continue
            detail = geometry.get(item["code"], {})
            have, need = item.get("have_mm", detail.get("have_mm")), item.get("need_mm", detail.get("need_mm"))
            check = {**item, "have_mm": have, "need_mm": need}
            if have is not None and need is not None and "short_mm" not in check:
                check["short_mm"] = max(0, round(need - have, 1))
            checks.append(check)
        return {"sku": prod.sku, "cabinet_id": cabinet_id, "cabinet_check": report, "can_place": True,
                "verdict": result.verdict.value, "reasons": result.reasons, "gaps": gaps, "placement_checks": checks,
                "pose": {"center_xz": app["center_xz"], "yaw_rad": pose.yaw_rad, "wall_id": None},
                "base_m": app["base_m"], "size_m": app["size_m"]}

    def set_cabinet_appliance(self, pid: str, placement_id: str, sku: str | None, resize: bool = False) -> dict:
        """장에 가전을 넣거나 바꾸거나 뺀다. 기존 장은 크기를 그대로 둔다."""
        room, p = self.get_room(pid), self.get_project(pid)
        cab = self._find_placement(p, placement_id)
        if not cab.get("cab"):
            raise self._invalid("맞춤장이 아니에요")
        self._cabinet_appliance_candidate(room, p, cab, sku, resize, lambda: self.db.next_id("pl"))
        self._rejudge_all(room, p)
        self._save_project(p)
        return self._cab_done(pid, placement_id)

    def cabinet_finish(self, pid: str, ids: list[str], part: str, finish: str) -> dict:
        """고른 장 여러 개에 같은 마감을 한 번에."""
        room, p = self.get_room(pid), self.get_project(pid)
        cabs = [self._find_placement(p, i) for i in ids]
        if not cabs or any(not x.get("cab") for x in cabs):
            raise self._invalid("맞춤장만 마감을 한 번에 바꿀 수 있어요")
        for x in cabs:
            if part == "glass":
                x["cab"] = self._cab_cfg({**x["cab"], "glass": finish}) if "glass" in x["cab"] else x["cab"]
            else:
                cfg = {**x["cab"], "finish": {**x["cab"]["finish"], part: finish}}
                forget_finish_tints(cfg, (part,))
                x["cab"] = self._cab_cfg(cfg)
        self._save_project(p)
        out = self._rebuild(pid)
        out["placements"] = [self._find_placement(self.get_project(pid), i) for i in ids]
        return out

    # ---- 추가 부품·검사 공간 (팀원 키트 1단계, 개발용 데모) ----
    @staticmethod
    def _addon_demo_on() -> bool:
        return os.getenv("CAB_ADDON_DEMO", "0") == "1"

    def cabinet_addons(self) -> dict:
        """붙일 수 있는 추가 부품 목록. enabled가 False면 붙이기는 꺼져 있다 (저장된 부품은 계속 보인다)."""
        return {"enabled": self._addon_demo_on(), "addons": cab_addons.catalog(),
                "note": "검사용 데모 치수예요. 실제 제품 설치 치수가 아니라서 설치 가능 여부는 말하지 않아요."}

    def set_cabinet_addon(self, pid: str, placement_id: str, addon: str, on: bool = True, mirror: bool = False) -> dict:
        """기존 장에 추가 부품을 붙이거나 뗀다. 장 자체(외경·부재·마감)는 바꾸지 않고 기록만 더한다.
        부품·검사 공간은 놓인 물건이 아니라서 구매 목록·금액에 들어가지 않는다. 실패하면 아무것도 바꾸지 않는다."""
        if not self._addon_demo_on():
            raise self._invalid("추가 부품은 개발용 데모예요. 서버 설정 CAB_ADDON_DEMO=1에서만 붙이거나 뗄 수 있어요")
        p = self.get_project(pid)
        x = self._find_placement(p, placement_id)
        if not x.get("cab"):
            raise self._invalid("맞춤장이 아니에요")
        cur = copy.deepcopy(x["cab"])
        recs = list(cur.get("addons") or [])
        if on:
            try:
                recs.append(cab_addons.attach(cur, addon, host_id=placement_id, mirror=mirror))
            except ValueError as e:
                raise self._invalid(str(e)) from None
        else:
            left = [r for r in recs if r["addon"] != addon]
            if len(left) == len(recs):
                raise self._invalid("이 장에 붙어 있지 않은 부품이에요")
            recs = left
        x["cab"] = self._cab_cfg({**cur, "addons": recs})
        self._save_project(p)
        out = self._cab_done(pid, placement_id)
        out["addon_review"] = cab_addons.review(out["placement"]["cab"])
        return out

    def _cab_done(self, pid: str, placement_id: str) -> dict:
        out = self._rebuild(pid)
        q = self.get_project(pid)
        out["placement"] = self._find_placement(q, placement_id)
        out["scene_state"] = q["scene_state"]
        return out


def _ray_seg(o, d, a, b) -> float | None:
    """반직선 o + t·d (t ≥ 0)가 선분 ab와 만나는 t (m). 안 만나면 None."""
    ex, ez = b[0] - a[0], b[1] - a[1]
    den = d[0] * ez - d[1] * ex
    if abs(den) < 1e-9:
        return None
    wx, wz = a[0] - o[0], a[1] - o[1]
    t = (wx * ez - wz * ex) / den
    s = (wx * d[1] - wz * d[0]) / den
    return t if t >= 0 and -1e-6 <= s <= 1 + 1e-6 else None


def is_cab(sku: str | None) -> bool:
    return cab_kind(sku) is not None
