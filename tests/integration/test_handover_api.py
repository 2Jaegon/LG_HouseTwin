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
    r = c.post(f"/api/handover/{lk['token']}/answers", json={"item_id": "electric:pl_001:power", "status": "ok"})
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
