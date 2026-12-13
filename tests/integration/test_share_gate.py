"""집을 바꾸는 API는 그 집 링크를 가진 사람만 (지예 결정, 2026-12-04).

- 로그인 없이 바꾸려면 고객 링크 토큰(`?t=` 또는 `X-Share-Token`)이 맞아야 한다. 주인·맡은 기사·승인된 기사·관리자는 로그인으로 된다.
- 보기(GET)와 새 집 만들기, 체험 흐름(링크로 연 집 꾸미기)은 그대로.
- 도면 읽기는 AI를 부르니 같은 곳에서 너무 자주 올리면 잠깐 막는다.
"""
import pytest
from fastapi.testclient import TestClient

from api import main
from core.plan_read import PlanReadError
from core.service import Service

SAMPLE = main.config.ROOT / "data" / "samples" / "synthetic_room.usdz"
ADMIN = ("admin@gate.test", "admin-pass-1234")
PNG_1PX = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                        "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")


def _no_read(*a):
    raise PlanReadError("시험이라 읽지 않음")


@pytest.fixture
def c(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    monkeypatch.setenv("SHARE_GATE", "1")
    monkeypatch.setenv("PLAN_AI_PER_HOUR", "3")
    monkeypatch.setenv("ADMIN_EMAIL", ADMIN[0])
    monkeypatch.setenv("ADMIN_PASSWORD", ADMIN[1])
    svc = Service(storage=tmp_path / "st")
    svc.plan_reader = _no_read
    main.app.dependency_overrides[main.get_service] = lambda: svc
    main.reset_login_limits()
    from api import gate
    gate.reset_plan_limits()
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def bearer(tok):
    return {"Authorization": f"Bearer {tok}"}


def signup(c, email):
    return c.post("/api/auth/signup", json={"email": email, "password": "pass-word-1", "name": "시험", "role": "customer"}).json()["token"]


def home(c, headers=None):
    with open(SAMPLE, "rb") as f:
        r = c.post("/api/projects", files={"file": ("room.usdz", f)}, data={"scanned_by": "customer"}, headers=headers or {})
    assert r.status_code == 201, r.text  # 새 집은 누구나 만든다 (체험 흐름)
    return r.json()


def measure(c, pid, **kw):
    return c.put(f"/api/projects/{pid}/walls/w1/measured", json={"length_m": 5.21, "by": "customer"}, **kw)


def test_without_the_link_nobody_can_change_a_home(c):
    pid = home(c)["project_id"]
    assert measure(c, pid).status_code == 403
    assert c.post(f"/api/projects/{pid}/furniture/clear").status_code == 403
    assert c.delete(f"/api/projects/{pid}/floorplan").status_code == 403
    assert c.post(f"/api/projects/{pid}/placements", json={"sku": "decor:sofa", "center_xz": [1, 1], "yaw_rad": 0, "snap": False}).status_code == 403
    assert c.get(f"/api/projects/{pid}").status_code == 200  # 보기는 그대로


def test_link_holder_can_change_it(c):
    made = home(c)
    pid, t = made["project_id"], made["share_token"]
    assert measure(c, pid, params={"t": t}).status_code == 200
    assert measure(c, pid, headers={"X-Share-Token": t}).status_code == 200
    assert measure(c, pid, headers={"X-Share-Token": "wrong"}).status_code == 403


def test_owner_and_admin_can_change_it_without_the_link(c):
    owner = signup(c, "owner@gate.test")
    made = home(c, bearer(owner))
    pid = made["project_id"]
    assert c.post(f"/api/projects/{pid}/claim", json={"share_token": made["share_token"]}, headers=bearer(owner)).status_code == 200
    assert measure(c, pid, headers=bearer(owner)).status_code == 200
    other = signup(c, "other@gate.test")
    assert measure(c, pid, headers=bearer(other)).status_code == 403
    adm = c.post("/api/auth/login", json={"email": ADMIN[0], "password": ADMIN[1]}).json()["token"]
    assert measure(c, pid, headers=bearer(adm)).status_code == 200


def test_reading_drawings_is_rate_limited(c):
    made = home(c)
    pid, t = made["project_id"], made["share_token"]
    codes = [c.post(f"/api/projects/{pid}/floorplan", params={"t": t}, files={"file": ("도면.png", PNG_1PX, "image/png")}).status_code
             for _ in range(4)]
    assert codes[:3] == [201, 201, 201] and codes[3] == 429
    assert c.post("/api/projects/from-plan", files={"file": ("도면.png", PNG_1PX, "image/png")}).status_code == 429
