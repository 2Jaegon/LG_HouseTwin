"""함께 보는 기준본: 고객이 집을 기준본으로 고정해 역할별 링크로 보내고, 업체가 자기 몫을 확인한다.

설계: docs/superpowers/specs/2026-12-19-handover-design.md
- 역할 링크로는 집을 바꾸지 못한다. 잰 값은 고객이 받아들일 때 set_site_measure(by=역할)로 들어간다.
- 역할 확인은 설치 판정(assess·install_answers)에 쓰지 않는다. 설치 전 확인 줄 옆에 누가 확인했는지만 붙인다.
- 링크 토큰·연락처는 집 문서 밖(db 'handover')에 둔다. 집 문서는 GET /api/projects/{pid}로 누구나 읽는다.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import logging
import re
import secrets
import threading
from collections import defaultdict

from .accounts import Conflict, is_approved_tech
from .handover import JOURNEYS, ROLES, changes, item_state, items_for, snapshot

log = logging.getLogger(__name__)

# 집마다 기준본 문서를 읽고-고치고-쓰는 동안 잠근다. 문서 하나에 링크·답이 다 들어 있어, 두 요청이 겹치면
# 늦게 쓴 쪽이 먼저 쓴 링크·답을 지운다. 이 문서를 쓰는 건 API 한 프로세스뿐이다 (MCP는 안 씀).
_LOCKS: dict[str, threading.RLock] = defaultdict(threading.RLock)

CONTACT_DEFAULT = {"installer"}
ACCOUNT = {"designer": "designer", "technician": "installer"}
POOL = object()  # 받는 사람 자리: 기사 모두
POOL_PARENT = "pool:installer"  # 계정 종류 → 받는 역할
# 역할 화면에 보여 줄 집 정보 칸 (연락처는 링크마다 고객이 켠 때만 따로)
PROFILE_SHARE = ("journey", "move_date", "work_from", "work_to", "access", "cabinet", "drain_h_mm")
ELEVATORS = ("passenger", "freight", "ladder", "stairs")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
AXES = ("w_mm", "h_mm", "d_mm")


class Gone(Exception):
    """고객이 끊은 역할 링크 (410)"""


def _bad(msg: str):
    from .service import Invalid
    return Invalid(msg)


def _text(v, n: int, what: str):
    if v is None:
        return None
    if not isinstance(v, str) or len(v) > n:
        raise _bad(f"{what}: {n}자 이내 글로 넣어 주세요")
    return v.strip() or None


def _mm(v, what: str, lo: int = 0):
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= 10000:
        raise _bad(f"{what}: {lo}~10,000 mm로 넣어 주세요")
    return round(v)


def _sub(d, keys: tuple, what: str) -> dict:
    if d is None:
        return {}
    if not isinstance(d, dict) or set(d) - set(keys):
        raise _bad(f"{what}에 모르는 칸이 있어요")
    return d


def clean_profile(d: dict) -> dict:
    """집 정보 한 벌. 모르는 칸·범위 밖 값은 거절한다 (나중에 업체 화면에 그대로 나간다)."""
    d = _sub(d, ("journey", "move_date", "work_from", "work_to", "access", "cabinet", "drain_h_mm", "contact"), "집 정보")
    out: dict = {}
    if "journey" in d:
        if d["journey"] is not None and d["journey"] not in JOURNEYS:
            raise _bad("리모델링·신축 입주·기존 집 이사 가운데 골라 주세요")
        out["journey"] = d["journey"]
    for k in ("move_date", "work_from", "work_to"):
        if k in d:
            v = d[k]
            if v is not None:
                try:
                    if not isinstance(v, str) or not DATE.match(v):
                        raise ValueError
                    dt.date.fromisoformat(v)
                except ValueError:
                    raise _bad("날짜는 2027-01-10 꼴로 넣어 주세요") from None
            out[k] = v
    if "drain_h_mm" in d:
        out["drain_h_mm"] = _mm(d["drain_h_mm"], "배수구 높이")
    if "access" in d:
        a = _sub(d["access"], ("elevator", "door_mm", "note"), "반입 경로")
        if a.get("elevator") is not None and a["elevator"] not in ELEVATORS:
            raise _bad("승강기는 승객용·화물용·사다리차·계단 가운데 골라 주세요")
        out["access"] = {"elevator": a.get("elevator"), "door_mm": _mm(a.get("door_mm"), "현관 문 폭"),
                         "note": _text(a.get("note"), 200, "반입 메모")}
    if "cabinet" in d:
        c = _sub(d["cabinet"], ("base_w_mm", "plinth_h_mm", "plinth_material", "top_material", "gas_oven"), "기존 장")
        if c.get("gas_oven") is not None and not isinstance(c["gas_oven"], bool):
            raise _bad("빌트인 가스오븐은 있음·없음으로 골라 주세요")
        out["cabinet"] = {"base_w_mm": _mm(c.get("base_w_mm"), "하부장 폭"), "plinth_h_mm": _mm(c.get("plinth_h_mm"), "걸레받이 높이"),
                          "plinth_material": _text(c.get("plinth_material"), 40, "걸레받이 재질"),
                          "top_material": _text(c.get("top_material"), 40, "상판 재질"), "gas_oven": c.get("gas_oven")}
    if "contact" in d:
        c = _sub(d["contact"], ("name", "phone", "address"), "연락처")
        out["contact"] = {"name": _text(c.get("name"), 50, "이름"), "phone": _text(c.get("phone"), 50, "전화"),
                          "address": _text(c.get("address"), 200, "주소")}
    for k in ("access", "cabinet", "contact"):  # 칸을 다 비운 묶음은 없는 것
        if k in out and all(v is None for v in out[k].values()):
            out[k] = None
    return out


class HandoverMixin:
    # ---- 저장 ----
    def _ho(self, pid: str) -> dict:
        h = self.db.get("handover", pid) or {}
        return {"profile": h.get("profile") or {}, "versions": h.get("versions") or [],
                "links": h.get("links") or [], "answers": h.get("answers") or []}

    def _ho_save(self, pid: str, h: dict) -> None:
        self.db.put("handover", pid, h, parent=pid)

    def _ho_file(self, pid: str, n: int):
        return self.pdir(pid) / "handover" / f"v{n}.json"

    def _ho_last(self, pid: str, h: dict) -> dict | None:
        if not h["versions"]:
            return None
        last = json.loads(self._ho_file(pid, h["versions"][-1]["n"]).read_text(encoding="utf-8"))
        # 역할을 줄이기 전 기준본·답에는 없어진 역할이 남아 있다. 기록은 두고 읽을 때만 뺀다 (_ho_latest도)
        return {**last, "items": [i for i in last["items"] if i["role"] in ROLES]}

    def _ho_live(self, pid: str, h: dict) -> tuple[dict, dict]:
        """지금 집으로 만든 기준본 몸통과 room(dict)"""
        p, room = self.get_project(pid), self.get_room(pid)
        ic = self.install_check(pid)["items"]
        sites = {}
        for it in ic:
            try:
                sites[it["placement_id"]] = self.site_info(pid, it["placement_id"])
            except Exception:  # 잴 자리를 못 찾는 제품은 잰 값 항목만 빠진다
                sites[it["placement_id"]] = {"available": False}
        rd = room.model_dump(mode="json")
        snap = snapshot(rd, p["scene_state"]["placements"], ic, self._home(p)["pins"], h["profile"], self.catalog.get, sites)
        return snap, rd

    @staticmethod
    def _ho_latest(h: dict) -> dict:
        """역할·항목마다 마지막 답 (앞 답은 기록으로 남는다)"""
        out = {}
        for a in h["answers"]:
            if a["role"] in ROLES:
                out[a["item_id"]] = a
        return out

    @staticmethod
    def _ho_rev(h: dict) -> str:
        """열어 둔 화면이 '바뀐 게 있나'만 가볍게 묻는 값 (handover_view는 집 전체를 다시 계산해 무겁다)"""
        seen = [len(h["versions"]), len(h["answers"]), sum(bool(a.get("applied_at")) for a in h["answers"]),
                [(x["lid"], x.get("revoked_at"), x.get("to_uid")) for x in h["links"]], h["profile"]]
        return hashlib.sha256(json.dumps(seen, sort_keys=True).encode()).hexdigest()[:16]

    @staticmethod
    def _ho_lock(pid: str) -> threading.RLock:
        return _LOCKS[pid]

    def _ho_link(self, token: str) -> tuple[str, dict, dict]:
        from .service import NotFound

        idx = self.db.get("handover_link", str(token or ""))
        if not idx:
            raise NotFound("링크가 없어요")
        h = self._ho(idx["pid"])
        lk = next((x for x in h["links"] if x["lid"] == idx["lid"]), None)
        # 색인만 남은 옛 토큰이 같은 번호의 다른 링크를 열지 않게 토큰까지 맞춰 본다
        if lk is None or not secrets.compare_digest(str(lk.get("token")), str(token)):
            raise NotFound("링크가 없어요")
        if lk.get("revoked_at") or lk["role"] not in ROLES:
            raise Gone("고객이 링크를 끊었어요")
        return idx["pid"], h, lk

    # ---- 고객 ----
    def set_handover_profile(self, pid: str, data: dict) -> dict:
        prof = clean_profile(data)
        with self._ho_lock(pid):
            self.get_project(pid)
            h = self._ho(pid)
            h["profile"] = prof
            self._ho_save(pid, h)
        return self.handover_view(pid)

    def freeze_handover(self, pid: str) -> dict:
        from .service import now

        with self._ho_lock(pid):
            snap, rd = self._ho_live(pid, self._ho(pid))
            h = self._ho(pid)  # 집을 계산하는 사이 들어온 답·링크를 지우지 않게 다시 읽는다
            last = self._ho_last(pid, h)
            ch = changes(last, snap)
            if last is not None and not ch:
                return {"n": last["n"], "at": last["at"]}
            n, at = len(h["versions"]) + 1, now()
            f = self._ho_file(pid, n)
            f.parent.mkdir(parents=True, exist_ok=True)
            zones = [{"name": z.get("name"), "polygon_m": z.get("polygon_m")} for z in self.list_zones(pid)]
            f.write_text(json.dumps({"n": n, "at": at, **snap, "items": items_for(snap), "room": rd, "zones": zones},
                                    ensure_ascii=False), encoding="utf-8")
            h["versions"].append({"n": n, "at": at, "changes": ch})
            self._ho_save(pid, h)
            return {"n": n, "at": at}

    def create_handover_link(self, pid: str, role: str, with_contact: bool | None = None, code: str | None = None,
                             direct: bool = False) -> dict:
        """역할 링크 만들기. code(받는 사람 코드)가 있으면 그 계정의 '받은 집'에도 넣는다. 이미 있는 링크면 그 링크를 쓴다.
        direct: 코드 없이 기사에게 바로. 이 집을 맡은 기사가 있으면 그 기사, 없으면 승인된 기사 모두가 보고 먼저 맡는 사람이 받는다."""
        from .service import now

        if role not in ROLES:
            raise _bad("모르는 역할이에요")
        if direct and role != "installer":
            raise _bad("코드 없이 바로 보내기는 기사(시공·설치)에게만 돼요")
        to = self._ho_receiver(role, code) if code is not None else None
        with self._ho_lock(pid):
            p = self.get_project(pid)  # 잠근 뒤에 본다: 보내는 사이 지운 집에 링크가 남지 않게
            if direct and to is None:
                t = self.accounts.get(p["technician_id"]) if p.get("technician_id") else None
                to = t if t and is_approved_tech(t) else POOL
            h = self._ho(pid)
            live = next((x for x in h["links"] if x["role"] == role and not x.get("revoked_at")), None)
            if live:
                if to is POOL:
                    if not live.get("to_uid") and not live.get("pool"):
                        self._ho_send(pid, live, to)
                        self._ho_save(pid, h)
                    return self._link_out(live)
                if to and live.get("to_uid") not in (None, to["user_id"]):
                    raise _bad(f"이미 {live['to_name']}님에게 보냈어요. 다른 사람에게 보내려면 먼저 끊어 주세요")
                if to:
                    self._ho_send(pid, live, to)
                    self._ho_save(pid, h)
                return self._link_out(live)
            self.freeze_handover(pid)
            h = self._ho(pid)
            lk = {"lid": f"hl_{secrets.token_hex(4)}", "role": role, "token": secrets.token_urlsafe(16),
                  "with_contact": role in CONTACT_DEFAULT if with_contact is None else bool(with_contact),
                  "created_at": now(), "revoked_at": None}
            h["links"].append(lk)
            self.db.put("handover_link", lk["token"], {"pid": pid, "lid": lk["lid"]}, parent=pid)
            if to:
                self._ho_send(pid, lk, to)
            self._ho_save(pid, h)
            return self._link_out(lk)

    def _ho_receiver(self, role: str, code: str) -> dict:
        u = self.accounts.find_by_code(code)
        kind = ACCOUNT.get(u["role"]) if u else None
        if kind is None:
            raise _bad("없는 코드예요. 받는 사람의 '받은 집' 화면에 있는 코드를 넣어 주세요")
        if kind != role:
            raise _bad(f"이 코드는 {ROLES[kind]} 계정 코드예요")
        return u

    def _ho_send(self, pid: str, lk: dict, to: dict) -> None:
        if to is POOL:  # 기사 모두가 보는 칸. 한 명이 맡으면(take_handover) 그 기사에게 옮긴다
            lk.update(to_uid=None, to_name="기사", pool=True)
            self.db.put("handover_inbox", lk["token"], {"pid": pid, "token": lk["token"]}, parent=POOL_PARENT)
            return
        lk.update(to_uid=to["user_id"], to_name=to["name"], pool=False)
        self.db.put("handover_inbox", lk["token"], {"pid": pid, "token": lk["token"]}, parent=to["user_id"])

    def take_handover(self, token: str, user: dict) -> dict:
        """기사 모두에게 온 집을 내가 맡는다. 먼저 맡은 기사가 있으면 받지 않는다."""
        from .accounts import Forbidden

        if not is_approved_tech(user):
            raise Forbidden("승인된 기사만 맡을 수 있어요")
        pid = self._ho_link(token)[0]
        with self._ho_lock(pid):
            _, h, lk = self._ho_link(token)
            if not lk.get("pool") or lk.get("to_uid"):
                raise Conflict("이미 다른 기사가 맡았어요")
            self._ho_send(pid, lk, user)
            self._ho_save(pid, h)
        return self._inbox_row(token)

    @staticmethod
    def _link_out(lk: dict) -> dict:
        return {"lid": lk["lid"], "role": lk["role"], "token": lk["token"], "url_hash": f"#/s/{lk['token']}",
                "with_contact": lk["with_contact"], "created_at": lk["created_at"], "to": lk.get("to_name")}

    def revoke_handover_link(self, pid: str, lid: str) -> None:
        from .service import NotFound, now

        with self._ho_lock(pid):
            h = self._ho(pid)
            lk = next((x for x in h["links"] if x["lid"] == lid), None)
            if lk is None:
                raise NotFound(f"링크 없음: {lid}")
            lk["revoked_at"] = lk.get("revoked_at") or now()
            self._ho_save(pid, h)
            self.db.delete("handover_inbox", lk["token"])

    def handover_rev(self, pid: str) -> str:
        self.get_project(pid)
        return self._ho_rev(self._ho(pid))

    def handover_view(self, pid: str) -> dict:
        """고객 보기: 역할·링크·마지막 기준본·지금 바뀐 것·항목별 확인. 링크 토큰이 들어 있어 문지기를 거친 사람에게만."""
        self.get_project(pid)
        h = self._ho(pid)
        last = self._ho_last(pid, h)
        drift = changes(last, self._ho_live(pid, h)[0]) if last else []
        latest = self._ho_latest(h)
        items = []
        if last:
            for it in last["items"]:
                a = latest.get(it["id"])
                items.append({**it, "answers": [self._answer_out(a, it, h)] if a else []})
            have = {i["id"] for i in last["items"]}
            for a in latest.values():
                if a["item_id"] not in have:
                    items.append({"id": a["item_id"], "role": a["role"], "kind": a["kind"], "label": a["label"],
                                  "placement_id": a["placement_id"], "check_type": a.get("check_type"), "sig": None,
                                  "answers": [self._answer_out(a, None, h)]})
        journey = h["profile"].get("journey")
        order = JOURNEYS.get(journey) or ["installer"]  # 가전은 설치기사가 재고 설치까지 한다. 설계는 공사가 먼저인 리모델링에서만
        sent = {x["role"] for x in h["links"] if not x.get("revoked_at")}
        roles = []
        for role in order + [r for r in ROLES if r in sent and r not in order]:  # 이미 보낸 역할은 끊을 수 있게 남긴다
            mine = [i for i in items if i["role"] == role]
            counts = {s: 0 for s in ("open", "ok", "issue", "recheck")}
            for i in mine:
                s = i["answers"][0]["state"] if i["answers"] else "open"
                if s in counts:
                    counts[s] += 1
            lk = next((x for x in h["links"] if x["role"] == role and not x.get("revoked_at")), None)
            roles.append({"role": role, "name": ROLES[role],
                          "link": self._link_out(lk) if lk else None, "counts": counts})
        return {"rev": self._ho_rev(h), "journey": journey, "profile": h["profile"], "roles": roles,
                "version": {"n": last["n"], "at": last["at"]} if last else None, "drift": drift, "items": items,
                "products": [{"placement_id": x["placement_id"], "name": x["name"]} for x in (last or {}).get("products", [])]}

    @staticmethod
    def _answer_out(a: dict, item: dict | None, h: dict) -> dict:
        lk = next((x for x in h["links"] if x["lid"] == a["lid"]), {})
        return {"aid": a["aid"], "role": a["role"], "role_name": ROLES[a["role"]], "status": a["status"],
                "state": item_state(a, item), "values": a.get("values"), "note": a.get("note"), "n": a["n"], "at": a["at"],
                "revoked": bool(lk.get("revoked_at")), "applied_at": a.get("applied_at")}

    def apply_handover_measure(self, pid: str, aid: str) -> dict:
        from .service import NotFound, now

        h = self._ho(pid)
        a = next((x for x in h["answers"] if x["aid"] == aid), None)
        if a is None:
            raise NotFound(f"확인 없음: {aid}")
        if a["kind"] != "measure" or not a.get("values"):
            raise _bad("잰 값이 들어 있는 확인만 집에 넣을 수 있어요")
        live = {i["id"]: i for i in items_for(self._ho_live(pid, h)[0])}.get(a["item_id"])
        if live is None or live["sig"] != a["sig"]:
            raise _bad("잰 뒤에 제품이나 벽이 바뀌었어요. 지금 자리를 다시 재 달라고 해 주세요")
        out = self.set_site_measure(pid, a["placement_id"], **a["values"], by=a["role"])
        with self._ho_lock(pid):
            h = self._ho(pid)  # set_site_measure가 오래 걸려도 그사이 들어온 답을 지우지 않게 다시 읽는다
            for x in h["answers"]:
                if x["aid"] == aid:
                    x["applied_at"] = now()
            self._ho_save(pid, h)
        return out

    def _ho_annotate(self, pid: str, ic_items: list[dict]) -> None:
        """설치 전 확인 항목마다 누가·어느 기준본에서 확인했는지 (판정은 그대로)"""
        h = self._ho(pid)
        last = self._ho_last(pid, h) if h["answers"] else None
        by_id = {i["id"]: i for i in (last or {}).get("items", [])}
        latest = self._ho_latest(h)
        for it in ic_items:
            it["handover"] = [{"role": a["role"], "role_name": ROLES[a["role"]], "check_type": a.get("check_type"),
                               "kind": a["kind"], "label": a["label"], "status": a["status"], "state": item_state(a, by_id.get(a["item_id"])),
                               "n": a["n"]}
                              for a in latest.values() if a["placement_id"] == it["placement_id"]]

    def _ho_drop(self, pid: str) -> None:
        for lk in self._ho(pid)["links"]:
            self.db.delete("handover_link", lk["token"])
            self.db.delete("handover_inbox", lk["token"])
        self.db.delete("handover", pid)

    # ---- 설계·시공 계정 ----
    def my_handovers(self, user: dict) -> dict:
        """받은 집 목록과 내 코드. 집을 여는 건 역할 링크 그대로라, 계정에 집 권한이 생기지 않는다."""
        from .accounts import Forbidden
        from .service import NotFound

        if user["role"] not in ACCOUNT:
            raise Forbidden("설계·기사 계정에서만 볼 수 있어요")
        items = []
        rows = self.db.list("handover_inbox", parent=user["user_id"])
        if ACCOUNT[user["role"]] == "installer" and is_approved_tech(user):
            rows += self.db.list("handover_inbox", parent=POOL_PARENT)
        for x in rows:
            try:
                items.append(self._inbox_row(x["token"]))
            except (Gone, NotFound):  # 끊거나 지운 집
                continue
            except Exception as e:  # 집 하나를 못 읽어도 다른 집은 보여 준다
                log.warning("받은 집 한 줄을 못 읽음: %s (%r)", x["pid"], e)
        items.sort(key=lambda i: i["at"], reverse=True)
        return {"code": self.accounts.handover_code(user["user_id"]), "items": items}

    def _inbox_row(self, token: str) -> dict:
        pid, h, lk = self._ho_link(token)
        last, latest = self._ho_last(pid, h), self._ho_latest(h)
        counts = {s: 0 for s in ("open", "ok", "issue", "recheck")}
        for it in last["items"]:
            if it["role"] == lk["role"]:
                counts[item_state(latest.get(it["id"]), it)] += 1
        return {"url_hash": f"#/s/{lk['token']}", "token": lk["token"], "project_id": pid,
                "project_name": self.get_project(pid).get("name") or "우리 집", "open": bool(lk.get("pool")) and not lk.get("to_uid"),
                "role_name": ROLES[lk["role"]], "n": last["n"], "at": last["at"], "counts": counts}

    # ---- 역할 링크 ----
    def handover_rev_for_token(self, token: str) -> str:
        return self._ho_rev(self._ho_link(token)[1])

    def handover_for_token(self, token: str) -> dict:
        pid, h, lk = self._ho_link(token)
        role = lk["role"]
        last = self._ho_last(pid, h)
        latest = self._ho_latest(h)
        items = []
        for it in last["items"]:
            if it["role"] == role:
                a = latest.get(it["id"])
                items.append({**it, "state": item_state(a, it),
                              "answer": {k: a.get(k) for k in ("status", "values", "note", "n", "at")} if a else None})
        prof = {k: h["profile"].get(k) for k in PROFILE_SHARE}
        p = self.get_project(pid)
        return {"rev": self._ho_rev(h), "project_name": p.get("name") or "우리 집", "role": role, "role_name": ROLES[role],
                "version": {"n": last["n"], "at": last["at"]}, "changes": h["versions"][-1]["changes"],
                "room": last["room"], "zones": last["zones"],
                "products": [{k: x[k] for k in ("placement_id", "sku", "name", "center_cm", "yaw_deg", "size_m",
                                                "in_cab", "verdict", "wall_id", "wall_len_cm", "site") if k in x}
                             for x in last["products"]],
                "pins": last["pins"], "items": items, "profile": prof,
                "contact": h["profile"].get("contact") if lk["with_contact"] else None}

    def answer_handover(self, token: str, item_id: str, status: str, values: dict | None = None, note: str | None = None,
                        sig: str | None = None) -> dict:
        """sig: 업체가 보고 있던 항목의 sig. 그사이 새 기준본이 와서 숫자가 바뀌었으면 받지 않는다."""
        pid = self._ho_link(token)[0]
        with self._ho_lock(pid):
            return self._answer_locked(token, item_id, status, values, note, sig)

    def _answer_locked(self, token: str, item_id: str, status: str, values: dict | None, note: str | None, sig: str | None) -> dict:
        from .accounts import Conflict, Forbidden
        from .service import NotFound, now

        pid, h, lk = self._ho_link(token)  # 잠근 뒤 다시 읽는다
        role = lk["role"]
        if str(item_id).split(":")[0] != role:
            raise Forbidden("이 링크로 확인할 수 없는 항목이에요")
        if status not in ("ok", "issue"):
            raise _bad("확인했어요·문제 있어요 가운데 골라 주세요")
        last = self._ho_last(pid, h)
        item = next((i for i in last["items"] if i["id"] == item_id), None)
        if item is None and sig is None:
            raise NotFound("지금 기준본에 없는 항목이에요")
        if item is None or sig not in (None, item["sig"]):
            raise Conflict("그사이 새 기준본이 왔어요. 바뀐 값을 보고 다시 보내 주세요")
        if values is not None:
            if item["kind"] != "measure":
                raise _bad("잰 값은 자리 치수 항목에만 넣어요")
            values = {k: _mm(v, "잰 값", 1) for k, v in _sub(values, AXES, "잰 값").items() if v is not None}
            if set(values) - set(item.get("axes", AXES)):
                raise _bad("이 자리는 옆 벽이 없어 폭을 잴 수 없어요" if "w_mm" in set(values) - set(item.get("axes", AXES))
                           else "이 자리에서 잴 수 없는 치수가 들어 있어요")
        a = {"aid": f"ha_{secrets.token_hex(4)}", "lid": lk["lid"], "role": role, "item_id": item_id, "kind": item["kind"],
             "label": item["label"], "placement_id": item["placement_id"], "check_type": item["check_type"],
             "n": last["n"], "sig": item["sig"], "status": status, "values": values or None,
             "note": _text(note, 300, "메모"), "at": now(), "applied_at": None}
        h["answers"].append(a)
        self._ho_save(pid, h)
        return {**item, "state": item_state(a, item), "answer": {k: a[k] for k in ("status", "values", "note", "n", "at")}}
