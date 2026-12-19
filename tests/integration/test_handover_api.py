"""함께 보는 기준본 API: 역할 링크는 자기 몫만, 집은 못 바꾸고, 고객 보기는 문지기를 거친다."""
import math

import pytest
from fastapi.testclient import TestClient

from api import main
from core.service import Service
from tests.unit.test_service_handover import NICHE


@pytest.fixture
def home(tmp_path, monkeypatch):
    svc = Service(storage=tmp_path / "st")
    monkeypatch.setattr(svc, "_rebuild", lambda pid, *a, **k: {"project_id": pid, "scene_state": svc.get_project(pid)["scene_state"]})
    sample = main.config.ROOT / "data/samples/synthetic_room.usdz"
    pid = svc.create_project_from_usdz(sample.read_bytes(), "sample.usdz")["project_id"]
    svc._save_room(pid, NICHE)
    p = svc.get_project(pid)
    p["scene_state"]["hidden_objects"] = []
    svc._save_project(p)
    svc.place_at(pid, "DEMO-RF-02", (1.5, -0.24), math.pi / 2, snap=False)
    svc.set_handover_profile(pid, {"contact": {"name": "김고객", "phone": "010-9876-5432"}})
    main.app.dependency_overrides[main.get_service] = lambda: svc
    with TestClient(main.app) as c:
        yield c, svc, pid, p["share_token"]
    main.app.dependency_overrides.clear()


def make_link(c, pid, tok, role="installer", **kw):
    r = c.post(f"/api/projects/{pid}/handover/links", json={"role": role, **kw}, headers={"X-Share-Token": tok})
    assert r.status_code == 200, r.text
    return r.json()


def test_customer_flow_and_role_answer(home):
    c, _, pid, tok = home
    lk = make_link(c, pid, tok)
    v = c.get(f"/api/handover/{lk['token']}").json()
    assert v["role"] == "installer" and v["version"]["n"] == 1 and v["items"]
    item = next(i for i in v["items"] if i["kind"] == "measure")
    r = c.post(f"/api/handover/{lk['token']}/answers", json={"item_id": item["id"], "status": "ok", "values": {"w_mm": 940}})
    assert r.status_code == 200 and r.json()["state"] == "ok"
    mine = c.get(f"/api/projects/{pid}/handover", headers={"X-Share-Token": tok}).json()
    ans = next(a for i in mine["items"] for a in i["answers"])
    assert ans["values"] == {"w_mm": 940}
    r = c.post(f"/api/projects/{pid}/handover/answers/{ans['aid']}/apply", headers={"X-Share-Token": tok})
    assert r.status_code == 200, r.text
    assert c.post(f"/api/projects/{pid}/handover/versions", headers={"X-Share-Token": tok}).json()["n"] == 2


def test_role_token_cannot_write_home(home, monkeypatch):
    c, _, pid, tok = home
    lk = make_link(c, pid, tok)
    monkeypatch.setenv("SHARE_GATE", "1")
    r = c.post(f"/api/projects/{pid}/placements", json={"sku": "DEMO-RF-02", "center_xz": [2, 1]}, headers={"X-Share-Token": lk["token"]})
    assert r.status_code == 403


def test_customer_view_is_gated(home, monkeypatch):
    c, _, pid, tok = home
    make_link(c, pid, tok)
    monkeypatch.setenv("SHARE_GATE", "1")
    assert c.get(f"/api/projects/{pid}/handover").status_code == 403
    assert c.get(f"/api/projects/{pid}/handover", headers={"X-Share-Token": tok}).status_code == 200


def test_project_read_leaks_no_handover(home, monkeypatch):
    c, _, pid, tok = home
    lk = make_link(c, pid, tok)
    monkeypatch.setenv("SHARE_GATE", "1")
    body = c.get(f"/api/projects/{pid}").text
    assert lk["token"] not in body and "010-9876-5432" not in body


