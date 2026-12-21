"""추가 가전의 미리보기와 적용에서 같은 장면·같은 순서로 실제 설치 자리를 찾는다."""
from __future__ import annotations

import math
from itertools import chain

from recommender.cabinet import interior
from recommender.fit import DOOR_CATEGORIES, Verdict, front_space
from recommender.mount import STANDOFF_M, default_base
from recommender.pose import (FLOOR_FIRST, ISLAND_HOOD, Pose, _clear, _wall_height, can_sit, floats,
                              overlaps, product_size, support_size)
from recommender.runs import frame, from_s, to_s

from .decor import is_flat
from .kitchen_area import foot, foot_inside
from .kitchen_dining import overlap


# 한 조합을 계산할 때 벽·상판마다 비싼 전체 설치 판정을 반복하지 않는다.
MAX_POSE_CHECKS = 24
MAX_REVERSE_CHECKS = 5


def _frames(service, room, q, spec):
    walls = spec.get("walls") or []
    if not walls and spec.get("scope") != "wall":
        walls = [{"wall_id": w.wall_id} for w in room.walls]
    seen = set(q["scene_state"].get("hidden_walls") or [])
    for wall in walls:
        wid = wall["wall_id"]
        if wid in seen:
            continue
        info = service._wall_info(room, wid, q)
        seen.update(info["wall_ids"])
        if spec.get("area"):
            polygon = spec["area"][0]
            info["inward_hint"] = tuple(sum(p[i] for p in polygon) / len(polygon) for i in (0, 1))
        fr = frame(info)
        lo, hi = spec.get("wall_range_mm") or (0, 1000 * fr["L"])
        yield fr, info["wall_ids"], lo, hi


def _within_wall(x, frames):
    for fr, _, lo, hi in frames:
        points = [to_s(fr, p) for p in foot(x)]
        if all(lo - .1 <= s <= hi + .1 and off >= -.1 for s, off in points) and min(
                off for _, off in points) <= 800:
            return True
    return False


def _top_spots(service, room, q, prod, inset):
    w, h, d = product_size(prod)
    sw, sd = support_size(prod) or (w, d)
    hosts = {x["placement_id"]: x for x in q["scene_state"]["placements"]}
    def preference(t):
        sink = hosts.get(t["id"], {}).get("sku") == "decor:cab_sink"
        return (not sink if inset else sink, -t["w"] * t["d"])

    for top in sorted(service._tops(room, q, prod), key=preference):
        host = hosts.get(top["id"], {})
        if inset:
            cabinet = host.get("cab") or {}
            if cabinet.get("kind") != "sink" or host.get("base_m"):
                continue
            opening = interior(cabinet)
            required = {"w": w, "h": h, "d": d}
            if any((opening.get(axis) or 0) < size * 1000 for axis, size in required.items()):
                continue
            yield top["center_xz"], top["yaw_rad"] + math.pi/2, None, {"kind": "cabinet", "id": top["id"]}
            continue
        if top["w"] < sw or top["d"] < sd or host.get("sku") == "decor:cab_sink":
            continue
        a = top["yaw_rad"]
        dx, dz = math.cos(a), math.sin(a)
        reach = (top["w"] - sw)/2
        for offset in (0, -reach, reach, -reach/2, reach/2):
            at = (top["center_xz"][0] + dx*offset, top["center_xz"][1] + dz*offset)
            yield at, a + math.pi/2, top["top_m"], {"kind": "countertop", "id": top["id"]}


def _forward_spots(service, room, q, prod):
    """상판 가운데에서는 뒤 이격이 모자랄 때 볼 자리: 상판 뒤끝에서 뒤 이격만큼 앞으로 당기되 앞끝은 넘지 않는다."""
    size, rear = support_size(prod), _clear(prod)[1]
    if not size or not rear:
        return
    need = rear + service.fit_cfg.margin_scanned_mm / 1000
    depths = {t["id"]: t["d"] for t in service._tops(room, q, prod)}
    for at, yaw, base, surface in _top_spots(service, room, q, prod, False):
        spare = (depths[surface["id"]] - size[1]) / 2  # 가운데에 놓았을 때 뒤(=앞)에 남는 상판
        push = min(need - spare, spare)
        if push > 1e-6:
            yield (at[0] + math.cos(yaw) * push, at[1] + math.sin(yaw) * push), yaw, base, surface


