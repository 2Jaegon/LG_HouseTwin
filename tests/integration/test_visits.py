"""방문 스캔 신청: 필수 항목, 상태(접수→배정→방문 예정→완료/취소), 관리자 배정, 기사 내 배정, 접수 번호 보호."""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service

SAMPLE = main.config.ROOT / "data" / "samples" / "synthetic_room.usdz"
ADMIN = ("admin@housetwin.test", "admin-pass-1234")
KST = timezone(timedelta(hours=9))


def day(n):
    return (datetime.now(KST).date() + timedelta(days=n)).isoformat()


def at(n, hm="10:00"):
    return f"{day(n)}T{hm}"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    monkeypatch.setenv("ADMIN_EMAIL", ADMIN[0])
    monkeypatch.setenv("ADMIN_PASSWORD", ADMIN[1])
    svc = Service(storage=tmp_path)
    main.app.dependency_overrides[main.get_service] = lambda: svc
    main.reset_login_limits()
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def bearer(tok):
    return {"Authorization": f"Bearer {tok}"}


def admin(c):
    return bearer(c.post("/api/auth/login", json={"email": ADMIN[0], "password": ADMIN[1]}).json()["token"])


def tech(c, email, adm, approve=True):
    t = c.post("/api/auth/signup", json={"email": email, "password": "pass-word-1", "name": f"기사{email[0]}",
                                         "role": "technician", "phone": "010-1111-2222", "center": "강남센터",
                                         "employee_no": "T-1"}).json()
    if approve:
        c.patch(f"/api/admin/technicians/{t['user']['user_id']}", json={"status": "approved"}, headers=adm)
    return t["user"]["user_id"], bearer(t["token"])


FORM = {"name": "김고객", "contact": "010-1234-5678", "address": "서울시 강남구 테헤란로 123, 101동 1201호", "agree": True}


def apply(c, headers=None, **over):
    r = c.post("/api/requests", json={**FORM, "preferred_date": day(1), **over}, headers=headers or {})
    assert r.status_code == 201, r.text
    return r.json()


# ---------- 신청 ----------
def test_request_needs_date_and_consent_and_returns_access_token(client):
    c = client
    assert c.post("/api/requests", json={**FORM}).status_code == 422  # 날짜 없음
    assert c.post("/api/requests", json={**FORM, "preferred_date": day(1), "agree": False}).status_code == 422
    assert c.post("/api/requests", json={**{k: v for k, v in FORM.items() if k != "agree"},
                                         "preferred_date": day(1)}).status_code == 422
    assert c.post("/api/requests", json={**FORM, "preferred_date": day(-1)}).status_code == 422
    assert c.post("/api/requests", json={**FORM, "preferred_date": day(15)}).status_code == 422
    assert c.post("/api/requests", json={**FORM, "preferred_date": day(1), "preferred_slot": "night"}).status_code == 422

    r = apply(c, preferred_slot="am", scope="kitchen", note="공동현관 1234")
    assert r["status"] == "requested" and r["preferred_date"] == day(1) and r["preferred_slot"] == "am"
    assert r["agreed_at"] and len(r["access_token"]) >= 16
    assert [x["status"] for x in r["log"]] == ["requested"]


def test_customer_sees_and_cancels_only_with_token(client):
    c = client
    r = apply(c)
    rid, k = r["request_id"], r["access_token"]
    for bad in ("", "?k=wrong"):
        res = c.get(f"/api/requests/{rid}{bad}")
        assert res.status_code in (403, 404) and "김고객" not in res.text
        assert c.post(f"/api/requests/{rid}/cancel{bad}").status_code in (403, 404)
    mine = c.get(f"/api/requests/{rid}?k={k}").json()
    assert mine["customer"]["name"] == "김고객" and mine["status"] == "requested"

    done = c.post(f"/api/requests/{rid}/cancel?k={k}")
    assert done.status_code == 200 and done.json()["status"] == "canceled"
    assert c.post(f"/api/requests/{rid}/cancel?k={k}").status_code == 409  # 이미 취소


def test_logged_in_owner_can_cancel_without_token(client):
    c = client
    cust = c.post("/api/auth/signup", json={"email": "c@example.com", "password": "pass-word-1", "name": "고객",
                                            "role": "customer"}).json()
    r = apply(c, headers=bearer(cust["token"]))
    assert c.get(f"/api/requests/{r['request_id']}", headers=bearer(cust["token"])).status_code == 200
    assert c.post(f"/api/requests/{r['request_id']}/cancel", headers=bearer(cust["token"])).json()["status"] == "canceled"


# ---------- 관리자 배정 ----------
def test_admin_assigns_schedules_and_customer_sees_technician(client):
    c = client
    adm = admin(c)
    tid, _ = tech(c, "a@example.com", adm)
    pending_id, _ = tech(c, "p@example.com", adm, approve=False)
    r = apply(c)
    rid, k = r["request_id"], r["access_token"]

    assert c.patch(f"/api/requests/{rid}", json={"technician_id": pending_id}, headers=adm).status_code == 422
    assert c.patch(f"/api/requests/{rid}", json={"visit_at": at(2)}, headers=adm).status_code == 422  # 기사 먼저

    a = c.patch(f"/api/requests/{rid}", json={"technician_id": tid}, headers=adm).json()
    assert a["status"] == "assigned" and a["technician"]["name"] == "기사a" and a["technician"]["center"] == "강남센터"
    assert c.patch(f"/api/requests/{rid}", json={"visit_at": at(-1)}, headers=adm).status_code == 422
    s = c.patch(f"/api/requests/{rid}", json={"visit_at": at(2, "14:30")}, headers=adm).json()
    assert s["status"] == "scheduled" and s["visit_at"] == at(2, "14:30")
    assert "access_token" not in s

    seen = c.get(f"/api/requests/{rid}?k={k}").json()
    assert seen["status"] == "scheduled" and seen["technician"] == {"name": "기사a", "center": "강남센터"}
    assert [x["status"] for x in seen["log"]] == ["requested", "assigned", "scheduled"]

    # 기사를 빼면 방문 시간도 같이 빠지고 접수로 돌아간다
    back = c.patch(f"/api/requests/{rid}", json={"technician_id": None}, headers=adm).json()
    assert back["status"] == "requested" and back["visit_at"] is None and back["technician"] is None

    gone = c.patch(f"/api/requests/{rid}", json={"status": "canceled"}, headers=adm).json()
    assert gone["status"] == "canceled"
    assert c.patch(f"/api/requests/{rid}", json={"technician_id": tid}, headers=adm).status_code == 409


