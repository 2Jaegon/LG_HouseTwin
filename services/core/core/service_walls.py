"""도면 벽 확인 (docs/specs/api.md '벽 확인'): 3D를 보기 전에 고객이 잘못 읽힌 벽을 지우고 빠진 벽을 그린다.

벽이 도면에서 온 집만 고친다: 도면만 올린 집, 스캔에 도면 구조를 맞춘 집. 스캔이 잰 벽은 숨기기(hidden_walls)만 한다.
가리는 것이 아니라 room.json에서 실제로 지우고 더한다. 스캔 + 도면 집은 고친 것을 도면 좌표로 적어 두었다가
도면을 다시 맞출 때 다시 적용한다 (service.py _apply_place).
"""
from __future__ import annotations

import json
import math

from worker.tidy import GAP_M, NoRoom, resize_opening
from worker.wall_edit import edit_openings, edit_walls, log_edit, log_hang, move_wall, moved_points, moved_ring, opening_span, set_wall_height

MIN_NEW_WALL_M = 0.2
OUTSIDE_M = 3.0  # 새 벽 끝은 지금 집 테두리에서 이만큼 안
MIN_WALLS = 3
MIN_ZONE_M2 = 0.5  # 벽을 옮겨 영역이 이보다 작게 남으면 없앤다 (발코니를 확장하고 남은 덕트 칸 같은 조각)
UNDO_N = 20  # 벽 옮기기·높이·창 넣기를 되돌릴 수 있는 수 (가장 최근 것부터)
SS_WALL_KEYS = ("hidden_walls", "hidden_openings", "wall_colors", "wall_materials")


def unpaint_built_walls(st: dict, poly=None) -> None:
    """직접 세운 벽(decor:wall)에 고른 색을 지운다: 벽지를 칠하면 스캔 벽 wall_colors처럼 벽지가 우선 (웹 room3d.builtWallLook).
    poly(방·영역 모양)를 주면 그 안에 선 벽만"""
    from worker.rooms import _inside

    for x in st.get("placements") or []:
        if x.get("sku") == "decor:wall" and x.get("center_xz") and (not poly or len(poly) < 3 or _inside(tuple(x["center_xz"]), [tuple(q) for q in poly])):
            x.pop("hex", None)
            x.pop("part_colors", None)


def hidden_aside(room, p: dict):
    """지운 문·창(hidden_openings)은 벽으로 메운 자리라, 문·창을 넣고 옮길 자리를 셀 때 뺀다. (보이는 것만 남긴 집, 지운 문·창)"""
    gone = set(p["scene_state"].get("hidden_openings") or [])
    return (room.model_copy(update={"openings": [o for o in room.openings if o.opening_id not in gone]}),
            [o for o in room.openings if o.opening_id in gone])


