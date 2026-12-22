"""기사 메모: 집의 벽·문·창·가구·놓은 제품마다 남겨 두고 다음 방문·설치 때 다시 본다.

고객에게는 보이지 않는다. 벽은 고치면 id가 바뀔 수 있어서, 남길 때의 이름과 자리(xz)를 같이 적어 두고
요소가 없어지면 지우지 않고 '없어진 요소'로 보여 준다.
"""
from __future__ import annotations

import secrets

from .accounts import Forbidden, is_approved_tech

KINDS = ("wall", "opening", "object", "placement")
MAX_TEXT = 500
KIND = "tech_note"


class NoteMixin:
    def _note_user(self, user: dict | None) -> dict:
        if not user or not (user["role"] == "admin" or is_approved_tech(user)):
            raise Forbidden("승인된 기사만 메모를 볼 수 있어요")
        return user

    def _note_alive(self, pid: str) -> dict[str, set]:
        room = self.get_room(pid)
        p = self.get_project(pid)
        return {"wall": {w.wall_id for w in room.walls}, "opening": {o.opening_id for o in room.openings},
                "object": {o.object_id for o in room.objects},
                "placement": {x["placement_id"] for x in p["scene_state"].get("placements") or []}}

    def list_notes(self, pid: str, user: dict | None) -> dict:
        self._note_user(user)
        alive = self._note_alive(pid)
        notes = sorted(self.db.list(KIND, parent=pid), key=lambda n: n["at"])
        return {"notes": [{**n, "gone": n["id"] not in alive.get(n["kind"], set())} for n in notes]}

    def add_note(self, pid: str, user: dict | None, kind: str, id_: str, text: str, label: str | None = None,
                 xz: list[float] | None = None) -> dict:
        from .service import Invalid, now

        self._note_user(user)
        self.get_project(pid)
        text = (text or "").strip()
        if kind not in KINDS:
            raise Invalid("메모를 달 수 있는 건 벽·문·창·가구·제품이에요")
        if not text or len(text) > MAX_TEXT:
            raise Invalid(f"메모는 1~{MAX_TEXT}자로 써 주세요")
        n = {"nid": f"n_{secrets.token_hex(5)}", "pid": pid, "kind": kind, "id": id_, "label": (label or "").strip()[:80] or None,
             "xz": [round(float(v), 3) for v in xz][:2] if xz else None, "text": text,
             "by": {"user_id": user["user_id"], "name": user["name"]}, "at": now(), "done_at": None}
        self.db.put(KIND, n["nid"], n, parent=pid)
        return {**n, "gone": False}

    def _note(self, pid: str, nid: str) -> dict:
        from .service import NotFound

        n = self.db.get(KIND, nid)
        if not n or n.get("pid") != pid:
            raise NotFound("메모를 찾을 수 없어요")
        return n

    def set_note_done(self, pid: str, nid: str, user: dict | None, done: bool) -> dict:
        from .service import now

        self._note_user(user)
        n = self._note(pid, nid)
        n["done_at"] = (n.get("done_at") or now()) if done else None
        self.db.put(KIND, nid, n, parent=pid)
        return n

    def delete_note(self, pid: str, nid: str, user: dict | None) -> None:
        self._note_user(user)
        n = self._note(pid, nid)
        if user["role"] != "admin" and n["by"]["user_id"] != user["user_id"]:
            raise Forbidden("내가 쓴 메모만 지울 수 있어요")
        self.db.delete(KIND, nid)

    def note_counts(self) -> dict[str, int]:
        """집마다 안 끝낸 메모 수 (기사 목록 줄에 띄운다)"""
        out: dict[str, int] = {}
        for n in self.db.list(KIND):
            if not n.get("done_at"):
                out[n["pid"]] = out.get(n["pid"], 0) + 1
        return out