def test_revoked_is_410_and_unknown_is_404(home):
    c, _, pid, tok = home
    lk = make_link(c, pid, tok)
    assert c.delete(f"/api/projects/{pid}/handover/links/{lk['lid']}", headers={"X-Share-Token": tok}).status_code == 204
    r = c.get(f"/api/handover/{lk['token']}")
    assert r.status_code == 410 and r.json()["detail"] == "고객이 링크를 끊었어요"
    assert c.get("/api/handover/nope").status_code == 404


def test_other_role_item_is_403(home):
    c, _, pid, tok = home
    lk = make_link(c, pid, tok)
    r = c.post(f"/api/handover/{lk['token']}/answers", json={"item_id": "designer:pl_001:power", "status": "ok"})
    assert r.status_code == 403


@pytest.mark.parametrize("body", [{"status": "maybe"}, {"status": "ok", "values": {"w_mm": 0}},
                                  {"status": "ok", "note": "가" * 301}, {"status": "ok", "extra": 1}])
def test_bad_input_is_422(home, body):
    c, _, pid, tok = home
    lk = make_link(c, pid, tok)
    item = next(i for i in c.get(f"/api/handover/{lk['token']}").json()["items"] if i["kind"] == "measure")
    assert c.post(f"/api/handover/{lk['token']}/answers", json={"item_id": item["id"], **body}).status_code == 422


def test_profile_put(home):
    c, _, pid, tok = home
    r = c.put(f"/api/projects/{pid}/handover/profile", json={"journey": "move_new", "move_date": "2027-02-01"},
              headers={"X-Share-Token": tok})
    assert r.status_code == 200 and r.json()["journey"] == "move_new"
    assert c.put(f"/api/projects/{pid}/handover/profile", json={"journey": "x"}, headers={"X-Share-Token": tok}).status_code == 422


def test_deleting_home_kills_role_links(home):
    c, _, pid, tok = home
    lk = make_link(c, pid, tok)
    assert c.delete(f"/api/projects/{pid}", headers={"X-Share-Token": tok}).status_code == 204
    assert c.get(f"/api/handover/{lk['token']}").status_code == 404


def test_three_accounts_share_one_home(home, monkeypatch):
    """고객이 코드로 보내면 설계·시공 계정의 받은 집에 뜨고, 그 계정으로 집을 고치지는 못한다"""
    c, _, pid, tok = home
    monkeypatch.setenv("SHARE_GATE", "1")

    def join(email, role, **kw):
        r = c.post("/api/auth/signup", json={"email": email, "password": "pw-123456", "name": email[:2], "role": role, **kw})
        assert r.status_code == 201, r.text
        return {"Authorization": f"Bearer {r.json()['token']}"}

    des = join("de@example.com", "designer")
    tech = join("te@example.com", "technician", phone="010-1", center="강남", employee_no="7")
    cust = join("cu@example.com", "customer")
    assert c.get("/api/me/handovers").status_code == 401
    assert c.get("/api/me/handovers", headers=cust).status_code == 403
    for hd, role in ((des, "designer"), (tech, "installer")):
        box = c.get("/api/me/handovers", headers=hd).json()
        assert box["items"] == []
        assert make_link(c, pid, tok, role, code=box["code"])["to"]
        it, = c.get("/api/me/handovers", headers=hd).json()["items"]
        rt = it["url_hash"].removeprefix("#/s/")
        assert c.get(f"/api/handover/{rt}").json()["role"] == role
        assert c.get(f"/api/handover/{rt}/rev").json()["rev"]
        w = c.post(f"/api/projects/{pid}/placements", json={"sku": "DEMO-RF-02", "center_xz": [2, 1]}, headers=hd)
        assert w.status_code == 403  # 설계 계정도, 승인 전 기사도
        assert c.get(f"/api/projects/{pid}/handover", headers=hd).status_code == 403
        assert c.get(f"/api/projects/{pid}/handover/rev", headers=hd).status_code == 403
    assert c.get(f"/api/projects/{pid}/handover/rev", headers={"X-Share-Token": tok}).json()["rev"]
    bad = c.post(f"/api/projects/{pid}/handover/links", json={"role": "designer", "code": "x" * 21}, headers={"X-Share-Token": tok})
    assert bad.status_code == 422
