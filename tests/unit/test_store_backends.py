"""저장소 백엔드 계약: SQLite와 Postgres(Supabase)가 똑같이 동작해야 한다.

Postgres 쪽은 TEST_DATABASE_URL이 있을 때만 돈다. 운영 DB(DATABASE_URL)는 테스트가 절대 쓰지 않는다.
테스트마다 새 스키마를 만들고 끝나면 지운다.
"""
import json
import os
import sqlite3
import uuid
from pathlib import Path

import pytest

from core import config
from core.store import Store, open_store

PG_URL = os.environ.get("TEST_DATABASE_URL", "").strip()
needs_pg = pytest.mark.skipif(not PG_URL, reason="TEST_DATABASE_URL 없음")


def _upgrade(schema: str) -> None:
    """서버와 같은 길로 표를 만든다: alembic upgrade head (스키마만 테스트용)."""
    from alembic import command
    from alembic.config import Config
    cfg = Config(str(config.ROOT / "alembic.ini"))
    cfg.attributes.update(schema=schema, conninfo=PG_URL)
    command.upgrade(cfg, "head")


def _pg_store(schema: str):
    from core.store_pg import PgStore
    _upgrade(schema)
    return PgStore(PG_URL, schema=schema)


def _drop_schema(schema: str) -> None:
    import psycopg
    with psycopg.connect(PG_URL, autocommit=True, prepare_threshold=None) as c:
        c.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')


@pytest.fixture(params=["sqlite", pytest.param("postgres", marks=needs_pg)])
def db(request, tmp_path):
    if request.param == "sqlite":
        yield Store(tmp_path / "app.sqlite3")
        return
    schema = f"t_{uuid.uuid4().hex[:12]}"
    s = _pg_store(schema)
    try:
        yield s
    finally:
        s.close()
        _drop_schema(schema)


def test_put_get_roundtrip_keeps_unicode(db):
    db.put("project", "p_001", {"name": "우리 집", "n": 1.5, "tags": ["a"]})
    assert db.get("project", "p_001") == {"name": "우리 집", "n": 1.5, "tags": ["a"]}
    assert db.get("project", "nope") is None


def test_body_key_order_survives(db):
    db.put("room", "r", {"z": 1, "a": {"y": 2, "b": 3}, "m": [1.25, None]})
    got = db.get("room", "r")
    assert list(got) == ["z", "a", "m"] and list(got["a"]) == ["y", "b"]
    assert list(db.list("room")[0]) == ["z", "a", "m"]


def test_list_keeps_insert_order_even_after_update(db):
    for i in (3, 1, 2):
        db.put("zone", f"z{i}", {"i": i}, parent="p_001")
    db.put("zone", "z3", {"i": 30}, parent="p_001")  # 고쳐도 자리는 그대로
    db.put("zone", "zx", {"i": 9}, parent="p_002")
    assert [d["i"] for d in db.list("zone", parent="p_001")] == [30, 1, 2]
    assert [d["i"] for d in db.list("zone")] == [30, 1, 2, 9]


def test_put_if_absent(db):
    assert db.put_if_absent("lock", "k", {"v": 1}) is True
    assert db.put_if_absent("lock", "k", {"v": 2}) is False
    assert db.get("lock", "k") == {"v": 1}


def test_delete_and_delete_by_parent(db):
    db.put("doc", "a", {}, parent="p")
    db.put("doc", "b", {}, parent="p")
    db.put("doc", "c", {}, parent="q")
    assert db.delete("doc", "a") is True
    assert db.delete("doc", "a") is False
    assert db.delete_by_parent("doc", "p") == 1
    assert [d for d in db.list("doc")] == [{}]


def test_next_id_counts_per_prefix(db):
    assert db.next_id("p") == "p_001"
    assert db.next_id("p") == "p_002"
    assert db.next_id("u") == "u_001"


def test_purge_expired_sessions(db):
    db.put("session", "old", {"expires_at": "2020-01-01T00:00:00+00:00"})
    db.put("session", "new", {"expires_at": "2099-01-01T00:00:00+00:00"})
    db.put("session", "bad", {})
    assert db.purge_expired_sessions("2026-01-01T00:00:00+00:00") == 1
    assert db.get("session", "old") is None
    assert db.get("session", "new") is not None


