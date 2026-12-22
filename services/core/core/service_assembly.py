"""빌트인 주방 설계안 (KitchenAssembly): 벽 하나 자동 채움 · 가전 교체 재조정 · 연속 상판·걸레받이 (docs/builtin-layout/PLAN.md).

- 설계 기준 데이터는 scene_state.kitchen_assembly (schema_version 있음). 장 3D는 기존 벽면 세트(cab_runs + decor:cab_*)로 만든다.
  그래서 벽면 맞춤가구 편집기·장 패널·판정이 그대로 동작하고, 세트가 바뀌면 상판·걸레받이를 다시 계산한다(_asm_refresh).
- 배치 계산은 recommender.autofill(순수 함수), 가전 장 치수는 모델별 공식 기준(_run_cfg → suggest)만 쓴다.
- 미리보기는 사본에만 적용하고 저장하지 않는다. 확정만 저장한다. 안 되는 조합은 억지로 만들지 않고 까닭만 돌려준다.
"""
from __future__ import annotations

import copy
import math

from recommender.assembly import (BASE_H, COUNTER_ROLES, ROLE_OF_KIND, SCHEMA_VERSION, doors_for, finishes, migrate, new_assembly, rule,
                                  wall_run)
from recommender.autofill import fill_wall
from recommender.cabinet import KINDS, counter_height, interior
from .decor import PREFIX
from .service_runs import CORNER_GAP_M, NEAR_WALL_MM, app_keep_home
from recommender.pose import wall_obstacles
from recommender.runs import TIERS, WALL_GAP_MM, frame, from_s, layout, to_s

PLINTH_T_MM = 18  # 걸레받이 판 두께 (cabinet.js PANEL과 같은 값)
LIMIT_END_MM = 5  # 영역 끝이 벽 끝에서 이만큼 안이면 반올림 차이로 보고 벽 끝(모서리)으로 둔다
APP_SLOTS = {"fridge": ("refrigerator", "bay_fridge"), "dishwasher": ("dishwasher", "bay_dishwasher"),
             "cooktop": ("cooktop", "bay_cooktop")}
ROLES = ("tall", "sink", "dishwasher", "cooktop")
SLOT_KIND = {"fridge": "fridge", "dishwasher": "dishwasher", "cooktop": "cooktop_base", "oven": "oven_tall"}


