"""하우니 포인터로 고른 벽·영역에 벽지(바닥) 칠하기 (12-21 지예).

- 벽 번호를 골랐으면 그 벽의 색을 묻는다. 방·영역 마감 요청은 칠할 곳과 색을 물어 벽지·바닥 탭에서 칠한다 (js/hauniact.js).
- 방·영역 마감에서 벽을 단서로 쓸 때는 한 줄로 이어진 벽 토막에 닿은 곳을 후보로 삼는다.
- 말에 영역 이름이 있으면 그곳을 추천한다. 포인터가 옆 방을 잡았어도 그 이름이 먼저 나온다.
- 색은 말한 색 이름과 맞는 톤, 없으면 집 스타일로 순위를 매긴다 (recommender.finishes). 계산은 코드가 한다.
"""
from __future__ import annotations

import math
import re

from recommender.cmf import delta_e2000, hex_to_lab
from recommender.finishes import TEXTURE_KO, rank_finishes

PAINT = re.compile(r"벽지|도배|페인트|칠해|칠하|칠 해|색(?:깔|상)?\s*(?:을|를|만)?\s*(?:바꿔|바꾸|변경|칠)|바닥(?:재)?\s*(?:을|를|만)?\s*(?:바꿔|바꾸|교체|변경|깔아)")
FLOOR = re.compile(r"바닥")
# 말로 하는 색 → 톤 이름에 든 말
COLOR_WORDS = {"흰": "화이트", "하얀": "화이트", "화이트": "화이트", "회색": "그레이", "그레이": "그레이", "베이지": "베이지",
               "파란": "블루", "파랑": "블루", "블루": "블루", "초록": "그린", "녹색": "그린", "그린": "그린", "분홍": "핑크",
               "핑크": "핑크", "노란": "옐로", "노랑": "옐로", "옐로": "옐로", "갈색": "모카", "모카": "모카", "브라운": "모카",
               "아이보리": "아이보리", "크림": "크림", "샌드": "샌드", "검정": "Silhouette", "어두운": "Silhouette",
               "테라코타": "테라코타", "카라멜": "카라멜", "오크": "오크", "스톤": "스톤", "마블": "마블", "린넨": "린넨"}
TEMPERATURE_TONES = {"warm": {"크림", "아이보리", "베이지", "샌드"}, "cool": {"블루", "그레이", "그린"}}
TONES_SHOWN = 4
DISTINCT_DE = 10  # 색 칩끼리 이만큼(ΔE2000)은 달라야 다른 색으로 보인다
MIN_REACH_M = 0.3  # 벽 끝이 살짝 닿기만 한 곳(모서리 너머 방)은 칠할 곳으로 묻지 않는다
CHAIN_GAP_M = 0.03  # 한 줄로 이어진 벽 토막: 같은 직선 위에서 끝이 이 안으로 맞닿으면 한 벽


def wants_paint(prompt: str) -> bool:
    return bool(PAINT.search(prompt or ""))


def _line_walls(walls, head):
    """head와 같은 직선 위에서 끝끼리 이어진 벽 토막 전부 (웹 viewer wallChainInfo와 같은 한 벽)"""
    (ax, ay), (bx, by) = head.start, head.end
    ln = math.hypot(bx - ax, by - ay) or 1.0
    ux, uy = (bx - ax) / ln, (by - ay) / ln
    off = lambda p: abs((p[0] - ax) * uy - (p[1] - ay) * ux)  # noqa: E731 - 직선에서 떨어진 거리
    on = [w for w in walls if off(w.start) < CHAIN_GAP_M and off(w.end) < CHAIN_GAP_M]
    t = lambda p: (p[0] - ax) * ux + (p[1] - ay) * uy  # noqa: E731
    span = lambda w: sorted((t(w.start), t(w.end)))  # noqa: E731
    got, lo, hi, grew = [head], *span(head), True
    while grew:
        grew = False
        for w in on:
            a, b = span(w)
            if w not in got and a <= hi + CHAIN_GAP_M and b >= lo - CHAIN_GAP_M:
                got.append(w)
                lo, hi, grew = min(lo, a), max(hi, b), True
    return got


