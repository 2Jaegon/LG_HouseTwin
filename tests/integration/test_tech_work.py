"""기사 일: 요소별 메모, 설치 신청 맡기·일정·완료 보고, 고객이 코드 없이 기사에게 바로 보내기."""
import math

import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service
from tests.integration.test_visits import ADMIN, admin, at, bearer, tech
from tests.unit.test_service_handover import NICHE


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    monkeypatch.setenv("ADMIN_EMAIL", ADMIN[0])
    monkeypatch.setenv("ADMIN_PASSWORD", ADMIN[1])
    svc = Service(storage=tmp_path / "st")
    monkeypatch.setattr(svc, "_rebuild", lambda pid, *a, **k: {"project_id": pid, "scene_state": svc.get_project(pid)["scene_state"]})
    sample = main.config.ROOT / "data/samples/synthetic_room.usdz"
    pid = svc.create_project_from_usdz(sample.read_bytes(), "sample.usdz")["project_id"]
    svc._save_room(pid, NICHE)
    svc.place_at(pid, "DEMO-RF-02", (1.5, -0.24), math.pi / 2, snap=False)
    main.app.dependency_overrides[main.get_service] = lambda: svc
    main.reset_login_limits()
    with TestClient(main.app) as c:
        yield c, svc, pid, svc.get_project(pid)["share_token"]
    main.app.dependency_overrides.clear()


# ---- 요소별 메모 ----
def test_technician_notes_an_element_and_sees_it_later(home):
    c, svc, pid, _ = home
    uid, h = tech(c, "a@t.test", admin(c))
    r = c.post(f"/api/projects/{pid}/notes", json={"kind": "wall", "id": "c", "label": "바깥벽 3", "xz": [4, 1.5],
                                                  "text": "콘센트 뒤 배관 있음, 타공 조심"}, headers=h)
    assert r.status_code == 201, r.text
    n = r.json()
    assert n["by"]["name"] == "기사a" and n["done_at"] is None
    got = c.get(f"/api/projects/{pid}/notes", headers=h).json()["notes"]
    assert [(x["kind"], x["id"], x["text"]) for x in got] == [("wall", "c", "콘센트 뒤 배관 있음, 타공 조심")]
    assert got[0]["gone"] is False  # 아직 있는 벽
    done = c.patch(f"/api/projects/{pid}/notes/{n['nid']}", json={"done": True}, headers=h).json()
    assert done["done_at"]
    assert c.patch(f"/api/projects/{pid}/notes/{n['nid']}", json={"done": False}, headers=h).json()["done_at"] is None


def test_note_on_a_removed_element_stays_and_says_gone(home):
    c, svc, pid, _ = home
    _, h = tech(c, "a@t.test", admin(c))
    c.post(f"/api/projects/{pid}/notes", json={"kind": "wall", "id": "no-such-wall", "label": "예전 벽", "text": "여기 보강"}, headers=h)
    pl = svc.get_project(pid)["scene_state"]["placements"][0]["placement_id"]
    c.post(f"/api/projects/{pid}/notes", json={"kind": "placement", "id": pl, "label": "냉장고", "text": "문 방향 확인"}, headers=h)
    got = {x["id"]: x["gone"] for x in c.get(f"/api/projects/{pid}/notes", headers=h).json()["notes"]}
    assert got == {"no-such-wall": True, pl: False}


def test_customers_and_strangers_cannot_read_or_write_notes(home, monkeypatch):
    c, svc, pid, tok = home
    monkeypatch.setenv("SHARE_GATE", "1")
    body = {"kind": "wall", "id": "c", "label": "벽", "text": "메모"}
    assert c.post(f"/api/projects/{pid}/notes", json=body, headers={"X-Share-Token": tok}).status_code in (401, 403)
    assert c.post(f"/api/projects/{pid}/notes", json=body).status_code in (401, 403)
    assert c.get(f"/api/projects/{pid}/notes", headers={"X-Share-Token": tok}).status_code in (401, 403)
    _, pending = tech(c, "p@t.test", admin(c), approve=False)
    assert c.post(f"/api/projects/{pid}/notes", json=body, headers=pending).status_code in (401, 403)