def hidden_back(fixed, hidden: list, changed: set[str]):
    """지운 문·창을 되돌리기용으로 다시 넣는다. 새로 넣거나 옮긴 문·창(changed)이 그 자리를 차지했으면(틈 GAP_M 안) 뺀다:
    지운 것은 숨긴 채라 화면엔 안 보이고, 남겨 두면 다음 정리(tidy)에서 새 것을 밀어낸다 (지예 12-22)"""
    new = [o for o in fixed.openings if o.opening_id in changed]
    clash = lambda h, o: o.wall_id == h.wall_id and min(o.offset_m + o.width_m, h.offset_m + h.width_m) - max(o.offset_m, h.offset_m) > -GAP_M + 1e-6  # noqa: E731
    return fixed.model_copy(update={"openings": fixed.openings + [h for h in hidden if not any(clash(h, o) for o in new)]})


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
                       "height_m": (w.measured.height_m if w.measured and w.measured.height_m else None) or w.scanned.height_m}
                      for w in room.walls],
            "openings": [{"id": o.opening_id, "type": o.type, "wall_id": o.wall_id, "offset_m": o.offset_m, "width_m": o.width_m,
                          "height_m": o.height_m, "sill_m": o.sill_m, "style": o.style,
                          "hinge": o.hinge, "swing": o.swing, "operation": o.operation} for o in room.openings if not o.closet],
            "labels": [{"text": x.text, "at": list(x.at)} for x in room.labels],
            "outline": self.wall_outline(pid, room),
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
        out = {"w": img["w"], "h": img["h"], "matrix": [x[0] - o[0], x[1] - o[1], y[0] - o[0], y[1] - o[1], o[0], o[1]]}
        if img.get("x"):  # 그림을 벽 자리에 맞춰 늘이고 줄인 것을 깐다. 도면만 올린 집도, 스캔 + 도면 집도 같게
            out["fit"] = self._fit_key(fp, room if not fp.get("image") else None, img)
        return out

    @staticmethod
    def _fit_key(fp: dict, room, img: dict) -> str:
        """늘이고 줄인 그림이 무엇으로 만들어졌는지: 도면 파일·벽 자리·축 맞춤이 같으면 같은 그림.
        스캔 + 도면 집(room None)은 도면에서 읽은 벽에 맞추니 도면 파일과 축 맞춤만으로 정해진다"""
        import hashlib

        walls = [(w.start, w.end) for w in room.walls] if room is not None else None
        raw = json.dumps([fp.get("file"), fp.get("uploaded_at"), walls, img["x"], img["y"]], default=str)
        return hashlib.sha1(raw.encode()).hexdigest()[:12]

    def floorplan_fit_path(self, pid: str) -> tuple:
        """벽 확인 화면 밑에 까는 그림: 도면 그림을 만든 벽 자리에 맞춰 칸마다 늘이고 줄인 것 (plan/floorplan_fit.png).
        도면은 칸마다 축척이 조금씩 다르게 그려져 있어 한 비율로 깔면 적힌 치수대로 선 벽과 그림 벽이 몇 px 어긋난다.
        도면만 올린 집은 만든 벽에, 스캔 + 도면 집은 도면에서 읽은 벽(도면 좌표, 맞출 때 재 둔 축 맞춤)에 맞춘다.
        축 맞춤을 못 한 도면이면 원래 그림 그대로"""
        from PIL import Image

        from .plan_underlay import drawn_walls, fit_picture

        hit = self.floorplan_path(pid)
        p = self.get_project(pid)
        fp = p.get("floorplan") or {}
        if hit is None:
            return hit
        if fp.get("image"):  # 스캔 + 도면: 그림은 도면 좌표에 깔리고 벽 확인 화면이 도면 → 집 좌표로 옮긴다
            img, room = fp["image"], None
            walls = self._plan_room(pid).walls if img.get("x") else None
        elif p["scan"].get("source") == "floorplan_image":
            room = self._load_room(pid)
            img, walls = self._plan_image(fp, room), room.walls
        else:
            return hit
        if not img or not img.get("x"):
            return hit
        key = self._fit_key(fp, room, img)
        out = self.pdir(pid) / "plan" / f"floorplan_fit_{key}.png"
        if not out.exists():
            for old in out.parent.glob("floorplan_fit_*.png"):
                old.unlink(missing_ok=True)
            with Image.open(hit[0]) as im:
                fit_picture(im, drawn_walls(hit[0]), walls, tuple(img["x"]), tuple(img["y"])).save(out)
        return out, "image/png"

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
        self._check_new_walls(room, add)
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
                                           set(take), reserved=set(p["scene_state"].get("hidden_openings") or []))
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
        self._carry_room_paint(pid, p, fixed)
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

    # ---- 발코니 확장: 벽 옮기기 · 벽 높이 · 벽에 창 넣기 (docs/superpowers/specs/2026-12-09-balcony-expand-design.md) ----
    def _undo_file(self, pid: str):
        return self.pdir(pid) / "plan" / "wall_undo.json"

    def _push_wall_undo(self, pid: str, p: dict, room) -> None:
        """바꾸기 전 집 (벽·문·창·바닥, 영역 모양, 제품 자리, 벽을 가리키던 장면 값, 도면 고친 기록)"""
        ss = p["scene_state"]
        snap = {"room": json.loads(room.model_dump_json(include={"walls", "openings", "floor", "floors", "labels"})),
                "zones": {z["zone_id"]: z for z in self.list_zones(pid)},  # 벽을 옮기다 없어진 영역도 되살리게 통째로
                "placements": {x["placement_id"]: {"center_xz": x["center_xz"], "wall_id": x.get("wall_id"), "zone_id": x.get("zone_id")}
                               for x in ss.get("placements") or []},
                "ss": {k: ss[k] for k in SS_WALL_KEYS if k in ss},
                "wall_edits": (p.get("floorplan") or {}).get("wall_edits")}
        f = self._undo_file(pid)
        stack = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps((stack + [snap])[-UNDO_N:], ensure_ascii=False), encoding="utf-8")

    def undo_wall_change(self, pid: str) -> dict:
        """가장 최근의 벽 옮기기·벽 높이·벽에 창 넣기를 그 전 집으로 되돌린다"""
        from .service import Invalid

        p = self.get_project(pid)
        f = self._undo_file(pid)
        stack = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
        if not stack:
            raise Invalid("되돌릴 벽 고치기가 없어요")
        snap = stack.pop()
        room = self._load_room(pid)
        fixed = room.model_validate({**json.loads(room.model_dump_json()), **snap["room"]})
        ss = p["scene_state"]
        for k in SS_WALL_KEYS:
            if k in snap["ss"]:
                ss[k] = snap["ss"][k]
            else:
                ss.pop(k, None)
        for x in ss.get("placements") or []:
            if x["placement_id"] in snap["placements"]:
                x.update(snap["placements"][x["placement_id"]])
        now = {z["zone_id"]: z for z in self.list_zones(pid)}
        for zid, v in snap["zones"].items():
            if zid in now or "purpose" in v:  # 예전 기록은 모양만 있다
                self.db.put("zone", zid, {**now.get(zid, {}), **v}, parent=pid)
        if p.get("floorplan") is not None:
            if snap["wall_edits"] is None:
                p["floorplan"].pop("wall_edits", None)
            else:
                p["floorplan"]["wall_edits"] = snap["wall_edits"]
        f.write_text(json.dumps(stack, ensure_ascii=False), encoding="utf-8")
        return self._wall_saved(pid, p, fixed, {"undone": True})

    def _wall_saved(self, pid: str, p: dict, fixed, out: dict) -> dict:
        self._carry_room_paint(pid, p, fixed)
        self._save_room(pid, fixed)
        self._rejudge_all(self.get_room(pid), p)
        self._save_project(p)
        self._rebuild(pid)
        return {"project_id": pid, **out, "version": self.get_project(pid)["version"]}

    def _wall_or_404(self, room, wall_id: str):
        from .service import NotFound
        try:
            return room.wall(wall_id)
        except KeyError:
            raise NotFound(f"벽 없음: {wall_id}")

    def wall_outline(self, pid: str, room) -> list | None:
        """벽 옮기기가 넘지 못하는 집 테두리 (벽 가운데 줄).
        도면이 있으면 도면 테두리다 (지예 12-16: 지금 벽이 아니라 도면 밖으로 안 넘어가게. 예전에 밖으로 민 집도).
        도면이 없으면 처음 옮기기 전에 적어 둔 것, 그것도 없으면 지금 벽의 바깥 테두리"""
        from worker.outline import floor_outline
        ring = self._plan_outline(pid) or room.outline or floor_outline(room.walls)
        return [[round(x, 3), round(y, 3)] for x, y in ring] if ring else None

    def _plan_outline(self, pid: str) -> list | None:
        """도면 벽의 바깥 테두리를 이 집 좌표로. 도면만 올린 집은 읽은 도면 그대로, 스캔에 붙인 도면은 맞춘 자리로 옮겨서.
        도면 자리가 바뀌지 않으면 다시 계산하지 않게 plan/outline.json에 둔다 (웹이 2초마다 집을 다시 읽는다)"""
        from recommender.planfit import plan_transform
        from worker.outline import floor_outline
        from worker.plan_place import scan_faces

        from .service import PLAN_SCALE_OK

        p = self.get_project(pid)
        fp = p.get("floorplan") or {}
        read = self.pdir(pid) / "plan" / "read.json"
        alone = p["scan"].get("source") == "floorplan_image"
        place = fp.get("place") or {}
        if not read.exists() or not (alone or place.get("found")):
            return None
        key = json.dumps([alone, place, fp.get("scale_from"), read.stat().st_mtime_ns], sort_keys=True)
        cache = self.pdir(pid) / "plan" / "outline.json"
        if cache.exists():
            got = json.loads(cache.read_text(encoding="utf-8"))
            if got.get("key") == key:
                return got["ring"]
        ring = floor_outline(self._plan_room(pid).walls)
        if ring and not alone:  # 도면에 맞추기와 같은 식으로 도면 좌표를 스캔 좌표로 (service._apply_place)
            dims = fp.get("scale_from") == "dimensions" and PLAN_SCALE_OK[0] <= place["scale"] <= PLAN_SCALE_OK[1]
            f, _ = plan_transform(scan_faces(self._scan_base(pid)).walls,
                                  (place["rot_deg"], place["scale"], place["tx"], place["ty"]), dims)
            ring = [f(q) for q in ring]
        ring = [[round(x, 4), round(y, 4)] for x, y in ring] if ring else None
        cache.write_text(json.dumps({"key": key, "ring": ring}), encoding="utf-8")
        return ring

    def move_wall(self, pid: str, wall_id: str, distance_m: float) -> dict:
        """벽 하나를 수직으로 옮긴다 (+ = 집 바깥쪽). 닿은 벽은 늘고 줄고, 새시까지 밀면 합친다 (worker/wall_edit.move_wall).
        그 벽에 붙여 놓은 제품과 그 벽 위에 있던 영역 꼭짓점은 같이 옮긴다. 판정은 모두 다시 계산한다."""
        from .service import Invalid

        room = self._load_room(pid)
        p = self.get_project(pid)
        old = self._wall_or_404(room, wall_id)
        ring = self.wall_outline(pid, room)
        try:
            fixed, info = move_wall(room, wall_id, distance_m, outline=[tuple(q) for q in ring] if ring else None)
        except ValueError as e:
            raise Invalid({"crossed": "그만큼 옮기면 옆 벽 끝을 넘어가요. 덜 옮겨 주세요",
                           "outside": "집의 원래 바깥 벽 너머로는 옮길 수 없어요. 그 벽까지만 옮길 수 있어요",
                           "through": "벽을 다 덮지 않는 바깥벽(새시)을 지나 집 밖으로 나가요. 그 벽까지만 옮길 수 있어요"}.get(str(e), "옮길 거리는 1 mm ~ 6 m로 적어 주세요"))
        if len(fixed.walls) < MIN_WALLS:
            raise Invalid("벽을 이만큼 옮기면 집이 남지 않아요")
        fixed = fixed.model_copy(update={"outline": [tuple(q) for q in ring] if ring else None})  # 다음 옮기기도 처음 테두리 안에서
        self._push_wall_undo(pid, p, room)
        # 새시를 지나 민 것은 두 번 옮겼다 (벽 → 새시 줄, 새시 → 바깥). 차례대로 그 벽의 제품·영역 꼭짓점도 같이
        legs = info.pop("legs", None) or [{"wall": wall_id, "delta": info["delta"], "old": old}]
        for leg in legs:
            delta, lw = leg["delta"], leg["old"]
            for x in p["scene_state"].get("placements") or []:  # 그 벽에 붙여 놓은 제품은 벽과 같이 간다
                if x.get("wall_id") == leg["wall"] or moved_points([x["center_xz"]], lw, (1.0, 0.0)) != [tuple(x["center_xz"])]:  # 벽에 단 창·문은 벽 위에 있다
                    x["center_xz"] = [round(x["center_xz"][0] + delta[0], 4), round(x["center_xz"][1] + delta[1], 4)]
            fixed = self._sweep_zones(pid, p, fixed, lw, delta)
        frame = self._drawing_frame(pid, p)
        if p.get("floorplan") and frame is not None:  # 도면을 다시 맞춰도 남게: 바뀐 벽은 지우고 새로 그린 것으로, 그 벽의 문·창도
            back = self._inverse(frame)
            seg = lambda w: (back(w.start), back(w.end))  # noqa: E731
            before = {w.wall_id for w in room.walls}
            changed = [w for w in [wall_id, *[leg["wall"] for leg in legs], *info["stretched"], *info["removed"], *filter(None, [info.get("merged_into")])] if w in before]
            now = {w.wall_id for w in fixed.walls}
            redrawn = [w for w in dict.fromkeys([wall_id, *[leg["wall"] for leg in legs], *info["stretched"], *info["added"], *filter(None, [info.get("merged_into")])]) if w in now]
            put = [(*(back(q) for q in opening_span(fixed, o)), o.type) for o in fixed.openings if o.wall_id in redrawn]
            p["floorplan"]["wall_edits"] = log_edit(p["floorplan"].get("wall_edits"), [seg(room.wall(w)) for w in dict.fromkeys(changed)],
                                                    [seg(fixed.wall(w)) for w in redrawn], put=put)
        self._forget_walls(p, set(info["removed"]), fixed)
        return self._wall_saved(pid, p, fixed, info)

    def _sweep_zones(self, pid: str, p: dict, fixed, lw, delta):
        """벽 lw가 delta만큼 옮겨 간 자리: 뒤쪽 영역은 그 벽을 따라 놓인 변이 같이 가고(벽 끝에 모서리만 닿은 영역은 그대로),
        앞쪽 영역은 쓸린 자리만큼 줄고 조금만 남으면 없어진다. 쓸린 자리의 방 이름(도면 글자)도 지운다.
        지예 (12-15): 주방을 확장해 발코니를 없앴는데 발코니 이름·영역이 남고, 옆 영역은 집 밖까지 사다리꼴로 늘었다."""
        from .kitchen_area import in_poly
        from .zone_clip import leftover
        from worker.wall_edit import _ring_area

        swept = [lw.start, lw.end, (lw.end[0] + delta[0], lw.end[1] + delta[1]), (lw.start[0] + delta[0], lw.start[1] + delta[1])]
        grown, gone = [], []
        for z in self.list_zones(pid):
            poly = [tuple(q) for q in z["polygon_m"]]
            moved = moved_ring(poly, lw, delta)
            if moved == poly:
                continue
            cx, cy = sum(q[0] for q in poly) / len(poly), sum(q[1] for q in poly) / len(poly)
            if (cx - lw.start[0]) * delta[0] + (cy - lw.start[1]) * delta[1] <= 0:  # 벽 뒤 (벽이 멀어지는 쪽): 넓어진다
                self.db.put("zone", z["zone_id"], {**z, "polygon_m": [list(q) for q in moved]}, parent=pid)
                grown.append(z["zone_id"])
                continue
            pieces = leftover(poly, swept)
            if pieces is None:
                continue
            pieces = [q for q in pieces if _ring_area(q) >= MIN_ZONE_M2]
            if pieces:
                self.db.put("zone", z["zone_id"], {**z, "polygon_m": [list(q) for q in pieces[0]]}, parent=pid)
            else:
                self.db.delete("zone", z["zone_id"])
                gone.append(z["zone_id"])
        for x in p["scene_state"].get("placements") or []:  # 없어진 영역에 놓은 제품은 넓어진 영역으로
            if x.get("zone_id") in gone:
                x["zone_id"] = grown[0] if grown else None
        labels = [x for x in fixed.labels if not in_poly(x.at, swept)]
        return fixed if len(labels) == len(fixed.labels) else fixed.model_copy(update={"labels": labels})

    @staticmethod
    def _check_new_walls(room, add) -> None:
        from .service import Invalid

        xs = [q[0] for w in room.walls for q in (w.start, w.end)]
        ys = [q[1] for w in room.walls for q in (w.start, w.end)]
        for a, b in add:
            inside = all(min(xs) - OUTSIDE_M <= q[0] <= max(xs) + OUTSIDE_M and min(ys) - OUTSIDE_M <= q[1] <= max(ys) + OUTSIDE_M
                         for q in (a, b))
            if not inside:
                raise Invalid("새 벽은 집 안이나 바로 옆에 그려 주세요")
            if math.dist(a, b) < MIN_NEW_WALL_M:
                raise Invalid(f"새 벽은 {MIN_NEW_WALL_M * 100:.0f} cm보다 길어야 해요")

    def add_wall(self, pid: str, start, end) -> dict:
        """3D 벽 고치기에서 새 벽을 그린다 (도면 집·스캔 집 모두). 두께·높이는 옆 벽을, 안 닿으면 지금 집 높이를 따른다.
        room.walls에 들어가니 평면도에 보이고 벽 고치기로 고를 수 있다. 되돌리기는 다른 벽 고치기와 같은 서버 기록으로."""
        room = self._load_room(pid)
        p = self.get_project(pid)
        a, b = tuple(start), tuple(end)
        self._check_new_walls(room, [(a, b)])
        fixed, [wid] = edit_walls(room, set(), [(a, b)], unseen=p["scan"].get("source") != "floorplan_image")
        frame = self._drawing_frame(pid, p)
        if p.get("floorplan") and frame is not None:  # 도면을 다시 맞춰도 남게
            back = self._inverse(frame)
            w = fixed.wall(wid)
            p["floorplan"]["wall_edits"] = log_edit(p["floorplan"].get("wall_edits"), [], [(back(w.start), back(w.end))])
        self._push_wall_undo(pid, p, room)
        return self._wall_saved(pid, p, fixed, {"wall_id": wid, "height_m": fixed.wall(wid).scanned.height_m})

    def set_wall_height(self, pid: str, wall_id: str, height_m: float) -> dict:
        """벽 높이를 바꾼다 (허리벽·난간벽, 발코니를 막는 벽). 벽 위로 나가는 문·창은 줄이고, 안 남으면 뺀다."""
        from .service import Invalid

        room = self._load_room(pid)
        p = self.get_project(pid)
        self._wall_or_404(room, wall_id)
        try:
            fixed, gone = set_wall_height(room, wall_id, height_m)
        except ValueError:
            raise Invalid("벽 높이는 100 ~ 5,000 mm로 적어 주세요")
        # shortcut: 높이는 도면 고친 기록(wall_edits)에 안 적는다. 스캔 + 도면 집에서 도면을 다시 맞추면 원래 높이로 돌아간다
        self._push_wall_undo(pid, p, room)
        return self._wall_saved(pid, p, fixed, {"wall_id": wall_id, "height_m": fixed.wall(wall_id).scanned.height_m, "openings_removed": gone})

    def add_wall_opening(self, pid: str, wall_id: str, kind: str, width_m: float, height_m: float | None = None,
                         sill_m: float | None = None, style: str | None = None, offset_m: float | None = None,
                         operation: str | None = None, hinge: str | None = None, swing: str | None = None) -> dict:
        """편집기에서 벽에 문·창을 새로 낸다 (발코니를 막은 벽에 창 넣기). 자리를 안 주면 벽 가운데.
        operation·hinge·swing: 복사한 문을 붙여넣을 때 원래 문처럼 열리게 (문만)."""
        from .service import Invalid

        room = self._load_room(pid)
        p = self.get_project(pid)
        w = self._wall_or_404(room, wall_id)
        L = math.dist(w.start, w.end)
        off = (L - width_m) / 2 if offset_m is None else offset_m
        live, hidden = hidden_aside(room, p)
        try:
            fixed, [oid] = edit_openings(live, put=[(wall_id, kind, off, width_m)], reserved=set(p["scene_state"].get("hidden_openings") or []))
            if height_m is not None or sill_m is not None or style:
                fixed = resize_opening(fixed, oid, None, height_m, sill_m, style)
            if kind == "door" and (operation or hinge or swing):
                how = {k: v for k, v in (("operation", operation), ("hinge", hinge), ("swing", swing)) if v}
                fixed = fixed.model_copy(update={"openings": [o.model_copy(update=how) if o.opening_id == oid else o for o in fixed.openings]})
        except NoRoom:
            raise Invalid("그 벽에는 그 폭이 들어갈 자리가 모자라요. 폭을 줄이거나 다른 벽에 넣어 주세요")
        except ValueError:
            raise Invalid("창 아래 높이와 창 높이를 더한 값이 천장보다 낮게 적어 주세요")
        self._push_wall_undo(pid, p, room)
        return self._wall_saved(pid, p, hidden_back(fixed, hidden, {oid}), {"opening_id": oid})
