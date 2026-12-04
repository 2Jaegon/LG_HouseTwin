"""레드팀에서 찾은 것 (2026-12-04, #161~#169 범위, 로컬 서버에서 재현).

- 로그인 없이 집 번호(p_001, p_002…)만 알면 고객 링크 토큰이 보여서, 남의 집을 내 계정으로 가져오거나 지울 수 있었다.
- 남이 내 이메일로 먼저 비밀번호 가입해 둔 계정에 구글로 들어와도, 그 사람이 받아 둔 로그인은 그대로 살아 있었다.
- 로그인 없이 '기사 실측'이라고 적어 보내면 기사 실측으로 저장됐다.
- 집에 붙이는 도면은 200 MB까지 받고, 그림이 아닌 파일도 .jpg로 이름만 바꾸면 그대로 받아 그림으로 내줬다.
"""
import pytest
from fastapi.testclient import TestClient

from api import main
from core import google_auth
from core.plan_read import PlanReadError
from core.service import Service

SAMPLE = main.config.ROOT / "data" / "samples" / "synthetic_room.usdz"
CLIENT_ID = "rt-client.apps.googleusercontent.com"
ADMIN = ("admin@rt.test", "admin-pass-1234")
PNG_1PX = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                        "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")


def _no_read(*a):
    raise PlanReadError("시험이라 읽지 않음")


