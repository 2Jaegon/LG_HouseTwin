"""카탈로그의 명시적 배치 확정. 자동 배치/기존 MCP 경로와 독립된 opt-in.

미리 보기와 확정은 같은 최신 공간을 읽는다. 사용자가 고른 위치/방향/모델을
보정하거나 장을 추가하지 않는다. 실제 지지 면을 고른 뒤 저장 전에 전부 검사한다.
"""
from __future__ import annotations

import copy
import math

from recommender.collide import body, fits_floor, floors_from, penetration
from recommender.fit import Verdict, worst
from recommender.mount import BUILTIN, FLUSH, WALL, TOUCH_M, mount_kind
from recommender.pose import (ISLAND_HOOD, MOUNT_SKUS, WALL_CABS, WALL_HOOD, Pose, PoseResult,
                              can_sit, check_pose, floats, needs_counter, needs_support_surface, on_surface, overlaps,
                              product_size, support_size, rect)

from .decor import cab_kind, is_decor, is_flat
from .kitchen_area import polygon_inside
from .model_datum import drop_m, review_product


def _invalid(message):
    from .service import Invalid
    return Invalid(message)


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


class CatalogPlacementMixin:
    @staticmethod
    def _catalog_surface_kind(prod):
        if prod.sku in MOUNT_SKUS:
            return "opening"
        if needs_support_surface(prod) or cab_kind(prod.sku) == "counter":
            return "countertop"
        if mount_kind(prod) == WALL or prod.category == WALL_HOOD or prod.category in WALL_CABS:
            return "wall"
        if prod.category == ISLAND_HOOD:
            return "ceiling"
        return None

    def _catalog_cabinet(self, prod, size, base_m):
        kind = cab_kind(prod.sku)
        if kind is None:
            return None
        requested = {k: round(v*1000) for k, v in zip("whd", size)}
        body = {"kind": kind, "mode": "new", "outer_mm": requested}
        if base_m is not None:
            body["base_mm"] = round(base_m*1000)
        cfg = self._cab_cfg(body)
        if cfg["outer_mm"] != requested:
            raise _invalid("선택한 장 크기를 임의로 바꾸지 않아요. 유효한 부재 치수를 골라 주세요")
        return cfg

    def _catalog_model_metadata(self, prod, size, base_m):
        """판정·미리보기·실제 적용에서 같은 GLB 기준 높이와 장 부재를 쓴다."""
        metadata = {}
        cabinet = self._catalog_cabinet(prod, size, base_m)
        if cabinet:
            metadata["cab"] = cabinet
        lowered = drop_m(prod.sku)
        if lowered:
            metadata["drop_m"] = lowered
        envelope = self._env_m({"sku": prod.sku, "size_m": list(size), **metadata})
        if envelope:
            metadata["env_m"] = envelope
        return metadata

    def _catalog_pose_result(self, room, p, prod, center_xz, yaw_rad, base_m=None, installation_surface=None, exclude=None):
        if not isinstance(center_xz, (tuple, list)) or len(center_xz) != 2 or not all(_number(v) for v in center_xz) or not _number(yaw_rad):
            raise _invalid("위치와 방향은 유한한 숫자로 입력해 주세요")
        if base_m is not None and (not _number(base_m) or not 0 <= base_m <= 10):
            raise _invalid("설치 높이는 유한한 0~10m 값으로 입력해 주세요")
        if installation_surface is not None and (not isinstance(installation_surface, dict) or set(installation_surface) != {"kind", "id"}
                                                or installation_surface.get("kind") not in ("countertop", "wall", "ceiling", "opening")
                                                or not isinstance(installation_surface.get("id"), str)):
            raise _invalid("설치 면의 종류와 실제 ID를 선택해 주세요")
        ss = p["scene_state"]
        hidden = set(self._blocked_off(p))
        flat = is_flat(prod.sku)
        if flat:
            hidden.update(o.object_id for o in room.objects)
        shut = set(ss.get("hidden_openings") or [])
        check_room = self._standing(room, p)
        pose = Pose(tuple(float(v) for v in center_xz), float(yaw_rad))
        size = product_size(prod)
        if size is None:
            return PoseResult(Verdict.UNKNOWN, pose, [{"code": "dims_unknown", "label": "제품 치수 정보가 없어 실제 배치를 확인할 수 없어요", "verdict": "unknown", "ref": prod.sku}])
        width, height, depth = size
        footprint = rect(pose.center_xz, yaw_rad - math.pi/2, width, depth)
        required = self._catalog_surface_kind(prod)
        selected = installation_surface or {}
        kind, key = selected.get("kind"), selected.get("id")
        extra, host = [], None

        def add(code, label, ref=None, verdict="no_fit"):
            extra.append({"code": code, "label": label, "ref": ref, "verdict": verdict})

        if required and kind != required:
            add("installation_surface_required", {"countertop": "제품을 받칠 실제 상판을 선택해 주세요", "wall": "설치할 실제 벽면을 선택해 주세요",
                "ceiling": "설치할 실제 천장을 선택해 주세요", "opening": "기존 문·창·트인 곳을 선택해 주세요"}[required])
        if kind == "countertop":
            if not can_sit(prod) and cab_kind(prod.sku) != "counter":
                add("surface_incompatible", "이 제품을 상판 위에 올려 설치할 수 없어요", key)
            host = next((copy.deepcopy(h) for h in self._tops(room, p, prod, exclude) if h["id"] == key and key not in hidden), None)
            if not host:
                add("surface_missing", "선택한 상판이 없어졌거나 이 제품을 받칠 수 없어요", key)
            else:
                if base_m is not None and abs(base_m - host["top_m"]) > .002:
                    add("surface_height_changed", "선택한 상판 높이가 달라졌어요. 위치를 다시 확인해 주세요", key)
                supported = rect(pose.center_xz, yaw_rad-math.pi/2, *(support_size(prod) or (width, depth)))
                if not all(on_surface(host, q, 1e-6) for q in supported):
                    add("surface_overhang", "제품의 받침 전체가 선택한 상판 안에 들어와야 해요", key)
        elif kind == "wall":
            if required != "wall" and mount_kind(prod) not in (BUILTIN, FLUSH):
                add("surface_incompatible", "이 제품은 벽걸이 설치 대상이 아니에요", key)
            face = next((f for f in self._wall_faces(room, p, hidden) if f[3] == key and key not in hidden), None)
            if not face:
                add("surface_missing", "선택한 벽면이 없어졌어요", key)
            else:
                a, b, thick, wid = face
                length = math.dist(a, b)
                d = [(b[i] - a[i]) / max(length, 1e-9) for i in (0, 1)]
                front = [math.cos(yaw_rad), math.sin(yaw_rad)]
                back = [center_xz[i] - front[i] * depth / 2 for i in (0, 1)]
                gap = abs((back[0]-a[0]) * d[1] - (back[1]-a[1]) * d[0]) - thick/2
                along = [sum((q[i]-a[i]) * d[i] for i in (0, 1)) for q in footprint]
                if abs(sum(front[i]*d[i] for i in (0, 1))) > .05 or gap < -1e-5 or gap > TOUCH_M + 1e-6 or min(along) < -1e-6 or max(along) > length + 1e-6:
                    add("surface_misaligned", "제품이 선택한 벽면의 설치 구간과 방향에 맞지 않아요", wid)
                pose.wall_id = wid
                if base_m is None and required == "wall":
                    add("installation_height_required", "벽면에 거는 높이를 선택해 주세요", wid)
        elif kind == "opening":
            op = next((o for o in room.openings if o.opening_id == key and o.opening_id not in shut and o.wall_id not in hidden), None)
            wall = next((w for w in room.walls if op and w.wall_id == op.wall_id), None)
            if required != "opening":
                add("surface_incompatible", "이 제품은 개구부에 설치하는 문·창이 아니에요", key)
            if not op or not wall:
                add("surface_missing", "기존 개구부를 찾을 수 없어요. 새 구멍은 만들지 않아요", key)
            else:
                door = prod.sku == "decor:door"
                if (door and op.type not in ("door", "opening")) or (not door and op.type != "window"):
                    add("opening_type_mismatch", "선택한 문·창 자리와 제품 종류가 달라요", key)
                length = math.dist(wall.start, wall.end)
                d = [(wall.end[i]-wall.start[i]) / max(length, 1e-9) for i in (0, 1)]
                along = [sum((q[i]-wall.start[i])*d[i] for i in (0, 1)) for q in footprint]
                off = abs((center_xz[0]-wall.start[0])*d[1] - (center_xz[1]-wall.start[1])*d[0])
                if min(along) < op.offset_m-1e-6 or max(along) > op.offset_m+op.width_m+1e-6 or off > .02 or height > op.height_m+1e-6:
                    add("opening_overhang", "제품 전체가 선택한 기존 개구부 안에 들어와야 해요", key)
                top = op.sill_m
                if base_m is not None and abs(base_m-top) > .002:
                    add("surface_height_changed", "개구부의 실제 아래 높이와 맞지 않아요", key)
                host = {"id": key, "center_xz": [wall.start[i]+d[i]*(op.offset_m+op.width_m/2) for i in (0, 1)],
                        "yaw_rad": math.atan2(d[1], d[0]), "w": op.width_m, "d": max(depth, wall.thickness_m or .1), "top_m": top}
                pose.wall_id = wall.wall_id
        elif kind == "ceiling":
            if required != "ceiling":
                add("surface_incompatible", "이 제품은 천장 설치 대상이 아니에요", key)
            ceiling = self._ceiling_data(p, room)
            zone = next((z for z in ceiling.get("zones") or [] if z.get("id") == key and z.get("kind") == "ceiling"), None)
            ceiling_m = (ceiling.get("base") or {}).get("mm") if key == "ceiling" else zone.get("height_mm") if zone else None
            if not ceiling_m or (zone and not polygon_inside(footprint, zone["polygon_m"])):
                add("surface_missing", "선택한 천장 높이·설치 범위를 확인해 주세요", key)
            elif base_m is None or abs(base_m+height-ceiling_m/1000) > .002:
                add("surface_misaligned", "제품 위쪽이 선택한 천장 설치 면에 맞아야 해요", key)

        visual, shift = review_product(prod)
        checked = Pose((pose.center_xz[0]+math.cos(yaw_rad)*shift, pose.center_xz[1]+math.sin(yaw_rad)*shift), pose.yaw_rad, pose.wall_id) if shift else pose
        result = check_pose(check_room, visual, checked, self.fit_cfg, others=[] if flat else self._others(p, exclude), hidden=hidden,
                            host=host, base_m=base_m,
                            window_walls={o.wall_id for o in check_room.openings if o.type == "window" and o.wall_id} or None,
                            front_requirement=self._front_requirement(prod), front_body=(prod, pose))
        result = self._model_pose_result(prod, result, shift)
        if base_m is not None and floats(prod) and abs(base_m-result.base_m) > 1e-6:
            add("installation_height_invalid", "선택한 높이가 바닥·천장 설치 범위를 벗어나요")
        if not host and not floats(prod) and required != "opening" and base_m is not None and abs(base_m) > .002:
            add("surface_required", "제품을 띄워 놓을 실제 지지 면을 선택해 주세요")
        if needs_counter(prod) and host:
            add("countertop_installation_unverified", "상판 타공·하부 설비·전원·후드는 설치 전에 확인해야 해요", host["id"], "conditional")
        elif needs_support_surface(prod) and host:
            add("portable_support_unverified", "포터블 제품을 받치는 면의 내열성·안정성과 전원·방열 조건을 확인해 주세요", host["id"], "conditional")
        for reason in result.reasons:
            if reason["code"] == "needs_wall" and mount_kind(prod) in (BUILTIN, FLUSH) and required is None:
                reason.update(code="builtin_support_unverified", label="가전 크기를 비교하는 배치예요. 최종 벽·가구장 연결 조건은 확인이 필요해요", verdict="conditional")
            elif reason["code"] == "covers_window":
                reason["verdict"] = "no_fit"
        candidate = {"placement_id": exclude or "__catalog_preview__", "sku": prod.sku, "center_xz": list(pose.center_xz),
                     "yaw_rad": pose.yaw_rad, "size_m": list(result.size_m or size), "base_m": result.base_m}
        candidate.update(self._catalog_model_metadata(prod, result.size_m or size, result.base_m))
        omitted = [i for i in (exclude, host.get("id") if host else None) if i]
        mine = body(candidate)
        wall_ids = {w.wall_id for w in room.walls} | {x["placement_id"] for x in ss.get("placements") or [] if x.get("sku") in ("decor:wall", "decor:partition")}
        for obstacle in self._obstacles(room, p, omitted):
            if flat and obstacle.get("id") not in wall_ids:
                continue
            if kind == "opening" and obstacle.get("id") == pose.wall_id:
                continue  # a frame occupies its selected opening, never another wall
            if penetration(mine, obstacle)[0] > 1e-6:
                add("geometry_overlap", "제품·손잡이·마감 부재가 다른 가구나 벽과 겹쳐요", obstacle.get("id"))
                break
        if kind != "opening" and not fits_floor([body(candidate)], [0, 0], floors_from(room)):
            add("outside_floor", "제품 전체가 도면 안에 들어와야 해요")
        top = result.base_m + height + candidate.get("env_m", {}).get("top", 0)
        ceiling = self._ceiling_data(p, room)
        base = (ceiling.get("base") or {}).get("mm")
        if base and top > base/1000 + 1e-6:
            add("ceiling_low", "제품이 현재 천장 높이를 넘어요", "ceiling")
        for z in ceiling.get("zones") or []:
            if z.get("height_mm") and z.get("kind") in ("ceiling", "beam") and overlaps(footprint, z.get("polygon_m") or []) and top > z["height_mm"]/1000+1e-6:
                add("ceiling_low", "제품이 천장 단차·보와 겹쳐요", z.get("id"))
        for beam in room.beams or []:
            length = math.dist(beam.start, beam.end)
            poly = rect(((beam.start[0]+beam.end[0])/2, (beam.start[1]+beam.end[1])/2), math.atan2(beam.end[1]-beam.start[1], beam.end[0]-beam.start[0]), length, beam.thickness_m)
            if result.base_m < beam.top_m and top > beam.bottom_m+1e-6 and overlaps(footprint, poly):
                add("beam_overlap", "제품이 실제 보와 겹쳐요", beam.beam_id)
        result.reasons.extend(extra)
        result.verdict = worst([Verdict(r["verdict"]) for r in result.reasons]) if result.reasons else Verdict.FIT
        return self._appliance_site_pose(room, p, prod, result, exclude)

    def _catalog_preview(self, room, p, prod, center_xz, yaw_rad, base_m, installation_surface, exclude=None):
        r = self._catalog_pose_result(room, p, prod, center_xz, yaw_rad, base_m, installation_surface, exclude)
        out = r.to_dict()
        out["pose"] = {"center_xz": list(r.pose.center_xz), "yaw_rad": r.pose.yaw_rad, "wall_id": r.pose.wall_id}
        out["base_m"] = r.base_m
        if r.size_m:
            out.update(self._catalog_model_metadata(prod, r.size_m, r.base_m))
        out["gaps"] = self._gaps(room, p, prod, r.pose, exclude, r.base_m, support_id=r.on)
        out["placement_checks"] = self._placement_checks(room, p, prod, r, exclude)
        return out

    def _catalog_place(self, pid, p, room, prod, center_xz, yaw_rad, color, base_m, installation_surface):
        r = self._catalog_pose_result(room, p, prod, center_xz, yaw_rad, base_m, installation_surface)
        if r.verdict == Verdict.NO_FIT or r.size_m is None:
            problems = [x["label"] for x in r.reasons if x["verdict"] == "no_fit"]
            raise _invalid(" · ".join(problems) or "제품 치수와 설치 면을 확인해 주세요")
        opt = self._color_option(prod, color)
        metadata = self._catalog_model_metadata(prod, r.size_m, r.base_m)
        x = {"placement_id": self.db.next_id("pl"), "sku": prod.sku, "zone_id": None, "center_xz": list(r.pose.center_xz),
             "yaw_rad": r.pose.yaw_rad, "size_m": list(r.size_m), "wall_id": r.pose.wall_id, "color": opt.color if opt else None,
             "hex": opt.hex_approx if opt else None, "verdict": r.verdict.value, "reasons": r.reasons,
             "base_m": r.base_m, "on": r.on, "tabletop": can_sit(prod), "catalog_strict": True,
             "installation_surface": copy.deepcopy(installation_surface), **metadata}
        if floats(prod):
            x["float" if prod.category == ISLAND_HOOD else "hung"] = True
        if is_decor(prod.sku):
            x["kind"] = "decor"
        if (metadata.get("cab") or {}).get("kind") == "counter":
            x["float"] = True
        p["scene_state"]["placements"].append(x)
        self._utility_sync(p, room)  # 상판·개구부 놓기(strict)도 같은 설비 경고
        self._save_project(p)
        out = self._rebuild(pid)
        out["placement"] = next(y for y in out["scene_state"]["placements"] if y["placement_id"] == x["placement_id"])
        return out
