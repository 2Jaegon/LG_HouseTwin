"""Phase 3 레드팀 운영·동시성·원자적 쓰기·MCP 격리·관측성 테스트 (TDD)."""
from __future__ import annotations

import logging
import math
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from core.accounts import Accounts, Conflict
from core.models import Room, ScannedDims, Wall
from core.service import Invalid
from core.store import Store, atomic_write_bytes, atomic_write_text
from sim.flow import FlowConfig, plan_routes
from worker.glb import write_glb
from worker.plan_render import render_png


def test_store_atomic_writes_cas_parent_delete_purge_and_audit(tmp_path):
    target = tmp_path / "sample.txt"
    atomic_write_text(target, "v1")
    atomic_write_text(target, "v2")
    assert target.read_text(encoding="utf-8") == "v2"
    assert [p.name for p in tmp_path.iterdir()] == ["sample.txt"]

    bin_target = tmp_path / "sample.bin"
    atomic_write_bytes(bin_target, b"\x00\x01\x02")
    assert bin_target.read_bytes() == b"\x00\x01\x02"

    db = Store(tmp_path / "app.sqlite3")
    assert db.put_if_absent("email", "a@example.com", {"user_id": "u_001"}) is True
    assert db.put_if_absent("email", "a@example.com", {"user_id": "u_002"}) is False

    db.put("session", "s1", {"user_id": "u_001", "expires_at": "2020-01-01T00:00:00+00:00"}, parent="u_001")
    db.put("session", "s2", {"user_id": "u_001", "expires_at": "2099-01-01T00:00:00+00:00"}, parent="u_001")
    db.put("session", "s3", {"user_id": "u_002", "expires_at": "2099-01-01T00:00:00+00:00"}, parent="u_002")

    assert db.purge_expired_sessions("2026-01-01T00:00:00+00:00") == 1
    assert db.get("session", "s1") is None
    assert db.delete_by_parent("session", "u_001") == 1
    assert db.get("session", "s2") is None
    assert db.get("session", "s3") is not None

    db.audit("test_event", "u_001", {"k": "v"})
    audits = db.list_audits()
    assert len(audits) == 1
    assert audits[0]["event"] == "test_event" and audits[0]["actor"] == "u_001"


def test_accounts_revoke_sessions_on_admin_pw_change_and_suspend(tmp_path, monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", "admin@example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "oldpassword123")
    db = Store(tmp_path / "app.sqlite3")
    acc = Accounts(db)
    tok_admin, admin_u = acc.login("admin@example.com", "oldpassword123")
    assert acc.user_for_token(tok_admin) is not None

    # Rotating ADMIN_PASSWORD revokes existing admin sessions
    monkeypatch.setenv("ADMIN_PASSWORD", "newpassword456")
    acc.ensure_admin()
    assert acc.user_for_token(tok_admin) is None

    # Suspending a technician revokes their active session immediately
    tok_tech, tech_u = acc.signup("tech@example.com", "password123", "김기사", "technician", "010-1-2", "강남", "E1")
    acc.set_technician_status(tech_u["user_id"], "approved")
    assert acc.user_for_token(tok_tech) is not None
    acc.set_technician_status(tech_u["user_id"], "suspended")
    assert acc.user_for_token(tok_tech) is None

    with pytest.raises(Conflict):
        acc.signup("tech@example.com", "password123", "김기사2", "customer")


def test_empty_walls_and_oversized_room_guards_and_atomic_glb(tmp_path):
    empty = Room(walls=[])
    out_png = tmp_path / "empty.png"
    render_png(empty, out_png, {"placements": []})
    assert out_png.exists()

    flow_empty = plan_routes(empty, {}, FlowConfig())
    assert flow_empty["routes"] == {}

    huge = Room(walls=[Wall(wall_id="w1", start=(0.0, 0.0), end=(10000.0, 0.0), scanned=ScannedDims(length_m=10000.0, height_m=2.4))])
    with pytest.raises(ValueError, match="200m"):
        plan_routes(huge, {}, FlowConfig())

    out_glb = tmp_path / "scene.glb"
    write_glb([], out_glb)
    assert out_glb.read_bytes()[:4] == b"glTF"
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith("scene.glb") and p.name != "scene.glb"] == []


def test_mcp_hardening_and_preflight(monkeypatch):
    from mcp_server import server as msrv

    fake_projects = [{"project_id": "p_001", "status": "scanned", "created_at": "2026-11-30", "style": {}}]
    monkeypatch.setattr(msrv, "svc", lambda: type("FakeSvc", (), {"list_projects": lambda self: fake_projects})())

    monkeypatch.setenv("MCP_ALLOWED_PROJECTS", "p_002")
    assert msrv.list_projects() == []
    with pytest.raises(ValueError, match="권한"):
        msrv._pid("p_001")

    monkeypatch.delenv("MCP_ALLOWED_PROJECTS", raising=False)
    monkeypatch.setenv("MCP_REQUIRE_PROJECT_ID", "1")
    with pytest.raises(ValueError, match="project_id"):
        msrv._pid(None)

    with pytest.raises(ValueError):
        msrv.create_zone("kitchen", [[math.nan, 0.0], [2.0, 0.0], [2.0, 2.0]], project_id="p_001")

    monkeypatch.setenv("MCP_HTTP_TOKEN", "x" * 24)
    with TestClient(msrv.http_app(), base_url="http://127.0.0.1:8765") as c:
        opt = c.options("/mcp", headers={"Origin": "http://localhost:8000", "Access-Control-Request-Method": "POST"})
        assert opt.status_code != 401


def test_api_request_id_and_access_log_redacts_query(caplog):
    from api import main

    client = TestClient(main.app)
    with caplog.at_level(logging.INFO, logger="housetwin.access"):
        r = client.get("/api/health?secret_tok=abc123", headers={"X-Request-ID": "req-42"})
    assert r.status_code == 200
    assert r.headers.get("x-request-id") == "req-42"
    joined = "\n".join(rec.getMessage() for rec in caplog.records)
    assert "req-42" in joined
    assert "secret_tok" not in joined