@pytest.fixture
def c(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_BLENDER", "0")
    monkeypatch.setenv("ADMIN_EMAIL", ADMIN[0])
    monkeypatch.setenv("ADMIN_PASSWORD", ADMIN[1])
    monkeypatch.setenv("GOOGLE_CLIENT_ID", CLIENT_ID)
    svc = Service(storage=tmp_path / "st")
    svc.plan_reader = _no_read  # 진짜 AI를 부르지 않는다
    main.app.dependency_overrides[main.get_service] = lambda: svc
    main.reset_login_limits()
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def bearer(tok):
    return {"Authorization": f"Bearer {tok}"}


def signup(c, email, role="customer"):
    r = c.post("/api/auth/signup", json={"email": email, "password": "pass-word-1", "name": "시험", "role": role})
    assert r.status_code in (200, 201), r.text
    return r.json()["token"]


def home(c):
    with open(SAMPLE, "rb") as f:
        return c.post("/api/projects", files={"file": ("room.usdz", f)}, data={"scanned_by": "customer"}).json()


def test_share_token_is_only_shown_to_people_who_already_have_access(c):
    made = home(c)
    pid, t = made["project_id"], made["share_token"]  # 만든 사람은 받는다
    anon = c.get(f"/api/projects/{pid}").json()
    assert "share_token" not in anon and "customer_url" not in anon
    assert c.get(f"/api/projects/{pid}?t={t}").json()["share_token"] == t  # 고객 링크를 가진 사람
    assert "share_token" not in c.get(f"/api/projects/{pid}?t=wrong").json()
    owner = signup(c, "owner@rt.test")
    assert c.post(f"/api/projects/{pid}/claim", json={"share_token": t}, headers=bearer(owner)).status_code == 200
    assert c.get(f"/api/projects/{pid}", headers=bearer(owner)).json()["share_token"] == t
    other = signup(c, "other@rt.test")
    assert "share_token" not in c.get(f"/api/projects/{pid}", headers=bearer(other)).json()
    adm = c.post("/api/auth/login", json={"email": ADMIN[0], "password": ADMIN[1]}).json()["token"]
    assert c.get(f"/api/projects/{pid}", headers=bearer(adm)).json()["share_token"] == t


def test_approved_technician_sees_the_link_like_the_technician_list(c):
    # 기사 화면은 목록(/api/projects)에서 모든 집의 링크를 보고, 한 집을 열면 '고객 결과' 링크를 만든다
    made = home(c)
    pid, t = made["project_id"], made["share_token"]
    r = c.post("/api/auth/signup", json={"email": "tech@rt.test", "password": "pass-word-1", "name": "기사", "role": "technician",
                                          "phone": "010", "center": "센터", "employee_no": "T-1"})
    assert r.status_code in (200, 201), r.text
    pending, uid = r.json()["token"], r.json()["user"]["user_id"]
    assert "share_token" not in c.get(f"/api/projects/{pid}", headers=bearer(pending)).json()  # 승인 전
    adm = c.post("/api/auth/login", json={"email": ADMIN[0], "password": ADMIN[1]}).json()["token"]
    assert c.patch(f"/api/admin/technicians/{uid}", json={"status": "approved"}, headers=bearer(adm)).status_code == 200
    tech = c.post("/api/auth/login", json={"email": "tech@rt.test", "password": "pass-word-1"}).json()["token"]
    assert c.get(f"/api/projects/{pid}", headers=bearer(tech)).json()["share_token"] == t


def test_google_takeover_logs_out_the_old_password_sessions(c, monkeypatch):
    attacker = signup(c, "victim@gmail.com")
    assert c.get("/api/auth/me", headers=bearer(attacker)).status_code == 200
    monkeypatch.setattr(google_auth, "fetch_tokeninfo", lambda cred: {
        "aud": CLIENT_ID, "iss": "https://accounts.google.com", "sub": "sub-victim", "email": "victim@gmail.com",
        "email_verified": "true", "name": "피해자", "exp": "9999999999"})
    r = c.post("/api/auth/google", json={"credential": "x" * 20})
    assert r.status_code == 200, r.text
    assert c.get("/api/auth/me", headers=bearer(attacker)).status_code == 401  # 먼저 받아 둔 로그인은 끊긴다
    assert c.get("/api/auth/me", headers=bearer(r.json()["token"])).status_code == 200


def test_technician_measurement_needs_a_technician(c):
    pid = home(c)["project_id"]
    w = c.get(f"/api/projects/{pid}/room").json()["walls"][0]
    r = c.put(f"/api/projects/{pid}/walls/{w['wall_id']}/measured",
              json={"length_m": round(w["scanned"]["length_m"] * 1.01, 3), "by": "technician"})
    assert r.status_code == 200 and r.json()["measured"]["by"] == "customer"


def test_floorplan_upload_is_capped_like_plan_homes(c):
    pid = home(c)["project_id"]
    big = PNG_1PX + b"\0" * (21 * 1024 * 1024)
    assert c.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", big, "image/png")}).status_code == 413


@pytest.mark.parametrize("name,data", [("도면.jpg", b"<html><script>alert(1)</script></html>"),
                                       ("도면.pdf", b"<html>not a pdf</html>"),
                                       ("도면.webp", b"RIFF\0\0\0\0<html>")])
def test_plan_file_must_really_be_that_kind(c, name, data):
    pid = home(c)["project_id"]
    r = c.post(f"/api/projects/{pid}/floorplan", files={"file": (name, data, "image/png")})
    assert r.status_code == 422 and "그림" in r.json()["detail"]


def test_picture_with_the_wrong_extension_is_kept_as_what_it_really_is(c):
    # 이름은 .png인데 속은 JPG인 사진은 흔하다: 막지 않고 진짜 종류로 내준다
    pid = home(c)["project_id"]
    jpg = b"\xff\xd8\xff\xe0 jpeg bytes in a png name"
    r = c.post(f"/api/projects/{pid}/floorplan", files={"file": ("도면.png", jpg, "image/png")})
    assert r.status_code == 201 and r.json()["floorplan"]["content_type"] == "image/jpeg"
    got = c.get(f"/api/projects/{pid}/files/floorplan")
    assert got.content == jpg and got.headers["content-type"] == "image/jpeg"


def test_responses_say_not_to_guess_the_file_type(c):
    assert c.get("/api/health").headers.get("x-content-type-options") == "nosniff"
