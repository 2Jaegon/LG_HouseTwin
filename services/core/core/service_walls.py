"""도면 벽 확인 (docs/specs/api.md '벽 확인'): 3D를 보기 전에 고객이 잘못 읽힌 벽을 지우고 빠진 벽을 그린다.

벽이 도면에서 온 집만 고친다: 도면만 올린 집, 스캔에 도면 구조를 맞춘 집. 스캔이 잰 벽은 숨기기(hidden_walls)만 한다.
가리는 것이 아니라 room.json에서 실제로 지우고 더한다. 스캔 + 도면 집은 고친 것을 도면 좌표로 적어 두었다가
도면을 다시 맞출 때 다시 적용한다 (service.py _apply_place).
"""
from __future__ import annotations

import math

from worker.tidy import NoRoom
from worker.wall_edit import edit_openings, edit_walls, log_edit, log_hang, opening_span

MIN_NEW_WALL_M = 0.2
OUTSIDE_M = 3.0  # 새 벽 끝은 지금 집 테두리에서 이만큼 안
MIN_WALLS = 3


class WallMixin:
    def _drawing_frame(self, pid: str, p: dict):
        """벽이 도면에서 온 집이면 '도면 좌표 → 집 좌표' 함수, 아니면 None"""
        if p["scan"].get("source") == "floorplan_image":
            return lambda q: (q[0], q[1])
        fp = p.get("floorplan") or {}
        pl = fp.get("place") or {}
        if not self._plan_built(p) or not pl.get("found"):
            return None
        from recommender.planfit import plan_transform
        from worker.plan_place import scan_faces

        f, _ = plan_transform(scan_faces(self._scan_base(pid)).walls, (pl["rot_deg"], pl["scale"], pl["tx"], pl["ty"]),
                              keep_size=fp.get("scale_from") == "dimensions")
        return f

    def wall_check(self, pid: str) -> dict:
        """벽 확인 화면에 필요한 것: 벽·문·창·방 이름과, 그 밑에 깔 도면 그림의 자리(그림 픽셀 → 집 좌표 행렬)"""
        room = self._load_room(pid)
        p = self.get_project(pid)
        frame = self._drawing_frame(pid, p)
        if frame is None:
            return {"needed": False, "turn_deg": 0, "walls": [], "openings": [], "labels": [], "image": None}
        scanned = p["scan"].get("source") != "floorplan_image"
        return {
            "needed": True,
            "turn_deg": (p["floorplan"]["place"]["rot_deg"] % 360) if scanned else 0,
            "walls": [{"id": w.wall_id, "start": list(w.start), "end": list(w.end), "thickness_m": w.thickness_m or 0.1,
                       "height_m": w.scanned.height_m} for w in room.walls],
            "openings": [{"id": o.opening_id, "type": o.type, "wall_id": o.wall_id, "offset_m": o.offset_m, "width_m": o.width_m}
                         for o in room.openings],
            "labels": [{"text": x.text, "at": list(x.at)} for x in room.labels],
            "image": self._underlay(p, room, frame),
        }

    def _underlay(self, p: dict, room, frame) -> dict | None:
        fp = p.get("floorplan")
        if not fp:
            return None
        # 도면만 올린 집은 집 좌표가 곧 도면 좌표라 여기서 그림 자리를 잰다. 스캔 + 도면은 맞출 때 재 둔 것을 쓴다
        img = fp.get("image") or (self._plan_image(fp, room) if p["scan"].get("source") == "floorplan_image" else None)
        if not img:
            return None
        # 축마다 따로 맞춘 자리(x·y: [px/m, 원점 px], core/plan_underlay.refit)가 있으면 그것을, 예전 집은 한 배율을 쓴다
        (kx, ox), (ky, oy) = (img["x"], img["y"]) if img.get("x") and img.get("y") else \
            ((img["px_per_m"], img["ox"]), (img["px_per_m"], img["oy"]))
        at = lambda px, py: frame(((px - ox) / kx, (py - oy) / ky))  # noqa: E731
        o, x, y = at(0, 0), at(1, 0), at(0, 1)
        return {"w": img["w"], "h": img["h"], "matrix": [x[0] - o[0], x[1] - o[1], y[0] - o[0], y[1] - o[1], o[0], o[1]]}

    def edit_walls(self, pid: str, remove: list[str], add: list[tuple], put: list[tuple] = (), take: list[str] = ()) -> dict:
        """벽 확인 결과를 한 번에 저장한다. add: [(시작, 끝)] 집 좌표 m. 두께·높이는 옆 벽을 따른다.
        put: 넣을 문·창 [(벽 id 또는 add 안의 번호, "door" | "window", 벽 start에서 m, 폭 m)]. take: 뺄 문·창 id."""
        from .service import Invalid, NotFound

        room = self._load_room(pid)
        p = self.get_project(pid)
        frame = self._drawing_frame(pid, p)
        if frame is None:
            raise Invalid("도면으로 만든 벽만 고칠 수 있어요")
        remove = list(dict.fromkeys(remove))
        have = {w.wall_id for w in room.walls}
        missing = [w for w in remove if w not in have]
        if missing:
            raise NotFound(f"벽 없음: {', '.join(missing)}")
        xs = [q[0] for w in room.walls for q in (w.start, w.end)]
        ys = [q[1] for w in room.walls for q in (w.start, w.end)]
        for a, b in add:
            inside = all(min(xs) - OUTSIDE_M <= q[0] <= max(xs) + OUTSIDE_M and min(ys) - OUTSIDE_M <= q[1] <= max(ys) + OUTSIDE_M
                         for q in (a, b))
            if not inside:
                raise Invalid("새 벽은 집 안이나 바로 옆에 그려 주세요")
            if math.dist(a, b) < MIN_NEW_WALL_M:
                raise Invalid(f"새 벽은 {MIN_NEW_WALL_M * 100:.0f} cm보다 길어야 해요")
        if len(have) - len(remove) + len(add) < MIN_WALLS:
            raise Invalid("벽을 이만큼 지우면 집이 남지 않아요")
        take = list(dict.fromkeys(take))
        ops = {o.opening_id for o in room.openings}
        missing = [o for o in take if o not in ops]
        if missing:
            raise NotFound(f"문·창 없음: {', '.join(missing)}")
        for ref, *_ in put:
            if isinstance(ref, int) and not 0 <= ref < len(add) or isinstance(ref, str) and (ref not in have or ref in remove):
                raise Invalid("문·창은 남아 있는 벽에 넣어 주세요")
        if not remove and not add and not put and not take:
            return {"project_id": pid, "removed": [], "added": [], "openings_added": [], "version": p["version"]}

        before = {o.opening_id: o for o in room.openings}
        take = [o for o in take if before[o].wall_id not in remove]  # 지운 벽의 문·창은 벽과 같이 없어진다
        fixed, added = edit_walls(room, set(remove), add, unseen=p["scan"].get("source") != "floorplan_image")
        try:
            fixed, put_ids = edit_openings(fixed, [(added[r] if isinstance(r, int) else r, kind, off, wid) for r, kind, off, wid in put],
                                           set(take))
        except NoRoom:
            raise Invalid("그 벽에는 문·창이 들어갈 자리가 모자라요. 더 긴 벽이나 빈 곳에 넣어 주세요")
        if p.get("floorplan"):
            back = self._inverse(frame)
            seg = lambda w: (back(w.start), back(w.end))  # noqa: E731
            span = lambda r, o: tuple(back(q) for q in opening_span(r, o))  # noqa: E731
            after = {o.opening_id: o for o in fixed.openings}
            p["floorplan"]["wall_edits"] = log_edit(
                p["floorplan"].get("wall_edits"), [seg(room.wall(w)) for w in remove], [seg(fixed.wall(w)) for w in added],
                put=[(*span(fixed, after[o]), after[o].type) for o in put_ids],
                take=[span(room, before[o]) for o in take])
        self._forget_walls(p, set(remove), fixed)
        self._save_room(pid, fixed)
        self._rejudge_all(self.get_room(pid), p)
        self._save_project(p)
        self._rebuild(pid)
        return {"project_id": pid, "removed": remove, "added": added, "openings_added": put_ids,
                "version": self.get_project(pid)["version"]}

    def set_opening_hang(self, pid: str, opening_id: str, hinge: str, swing: str) -> dict:
        """문 여는 쪽을 정한다: 경첩(벽 start 쪽·end 쪽·양쪽)과 열리는 쪽(벽 start→end 방향의 왼쪽·오른쪽).
        스캔 + 도면 집은 도면 좌표로 적어 두었다가 도면을 다시 맞출 때 다시 단다."""
        from .service import Invalid, NotFound

        room = self._load_room(pid)
        p = self.get_project(pid)
        op = next((o for o in room.openings if o.opening_id == opening_id), None)
        if op is None:
            raise NotFound(f"문·창 없음: {opening_id}")
        if op.type != "door" or op.operation != "swing":
            raise Invalid("여닫이문만 여는 쪽을 바꿀 수 있어요")
        fixed = room.model_copy(update={"openings": [o.model_copy(update={"hinge": hinge, "swing": swing}) if o is op else o
                                                    for o in room.openings]})
        frame = self._drawing_frame(pid, p)
        if p.get("floorplan") and frame is not None:
            back = self._inverse(frame)
            span = tuple(back(q) for q in opening_span(fixed, op))
            p["floorplan"]["wall_edits"] = log_hang(p["floorplan"].get("wall_edits"), span, hinge, swing)
        self._save_room(pid, fixed)
        self._rejudge_all(self.get_room(pid), p)
        self._save_project(p)
        return self._rebuild(pid)

    @staticmethod
    def _inverse(frame):
        """'도면 → 집' 좌표 함수(돌리기·배율·옮기기)를 거꾸로"""
        o, x, y = frame((0.0, 0.0)), frame((1.0, 0.0)), frame((0.0, 1.0))
        a, b, c, d = x[0] - o[0], y[0] - o[0], x[1] - o[1], y[1] - o[1]
        det = a * d - b * c

        def back(q):
            dx, dy = q[0] - o[0], q[1] - o[1]
            return ((d * dx - b * dy) / det, (a * dy - c * dx) / det)

        return back

    def _forget_walls(self, p: dict, gone: set[str], room) -> None:
        """지운 벽(과 그 벽의 문·창)을 가리키던 것을 정리한다"""
        ss = p["scene_state"]
        if "hidden_walls" in ss:
            ss["hidden_walls"] = [w for w in ss["hidden_walls"] if w not in gone]
        if "hidden_openings" in ss:
            left = {o.opening_id for o in room.openings}
            ss["hidden_openings"] = [o for o in ss["hidden_openings"] if o in left]
        for key in ("wall_colors", "wall_materials"):
            for wid in gone & set(ss.get(key) or {}):
                del ss[key][wid]
        for x in [*(ss.get("placements") or []), *(x for c in ss.get("cleared") or [] for x in c.get("placements") or [])]:
            if x.get("wall_id") in gone:
                x["wall_id"] = None
        for z in self.list_zones(p["project_id"]):
            if gone & set(z.get("wall_ids") or []):
                z["wall_ids"] = [w for w in z["wall_ids"] if w not in gone]
                self.db.put("zone", z["zone_id"], z, parent=p["project_id"])