class PaintMixin:
    def _paint_turn(self, pid: str, prompt: str, targets: list[dict], *,
                    kind=None, temperature=None, scope=None, preferred_place=None) -> dict | None:
        """칠할 수 있는 대상(벽·문·창·영역)이 있고 칠하자는 말이면 질문을 돌려준다. 아니면 None (예전 길)"""
        if not (kind or wants_paint(prompt)) or not any(t["kind"] in ("wall", "opening", "zone") for t in targets):
            return None
        kind = kind or ("floor" if FLOOR.search(prompt) and not re.search(r"벽지|도배|벽\s*색|벽을|벽에", prompt) else "wall")
        wall = targets[0] if kind == "wall" and len(targets) == 1 and targets[0]["kind"] == "wall" else None
        if kind == "wall" and scope == "wall" and wall is None:
            return None
        said = None
        if not (wall and scope == "wall"):
            names, length = self._paint_places(pid)
            # 긴 이름부터: '침실 4'가 '침실'보다 먼저
            said = next((rid for rid, name in sorted(names.items(), key=lambda kv: -len(kv[1]))
                         if name and name.replace(" ", "") in prompt.replace(" ", "")), None)
        if wall and (scope == "wall" or (scope is None and not said)):
            if wall["id"] in (self.get_project(pid)["scene_state"].get("hidden_walls") or []):
                return None
            tone = {"key": "tone", "question": "이 벽을 어떤 색으로 바꿀까요?",
                    "choices": self._paint_tones(pid, prompt, kind, temperature)}
            return {"type": "agent", "action": "paint", "kind": kind, "wall_id": wall["id"], "targets": targets,
                    "questions": [tone], "message": f"#{wall['hash']} {wall['label']}만 바꿀게요."}
        reach: dict[str, float] = {}
        for t in targets:
            for rid, m in self._paint_reach(pid, t, length).items():
                reach[rid] = reach.get(rid, 0.0) + m
        zones = {t["id"] for t in targets if t["kind"] == "zone"}
        order = sorted((rid for rid in reach if rid in names and (rid in zones or reach[rid] >= MIN_REACH_M)), key=lambda rid: -reach[rid])
        if said:
            order = [said] + [rid for rid in order if rid != said]
        elif preferred_place in order:
            order.remove(preferred_place)
            order.insert(0, preferred_place)
        if not order:
            return None
        pick = order[0]
        place = {"key": "place", "question": "어디를 칠할까요?", "one": "고른 곳",
                 "choices": [{"id": rid, "label": names[rid], "recommended": rid == pick,
                              **({"meta": f"닿은 벽 {reach[rid]:.1f} m"} if reach.get(rid) and any(t["kind"] != "zone" for t in targets) else {})}
                             for rid in order]}
        tone = {"key": "tone", "question": f"{'벽지' if kind == 'wall' else '바닥'} 색은요?",
                "choices": self._paint_tones(pid, prompt, kind, temperature)}
        what = "벽지" if kind == "wall" else "바닥"
        head = f"{names[pick]} {what}를" if len(order) == 1 else f"{what}를"
        return {"type": "agent", "action": "paint", "kind": kind, "targets": targets, "questions": [place, tone],
                "message": f"{head} 칠할게요. 정할 것만 묻고 벽지·바닥 탭에서 제가 직접 칠할게요."}

    def _paint_places(self, pid: str) -> tuple[dict[str, str], dict]:
        """칠할 곳 이름 {id: 이름}. 영역을 그렸으면 영역, 없으면 벽으로 닫힌 방 (웹 areas.paintPlaces와 같게)"""
        zones = [z for z in self.list_zones(pid) if len(z.get("polygon_m") or []) >= 3]
        rs = self.rooms(pid)
        if zones:
            return {z["zone_id"]: z.get("name") or z["purpose"] for z in zones}, rs.get("zone_sides") or {}
        return {r["room_id"]: r["name"] for r in rs.get("rooms") or []}, rs.get("sides") or {}

    def _paint_reach(self, pid: str, t: dict, sides: dict) -> dict[str, float]:
        """대상이 닿은 칠할 곳과 닿은 길이(m). 영역이면 그 영역 하나"""
        if t["kind"] == "zone":
            return {t["id"]: 0.0}
        room = self.get_room(pid)
        wid = t["id"]
        if t["kind"] == "opening":
            wid = next((o.wall_id for o in room.openings if o.opening_id == t["id"]), None)
        head = next((w for w in room.walls if w.wall_id == wid), None)
        if head is None:
            return {}
        out: dict[str, float] = {}
        for w in _line_walls(room.walls, head):
            ln = math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1])
            for side in (sides.get(w.wall_id) or {}).values():
                for a, b, rid in side:
                    out[rid] = out.get(rid, 0.0) + (b - a) * ln
        return out

    def _paint_tones(self, pid: str, prompt: str, kind: str, temperature=None) -> list[dict]:
        """색 칩: 말한 색과 맞는 톤 먼저, 아니면 집 스타일 순위. 첫 칩이 추천"""
        pairs = [(f, t) for f in self.finishes if f.kind == kind for t in f.tones]
        want = {v for k, v in COLOR_WORDS.items() if k in prompt} or TEMPERATURE_TONES.get(temperature, set())
        said = [(f, t) for f, t in pairs if any(w in t.name for w in want)]
        if said:
            pick = said[:TONES_SHOWN]
        else:
            st = self.get_project(pid).get("style") or {}
            palette = st.get("palette") or []
            ranked = rank_finishes(self.finishes, kind, palette, st.get("materials") or [])
            if palette:  # 집 스타일이 있으면 그 색에 가까운 순서, 같은 제품은 하나씩
                pick, seen = [], set()
                for m in ranked:
                    if m.finish.id not in seen:
                        pick.append((m.finish, m.tone))
                        seen.add(m.finish.id)
                    if len(pick) == TONES_SHOWN:
                        break
            else:  # 스타일이 없으면 카탈로그 순서에서 앞 칩과 눈에 띄게 다른 색만 (흰색만 넷이 나오지 않게)
                pick = []
                for f, t in ((m.finish, t) for m in ranked for t in m.finish.tones):
                    if all(delta_e2000(hex_to_lab(t.hex), hex_to_lab(u.hex)) >= DISTINCT_DE for _, u in pick):
                        pick.append((f, t))
                    if len(pick) == TONES_SHOWN:
                        break
        return [{"id": f"{f.id}:{t.hex}", "finish_id": f.id, "hex": t.hex, "label": f"{TEXTURE_KO[f.texture]} {t.name.replace(' 톤', '')}",
                 "recommended": i == 0} for i, (f, t) in enumerate(pick)]
