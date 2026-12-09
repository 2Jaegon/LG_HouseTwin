"""가전 자리 실측 (docs/superpowers/specs/2026-12-09-site-measure-design.md).

잰 값은 scene_state.site_measures에 자리마다 한 줄로 두고, get_room이 recommender.site.apply_sites로 덧씌운다.
room.json(스캔·도면 원본)과 벽 실측(Wall.measured, 집 전체 배율)은 건드리지 않는다. 지우면 처음 모양으로 돌아간다.
"""
from __future__ import annotations

from recommender.site import SiteError, apply_site, apply_sites, find_site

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

    def _site_ctx(self, pid: str, placement_id: str):
        """(프로젝트, 이 자리를 뺀 잰 값만 덧씌운 집, 자리, 이 자리의 잰 값, 가전 가운데)"""
        from .service import Invalid

        p = self.get_project(pid)
        x = self._find_placement(p, placement_id)
        at = tuple(x["center_xz"])
        entries = self._site_entries(p)
        base = self._load_room(pid)
        s = find_site(apply_sites(base, entries)[0], at, yaw=x.get("yaw_rad"))
        if s is None:
            raise Invalid("이 가전 뒤에서 벽을 찾지 못했어요")
        mine = next((e for e in entries if self._same_site(e, s)), None)
        others = [e for e in entries if e is not mine]
        before = apply_sites(base, others)[0]
        s0 = find_site(before, at, s.back)
        return p, before, s0, mine, at

    def site_info(self, pid: str, placement_id: str) -> dict:
        from .service import Invalid

        try:
            p, before, s0, mine, at = self._site_ctx(pid, placement_id)
        except Invalid:  # 뒤에 벽이 없는 자리: 가전을 고를 때마다 묻는 조회라 오류 대신 '잴 자리 없음'으로 답한다
            return {"placement_id": placement_id, "available": False}
        now = find_site(apply_sites(before, [mine])[0] if mine else before, at, s0.back)
        return {"placement_id": placement_id, "available": True, "niche": s0.niche, "before": s0.to_dict(), "now": now.to_dict(),
                "can": {"w_mm": s0.w_m is not None, "h_mm": True, "d_mm": s0.niche},
                "measured": {k: mine.get(k) for k in AXES} if mine else None}

    def set_site_measure(self, pid: str, placement_id: str, w_mm=None, h_mm=None, d_mm=None) -> dict:
        from .service import Invalid, now

        vals = {"w_mm": w_mm, "h_mm": h_mm, "d_mm": d_mm}
        if all(v is None for v in vals.values()):
            raise Invalid("잰 폭·높이·깊이 가운데 하나는 넣어 주세요")
        p, before, s0, mine, at = self._site_ctx(pid, placement_id)
        e = {"back": s0.back, "left": s0.left, "right": s0.right, "center": [round(at[0], 4), round(at[1], 4)],
             **{k: (None if v is None else round(float(v))) for k, v in vals.items()}, "by": "customer", "at": now()}
        try:
            apply_site(before, e)
        except SiteError as err:
            raise Invalid(str(err)) from None
        ss = p["scene_state"]
        ss["site_measures"] = [x for x in self._site_entries(p) if x is not mine and not self._same_site(x, s0)] + [e]
        self._after_site(pid, p)
        return self.site_info(pid, placement_id)

    def clear_site_measure(self, pid: str, placement_id: str) -> dict:
        p, _, s0, mine, _ = self._site_ctx(pid, placement_id)
        if mine is not None:
            p["scene_state"]["site_measures"] = [x for x in self._site_entries(p) if not self._same_site(x, s0)]
            if not p["scene_state"]["site_measures"]:
                p["scene_state"].pop("site_measures")
            self._after_site(pid, p)
        return self.site_info(pid, placement_id)

    def _after_site(self, pid: str, p: dict) -> None:
        self._save_project(p)
        p = self.get_project(pid)
        self._rejudge_all(self.get_room(pid), p)
        self._save_project(p)
        if p.get("scene"):
            self._rebuild(pid)
