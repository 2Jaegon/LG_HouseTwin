"""하우니가 포인터로 고른 벽·창의 창을 고친다: 창 지우기, 통창으로 바꾸기(여러 창을 하나로), 창 넣기 (지예 12-22).

무엇을 지우고 어디에 어떤 창을 넣을지는 여기서 계산하고, 그 창이 정말 들어가는지 창·문 모드와 같은 계산으로
미리 재 본다(지운 창 자리는 빼고 센다 hidden_aside, 자리 정리 edit_openings·resize_opening). 실제 고치기는 화면이
창·문 모드와 같은 API로 한 단계씩 한다: 커서가 창을 눌러 지우고, 새 창을 끌어 넣는다 (apps/web/js/hauniwin.js).
그래서 되돌리기·지운 창 되살리기도 창·문 모드와 같다.
"""
from __future__ import annotations

import math
import re

from .ai_target import CABINET
from .objhash import TOKEN
from .service_walls import hidden_aside

WIN_WORD = re.compile(r"(통\s*창|창문|큰\s*창|창(?=\s|을|를|은|는|이|도|만|으로|로|들|과|와|,|\.|$))")
BIG = re.compile(r"(통\s*창|하나(의|로)|한\s*개로|합쳐|합치|큰\s*창)")
ONE = re.compile(r"(하나(의|로)|한\s*개로|합쳐|합치)")
REMOVE = re.compile(r"(지워|지우|없애|제거|막아|빼|치워)")
ADD = re.compile(r"(넣|달아|달고|내\s*줘|내\s*주|만들|뚫)")
CHANGE = re.compile(r"(바꿔|바꾸|변경)")
# 창·문 모드 추천 묶음과 같은 값 (웹 wallmove.js WIN_PRESETS): 거실 통창은 바닥부터 벽 위 50 mm 아래까지, 일반 창은 미닫이 2짝
BIG_WIN = {"width_m": 2.4, "sill_m": 0.0, "style": "fixed"}
PLAIN_WIN = {"width_m": 1.5, "sill_m": 0.9, "height_m": 1.2, "style": "sliding2"}
EDGE_M = 0.1  # 벽 끝에서 띄우는 거리


def read_window(text: str) -> str | None:
    """창을 고치는 말이면 merge(여러 창 → 통창 하나) · add_big(통창 넣기) · add(창 넣기) · remove(창 지우기), 아니면 None"""
    t = TOKEN.sub(" ", text or "")
    if not WIN_WORD.search(t) or CABINET.search(t):
        return None  # '창문 옆에 수납장 넣어 줘'는 맞춤장
    big = BIG.search(t)
    if big and (REMOVE.search(t) or CHANGE.search(t) or ONE.search(t)):
        return "merge"
    if ADD.search(t):
        return "add_big" if big else "add"
    if REMOVE.search(t):
        return "remove"
    return None


def _mm(v: float) -> str:
    return f"{round(v * 1000):,}"


