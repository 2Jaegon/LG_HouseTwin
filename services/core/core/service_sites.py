"""가전 자리 실측 (docs/superpowers/specs/2026-12-09-site-measure-design.md).

잰 값은 scene_state.site_measures에 자리마다 한 줄로 두고, get_room이 recommender.site.apply_sites로 덧씌운다.
room.json(스캔·도면 원본)과 벽 실측(Wall.measured, 집 전체 배율)은 건드리지 않는다. 지우면 처음 모양으로 돌아간다.
자리는 놓은 가전(placement_id)으로 고르거나, 가전 없이 벽과 그 벽 앞 방 쪽 한 점(wall_id + at)으로 고른다.
"""
from __future__ import annotations

from recommender.install_flow import BUILT_IN, cab_guide, cab_measured, measure_reason, stage
from recommender.pose import Pose
from recommender.site import REACH_M, SiteError, _seg_dist, apply_site, apply_sites, find_site, guide, settle, site_at

from .decor import is_decor

AXES = ("w_mm", "h_mm", "d_mm")


class SiteMixin:
    @staticmethod
    def _site_entries(p: dict) -> list[dict]:
        return list(p["scene_state"].get("site_measures") or [])

    def _with_sites(self, room, p: dict):
        entries = self._site_entries(p)
        return apply_sites(room, entries)[0] if entries else room

    @staticmethod
    def _same_site(e: dict, s) -> bool:
        return (e.get("back"), e.get("left"), e.get("right")) == (s.back, s.left, s.right)

    def _site_ctx(self, pid: str, placement_id: str | None, wall_id: str | None = None, at=None):
        """(프로젝트, 이 자리를 뺀 잰 값만 덧씌운 집, 자리, 이 자리의 잰 값, 자리 안 한 점)"""
        from .service import Invalid, NotFound

        p = self.get_project(pid)
        yaw = None
        if placement_id:
            x = self._find_placement(p, placement_id)
            if x.get("in_cab"):  # 장 안 가전은 벽 앞 자리가 아니라 그 장 안쪽을 잰다 (장 수정 API의 measured_mm)
                raise Invalid("장 안 가전은 장 안쪽 폭·높이·깊이를 재서 넣어 주세요")
            at, yaw, wall_id = tuple(x["center_xz"]), x.get("yaw_rad"), None
        elif not wall_id or at is None:
            raise Invalid("잴 자리의 가전이나 벽을 골라 주세요")
        at = (float(at[0]), float(at[1]))
        entries = self._site_entries(p)
        base = self._load_room(pid)
        cur = apply_sites(base, entries)[0]
        if wall_id and cur.wall(wall_id) is None:
            raise NotFound(f"벽 없음: {wall_id}")
        s = find_site(cur, at, wall_id, yaw=yaw)
        if s is None:
            raise Invalid("이 가전 뒤에서 벽을 찾지 못했어요")
        mine = next((e for e in entries if self._same_site(e, s)), None)
        others = [e for e in entries if e is not mine]
        before = apply_sites(base, others)[0]
        s0 = find_site(before, at, s.back)
        return p, before, s0, mine, at

    def site_info(self, pid: str, placement_id: str | None = None, wall_id: str | None = None, at=None) -> dict:
        from .service import Invalid

        try:
            p, before, s0, mine, at = self._site_ctx(pid, placement_id, wall_id, at)
        except Invalid:
            if not placement_id:
                raise
            host = self._find_placement(self.get_project(pid), placement_id).get("in_cab")
            if host:
                return {"placement_id": placement_id, "available": False, "cab": host}
            # 뒤에 벽이 없는 가전: 고를 때마다 묻는 조회라 오류 대신 '잴 자리 없음'으로 답한다
            return {"placement_id": placement_id, "available": False}
        now = find_site(apply_sites(before, [mine])[0] if mine else before, at, s0.back)
        spot = {"placement_id": placement_id} if placement_id else {"wall_id": wall_id, "at": [round(at[0], 4), round(at[1], 4)]}
        return {**spot, "available": True, "niche": s0.niche, "before": s0.to_dict(), "now": now.to_dict(),
                "can": {"w_mm": s0.w_m is not None, "h_mm": True, "d_mm": s0.niche},
                "measured": {k: mine.get(k) for k in AXES} if mine else None,
                "guide": guide(before, s0, at)}

    # 지예 12-16: 가구장에 넣거나 주변에 영향을 받는 제품은 주변 공간을 재야 '최종 판정'이 된다
    NO_FLOW = ("zone_id", "stack_on", "on", "hung", "float", "cab")

    def _catalog_or_none(self, sku: str):
        from .service import NotFound

        try:
            return self.catalog.get(sku)
        except NotFound:
            return None

    def _measure_sync(self, room, p: dict) -> None:
        """놓은 LG 가전마다 measure = {need 실측 대상 까닭, done 잰 적 있음, stage 흐름 단계} (recommender/install_flow.py)."""
        entries = self._site_entries(p)
        cabs = {c["placement_id"]: c for c in p["scene_state"]["placements"] if c.get("cab")}
        for x in p["scene_state"]["placements"]:
            host = cabs.get(x.get("in_cab"))
            if host is not None and not is_decor(x["sku"]) and self._catalog_or_none(x["sku"]) is not None:
                # 장 안 가전: 벽 실측과 상관없이 그 장 안쪽 실측값이 셋 다 있어야 최종 판정 (판정은 장 판정 cab_check)
                done = cab_measured(host["cab"])
                x["measure"] = {"need": "in_cab", "done": done, "stage": stage(x.get("verdict"), "in_cab", done),
                                "cab": host["placement_id"],
                                "guide": cab_guide(host["center_xz"], host.get("yaw_rad") or 0.0, host.get("base_m") or 0.0, host["cab"])}
                continue
            prod = None if is_decor(x["sku"]) or any(x.get(k) for k in self.NO_FLOW) else self._catalog_or_none(x["sku"])
            if prod is None:
                x.pop("measure", None)
                continue
            at = tuple(x["center_xz"])
            s = find_site(room, at, yaw=x.get("yaw_rad"))
            back = s and room.wall(s.back)
            if s and not s.niche and _seg_dist(at, back.start, back.end) > REACH_M:
                s = None  # 벽에서 떨어져 선 가전: 잴 자리가 없다
            need, done = None, False
            if s is not None:
                built = bool(x.get("in_cab")) or prod.install_type in BUILT_IN or s.niche
                gaps = {} if built else self._gaps(room, p, prod, Pose(at, x.get("yaw_rad") or 0.0), x["placement_id"], x.get("base_m") or 0.0)
                need = measure_reason(prod.install_type, bool(x.get("in_cab")), s.niche, gaps)
                done = any(self._same_site(e, s) for e in entries)
            x["measure"] = {"need": need, "done": done, "stage": stage(x.get("verdict"), need, done)}

    def set_site_measure(self, pid: str, placement_id: str | None = None, w_mm=None, h_mm=None, d_mm=None,
                         wall_id: str | None = None, at=None, by: str = "customer") -> dict:
        from .service import Invalid, now

        vals = {"w_mm": w_mm, "h_mm": h_mm, "d_mm": d_mm}
        if all(v is None for v in vals.values()):
            raise Invalid("잰 폭·높이·깊이 가운데 하나는 넣어 주세요")
        p, before, s0, mine, at = self._site_ctx(pid, placement_id, wall_id, at)
        e = {"back": s0.back, "left": s0.left, "right": s0.right, "center": [round(at[0], 4), round(at[1], 4)],
             **{k: (None if v is None else round(float(v))) for k, v in vals.items()}, "by": by, "at": now()}
        try:
            after = apply_site(before, e)
        except SiteError as err:
            raise Invalid(str(err)) from None
        ss = p["scene_state"]
        ss["site_measures"] = [x for x in self._site_entries(p) if x is not mine and not self._same_site(x, s0)] + [e]
        if e["w_mm"] is not None:
            self._settle_in_site(p, after, e)
        self._after_site(pid, p)
        return self.site_info(pid, placement_id, wall_id, at)

    def _settle_in_site(self, p: dict, room, e: dict) -> None:
        """폭을 잰 자리에 가전이 하나만 있으면 벽감은 가운데로, 벽 구간은 옆벽 안쪽으로 옮긴다 (둘 이상이면 그대로)."""
        inside = [x for x in p["scene_state"]["placements"]
                  if not is_decor(x["sku"]) and not any(x.get(k) for k in ("zone_id", "stack_on", "in_cab", "cab", "hung"))
                  and site_at(room, [e], tuple(x["center_xz"])) is e]
        if len(inside) != 1:
            return
        x = inside[0]
        prod = self.catalog.get(x["sku"])
        w = prod.product_dims_mm.w if prod else None
        c = settle(room, e, tuple(x["center_xz"]), w / 2000 if w else None)
        x["center_xz"] = [round(c[0], 4), round(c[1], 4)]

    def clear_site_measure(self, pid: str, placement_id: str | None = None, wall_id: str | None = None, at=None) -> dict:
        p, _, s0, mine, at = self._site_ctx(pid, placement_id, wall_id, at)
        if mine is not None:
            p["scene_state"]["site_measures"] = [x for x in self._site_entries(p) if not self._same_site(x, s0)]
            if not p["scene_state"]["site_measures"]:
                p["scene_state"].pop("site_measures")
            self._after_site(pid, p)
        return self.site_info(pid, placement_id, wall_id, at)

    def _after_site(self, pid: str, p: dict) -> None:
        self._save_project(p)
        p = self.get_project(pid)
        self._rejudge_all(self.get_room(pid), p)
        self._save_project(p)
        if p.get("scene"):
            self._rebuild(pid)