def _spots(service, room, q, spec, frames, prod, inset, tabletop):
    if inset or (can_sit(prod) and prod.category not in FLOOR_FIRST):
        yield from _top_spots(service, room, q, prod, inset)
        if inset or tabletop:
            return
    w, h, d = product_size(prod)
    kind = service._catalog_surface_kind(prod)
    side, rear, _, _ = _clear(prod)
    margin = service.fit_cfg.margin_scanned_mm / 1000
    if kind == "ceiling":
        mm = (service._ceiling_data(q, room).get("base") or {}).get("mm")
        if not mm or mm/1000 < h:
            return
        for x in q["scene_state"]["placements"]:
            if service._cat(x.get("sku")) == "cooktop":
                yield x["center_xz"], x["yaw_rad"], mm/1000 - h, {"kind": kind, "id": "ceiling"}
        return
    if kind in ("opening", "countertop"):
        return
    for fr, ids, lo, hi in frames:
        half = min(1000 * (w/2 + side + margin), (hi-lo)/2)
        if hi - lo < w * 1000:
            continue
        off = d/2 + (STANDOFF_M if kind == "wall" else rear + margin)
        for f in (.5, 0, 1, .25, .75, .125, .875, .375, .625):
            at = from_s(fr, lo + half + max(0, hi-lo-2*half)*f, 1000 * off)
            if kind == "wall":
                for wid in ids:
                    wall = room.wall(wid)
                    ceiling = _wall_height(wall) or 2.4
                    yield at, fr["yaw"], default_base(prod, ceiling), {"kind": "wall", "id": wid}
            else:
                yield at, fr["yaw"], None, None
    if spec.get("scope") == "wall" or kind == "wall":
        return
    # 실제 벽에 닿지 않는 방 영역도 있다. 영역을 벗어나는 후보는 판정 전에 거른다.
    for polygon in spec.get("area") or []:
        xs, zs = zip(*polygon)
        for a, b in ((.5, .5), (.2, .2), (.8, .2), (.2, .8), (.8, .8),
                     (.2, .5), (.8, .5), (.5, .2), (.5, .8)):
            at = (min(xs) + a*(max(xs)-min(xs)), min(zs) + b*(max(zs)-min(zs)))
            yield at, math.pi/2 if b <= .5 else -math.pi/2, None, None
            yield at, 0 if a <= .5 else math.pi, None, None


def _failures(service, room, q, old, prod):
    """_rejudge_all과 같이 장 속 가전은 가구장 판정과 모델별 현장 판정을 쓴다."""
    ident = old["placement_id"]
    if old.get("in_cab") or old.get("zone_id"):
        report = service._appliance_site_review(room, q, old)
        failures = {("site", c["type"]) for c in report.get("checks", []) if c["status"] == "no_fit"}
        if old.get("in_cab"):
            host = next((x for x in q["scene_state"]["placements"]
                         if x["placement_id"] == old["in_cab"] and x.get("cab")), None)
            if host and (service._cab_judge(q, host, room) or {}).get("verdict") == "no_fit":
                failures.add(("cabinet", old["in_cab"]))
        return failures
    if old.get("catalog_strict"):
        result = service._catalog_pose_result(room, q, prod, old["center_xz"], old["yaw_rad"],
                                              old.get("base_m"), old.get("installation_surface"), ident)
    else:
        pose = Pose(tuple(old["center_xz"]), old["yaw_rad"], old.get("wall_id"))
        result = service._judge(room, q, prod, pose, ident, old.get("base_m") if floats(prod) else None)
    return {(r["code"], r.get("ref")) for r in result.reasons if r["verdict"] == "no_fit"}


def _blocks_existing(service, room, q):
    """배치 전에도 있던 문제와 새 제품 때문에 막힌 문 열림·서비스 공간을 구분한다."""
    ss = q["scene_state"]
    previous = ss["placements"][:-1]
    before = {**q, "scene_state": {**ss, "placements": previous}}
    for old in reversed(previous):
        if not old.get("size_m") or not (prod := service._prod(old["sku"])):
            continue
        failures = _failures(service, room, q, old, prod)
        if failures and failures - _failures(service, room, before, old, prod):
            return True
    return False


def _occupied(x, base, scene, surface):
    """실제 높이가 겹치는 본체만 먼저 제외한다. 나머지 이격·외곽은 정식 판정에서 본다."""
    shape = foot(x)
    for old in scene:
        if not old.get("size_m") or is_flat(old.get("sku")) or old.get("placement_id") == (surface or {}).get("id"):
            continue
        old_base = old.get("base_m") or 0.
        if old_base + old["size_m"][1] <= base + 1e-6 or base + x["size_m"][1] <= old_base + 1e-6:
            continue
        if overlaps(shape, foot(old)):
            return True
    return False


