"""도면에서 만든 붙박이장의 디자인 (문 스타일·여는 방식·손잡이·문짝 수·마감).

고른 값은 scene_state.object_designs에만 적는다. 빈 값 채우기와 부재는 worker.closet_design·plan_builtin_parts가 정한다.
"""
from __future__ import annotations

from recommender.cabinet import palette
from worker.closet_design import METALS, object_design, painted
from worker.plan_builtin_parts import builtin_parts


class ClosetMixin:
    def closets(self, pid: str) -> dict:
        """{장 id: 빈 값 없는 디자인 + 3D 부재}"""
        state, out = self.get_project(pid)["scene_state"], {}
        for o in self.get_room(pid).objects:
            if o.plan_builtin:
                design = object_design(o, state)
                out[o.object_id] = {**design, "parts": builtin_parts((o.bbox_m.w, o.bbox_m.h, o.bbox_m.d), design["doors"], design)}
        return out

    def set_closet_designs(self, pid: str, designs: dict[str, dict | None]) -> dict:
        """장마다 디자인을 통째로 바꾼다. None이면 고르기 전 모습으로. 하나라도 잘못되면 아무것도 안 바꾼다."""
        from .service import Invalid, NotFound

        known = {o.object_id for o in self.get_room(pid).objects if o.plan_builtin}
        if missing := [i for i in designs if i not in known]:
            raise NotFound(f"붙박이장 없음: {', '.join(missing)}")
        fronts = {f["id"] for f in palette()["panel"]}
        for d in filter(None, designs.values()):
            if d.get("front") is not None and d["front"] not in fronts and not painted(d["front"]):
                raise Invalid("모르는 마감이에요")
            if d.get("metal") is not None and d["metal"] not in METALS:
                raise Invalid("모르는 손잡이 색이에요")
        p = self.get_project(pid)
        every = p["scene_state"].setdefault("object_designs", {})
        for oid, d in designs.items():
            kept = {k: v for k, v in (d or {}).items() if v is not None}
            if kept:
                every[oid] = kept
            else:
                every.pop(oid, None)
        self._save_project(p)
        return self.closets(pid)
