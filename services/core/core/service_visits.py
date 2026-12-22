"""기사 방문 스캔 신청: 상태·배정·고객 확인 (docs/superpowers/specs/2026-12-09-visit-booking-design.md).

상태: requested(접수) → assigned(기사 배정) → scheduled(방문 예정) → scanned(완료). 끝나기 전엔 canceled(취소).
예전 데이터의 designed(스캔 뒤 스타일까지 정함)도 끝난 것으로 본다.
설치 상담(kind=install)도 기사가 맡고 시간을 잡는 건 같고, 끝은 installed(설치 완료, 기사 보고 글과 함께)다.
"""
from __future__ import annotations

import re
import secrets
from datetime import date, datetime, timedelta

from .accounts import Conflict, Forbidden, is_approved_tech

DONE = ("scanned", "designed", "canceled", "installed")
MAX_REPORT = 1000
SLOTS = ("am", "pm")
DAYS_AHEAD = 14  # 희망 날짜는 오늘부터 2주 안
_DT = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")


def _today() -> date:
    from .service import KST
    return datetime.now(KST).date()


def _is_visit(r: dict) -> bool:
    return r.get("kind") != "install"


class VisitMixin:
    # ---- 신청 ----
    def create_request(self, name: str, contact: str, address: str, preferred_date: str, preferred_slot: str | None = None,
                       scope: str | None = None, note: str | None = None, agree: bool = False,
                       user: dict | None = None) -> dict:
        from .service import Invalid, now

        if agree is not True:
            raise Invalid("개인정보 수집·이용에 동의해 주세요")
        try:
            want = date.fromisoformat(preferred_date)
        except (TypeError, ValueError):
            raise Invalid("희망 날짜를 골라 주세요") from None
        if not _today() <= want <= _today() + timedelta(days=DAYS_AHEAD):
            raise Invalid(f"희망 날짜는 오늘부터 {DAYS_AHEAD}일 안으로 골라 주세요")
        if preferred_slot not in (None, *SLOTS):
            raise Invalid("시간대는 오전(am)·오후(pm) 중 하나예요")
        rid, at = self.db.next_id("r"), now()
        req = {
            "request_id": rid,
            "customer": {"name": name.strip(), "contact": contact.strip()},
            "address": address.strip(),
            "preferred_date": want.isoformat(),
            "preferred_slot": preferred_slot,
            "scope": (scope or "").strip() or None,
            "note": (note or "").strip() or None,
            "user_id": user["user_id"] if user else None,
            "customer_user_id": user["user_id"] if user and user.get("role") == "customer" else None,
            "status": "requested",
            "technician_id": None,
            "visit_at": None,
            "agreed_at": at,
            "access_token": secrets.token_urlsafe(16),
            "log": [{"status": "requested", "at": at}],
            "created_at": at,
        }
        self.db.put("request", rid, req)
        return self._visit_view(req, token=True)

    def _visit_view(self, r: dict, token: bool = False) -> dict:
        """화면에 보낼 모양. 담당 기사는 이름·센터만, 접근 토큰은 신청한 본인에게 처음 한 번만."""
        out = {k: v for k, v in r.items() if token or k != "access_token"}
        t = self.accounts.get(r["technician_id"]) if r.get("technician_id") else None
        out["technician"] = {"name": t["name"], "center": t.get("center")} if t else None
        return out

    def _customer_request(self, rid: str, key: str | None, user: dict | None) -> dict:
        from .service import NotFound

        r = self.db.get("request", rid)
        mine = r and ((key and r.get("access_token") and secrets.compare_digest(key.encode(), r["access_token"].encode()))
                      or (user and (user["role"] == "admin" or user["user_id"] == r.get("user_id"))))
        if not mine or not _is_visit(r):
            raise NotFound("신청을 찾을 수 없어요")  # 번호만으로는 있는지도 알려 주지 않는다
        return r

    def customer_request(self, rid: str, key: str | None = None, user: dict | None = None) -> dict:
        r = self._visit_view(self._customer_request(rid, key, user))
        p = self.db.get("project", r["project_id"]) if r.get("project_id") else None
        if p and p.get("owner_id") in (None, r.get("user_id")):
            r["share_token"] = p.get("share_token")  # 신청한 사람에게 3D 집 링크
        return r

    def cancel_request(self, rid: str, key: str | None = None, user: dict | None = None) -> dict:
        r = self._customer_request(rid, key, user)
        if r["status"] in DONE:
            raise Conflict("이미 끝났거나 취소된 신청이에요")
        r["canceled_by"] = "admin" if user and user["role"] == "admin" else "customer"
        return self._visit_view(self._move(r, "canceled"))

    def _move(self, r: dict, status: str) -> dict:
        from .service import now

        if r.get("status") != status:
            r["status"] = status
            r.setdefault("log", []).append({"status": status, "at": now()})
        return self.db.put("request", r["request_id"], r)

    # ---- 목록 ----
    def list_requests(self, user: dict | None = None) -> list[dict]:
        """관리자는 전부, 기사는 내 배정 + 아직 아무도 안 맡은 신청(방문·설치)만."""
        uid = user["user_id"] if user and user.get("role") != "admin" else None
        rows = [r for r in self.db.list("request") if uid is None or r.get("technician_id") in (None, uid)]
        return [self._visit_view(r) for r in rows]

    # ---- 배정·일정 (기사·관리자) ----
    def update_request(self, rid: str, user: dict, changes: dict) -> dict:
        """changes: technician_id(None이면 배정 풀기)·visit_at("YYYY-MM-DDTHH:MM", 한국 시간)·status("canceled").
        설치 상담은 status="installed"(맡은 기사·관리자)와 report(보고 글)로 끝낸다."""
        from .service import Invalid, NotFound, now

        r = self.db.get("request", rid)
        if not r:
            raise NotFound("신청을 찾을 수 없어요")
        is_admin, uid = user["role"] == "admin", user["user_id"]
        if not is_admin and r.get("technician_id") not in (None, uid):
            raise Conflict("이미 다른 기사가 맡았어요")  # 목록을 연 뒤 다른 기사가 먼저 맡은 경우
        if r["status"] in DONE:
            raise Conflict("이미 끝났거나 취소된 신청이에요")

        if changes.get("status") == "installed":
            if _is_visit(r):
                raise Invalid("설치 완료는 설치 신청에만 있어요")
            if not r.get("technician_id"):
                raise Invalid("맡은 기사가 있어야 설치 완료로 바꿀 수 있어요")
            text = (changes.get("report") or "").strip()
            if len(text) > MAX_REPORT:
                raise Invalid(f"보고는 {MAX_REPORT}자 안으로 써 주세요")
            r["report"] = {"text": text or None, "by": user["name"], "at": now()}
            return self._visit_view(self._move(r, "installed"))
        if changes.get("status") is not None:
            if changes["status"] != "canceled":
                raise Invalid("바꿀 수 있는 상태는 취소뿐이에요")
            if not is_admin:
                raise Forbidden("취소는 고객이나 관리자만 할 수 있어요")
            r["canceled_by"] = "admin"
            return self._visit_view(self._move(r, "canceled"))

        if "technician_id" in changes:
            tid = changes["technician_id"]
            if tid is None:
                if not is_admin and r.get("technician_id") != uid:
                    raise Forbidden("내 배정만 풀 수 있어요")
                r["technician_id"], r["visit_at"] = None, None
            else:
                if not is_admin and tid != uid:
                    raise Forbidden("다른 기사에게는 관리자만 배정할 수 있어요")
                if not is_admin and r.get("technician_id") not in (None, uid):
                    raise Conflict("이미 다른 기사가 맡았어요")
                t = self.accounts.get(tid)
                if not t or t["role"] != "technician" or not is_approved_tech(t):
                    raise Invalid("승인된 기사에게만 배정할 수 있어요")
                if tid != r.get("technician_id"):
                    r["visit_at"] = None  # 사람이 바뀌면 시간은 새로 잡는다
                r["technician_id"] = tid

        if "visit_at" in changes:
            v = changes["visit_at"]
            if v is not None:
                if not r.get("technician_id"):
                    raise Invalid("기사를 먼저 정해 주세요")
                try:
                    ok = bool(_DT.match(v)) and datetime.fromisoformat(v).date() >= _today()
                except ValueError:
                    ok = False
                if not ok:
                    raise Invalid("방문 시간은 오늘 이후로 골라 주세요")
            r["visit_at"] = v

        status = "scheduled" if r.get("technician_id") and r.get("visit_at") else "assigned" if r.get("technician_id") else "requested"
        return self._visit_view(self._move(r, status))

    def check_scan_request(self, req: dict | None, user: dict | None) -> None:
        """스캔을 올릴 때: 취소·끝난 신청이나 다른 기사 배정 건으로는 못 올린다."""
        if not req or not _is_visit(req):
            return
        if req.get("status") == "canceled":
            raise Conflict("취소된 신청이에요")
        if req.get("status") in DONE:
            raise Conflict("이미 스캔을 마친 신청이에요. 다시 찍었다면 신청 없이 올려 주세요")
        t = req.get("technician_id")
        if t and (not user or (user["role"] != "admin" and user["user_id"] != t)):
            raise Forbidden("다른 기사에게 배정된 신청이에요")