class WindowMixin:
    def _window_turn(self, pid: str, prompt: str, targets: list[dict], aim: dict) -> dict | None:
        """'#벽 창문 지우고 통창으로 바꿔 줘': 지울 창과 넣을 창을 계산해 화면에 넘긴다. 창 말이 아니면 None"""
        op = read_window(prompt)
        if op is None:
            return None
        room, p = self._load_room(pid), self.get_project(pid)
        live, _ = hidden_aside(room, p)
        ops = {o.opening_id: o for o in live.openings}
        picked = [ops[t["id"]] for t in targets if t["kind"] == "opening" and t["id"] in ops]
        wall_t = next((t for t in targets if t["kind"] == "wall"), None)
        wid = wall_t["id"] if wall_t else (picked[0].wall_id if picked else None)
        out = {"type": "window_edit", "op": op, "wall_id": wid, "remove": [], "add": None}
        if wid is None or not any(w.wall_id == wid for w in live.walls):
            return {**out, "type": "target_edit", "changed": False, "undo": False,
                    "message": "창을 고칠 벽이나 창을 포인터로 골라 주세요."}
        w = live.wall(wid)
        L = math.dist(w.start, w.end)
        ux, uz = (w.end[0] - w.start[0]) / L, (w.end[1] - w.start[1]) / L
        at = lambda s: [round(w.start[0] + ux * s, 3), round(w.start[1] + uz * s, 3)]  # noqa: E731 벽 시작에서 s m 지점 (집 좌표)
        top = ((w.measured.height_m if w.measured else None) or w.scanned.height_m or 2.4) - 0.05
        wins = [o for o in picked if o.type == "window" and o.wall_id == wid] or \
               [o for o in live.openings if o.wall_id == wid and o.type == "window"]
        wins.sort(key=lambda o: o.offset_m)
        if op == "remove" and picked and not any(o.type == "window" for o in picked):
            wins = [o for o in picked if o.wall_id == wid]  # 창이 아니라 문을 콕 집어 '지워 줘'면 그 문
        gone = [{"opening_id": o.opening_id, "type": o.type, "width_m": o.width_m,
                 "at": at(o.offset_m + o.width_m / 2), "y": round(o.sill_m + o.height_m / 2, 3)} for o in wins]
        if op == "remove":
            if not wins:
                return {**out, "type": "target_edit", "changed": False, "undo": False, "message": "이 벽에는 지울 창이 없어요."}
            return {**out, "remove": gone, "message": f"이 벽의 창 {len(wins)}개를 지울게요. 지운 자리는 벽으로 메워요."}
        if op == "merge" and not wins:
            op = "add_big"
        if op == "merge":
            lo, hi = wins[0].offset_m, max(o.offset_m + o.width_m for o in wins)
            width = max(hi - lo, BIG_WIN["width_m"]) if len(wins) == 1 else hi - lo
            mid = (lo + hi) / 2
        else:
            spec = BIG_WIN if op == "add_big" else PLAIN_WIN
            width = spec["width_m"]
            pt = next(iter(aim.values()), None) if aim else None
            mid = L / 2 if pt is None else (pt[0] - w.start[0]) * ux + (pt[1] - w.start[1]) * uz
        width = round(min(width, 6.0, L - 2 * EDGE_M), 3)  # 6 m: 창·문 폭 끝 (worker.tidy MAX_W_M)
        if width < 0.4:
            return {**out, "type": "target_edit", "changed": False, "undo": False, "message": "이 벽은 짧아서 창을 넣을 자리가 없어요."}
        mid = min(max(mid, EDGE_M + width / 2), L - EDGE_M - width / 2)
        spec = PLAIN_WIN if op == "add" else BIG_WIN
        # 여러 창을 하나로: 창 아래 높이는 원래 창 중 가장 낮은 것 그대로 (창 앞 조리대·가구에 통창이 가리지 않게).
        # 창이 없던 벽에 통창을 넣을 때만 '거실 통창'처럼 바닥부터
        sill = min(o.sill_m for o in wins) if op == "merge" else spec["sill_m"]
        height = round(spec.get("height_m") or (top - sill), 3)
        took = {o.opening_id for o in wins} if op == "merge" else set()
        new, why = self._window_try(live, took, wid, mid - width / 2, width, height, sill, spec["style"])
        if new is None and op == "merge" and len(wins) == 1 and width > wins[0].width_m:  # 넓히다 옆 문에 걸리면 원래 폭으로
            width = wins[0].width_m
            new, why = self._window_try(live, took, wid, wins[0].offset_m, width, height, sill, spec["style"])
        if new is None:
            return {**out, "type": "target_edit", "changed": False, "undo": False, "message": why}
        look = "통창" if spec is BIG_WIN else "창"
        add = {"type": "window", "offset_m": new.offset_m, "width_m": new.width_m, "height_m": new.height_m, "sill_m": new.sill_m,
               "style": new.style, "ends": [at(new.offset_m), at(new.offset_m + new.width_m)], "y": round(new.sill_m + new.height_m / 2, 3)}
        size = f"폭 {_mm(new.width_m)} · 높이 {_mm(new.height_m)} mm" + (", 바닥부터" if new.sill_m < 0.01 else f", 창 아래 {_mm(new.sill_m)} mm")
        if op == "merge":
            say = f"이 벽의 창 {len(wins)}개를 지우고 그 자리에 {look} 하나({size})를 넣을게요."
            out["remove"] = [g for g in gone if g["opening_id"] in took]
        else:
            say = f"이 벽에 {look}({size})을 넣을게요."
        why = ("창 아래 높이는 원래 창에 맞췄어요." if op == "merge" else
               "창·문 모드의 '거실 통창'과 같은 크기예요." if spec is BIG_WIN else "창·문 모드의 '일반 창'과 같은 크기예요.")
        return {**out, "op": op, "add": add, "message": say, "why": why}

    def _window_try(self, live, took: set, wid: str, off: float, width: float, height: float, sill: float, style: str):
        """창·문 모드와 같은 계산으로 미리 넣어 본다 (지울 창은 빼고). (넣은 창, None) 또는 (None, 못 넣는 까닭)"""
        from worker.tidy import NoRoom, resize_opening
        from worker.wall_edit import edit_openings

        rest = live.model_copy(update={"openings": [o for o in live.openings if o.opening_id not in took]})
        try:
            fixed, [oid] = edit_openings(rest, put=[(wid, "window", off, width)])
            fixed = resize_opening(fixed, oid, None, height, sill, style)
        except NoRoom:
            return None, "그 벽에는 그 폭이 들어갈 자리가 모자라요. 옆 문이나 벽 끝에 걸려요."
        except ValueError:
            return None, "창 높이가 천장보다 높아져서 넣지 못했어요."
        lost = [o for o in rest.openings if o.opening_id not in {q.opening_id for q in fixed.openings}]
        if lost:  # 넣다가 옆 문·창이 밀려 빠지면 (창·문 모드는 겹친 원래 것을 새 것으로 바꾼다) 하우니는 하지 않는다
            name = "문" if any(o.type == "door" for o in lost) else "다른 창"
            return None, f"그 자리에 {name}이 있어 통창을 넣으면 {name}까지 빠져요. 그 {name}을 비켜 다시 골라 주세요."
        return next(o for o in fixed.openings if o.opening_id == oid), None