def test_note_text_is_checked_and_only_the_writer_deletes(home):
    c, svc, pid, _ = home
    adm = admin(c)
    _, a = tech(c, "a@t.test", adm)
    _, b = tech(c, "b@t.test", adm)
    assert c.post(f"/api/projects/{pid}/notes", json={"kind": "wall", "id": "c", "label": "벽", "text": "  "}, headers=a).status_code == 422
    assert c.post(f"/api/projects/{pid}/notes", json={"kind": "wall", "id": "c", "label": "벽", "text": "x" * 501}, headers=a).status_code == 422
    assert c.post(f"/api/projects/{pid}/notes", json={"kind": "sofa", "id": "c", "label": "벽", "text": "x"}, headers=a).status_code == 422
    nid = c.post(f"/api/projects/{pid}/notes", json={"kind": "wall", "id": "c", "label": "벽", "text": "x"}, headers=a).json()["nid"]
    assert c.delete(f"/api/projects/{pid}/notes/{nid}", headers=b).status_code == 403
    assert c.delete(f"/api/projects/{pid}/notes/{nid}", headers=a).status_code == 204
    assert c.get(f"/api/projects/{pid}/notes", headers=a).json()["notes"] == []


def test_deleting_the_home_deletes_its_notes(home):
    c, svc, pid, tok = home
    _, h = tech(c, "a@t.test", admin(c))
    c.post(f"/api/projects/{pid}/notes", json={"kind": "wall", "id": "c", "label": "벽", "text": "x"}, headers=h)
    svc.delete_project(pid, None, share_token=tok)
    assert svc.db.list("tech_note", parent=pid) == []


def test_note_counts_show_on_the_project_for_technicians(home):
    c, svc, pid, _ = home
    _, h = tech(c, "a@t.test", admin(c))
    for t in ("하나", "둘"):
        c.post(f"/api/projects/{pid}/notes", json={"kind": "wall", "id": "c", "label": "벽", "text": t}, headers=h)
    assert svc.note_counts() == {pid: 2}


# ---- 설치 신청: 맡기 → 일정 → 설치 완료 ----
def install_request(svc, pid):
    return svc.create_install_request(pid, "김고객", "010-1234-5678", "서울 강남구", None)["request_id"]


def test_technician_takes_schedules_and_finishes_an_install(home):
    c, svc, pid, _ = home
    adm = admin(c)
    uid, a = tech(c, "a@t.test", adm)
    _, b = tech(c, "b@t.test", adm)
    rid = install_request(svc, pid)
    r = c.patch(f"/api/requests/{rid}", json={"technician_id": uid}, headers=a)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "assigned"
    assert c.patch(f"/api/requests/{rid}", json={"visit_at": at(1)}, headers=a).json()["status"] == "scheduled"
    assert c.patch(f"/api/requests/{rid}", json={"visit_at": at(2)}, headers=b).status_code == 409  # 다른 기사가 맡은 건
    done = c.patch(f"/api/requests/{rid}", json={"status": "installed", "report": "냉장고 설치, 수평 맞춤"}, headers=a)
    assert done.status_code == 200, done.text
    j = done.json()
    assert j["status"] == "installed" and j["report"]["text"] == "냉장고 설치, 수평 맞춤" and j["report"]["by"] == "기사a"
    assert [x["status"] for x in j["log"]][-1] == "installed"
    assert c.patch(f"/api/requests/{rid}", json={"visit_at": at(3)}, headers=a).status_code == 409  # 끝난 건


def test_install_cannot_be_finished_before_someone_takes_it(home):
    c, svc, pid, _ = home
    _, a = tech(c, "a@t.test", admin(c))
    rid = install_request(svc, pid)
    assert c.patch(f"/api/requests/{rid}", json={"status": "installed"}, headers=a).status_code == 422