def test_audit_newest_first(db):
    db.audit("login", "u_001", {"ip": "1.2.3.4"})
    db.audit("logout", None)
    got = db.list_audits()
    assert [a["event"] for a in got] == ["logout", "login"]
    assert got[1] == {"ts": got[1]["ts"], "event": "login", "actor": "u_001", "detail": {"ip": "1.2.3.4"}}
    assert len(db.list_audits(limit=1)) == 1


# ---------- 어느 백엔드를 쓸지 ----------

def test_open_store_without_database_url_is_sqlite(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")
    s = open_store(tmp_path)
    assert isinstance(s, Store) and s.path == tmp_path / "app.sqlite3"


def test_open_store_with_database_url_uses_postgres(tmp_path, monkeypatch):
    import core.store_pg as store_pg
    seen = {}

    class Fake:
        def __init__(self, url, schema="lgb"):
            seen["url"], seen["schema"] = url, schema
            self.schema = schema

    monkeypatch.setattr(store_pg, "PgStore", Fake)
    monkeypatch.setattr("core.store._PG", {})
    monkeypatch.setenv("DATABASE_URL", " postgresql://x:pw@h:5432/postgres ")
    assert isinstance(open_store(tmp_path), Fake)
    assert seen == {"url": "postgresql://x:pw@h:5432/postgres", "schema": "lgb"}
    assert not (tmp_path / "app.sqlite3").exists()


@pytest.fixture
def pg_env(tmp_path, monkeypatch):
    """DB_BACKEND=postgres로 켠 상태. 연결 정보는 테스트마다 넣는다."""
    monkeypatch.setenv("DB_BACKEND", "postgres")
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.delenv("DATABASE_PASSWORD", raising=False)
    return tmp_path


def test_postgres_backend_without_url_stops_instead_of_sqlite(pg_env):
    from core.store_pg import DatabaseSetupError
    with pytest.raises(DatabaseSetupError) as e:
        open_store(pg_env)
    msg = str(e.value)
    assert "DATABASE_URL" in msg and str(config.ROOT / ".env") in msg
    assert not (pg_env / "app.sqlite3").exists()


@pytest.mark.parametrize("url, hint", [
    ("mysql://postgres.ref:secret-pw@h.pooler.supabase.com:5432/postgres", "postgresql://"),
    ("postgresql://postgres.ref:[YOUR-PASSWORD]@h.pooler.supabase.com:5432/postgres", "[YOUR-PASSWORD]"),
    ("postgresql://postgres.ref:secret-pw@h.pooler.supabase.com:6543/postgres", "5432"),
    ("postgresql://postgres.ref@h.pooler.supabase.com:5432/postgres", "비밀번호"),
    ("postgresql://postgres.ref:secret@pw@h.pooler.supabase.com:5432/postgres", "%40"),
])
def test_wrong_url_stops_with_hint_and_hides_password(pg_env, monkeypatch, url, hint):
    from core.store_pg import DatabaseSetupError
    monkeypatch.setenv("DATABASE_URL", url)
    with pytest.raises(DatabaseSetupError) as e:
        open_store(pg_env)
    assert hint in str(e.value)
    assert "secret" not in str(e.value) and url not in str(e.value)
    assert not (pg_env / "app.sqlite3").exists()


def test_database_password_can_be_given_apart_from_url(pg_env, monkeypatch):
    from psycopg.conninfo import conninfo_to_dict
    from core.store_pg import conninfo
    monkeypatch.setenv("DATABASE_URL", "postgresql://postgres.ref@h.pooler.supabase.com:5432/postgres")
    monkeypatch.setenv("DATABASE_PASSWORD", "p@ss:w/rd!%x")
    d = conninfo_to_dict(conninfo())
    assert d["password"] == "p@ss:w/rd!%x" and d["user"] == "postgres.ref" and d["port"] == "5432"


@pytest.mark.parametrize("raw, hint", [
    ('connection to server at "1.2.3.4", port 5432 failed: FATAL:  password authentication failed for user "postgres.ref"', "비밀번호가 맞지 않습니다"),
    ("FATAL:  Tenant or user not found", "postgres.<프로젝트ID>"),
    ("FATAL:  (ECIRCUITBREAKER) too many authentication errors", "몇 분"),
    ('could not translate host name "aws-0-x.pooler.supabase.com" to address', "pooler.supabase.com"),
    ("connection timeout expired", "방화벽"),
    ('connection to server at "1.2.3.4", port 5432 failed: FATAL:  (EAUTHQUERY) authentication query failed: connection to database not available', "Restore"),
])
def test_connection_errors_become_checklists_without_the_address(raw, hint):
    from core.store_pg import explain
    msg = str(explain(Exception(raw)))
    assert hint in msg and "1.2.3.4" not in msg and "aws-0-x" not in msg


def test_unknown_db_backend_stops(pg_env, monkeypatch):
    from core.store_pg import DatabaseSetupError
    monkeypatch.setenv("DB_BACKEND", "postgress")
    with pytest.raises(DatabaseSetupError) as e:
        open_store(pg_env)
    assert "DB_BACKEND" in str(e.value)


@needs_pg
def test_alembic_upgrade_twice_is_a_no_op():
    schema = f"t_{uuid.uuid4().hex[:12]}"
    try:
        _upgrade(schema)
        s = _pg_store(schema)  # 두 번째 upgrade
        s.put("project", "p_001", {"name": "하나"})
        _upgrade(schema)  # 세 번째: 이미 적용된 것은 다시 돌지 않고 데이터도 그대로
        assert s.get("project", "p_001") == {"name": "하나"}
        s.close()
        import psycopg
        with psycopg.connect(PG_URL, autocommit=True) as c:
            rows = c.execute(f'SELECT version_num FROM "{schema}".alembic_version').fetchall()
        assert rows == [("0001",)]
    finally:
        _drop_schema(schema)


@needs_pg
def test_server_without_tables_says_which_command_to_run():
    from core.store_pg import DatabaseSetupError, PgStore
    schema = f"t_{uuid.uuid4().hex[:12]}"
    try:
        with pytest.raises(DatabaseSetupError) as e:
            PgStore(PG_URL, schema=schema)
        assert "alembic upgrade head" in str(e.value)
        import psycopg
        with psycopg.connect(PG_URL, autocommit=True) as c:  # 서버는 표를 직접 만들지 않는다
            assert c.execute("SELECT to_regclass(%s)", (f'"{schema}".docs',)).fetchone() == (None,)
    finally:
        _drop_schema(schema)


def test_postgres_store_is_opened_once_per_process(tmp_path, monkeypatch):
    """api는 요청마다 Service()를 만든다. Postgres 연결 풀은 프로세스에 하나만 (Supabase 연결 수 한도)."""
    import core.store as store
    import core.store_pg as store_pg
    made = []

    class Fake:
        def __init__(self, url, schema="lgb"):
            made.append(url)
            self.schema = schema

    monkeypatch.setattr(store_pg, "PgStore", Fake)
    monkeypatch.setattr(store, "_PG", {})
    monkeypatch.setenv("DATABASE_URL", "postgresql://x:pw@h:5432/postgres")
    assert open_store(tmp_path) is open_store(tmp_path)
    assert len(made) == 1


def test_db_schema_keeps_pc_and_server_apart(tmp_path, monkeypatch):
    """같은 Supabase를 써도 PC는 DB_SCHEMA=lgb_pc로 운영(lgb)과 섞이지 않는다 (집 파일은 PC마다 따로라서)."""
    import core.store_pg as store_pg
    seen = {}

    class Fake:
        def __init__(self, url, schema="lgb"):
            seen["schema"] = self.schema = schema

    monkeypatch.setattr(store_pg, "PgStore", Fake)
    monkeypatch.setattr("core.store._PG", {})
    monkeypatch.setenv("DATABASE_URL", "postgresql://x:pw@h:5432/postgres")
    monkeypatch.setenv("DB_SCHEMA", "lgb_pc")
    open_store(tmp_path)
    assert seen["schema"] == "lgb_pc"


def test_store_pg_reads_env_file_on_import():
    """alembic env.py는 store_pg만 불러 DB_SCHEMA를 먼저 읽는다. 그 전에 .env가 읽혀 있어야 한다."""
    import subprocess
    import sys
    code = "import sys, core.store_pg; print('core.config' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=config.ROOT)
    assert out.stdout.strip() == "True", out.stderr


def test_tests_never_see_production_database_url():
    assert config.database_url() == ""


# ---------- SQLite → Postgres 옮기기 ----------

def _sqlite_with_data(path: Path) -> Store:
    s = Store(path)
    s.put("project", "p_002", {"name": "둘"})
    s.put("project", "p_001", {"name": "하나"})
    s.put("zone", "z1", {"k": 1}, parent="p_001")
    s.next_id("p"), s.next_id("p")
    s.audit("login", "u_001", {"a": 1})
    s.audit("logout", "u_001")
    return s


@needs_pg
def test_migrate_copies_everything_and_keeps_sqlite(tmp_path):
    from core.store_migrate import migrate
    src = _sqlite_with_data(tmp_path / "app.sqlite3")
    schema = f"t_{uuid.uuid4().hex[:12]}"
    dst = _pg_store(schema)
    try:
        report = migrate(tmp_path / "app.sqlite3", dst)
        assert report["docs"] == (3, 3) and report["audit_logs"] == (2, 2)
        assert [d["name"] for d in dst.list("project")] == ["둘", "하나"]  # 원래 순서
        assert dst.list("zone", parent="p_001") == [{"k": 1}]
        assert dst.next_id("p") == "p_003"  # 번호가 이어진다
        assert [a["event"] for a in dst.list_audits()] == ["logout", "login"]
        # 전환 뒤 실수로 다시 돌리면 멈춘다 (운영에서 고친 내용을 옛 값으로 덮지 않게)
        dst.put("project", "p_001", {"name": "운영에서 고침"})
        from core.store_migrate import TargetNotEmpty
        with pytest.raises(TargetNotEmpty):
            migrate(tmp_path / "app.sqlite3", dst)
        assert dst.get("project", "p_001") == {"name": "운영에서 고침"}
        # --force면 다시 넣어도 늘지 않는다
        report2 = migrate(tmp_path / "app.sqlite3", dst, force=True)
        assert report2["docs"] == (3, 3) and report2["audit_logs"] == (2, 2)
        assert dst.next_id("p") == "p_004"
        assert Path(report["backup"]).exists()
    finally:
        dst.close()
        _drop_schema(schema)
    assert src.get("project", "p_001") == {"name": "하나"}
    assert sqlite3.connect(tmp_path / "app.sqlite3").execute("SELECT count(*) FROM docs").fetchone()[0] == 3


def test_bad_database_url_fails_once_without_leaking_url():
    from core.store_pg import PgStore
    url = "postgresql://postgres:secret-pw@127.0.0.1:1/postgres"
    with pytest.raises(RuntimeError) as e:
        PgStore(url)
    assert "secret-pw" not in str(e.value) and "127.0.0.1" not in str(e.value)
    assert e.value.__cause__ is None


def test_backup_sqlite_makes_a_readable_copy(tmp_path):
    from core.store_migrate import backup_sqlite
    tmp_path = tmp_path / "서버 백업 #1"
    tmp_path.mkdir()
    _sqlite_with_data(tmp_path / "app.sqlite3")
    out = backup_sqlite(tmp_path / "app.sqlite3")
    assert out.parent == tmp_path and out.name.startswith("app.sqlite3.pre-postgres-")
    rows = sqlite3.connect(out).execute("SELECT body FROM docs ORDER BY rowid").fetchall()
    assert [json.loads(r[0]).get("name") for r in rows][:2] == ["둘", "하나"]


def test_migrate_command_uses_server_settings_and_stops_without_them(tmp_path, monkeypatch, capsys):
    from core.store_migrate import main
    _sqlite_with_data(tmp_path / "app.sqlite3")
    monkeypatch.setenv("DATABASE_URL", "")
    assert main(["--sqlite", str(tmp_path / "app.sqlite3")]) == 2
    assert "DATABASE_URL" in capsys.readouterr().out
    assert sqlite3.connect(tmp_path / "app.sqlite3").execute("SELECT count(*) FROM docs").fetchone()[0] == 3


def test_next_ids_hands_out_a_block_after_next_id(db):
    """영역 여럿을 한 번에 만들 때 번호를 한 번에 받는다 (운영 DB는 왕복마다 수십 ms)"""
    assert db.next_id("z") == "z_001"
    assert db.next_ids("z", 3) == ["z_002", "z_003", "z_004"]
    assert db.next_id("z") == "z_005"
    assert db.next_ids("q", 2) == ["q_001", "q_002"]


def test_put_many_saves_all_in_order(db):
    db.put("zone", "z_000", {"n": 0}, parent="p_001")
    db.put_many("zone", [("z_001", {"n": 1}), ("z_002", {"n": 2, "이름": "주방"})], parent="p_001")
    assert [z["n"] for z in db.list("zone", parent="p_001")] == [0, 1, 2]
    assert db.get("zone", "z_002") == {"n": 2, "이름": "주방"}
    db.put_many("zone", [], parent="p_001")  # 빈 목록은 아무것도 안 한다