def test_request_lists_hide_tokens_and_other_technicians_visits(client):
    c = client
    adm = admin(c)
    a_id, a = tech(c, "a@example.com", adm)
    b_id, b = tech(c, "b@example.com", adm)
    r1, r2, r3 = apply(c), apply(c), apply(c)
    c.patch(f"/api/requests/{r1['request_id']}", json={"technician_id": a_id}, headers=adm)
    c.patch(f"/api/requests/{r2['request_id']}", json={"technician_id": b_id}, headers=adm)

    every = c.get("/api/requests", headers=adm).json()
    assert {x["request_id"] for x in every} == {r1["request_id"], r2["request_id"], r3["request_id"]}
    assert all("access_token" not in x for x in every)
    seen_a = {x["request_id"] for x in c.get("/api/requests", headers=a).json()}
    assert seen_a == {r1["request_id"], r3["request_id"]}  # 내 배정 + 안 맡은 것, 남의 배정은 안 보인다


# ---------- 기사 ----------
def test_technician_takes_unassigned_once_and_schedules_own(client):
    c = client
    adm = admin(c)
    a_id, a = tech(c, "a@example.com", adm)
    b_id, b = tech(c, "b@example.com", adm)
    rid = apply(c)["request_id"]

    assert c.patch(f"/api/requests/{rid}", json={"technician_id": b_id}, headers=a).status_code == 403  # 남에게 못 줌
    took = c.patch(f"/api/requests/{rid}", json={"technician_id": a_id}, headers=a)
    assert took.status_code == 200 and took.json()["status"] == "assigned"
    assert c.patch(f"/api/requests/{rid}", json={"technician_id": b_id}, headers=b).status_code == 409  # 먼저 맡은 사람
    assert c.patch(f"/api/requests/{rid}", json={"visit_at": at(1)}, headers=b).status_code == 409
    assert c.patch(f"/api/requests/{rid}", json={"status": "canceled"}, headers=a).status_code == 403  # 취소는 고객·관리자
    s = c.patch(f"/api/requests/{rid}", json={"visit_at": at(1, "09:00")}, headers=a).json()
    assert s["status"] == "scheduled"


def upload(c, rid, headers):
    with open(SAMPLE, "rb") as f:
        return c.post("/api/projects", files={"file": ("visit.usdz", f, "model/vnd.usdz+zip")},
                      data={"request_id": rid, "scanned_by": "technician"}, headers=headers)


def test_scan_upload_respects_assignment_and_cancel(client):
    c = client
    adm = admin(c)
    a_id, a = tech(c, "a@example.com", adm)
    b_id, b = tech(c, "b@example.com", adm)
    mine = apply(c)
    c.patch(f"/api/requests/{mine['request_id']}", json={"technician_id": a_id}, headers=adm)
    assert upload(c, mine["request_id"], b).status_code == 403

    canceled = apply(c)
    c.post(f"/api/requests/{canceled['request_id']}/cancel?k={canceled['access_token']}")
    assert upload(c, canceled["request_id"], a).status_code in (409, 422)

    free = apply(c)
    p = upload(c, free["request_id"], b)
    assert p.status_code == 201, p.text
    done = c.get(f"/api/requests/{free['request_id']}?k={free['access_token']}").json()
    assert done["status"] == "scanned" and done["technician"]["name"] == "기사b" and done["project_id"] == p.json()["project_id"]
    assert c.patch(f"/api/requests/{free['request_id']}", json={"status": "canceled"}, headers=adm).status_code == 409


def test_scan_upload_without_login_cannot_close_assigned_or_finished_requests(client):
    c = client
    adm = admin(c)
    a_id, a = tech(c, "a@example.com", adm)
    assigned = apply(c)
    c.patch(f"/api/requests/{assigned['request_id']}", json={"technician_id": a_id}, headers=adm)
    assert upload(c, assigned["request_id"], {}).status_code == 403  # 로그인 없이 남의 배정 건 마무리 금지

    done = apply(c)
    assert upload(c, done["request_id"], a).status_code == 201
    assert upload(c, done["request_id"], a).status_code == 409  # 끝난 신청에 다시 올려 집이 바뀌지 않게


def test_odd_token_is_just_not_found(client):
    c = client
    rid = apply(c)["request_id"]
    assert c.get(f"/api/requests/{rid}?k=한글토큰").status_code == 404
    assert c.post(f"/api/requests/{rid}/cancel?k=한글토큰").status_code == 404


def test_admin_cancel_via_customer_route_is_recorded_as_admin(client):
    c = client
    adm = admin(c)
    rid = apply(c)["request_id"]
    assert c.post(f"/api/requests/{rid}/cancel", headers=adm).json()["canceled_by"] == "admin"