def test_visit_request_cannot_be_marked_installed(home):
    c, svc, pid, _ = home
    uid, a = tech(c, "a@t.test", admin(c))
    rid = svc.create_request("고객", "010", "서울", at(1)[:10], agree=True)["request_id"]
    c.patch(f"/api/requests/{rid}", json={"technician_id": uid}, headers=a)
    assert c.patch(f"/api/requests/{rid}", json={"status": "installed"}, headers=a).status_code == 422


# ---- 고객이 코드 없이 기사에게 바로 보내기 ----
def test_sending_without_a_code_reaches_every_technician_until_one_takes_it(home):
    c, svc, pid, tok = home
    adm = admin(c)
    _, a = tech(c, "a@t.test", adm)
    _, b = tech(c, "b@t.test", adm)
    r = c.post(f"/api/projects/{pid}/handover/links", json={"role": "installer", "direct": True}, headers={"X-Share-Token": tok})
    assert r.status_code == 200, r.text
    assert r.json()["to"] == "기사"
    seen_a = c.get("/api/me/handovers", headers=a).json()["items"]
    seen_b = c.get("/api/me/handovers", headers=b).json()["items"]
    assert len(seen_a) == len(seen_b) == 1 and seen_a[0]["open"] is True and seen_a[0]["project_id"] == pid
    took = c.post(f"/api/me/handovers/{seen_a[0]['token']}/take", headers=a)
    assert took.status_code == 200, took.text
    assert c.get("/api/me/handovers", headers=b).json()["items"] == []
    mine = c.get("/api/me/handovers", headers=a).json()["items"]
    assert len(mine) == 1 and mine[0]["open"] is False
    assert c.post(f"/api/me/handovers/{seen_a[0]['token']}/take", headers=b).status_code == 409
    v = c.get(f"/api/projects/{pid}/handover", headers={"X-Share-Token": tok}).json()
    assert next(r for r in v["roles"] if r["role"] == "installer")["link"]["to"] == "기사a"


def test_sending_goes_straight_to_the_technician_who_scanned_the_home(home):
    c, svc, pid, tok = home
    adm = admin(c)
    uid, a = tech(c, "a@t.test", adm)
    _, b = tech(c, "b@t.test", adm)
    p = svc.get_project(pid)
    p["technician_id"] = uid
    svc._save_project(p)
    r = c.post(f"/api/projects/{pid}/handover/links", json={"role": "installer", "direct": True}, headers={"X-Share-Token": tok})
    assert r.json()["to"] == "기사a"
    assert len(c.get("/api/me/handovers", headers=a).json()["items"]) == 1
    assert c.get("/api/me/handovers", headers=b).json()["items"] == []


def test_direct_send_is_only_for_installers(home):
    c, svc, pid, tok = home
    r = c.post(f"/api/projects/{pid}/handover/links", json={"role": "designer", "direct": True}, headers={"X-Share-Token": tok})
    assert r.status_code == 422


@pytest.mark.parametrize("how", ["cut", "delete"])
def test_pool_send_that_was_cut_or_whose_home_was_deleted_drops_out(home, how):
    c, svc, pid, tok = home
    adm = admin(c)
    _, a = tech(c, "a@t.test", adm)
    lk = c.post(f"/api/projects/{pid}/handover/links", json={"role": "installer", "direct": True}, headers={"X-Share-Token": tok}).json()
    assert len(c.get("/api/me/handovers", headers=a).json()["items"]) == 1
    if how == "cut":
        assert c.delete(f"/api/projects/{pid}/handover/links/{lk['lid']}", headers={"X-Share-Token": tok}).status_code in (200, 204)
    else:
        assert c.delete(f"/api/projects/{pid}", headers={"X-Share-Token": tok}).status_code == 204
    r = c.get("/api/me/handovers", headers=a)
    assert r.status_code == 200 and r.json()["items"] == []
    assert c.post(f"/api/me/handovers/{lk['token']}/take", headers=a).status_code in (404, 409, 410)