def place_extras(service, room, q, spec, extra):
    """q는 호출자가 만든 임시 프로젝트다. 영구 ID를 발급하거나 저장하지 않는다."""
    if not extra:
        return [], []
    ss = q["scene_state"]
    dining = (ss.get("kitchen_assembly") or {}).get("dining_reservation") or {}
    reserved = list(dining.get("clearance_polygons_m") or [])
    if dining.get("table_polygon_m"):
        reserved.append(dining["table_polygon_m"])
    frames = None
    placed, issues = [], []
    for index, request in enumerate(extra):
        prod = service.catalog.get(request["sku"])
        size = product_size(prod)
        inset = service._undersink(prod.sku)
        if prod.install_type == "built_in" and not inset:
            issues.append({"code": "appliance_cabinet_required", "level": "no",
                           "label": f"{prod.sku} · 빌트인 전용 장 또는 지정 설치면을 갖춘 배치가 필요해요"})
            continue
        tabletop = can_sit(prod) and prod.category in {"water_purifier", "microwave", "oven", "tv", "cooktop"}
        if frames is None and (spec.get("scope") == "wall" or not (inset or tabletop)):
            frames = list(_frames(service, room, q, spec))
        spots = _spots(service, room, q, spec, frames or [], prod, inset, tabletop) if size else ()
        # 가운데 자리를 다 본 뒤에만 당긴 자리를 본다. 검사 한도는 따로 세어 하부장이 많아도 당긴 자리까지 간다
        forward = _forward_spots(service, room, q, prod) if size and tabletop and not inset else ()
        front_mm, _ = front_space(prod, service.fit_cfg)
        if front_mm is None and prod.category in DOOR_CATEGORIES:
            front_mm = prod.door_swing_mm or service.fit_cfg.front_default_mm
        metadata = service._catalog_model_metadata(prod, size, 0) if size else {}
        problem = None
        operation_issue = None
        attempts, reverse = [0, 0], 0
        seen = set()
        for group, (at, yaw, base, surface) in chain(((0, s) for s in spots), ((1, s) for s in forward)):
            key = (tuple(at), yaw, base, (surface or {}).get("id"))
            if key in seen or attempts[group] >= MAX_POSE_CHECKS or reverse >= MAX_REVERSE_CHECKS:
                continue
            seen.add(key)
            x = {"placement_id": f"new_extra_{index}", "sku": prod.sku, "zone_id": None,
                 "center_xz": list(at), "yaw_rad": yaw, "size_m": list(size), "planned_extra": True}
            x.update(metadata)
            if spec.get("area") and not foot_inside(x, spec["area"]):
                continue
            if spec.get("scope") == "wall" and not _within_wall(x, frames):
                continue
            if reserved and (base or 0) < 1.4:
                reach = max(.6, (front_mm or 0) / 1000) if front_mm or inset or not surface else 0.
                access = foot({**x, "_front_extension_m": reach})
                if any(overlap(access, poly) for poly in reserved):
                    continue
            if not inset and _occupied(x, base or 0., ss["placements"], surface):
                continue
            attempts[group] += 1
            # 하부장 안에 매립하는 정수기는 기존 판정에서만 해당 장과 겹침을 허용한다.
            r = (service._judge(room, q, prod, Pose(tuple(at), yaw)) if inset else
                 service._catalog_pose_result(room, q, prod, at, yaw, base, surface))
            if r.verdict == Verdict.NO_FIT or not r.size_m:
                problem = next((v["label"] for v in r.reasons if v["verdict"] == "no_fit"), None)
                front = next((v for v in r.reasons if v["code"] == "front_blocked" and v["verdict"] == "no_fit"), None)
                if front and front.get("need_mm") is not None:
                    operation_issue = {**front, "sku": prod.sku, "direction": "front", "obstacle_id": front.get("ref"),
                                       "status": "blocked", "level": "no", "label": f"{prod.sku} · {front['label']}"}
                continue
            opt = service._color_option(prod, None)
            x.update(wall_id=r.pose.wall_id, color=opt.color if opt else None, hex=opt.hex_approx if opt else None,
                     tabletop=can_sit(prod), catalog_strict=not inset, installation_surface=surface)
            service._seat(x, r)
            if floats(prod):
                x["float" if prod.category == ISLAND_HOOD else "hung"] = True
            ss["placements"].append(x)
            if _blocks_existing(service, room, q):
                ss["placements"].pop()
                reverse += 1
                problem = "기존 가전의 사용 공간이나 설치 조건을 확보할 수 없어요"
                continue
            placed.append(x)
            if r.verdict != Verdict.FIT:
                note = next((v["label"] for v in r.reasons if v["verdict"] != "fit"), "설치 조건 확인 필요")
                issues.append({"code": "appliance_check", "level": "check", "label": f"{prod.sku} · {note}"})
            break
        else:
            note = ("제품 규격 확인 필요" if not size else "사용 가능한 하부장이 필요해요" if inset else
                    "제품을 받칠 수 있는 상판이 필요해요" if tabletop else "선택 범위 안에 설치할 자리가 없어요")
            issues.append(operation_issue or
                          {"code": "appliance_space", "level": "no", "label": f"{prod.sku} · {problem or note}"})
    return placed, issues