class AssemblyMixin:
    # ---- 데이터 ----
    @staticmethod
    def _asm(p: dict) -> dict | None:
        cur = p["scene_state"].get("kitchen_assembly")
        if cur is None or cur.get("schema_version") == SCHEMA_VERSION:
            return cur  # 같은 객체를 돌려준다 (고친 내용이 장면에 그대로 남게)
        a = migrate(cur)
        p["scene_state"]["kitchen_assembly"] = a
        return a

    def _has_kitchen_motion_evidence(self, sku: str) -> bool:
        """새 추천에 필요한 가전 개폐 자료가 있거나 개폐 검사가 필요 없는 제품이다."""
        from recommender.appliance_motion import models, motion_applicable

        return sku in models() or not motion_applicable(self.catalog.get(sku))

    def _asm_default_apps(self) -> dict:
        """고른 가전이 없을 때는 개폐 검증이 가능한 모델 중 카탈로그의 우선순위를 따른다."""
        out = {}
        for key, (slot, _pre) in APP_SLOTS.items():
            verified = next((c["sku"] for c in self._candidates(slot) if self._has_kitchen_motion_evidence(c["sku"])), None)
            out[key] = {"sku": verified, "recommended": True} if verified else None
        return {"fridges": [out["fridge"]] if out["fridge"] else [], "dishwasher": out["dishwasher"], "cooktop": out["cooktop"]}

    def _asm_item(self, key: str, preset: str, sku: str | None, recommended: bool, parts: dict | None = None) -> dict:
        """가전 장 하나의 외경: 모델 공식 기준(_run_cfg → suggest). 측면 마감판을 붙이면 안쪽은 그대로 두고 외경이 커진다."""
        spec = {"preset": preset, **({"app": {"sku": sku}} if sku else {}), **({"parts": parts} if parts else {})}
        cfg = self._run_cfg(spec, None, sku)
        bay_rule = self._bay_rule({"cab": cfg}, sku) if cfg["kind"] == "fridge" else None
        if bay_rule:
            bands = bay_rule["inner"]["w"]["bands"]
            confirmed = next((b.get("from") for b in bands if b["verdict"] == "fit"), None)
            # 도어부 기준 권장치만으로는 본체의 측면 방열판까지 여유가 확보되지 않을 수 있다.
            if confirmed is not None and (short := confirmed - interior(cfg)["w"]) > 0:
                cfg["outer_mm"]["w"] += short
        # 식기세척기: 연속 상판 아래(하부장 높이 − 상판)가 그 모델 공식 높이 범위(다리 조절 포함) 안이면 하부장과 같은 높이로.
        # 예전엔 권장 820 + 상판으로 850 장을 만들어 상판 아래 60 mm가 비었다. 범위 밖이면 늘리지 않는다
        h = counter_height(cfg, self.cab_rules.get(sku), BASE_H) if sku else None
        if h:
            cfg["outer_mm"] = {**cfg["outer_mm"], "h": h}
        o = cfg["outer_mm"]
        item = {"key": key, "preset": preset, "kind": cfg["kind"], "w": o["w"], "h": o["h"], "d": o["d"], "sku": sku,
                "recommended": recommended}
        if bay_rule:
            from recommender.bay import fridge_wall_filler

            item["wall_filler_mm"] = fridge_wall_filler(bay_rule, cfg)
        if sku and cfg["kind"] == "cooktop_base":
            cm = self.catalog.get(sku).cutout_mm
            if cm.w and cm.d:
                item["cutout_mm"] = {"w": cm.w, "d": cm.d}
        return item

    def _asm_ctx(self, room, p: dict, wall_id: str, apps: dict, tall_side: str | None, skip: set,
                 ends: dict | None = None, spec: dict | None = None) -> tuple[dict, dict]:
        """spec: 이 벽이 맡을 기능(roles: tall·sink·dishwasher·cooktop, 없으면 전부), 코너(corner: {l|r: 옆 벽 장이 차지한 mm}),
        코너에서 시작하는 줄이면 lead. 여러 벽 레이아웃(ㄱ·ㄷ·11자)은 벽마다 이 spec으로 나눠 채운다.
        fridges: 이 벽이 맡을 냉장고 번호(apps.fridges의 순서, 없으면 전부). 보관 구역을 두 벽으로 나눌 때 쓴다. dw_first: 식세기를 싱크 앞에."""
        ends, spec = ends or {}, spec or {}
        roles = set(ROLES if spec.get("roles") is None else spec["roles"])
        corner = spec.get("corner") or {}
        wall = self._wall_info(room, wall_id, p)
        fr = frame(wall)
        lay = layout(wall, {"start_mm": {"base": 0, "wall": 0}, "rows": {}}, {})
        things = [x for x in self._wall_things(p, fr, lay, skip) if x.get("in_cab") not in skip
                  and x["id"] not in (spec.get("reuse_ids") or ())]
        obstacles = self._asm_obstacles(p, fr, things)
        obstacles += self._scan_things(room, p, fr, lay["length_mm"])
        ceil = wall.get("ceiling") or {}
        talls = [self._asm_item(f"fridge{i + 1}", "bay_fridge", f.get("sku"), bool(f.get("recommended")), ends.get(f"fridge{i + 1}"))
                 for i, f in enumerate(apps.get("fridges") or []) if f and (spec.get("fridges") is None or i in spec["fridges"])] if "tall" in roles else []
        if "tall" in roles:  # 키큰장 블록: 냉장고 → 팬트리(냉장고 옆) → 오븐장
            if apps.get("pantry"):
                talls.append(self._asm_item("pantry", "tall_pantry", None, False, ends.get("pantry")))
            if (apps.get("oven") or {}).get("sku"):
                talls.append(self._asm_item("oven", "bay_oven", apps["oven"]["sku"], bool(apps["oven"].get("recommended")), ends.get("oven")))
        base = {"sink": self._asm_item("sink", "sink_800", None, False)} if "sink" in roles else {}
        for key in ("dishwasher", "cooktop"):
            a = apps.get(key)
            if a is not None and key in roles:
                base[key] = self._asm_item(key, APP_SLOTS[key][1], a.get("sku"), bool(a.get("recommended")), ends.get(key))
        L = lay["length_mm"]
        obstacles += self._door_sweeps(room, p, wall_id, fr, L)
        obstacles += self._wall_blocks(room, p, wall, fr, L)
        for side, mm in corner.items():  # 코너: 옆 벽 장이 차지한 자리는 바닥부터 천장까지 비운다
            obstacles.append({"s0": 0 if side == "l" else L - mm, "s1": mm if side == "l" else L, "y0": 0, "y1": 4000})
        for side, mm in (spec.get("reserve") or {}).items():  # 반도형 아일랜드가 벽에 붙을 자리 (그 끝은 열린 끝으로 본다)
            obstacles.append({"s0": 0 if side == "l" else L - mm, "s1": mm if side == "l" else L, "y0": 0, "y1": 4000})
        lim = spec.get("limit")  # 주방 영역이 이 벽의 일부만 덮으면 그 구간 밖은 바닥부터 천장까지 비운다 (core.kitchen_area)
        if lim:
            obstacles += [{"s0": 0, "s1": lim[0], "y0": 0, "y1": 4000}, {"s0": lim[1], "s1": L, "y0": 0, "y1": 4000}]
        ctx = {"length_mm": L, "openings": lay["openings"], "obstacles": obstacles,
               "ends": {s: "corner" if s in corner else "open" if lim and (lim[0] > LIMIT_END_MM if s == "l" else lim[1] < L - LIMIT_END_MM)
                        else "wall" if fr["left" if s == "l" else "right"] > 0 else "open" for s in ("l", "r")},
               "corner_mm": corner, "lead": bool(spec.get("lead")), "dw_first": bool(spec.get("dw_first")),
               "cooktop_first": bool(spec.get("cooktop_first")),
               "ceiling": {"mm": ceil.get("mm"), "ok": bool(ceil.get("ok")), "confirmed": ceil.get("confirmed", True)}, "tall": talls, "base": base, "tall_side": tall_side}
        if spec.get("composition") is not None:
            ctx["composition"] = copy.deepcopy(spec["composition"])
        for key in ("essential_only", "extra_storage_mm", "optional_uppers", "base_order"):
            if key in spec:
                ctx[key] = spec[key]
        return ctx, wall

    def _asm_obstacles(self, p, fr, things):
        """기존 코너 냉장고 앞을 가로지르는 새 장은 문이 열린 뒤에도 사용할 자리를 남긴다."""
        from recommender.appliance_motion import models

        placed = {x["placement_id"]: x for x in p["scene_state"]["placements"]}
        obstacles = []
        for thing in things:
            span = {k: thing[k] for k in ("s0", "s1", "y0", "y1")}
            if thing.get("in_cab") and thing["kind"] == "fridge":
                appliance = placed[thing["id"]]
                yaw = appliance["yaw_rad"]
                if abs(math.cos(yaw - fr["yaw"])) < .35 and (row := models().get(thing["sku"])) and row["parts"]:
                    front = max(part["bounds"][3] for part in row["parts"]) + self.fit_cfg.passage_mm
                    front += ((appliance.get("env_m") or {}).get("front") or 0) * 500
                    center = appliance["center_xz"]
                    s, _ = to_s(fr, [center[0] + math.cos(yaw) * front / 1000,
                                     center[1] + math.sin(yaw) * front / 1000])
                    span.update(s0=min(span["s0"], s), s1=max(span["s1"], s))
            obstacles.append(span)
        return obstacles

    def _scan_things(self, room, p: dict, fr: dict, L: float) -> list[dict]:
        """이 벽에 붙은 스캔 가구(숨기지 않은 것)도 빈 자리에서 뺀다. 예전엔 무시하고 채운 뒤 겹침 판정에서 막혀서,
        벽 끝에 거실장 하나만 있어도 그 벽 전체를 못 썼다. 이제 장 줄이 그 앞에서 멈춘다 (치우면 다시 그 자리까지 쓴다)."""
        hidden, out = set(p["scene_state"].get("hidden_objects") or []), []
        for o in room.objects:
            if o.object_id in hidden:
                continue
            sc, off = to_s(fr, (o.position[0], o.position[2]))
            # 스캔 가구 yaw 0은 폭(w)이 x축을 따른다. 장·가전(placements)은 yaw가 벽 yaw와 같을 때 폭이 벽을 따른다 → π/2 차이
            turn = abs(((o.yaw_rad + math.pi / 2 - fr["yaw"] + math.pi) % (2 * math.pi)) - math.pi)
            w, h, d = o.bbox_m.w * 1000, o.bbox_m.h * 1000, o.bbox_m.d * 1000
            if math.pi / 4 < turn < 3 * math.pi / 4:
                w, d = d, w
            if off - d / 2 > NEAR_WALL_MM or off < 0 or sc + w / 2 < 0 or sc - w / 2 > L:
                continue
            out.append({"s0": max(0.0, round(sc - w / 2, 1)), "s1": min(L, round(sc + w / 2, 1)), "y0": 0,
                        "y1": round((o.position[1] * 1000) + h / 2)})
        return out

    @staticmethod
    def _wall_blocks(room, p: dict, wall: dict, fr: dict, L: float) -> list[dict]:
        """이 벽 가운데에서 방 안쪽으로 선 다른 벽(옆 벽·칸막이)이 장 깊이 안에 들어오면 그 구간을 비운다.
        한 줄로 이어진 벽은 한 벽면으로 묶는데(recommender/wallspan), 스캔에는 옆 벽 너머까지 이어진 짧은 벽 조각이 있어
        묶인 벽 가운데에 옆 벽이 서기도 한다. 예전엔 그 자리에도 장을 채워 모든 안이 '벽을 뚫고 들어감'으로 떨어졌다.
        끝에 붙은 모서리 벽은 벽 길이에서 이미 빠져 있고(_wall_info), 벽 뒤쪽에 붙은 벽은 장 자리가 아니라 보지 않는다."""
        out, lo, hi, gap = [], float(WALL_GAP_MM), WALL_GAP_MM + 600 + 20, CORNER_GAP_M * 1000
        skip = set(wall.get("wall_ids") or [wall["wall_id"]]) | set(p["scene_state"].get("hidden_walls") or [])
        for w in room.walls:
            if w.wall_id in skip:
                continue
            for poly, base in wall_obstacles(w, room.openings):
                pts = [to_s(fr, q) for q in poly]
                ss = [s for s, off in pts if lo < off < hi]
                for (s0, o0), (s1, o1) in zip(pts, pts[1:] + pts[:1]):  # 장 깊이 띠(lo~hi) 안에 든 부분만 잰다
                    ss += [s0 + (s1 - s0) * (c - o0) / (o1 - o0) for c in (lo, hi) if min(o0, o1) < c < max(o0, o1)]
                if not ss or max(ss) <= 0 or min(ss) >= L:
                    continue
                out.append({"s0": round(max(0.0, min(ss) - gap)), "s1": round(min(L, max(ss) + gap)),
                            "y0": round(base * 1000), "y1": 4000})
        return out

    def _door_sweeps(self, room, p: dict, wall_id: str, fr: dict, L: float) -> list[dict]:
        """다른 벽 문이 열리는 자리(문 폭 × 문 폭, 방 안쪽으로 연다고 보수적으로 가정)가 이 벽 장 깊이 안에 들어오면 그 구간을 비운다.
        자리를 다 놓은 뒤 판정(door_blocked)에서 걸리기 전에 처음부터 피한다."""
        out, depth = [], WALL_GAP_MM + 600 + 20
        members = self._wall_info(room, wall_id, p).get("wall_ids", [wall_id])
        for o in room.openings:
            if o.wall_id in members or o.type not in ("door", "opening"):
                continue
            try:
                ofr = frame(self._wall_info(room, o.wall_id, p))
            except Exception:
                continue
            w = room.wall(o.wall_id)
            L0 = ((w.end[0] - w.start[0]) ** 2 + (w.end[1] - w.start[1]) ** 2) ** 0.5 or 1e-9
            u = ((w.end[0] - w.start[0]) / L0, (w.end[1] - w.start[1]) / L0)
            a = (w.start[0] + u[0] * o.offset_m, w.start[1] + u[1] * o.offset_m)
            b = (a[0] + u[0] * o.width_m, a[1] + u[1] * o.width_m)
            # 판정(pose.py 문 앞뒤)과 같게: 벽 면(두께 절반)에서 문짝 폭(최대 0.9 m)만큼, 스캔 여유 0.05 m 더
            v, r = ofr["v"], ofr["face"] + min(o.width_m, 0.9) + 0.05
            pts = [a, b, (a[0] + v[0] * r, a[1] + v[1] * r), (b[0] + v[0] * r, b[1] + v[1] * r)]
            sv = [to_s(fr, q) for q in pts]
            ss, offs = [x[0] for x in sv], [x[1] for x in sv]
            if max(offs) < 0 or min(offs) > depth:
                continue
            s0, s1 = max(0.0, min(ss)), min(L, max(ss))
            if s1 - s0 > 1:
                out.append({"s0": round(s0), "s1": round(s1), "y0": 0, "y1": 2100})
        return out

    @staticmethod
    def _asm_free_apps(p: dict, cab_ids: set) -> None:
        """하우니와 설계하기: 다시 짜는 벽의 장 안 가전도 고객이 가진 가전이다. 장을 바꿔도 지우지 않고 지금 자리에 따로 세워 둔다.
        '현재 자리 유지'면 그대로 장애물이 되고, '이동 허용'(reuse_ids)이면 _asm_reuse_apps가 새 장에 넣는다."""
        for y in p["scene_state"]["placements"]:
            if y.get("in_cab") in cab_ids and not y.get("cab"):
                y.pop("in_cab")
                y.pop("cab_home", None)
                y["cab_made"] = False

    @staticmethod
    def _asm_reuse_apps(p: dict, rows: dict, allow: list[str] | None = None) -> None:
        """설계안 가전 자리에 같은 모델을 이미 따로 놓았으면 하나 더 만들지 않고 그 가전을 장에 넣는다 (한 대에 한 자리씩).
        다시 채우는 장에 이미 같은 모델이 들어 있으면 그대로 둔다. 연결만 한 가전이라 장을 지워도 남고, 처음 자리로 돌아간다 (app_out).
        allow: 하우니와 설계하기에서 고객이 '설계 안에서 이동 허용'을 고른 가전만 (없으면 예전처럼 같은 모델 아무거나)."""
        pls = p["scene_state"]["placements"]
        held = {(y["in_cab"], y.get("sku")) for y in pls if y.get("in_cab")}
        free = [y for y in pls if not y.get("in_cab") and not y.get("cab") and not str(y.get("sku", "")).startswith(PREFIX)
                and (allow is None or y["placement_id"] in allow)]
        for t in TIERS:
            for row in rows[t]:
                sku = (row.get("app") or {}).get("sku")
                y = next((y for y in free if y.get("sku") == sku), None) if sku and (row.get("id"), sku) not in held else None
                if y is not None:
                    free.remove(y)
                    app_keep_home(y)
                    row["app"] = {"id": y["placement_id"]}


    @staticmethod
    def _asm_rows(plan: dict, old_ids: dict, old_cabs: dict) -> dict:
        """자동 채움 결과 → 벽면 세트 요청(절대 위치). 같은 key의 장은 그 장을 이어 써서 색·마감이 남는다."""
        rows = {t: [] for t in TIERS}
        for m in sorted(plan["modules"], key=lambda m: (m["tier"], m["s0"])):
            row = {"s_mm": m["s0"], "fill": bool(m.get("fill")), "gap_mm": 0}
            if m["kind"] == "filler":
                row.update({"kind": "filler", "outer_mm": {"w": m["w"], "h": m["h"], "d": m["d"]}})
            else:
                row["preset"] = m["preset"]
            parts = {}
            if m.get("doors") is not None:
                parts["doors"] = m["doors"]
            for s in ("l", "r"):
                # 계획이 계산한 외경과 일치시킨다. 생략하면 같은 preset의 예전 측판/필러가 병합되어 남는다.
                if f"end_{s}" in KINDS[m["kind"]]["parts"]:
                    parts[f"end_{s}"] = 18 if m.get(f"end_{s}") else 0
                if f"filler_{s}" in KINDS[m["kind"]]["parts"]:
                    parts[f"filler_{s}"] = m.get(f"filler_{s}") or 0
            if parts:
                row["parts"] = parts
            if m["role"] in ("storage", "prep", "upper", "tall"):
                # 기능 preset을 바꿔도 계획에서 검증한 외경을 그대로 생성한다.
                row["outer_mm"] = {k: m[k] for k in "whd"}
            elif m["kind"] in KINDS and KINDS[m["kind"]].get("host"):
                # 가전 장: 계획에 쓴 외경(_asm_item = 모델 공식 기준, 없으면 프리셋 기본) 그대로. 안 넘기면 이어 쓰는 장은
                # 예전 모델 치수가 남아(기준 없는 모델은 suggest가 None) 옆 장과 겹친다
                row["outer_mm"] = {"w": m["w"], "h": m["h"], "d": m["d"]}
            if m.get("align_d"):  # 키큰장 블록 앞면 맞추기 (냉장고장 깊이로)
                row["outer_mm"] = {**row.get("outer_mm", {}), "d": m["d"]}
            if m.get("align_h"):  # 키큰장 블록 윗면 맞추기 (가전 장 높이로)
                row["outer_mm"] = {**row.get("outer_mm", {}), "h": m["h"]}
            if m.get("base_mm") is not None and m["tier"] == "wall":
                row["base_mm"] = m["base_mm"]
            if m.get("sku"):
                row["app"] = {"sku": m["sku"]}
            if m["key"] in old_ids:
                row["id"] = old_ids[m["key"]]
                fin = (old_cabs.get(old_ids[m["key"]]) or {}).get("finish")
                if fin:
                    row["finish"] = fin
            rows[m["tier"]].append(row)
        return rows

    # ---- 상판·걸레받이 다시 계산 (세트가 바뀔 때마다) ----
    def _asm_refresh(self, room, p: dict) -> None:
        """설계안의 벽면 세트마다 지금 장 자리로 연속 상판·걸레받이·틈막이판·측면 마감을 다시 계산한다.
        상판·걸레받이를 맡은 장에는 cab.asm 표시를 붙여 장마다 따로 그리던 상판·걸레받이를 3D에서 숨긴다."""
        pls = p["scene_state"]["placements"]
        for x in pls:
            if x.get("cab"):
                x["cab"].pop("asm", None)
        asm = self._asm(p)
        if asm is None:
            return
        runs = {r["run_id"]: r for r in self._runs(p)}
        by = {x["placement_id"]: x for x in pls}
        keep = []
        for ar in asm["runs"]:
            run = runs.get(ar["run_id"])
            if run is None:
                continue  # 세트를 지웠으면 설계안에서도 뺀다
            try:
                wall = self._wall_info(room, run["wall_id"], p)
            except Exception:
                continue
            cfgs = {r["id"]: by[r["id"]]["cab"] for t in TIERS for r in run["rows"][t] if r["id"] in by}
            lay = layout(wall, run, cfgs)
            key_of = {c["placement_id"]: c["module_id"] for c in ar["cabinets"] if c.get("placement_id")}
            mods = []
            for m in lay["modules"]:
                c = cfgs[m["id"]]
                role = ROLE_OF_KIND.get(c["kind"], "storage")
                o, pp = c["outer_mm"], c["parts"]
                mods.append({"key": key_of.get(m["id"], m["id"]), "placement_id": m["id"], "tier": m["tier"], "role": role,
                             "kind": c["kind"], "s0": m["s0"], "w": o["w"], "h": o["h"], "d": o["d"],
                             "counter": m["tier"] == "base" and role in COUNTER_ROLES and pp.get("counter", 0) > 0,
                             "toe": pp.get("toe_kick", 0), "recess": pp.get("toe_recess", 0),
                             "end_l": bool(pp.get("end_l")), "end_r": bool(pp.get("end_r")), "fill": bool(m.get("top_fill_mm")),
                             "filler_l": pp.get("filler_l", 0), "filler_r": pp.get("filler_r", 0),
                             "cutout_mm": {"w": pp["cutout_w"], "d": pp["cutout_d"]} if pp.get("cutout_w") and pp.get("cutout_d") else None})
            f = finishes(mods)
            fr = frame(wall)
            for ct in f["countertops"]:
                g = [m for m in mods if m["counter"] and m["s0"] >= ct["s0"] - 0.5 and m["s0"] + m["w"] <= ct["s1"] + 0.5]
                hs = [m["h"] for m in g]
                top = max(set(hs), key=lambda h: (hs.count(h), h))  # 가장 많은 장 높이 (가전 장이 낮으면 그 위는 비고 알린다)
                d = max(m["d"] for m in g)
                low = [m for m in g if m["h"] < top - 2]
                ct["state"] = "check" if low else "ok"
                ct["notes"] = [f"{m['key']} 장 윗면이 상판 아래보다 {round(top - m['h']):,} mm 낮아요. 가전 다리 높이·설치 설명서 확인 필요" for m in low]
                ct["y0"] = top - ct["thk"]
                ct["box"] = self._asm_box(fr, ct["s0"], ct["s1"], WALL_GAP_MM + (d + ct["overhang"]) / 2, d + ct["overhang"],
                                          ct["y0"], ct["thk"])
                for m in g:
                    by[m["placement_id"]]["cab"]["asm"] = {"id": asm["assembly_id"], "counter": True, "plinth": m["toe"] > 0}
            for pl in f["plinths"]:
                g = [m for m in mods if m["counter"] and m["s0"] >= pl["s0"] - 0.5 and m["s0"] + m["w"] <= pl["s1"] + 0.5]
                toe = min(m["toe"] for m in g)
                pl["h"] = toe
                front = min(m["d"] - m["recess"] for m in g)
                pl["box"] = self._asm_box(fr, pl["s0"], pl["s1"], WALL_GAP_MM + front - PLINTH_T_MM / 2, PLINTH_T_MM, 0, toe) if toe > 0 else None
            ar["finishes"] = f
            pid_of = {m["key"]: m["placement_id"] for m in mods}
            # 모듈 목록은 지금 장 자리에서 다시 만든다 (편집기·모듈 편집으로 폭·자리·종류가 바뀌어도 맞게). 잠금·가변 범위는 이어 받는다
            prev = {c.get("placement_id"): c for c in ar["cabinets"]}
            cabs = []
            for m in mods:
                c = cfgs[m["placement_id"]]
                old = prev.get(m["placement_id"]) or {}
                var = old.get("variable", m["role"] in ("storage", "upper") and not KINDS[c["kind"]].get("host"))
                cabs.append({"module_id": m["key"], "placement_id": m["placement_id"], "type": old.get("type", m["role"]) if old.get("type") in (m["role"], "prep") else m["role"],
                             "kind": c["kind"], "preset": c.get("preset"), "tier": m["tier"], "s0": m["s0"], "w": m["w"], "h": m["h"], "d": m["d"],
                             "variable": bool(var), "min_w": old.get("min_w", rule("storage_min_w") if var else m["w"]),
                             "max_w": old.get("max_w", rule("storage_max_w") if var else m["w"]),
                             "doors": c["parts"].get("doors"), "locked": bool(old.get("locked")), "fill": m["fill"]})
            ar["cabinets"] = cabs
            for s in ar["slots"]:
                s["placement_id"] = pid_of.get(s["module_id"])
            keep.append(ar)
        asm["runs"] = keep

    @staticmethod
    def _asm_box(fr: dict, s0: float, s1: float, off: float, depth: float, y0: float, h: float) -> dict:
        """정면도 구간 → 세계 상자 (가운데 xz m, 방향, 크기 [길이, 높이, 깊이] m, 밑면 m)."""
        return {"center_xz": from_s(fr, (s0 + s1) / 2, off), "yaw_rad": fr["yaw"],
                "size_m": [round((s1 - s0) / 1000, 4), round(h / 1000, 4), round(depth / 1000, 4)], "base_m": round(y0 / 1000, 4)}

    # ---- 벽 하나 자동 채움 ----
    def _asm_area_now(self, room, p: dict, wall_id: str, spec: dict | None) -> dict | None | bool:
        """주방 영역으로 자른 설계안이면 저장할 때가 아니라 지금 영역으로 구간을 다시 잡는다 (다시 맞추기·가전 바꾸기).
        영역을 지웠으면 구간 제한을 뺀다. 벽이 지금 영역에 안 닿으면 False."""
        if not spec or not spec.get("limit"):
            return spec
        if spec.get("range_source") == "wall":
            return spec
        areas = self._kitchen_area(p,spec.get("zone_id"))
        if not areas:
            return {k: v for k, v in spec.items() if k != "limit"}
        lim = self._area_limit(room, p, wall_id, areas)
        return {**spec, "limit": lim} if lim else False

    @staticmethod
    def _asm_washing_corner(plan: dict, ctx: dict) -> dict:
        """0 mm 예약 코너에는 싱크를 두어 DW 문 앞을 옆 벽 수납이 막지 않게 한다."""
        out = copy.deepcopy(plan)
        base = sorted((m for m in out["modules"] if m["tier"] == "base"), key=lambda m: m["s0"])
        sink = next((m for m in base if m["role"] == "sink"), None)
        dw = next((m for m in base if m["role"] == "dishwasher"), None)
        if not sink or not dw or abs(base.index(sink)-base.index(dw)) != 1:
            return out
        a, b = sorted((sink, dw), key=lambda m: m["s0"])
        if abs(a["s0"]+a["w"]-b["s0"]) > .5:
            return out
        depth = max(m["d"] for m in base if m["role"] != "tall") + WALL_GAP_MM + rule("counter_overhang")
        for side, reserved in (ctx.get("corner_mm") or {}).items():
            near = dw["s0"] if side == "l" else ctx["length_mm"]-dw["s0"]-dw["w"]
            if reserved != 0 or near >= depth or (dw is a) != (side == "l"):
                continue
            b["s0"], a["s0"] = a["s0"], a["s0"]+b["w"]
            out["finishes"] = finishes(out["modules"])
            break
        return out

    def _asm_fill(self, room, p: dict, wall_id: str, apps: dict | None, tall_side: str | None, commit: bool,
                  spec: dict | None = None) -> dict:
        wall_id = self._wall_info(room, wall_id, p)["wall_id"]
        asm = self._asm(p)
        old = next((r for r in self._runs(p) if r["wall_id"] == wall_id), None)
        old_ar = next((r for r in (asm or {}).get("runs", []) if old and r["run_id"] == old["run_id"]), None)
        if apps is None:
            apps = (old_ar or {}).get("apps") or self._asm_default_apps()
        spec = self._asm_area_now(room, p, wall_id, spec)
        if spec is False:
            return {"ok": False, "apps": apps, "plan": {"issues": [{"code": "out_of_area", "level": "no",
                    "label": "이 벽이 지금 주방 영역에 닿지 않아요 (주방 영역을 고친 뒤 그대로 둔 벽)"}]}}
        skip = {r["id"] for t in TIERS for r in old["rows"][t]} if old else set()
        if (spec or {}).get("reuse_ids") is not None:
            self._asm_free_apps(p, skip)
        ctx, wall = self._asm_ctx(room, p, wall_id, apps, tall_side, skip, spec=spec)
        plan = fill_wall(ctx)
        # 가전 장에 측면 마감판이 붙으면 외경이 그만큼 커진다: 그 폭으로 한 번 더 채운다 (같은 쪽·같은 순서)
        ends = {m["key"]: {f"end_{s}": 18 for s in ("l", "r") if m.get(f"end_{s}")} for m in plan["modules"]
                if m["kind"] in KINDS and KINDS[m["kind"]].get("host") and (m.get("end_l") or m.get("end_r"))}
        if plan["ok"] and ends:
            ctx, wall = self._asm_ctx(room, p, wall_id, apps, plan["tall_side"], skip, ends, spec)
            plan = fill_wall(ctx)
        if not plan["ok"]:
            return {"ok": False, "plan": plan, "apps": apps}
        plan = self._asm_washing_corner(plan, ctx)
        old_ids = {c["module_id"]: c["placement_id"] for c in (old_ar or {}).get("cabinets", []) if c.get("placement_id")}
        by = {x["placement_id"]: x for x in p["scene_state"]["placements"]}
        old_cabs = {i: (by.get(i) or {}).get("cab") or {} for i in old_ids.values()}
        rows = self._asm_rows(plan, old_ids, old_cabs)
        self._asm_reuse_apps(p, rows, (spec or {}).get("reuse_ids"))
        rspec = {"run_id": old["run_id"] if old else None, "wall_id": wall_id, "absolute": True, "room": "kitchen", "rows": rows}
        rep = self._run_apply(room, p, rspec, commit)
        rid = rep["run"]["run_id"]
        keys = {}
        for t in TIERS:
            mods = sorted((m for m in plan["modules"] if m["tier"] == t), key=lambda m: m["s0"])
            for m, r in zip(mods, rep["run"]["rows"][t]):
                keys[m["key"]] = r["id"]
        if asm is None:
            asm = new_assembly(self.db.next_id("asm") if commit else "asm_new")
            p["scene_state"]["kitchen_assembly"] = asm
        wr = wall_run(rid, wall_id, plan, keys)
        wr["apps"] = apps
        # reuse_ids(이동 허용한 가전)는 이 안을 만들 때만 쓴다. 남겨 두면 나중에 모델을 바꿀 때 옛 가전이 장 밖에 남는다
        wr["fill_spec"] = {k: v for k, v in spec.items() if k != "reuse_ids"} if spec else spec
        if plan.get("composition"):
            wr["composition"] = copy.deepcopy(plan["composition"])
        locks = {c["placement_id"] for c in (old_ar or {}).get("cabinets", []) if c.get("locked")}
        for c in wr["cabinets"]:  # 다시 채워도 잠금은 이어 간다
            c["locked"] = c.get("placement_id") in locks
        asm["runs"] = [r for r in asm["runs"] if r["run_id"] != rid] + [wr]
        self._asm_refresh(room, p)
        run = next(r for r in self._runs(p) if r["run_id"] == rid)
        rep = self._run_report(room, p, run, self._wall_info(room, wall_id, p), rep["notes"])
        return {"ok": True, "plan": plan, "apps": apps, "run": rep, "assembly": p["scene_state"]["kitchen_assembly"]}

    def assembly_autofill(self, pid: str, body: dict, commit: bool) -> dict:
        room = self.get_room(pid)
        p0 = self.get_project(pid)
        p = copy.deepcopy(p0)
        out = self._asm_fill(room, p, body["wall_id"], body.get("apps"), body.get("tall_side"), commit)
        return self._asm_done(pid, p, out, commit, p0)

    def _asm_done(self, pid: str, p: dict, out: dict, commit: bool, p0: dict | None = None) -> dict:
        if commit and out["ok"]:
            if p0 is not None:  # 되돌리기용: 바꾸기 전 장면을 쌓는다 (service_asm_edit)
                self._asm_remember(p0, p)
                p0["scene_state"] = p["scene_state"]
                p = p0
            self._save_project(p)
            res = self._rebuild(pid)
            res["assembly_result"] = out
            return res
        out["preview"] = not commit
        if out["ok"]:
            out["scene_state"] = p["scene_state"]
        return out

    def assembly_swap(self, pid: str, run_id: str, slot_id: str, sku: str, commit: bool) -> dict:
        """가전 교체: 같은 조합(키큰장 쪽·순서)을 지키고 가전 장 폭을 새 모델 기준으로 바꾼 뒤 옆 가변 장·마감을 다시 맞춘다.
        자동으로 맞출 수 없으면 지금 설계를 그대로 두고 까닭과 (반대쪽 배치가 되면) 대안을 돌려준다."""
        room, p0 = self.get_room(pid), self.get_project(pid)
        asm = self._asm(p0)
        ar = next((r for r in (asm or {}).get("runs", []) if r["run_id"] == run_id), None)
        if ar is None:
            raise self._invalid(f"설계안에 없는 벽면 세트: {run_id}")
        slot = next((s for s in ar["slots"] if s["slot_id"] == slot_id), None)
        if slot is None:
            raise self._invalid(f"없는 가전 자리: {slot_id}")
        mod = slot["module_id"]
        kind = "fridge" if mod.startswith("fridge") else mod
        if kind not in SLOT_KIND:
            raise self._invalid("바꿀 수 없는 자리예요")
        self._cab_category_ok(SLOT_KIND[kind], sku)
        apps = copy.deepcopy(ar.get("apps") or {})
        new = {"sku": sku, "recommended": False}
        if kind == "fridge":
            apps.setdefault("fridges", [])[int(mod[len("fridge"):]) - 1] = new
        else:
            apps[kind] = new
        before = {c["module_id"]: c["w"] for c in ar["cabinets"]}
        locked = {c["placement_id"]: (c["s0"], c["w"]) for c in ar["cabinets"] if c.get("locked")}
        p = copy.deepcopy(p0)
        out = self._asm_fill(room, p, ar["wall_id"], apps, ar.get("tall_side"), commit, ar.get("fill_spec"))
        if out["ok"] and locked:  # 잠근 장이 움직이거나 폭이 바뀌어야 하면 바꾸지 않는다
            now = {c["placement_id"]: (c["s0"], c["w"]) for r in out["assembly"]["runs"] for c in r["cabinets"]}
            moved = [i for i, v in locked.items() if i not in now or abs(now[i][0] - v[0]) > 0.5 or abs(now[i][1] - v[1]) > 0.5]
            if moved:
                return {"ok": False, "kept": True, "plan": {"issues": [{"code": "locked", "level": "no",
                        "label": f"잠근 장 {len(moved)}개가 움직여야 해서 바꾸지 않았어요. 잠금을 풀면 바꿀 수 있어요"}]}, "alternative": None}
        if not out["ok"]:
            other = "r" if ar.get("tall_side") == "l" else "l"
            q = copy.deepcopy(p0)
            alt = self._asm_fill(room, q, ar["wall_id"], apps, other, False, ar.get("fill_spec"))
            return {"ok": False, "kept": True, "plan": out["plan"],
                    "alternative": {"tall_side": other, "plan": alt["plan"], "scene_state": q["scene_state"]} if alt["ok"] else None}
        after = {m["key"]: m["w"] for m in out["plan"]["modules"]}
        out["changed"] = sorted(k for k in after if k in before and abs(after[k] - before[k]) > 0.5)
        return self._asm_done(pid, p, out, commit, p0)

    def get_assembly(self, pid: str) -> dict | None:
        return self._asm(self.get_project(pid))
