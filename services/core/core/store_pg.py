"""Postgres 저장소 (Supabase). store.Store와 똑같은 메서드·동작.

- 표는 `lgb` 스키마에 둔다. Supabase가 public 스키마를 웹 API(anon 키)로 열어 두기 때문이다.
- body는 JSONB가 아니라 JSON으로 둔다. SQLite처럼 키 순서를 그대로 지키기 위해서다.
- Supabase 연결은 pooler(pgbouncer)를 거칠 수 있어 prepared statement를 끈다.
- 연결 문자열은 예외 메시지·로그에 넣지 않는다.
- 표는 서버가 만들지 않는다. `uv run alembic upgrade head`(services/core/migrations)가 만든다.
  서버는 시작할 때 표가 최신인지만 보고, 아니면 그 명령을 알려 주고 멈춘다.
"""
from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import psycopg
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.types.json import Json
from psycopg_pool import ConnectionPool

from core import config  # noqa: F401  DB_SCHEMA 등을 읽기 전에 .env부터 (alembic env.py는 이 모듈만 부른다)

_NOW = """to_char(now() at time zone 'utc', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"')"""


MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"
UPGRADE_CMD = "uv run alembic upgrade head"


class DatabaseSetupError(RuntimeError):
    """Postgres 설정이 없거나 틀림. 메시지는 확인할 점 목록이고 비밀번호·연결 문자열은 넣지 않는다."""


def _env_path() -> str:
    from core import config
    return str(config.ROOT / ".env")


def _fail(problem: str, *checks: str) -> DatabaseSetupError:
    lines = [f"Postgres(Supabase) 설정 문제: {problem}", f"읽은 설정 파일: {_env_path()}", "확인할 것:"]
    lines += [f"  - {c}" for c in checks]
    lines.append("  (SQLite로 대신 켜지 않습니다. 고친 뒤 다시 실행하세요)")
    return DatabaseSetupError("\n".join(lines))


_URL_SHAPE = "DATABASE_URL=postgresql://postgres.<프로젝트ID>:<비밀번호>@aws-0-<지역>.pooler.supabase.com:5432/postgres"


def conninfo() -> str:
    """.env의 DATABASE_URL(+DATABASE_PASSWORD)을 검사해 psycopg 연결 정보로. 틀리면 DatabaseSetupError."""
    from core import config
    url = config.database_url()
    pw = os.getenv("DATABASE_PASSWORD", "")
    if not url:
        raise _fail("DATABASE_URL이 비어 있습니다",
                     "위 위치에 .env 파일이 있는지 (.env.example을 복사해 이름을 .env로)",
                     f"그 안에 한 줄: {_URL_SHAPE}",
                     "Supabase 대시보드 > Connect > Session pooler의 URI를 복사")
    if not url.startswith(("postgresql://", "postgres://")):
        raise _fail("DATABASE_URL이 postgresql:// 로 시작하지 않습니다", f"모양: {_URL_SHAPE}")
    if "[YOUR-PASSWORD]" in url or "<" in url:
        raise _fail("주소에 [YOUR-PASSWORD] 같은 자리 표시가 남아 있습니다",
                    "그 자리를 실제 DB 비밀번호로 바꾸기 (대괄호까지 지움)",
                    "또는 주소에서 ':[YOUR-PASSWORD]'를 지우고 DATABASE_PASSWORD= 줄에 비밀번호를 따로 넣기")
    netloc = urlsplit(url).netloc
    if netloc.count("@") > 1:
        raise _fail("비밀번호에 @ 같은 특수문자가 그대로 들어 있어 주소를 읽을 수 없습니다",
                    "비밀번호의 특수문자를 바꿔 쓰기: @ → %40, : → %3A, / → %2F, # → %23, ! → %21",
                    "또는 주소에서 비밀번호를 빼고 DATABASE_PASSWORD= 줄에 그대로 넣기 (바꿔 쓰지 않아도 됨)")
    try:
        d = conninfo_to_dict(url)
    except psycopg.Error:
        raise _fail("DATABASE_URL을 읽을 수 없습니다", f"모양: {_URL_SHAPE}") from None
    if d.get("port") == "6543":
        raise _fail("포트 6543은 Transaction pooler입니다",
                    "Supabase Connect 창에서 Session pooler를 골라 포트 5432 주소를 쓰기")
    if not d.get("host"):
        raise _fail("DATABASE_URL에 서버 주소(host)가 없습니다", f"모양: {_URL_SHAPE}")
    if not (pw or d.get("password")):
        raise _fail("비밀번호가 없습니다",
                    "주소의 'postgres.<프로젝트ID>:' 뒤에 비밀번호를 넣거나 DATABASE_PASSWORD= 줄에 넣기",
                    "비밀번호를 잊었으면 Supabase > Project Settings > Database > Reset database password")
    return make_conninfo(url, password=pw) if pw else url


def schema_name() -> str:
    """표를 둘 스키마. 비우면 lgb (운영). 같은 Supabase를 쓰는 PC는 lgb_pc처럼 따로 둔다."""
    return os.getenv("DB_SCHEMA", "").strip() or "lgb"


def describe(info: str) -> str:
    """로그용: 서버 주소·포트·사용자만 (비밀번호 없이)."""
    d = conninfo_to_dict(info)
    return f"{d.get('host')}:{d.get('port', '5432')} 사용자 {d.get('user', '?')}"


def explain(e: Exception) -> DatabaseSetupError:
    """psycopg 연결 오류를 확인할 점으로. 원래 메시지(주소가 들어 있음)는 그대로 내보내지 않는다."""
    m = str(e).lower()
    if "password authentication failed" in m:
        return _fail("비밀번호가 맞지 않습니다",
                     "Supabase의 DB 비밀번호인지 (Supabase 로그인 비밀번호가 아님)",
                     "특수문자는 바꿔 썼는지 (@ → %40 등), 또는 DATABASE_PASSWORD에 따로",
                     "여러 번 틀리면 Supabase가 몇 분 막으니 고친 뒤 한 번만 시도")
    if "tenant or user not found" in m:
        return _fail("Supabase가 사용자/프로젝트를 찾지 못했습니다",
                     "사용자 이름이 postgres.<프로젝트ID> 모양인지 (Session pooler 주소 그대로)",
                     "주소의 지역(aws-0-ap-northeast-2 등)이 프로젝트와 같은지")
    if "eauthquery" in m or "database not available" in m:
        return _fail("Supabase 주소는 닿는데 그 뒤의 데이터베이스가 응답하지 않습니다",
                     "Supabase 대시보드에서 프로젝트가 일시정지(Paused)면 Restore, 재시작 중이면 몇 분 뒤 한 번만 다시",
                     "Supabase 상태 페이지(status.supabase.com)에 서울 지역 장애가 있는지")
    if "circuit" in m or "too many" in m:
        return _fail("잘못된 접속이 많아 Supabase가 잠시 막았습니다", "몇 분 기다린 뒤 한 번만 다시 시도")
    if "translate host" in m or "name or service" in m or "getaddrinfo" in m or "nodename" in m:
        return _fail("서버 주소를 찾지 못했습니다",
                     "host가 …pooler.supabase.com 인지 (db.<ID>.supabase.co 직접 주소는 IPv6만 돼 집·회사망에서 안 될 수 있음)",
                     "인터넷 연결")
    if "timeout" in m or "timed out" in m or "could not connect" in m or "connection refused" in m:
        return _fail("서버에 닿지 않습니다",
                     "인터넷 연결, 회사망·방화벽이 5432 포트를 막는지",
                     "Supabase 프로젝트가 일시정지(Paused)되지 않았는지")
    return _fail(f"연결하지 못했습니다 ({type(e).__name__})", f"모양: {_URL_SHAPE}")


def head_revision() -> str:
    from alembic.script import ScriptDirectory
    return ScriptDirectory(str(MIGRATIONS)).get_current_head()


class PgStore:
    def __init__(self, url: str, schema: str = "lgb", max_size: int = 4):
        if not re.fullmatch(r"[a-z_][a-z0-9_]*", schema):
            raise ValueError("schema 이름이 올바르지 않습니다")
        self.schema = schema
        self.path = None  # SQLite 파일 경로 자리. Postgres에는 없다
        # 먼저 한 번만 붙어 본다. 주소가 틀렸을 때 풀이 계속 다시 붙으면 Supabase가 이 IP를 잠시 막는다
        try:
            with psycopg.connect(url, prepare_threshold=None, connect_timeout=10, autocommit=True) as c:
                tables = c.execute("SELECT to_regclass(%s), to_regclass(%s)",
                                   (f'"{schema}".docs', f'"{schema}".alembic_version')).fetchone()
                ver = c.execute(f'SELECT version_num FROM "{schema}".alembic_version').fetchone() if tables[1] else None
        except psycopg.Error as e:
            raise explain(e) from None
        head = head_revision()
        if tables[0] is None or ver is None or ver[0] != head:
            raise _fail(f"표가 준비되지 않았습니다 (지금 {ver[0] if ver else '없음'}, 필요 {head})",
                        f"저장소 맨 위 폴더에서 한 번: {UPGRADE_CMD}", "그다음 서버를 다시 켜기")
        # 무료 플랜 pooler 연결 수가 적다: api·mcp 프로세스마다 최대 4개
        self._pool = ConnectionPool(url, min_size=1, max_size=max_size, open=True, timeout=15,
                                    kwargs={"prepare_threshold": None, "connect_timeout": 10},
                                    check=ConnectionPool.check_connection)
        self._t = lambda name: f'"{schema}".{name}'

    def close(self) -> None:
        self._pool.close()

    def _run(self, sql: str, args=(), fetch: str | None = None):
        with self._pool.connection() as c:  # 블록이 끝나면 commit, 예외면 rollback
            cur = c.execute(sql, args)
            if fetch == "one":
                return cur.fetchone()
            if fetch == "all":
                return cur.fetchall()
            return cur.rowcount

    def next_id(self, prefix: str) -> str:
        (v,) = self._run(f"INSERT INTO {self._t('counters')}(name, value) VALUES(%s, 1) "
                         f"ON CONFLICT(name) DO UPDATE SET value = {self._t('counters')}.value + 1 RETURNING value",
                         (prefix,), "one")
        return f"{prefix}_{v:03d}"

    def next_ids(self, prefix: str, n: int) -> list[str]:
        (v,) = self._run(f"INSERT INTO {self._t('counters')}(name, value) VALUES(%s, %s) "
                         f"ON CONFLICT(name) DO UPDATE SET value = {self._t('counters')}.value + %s RETURNING value",
                         (prefix, n, n), "one")
        return [f"{prefix}_{i:03d}" for i in range(v - n + 1, v + 1)]

    def put_many(self, kind: str, items: list[tuple[str, dict[str, Any]]], parent: str | None = None) -> None:
        if not items:
            return
        with self._pool.connection() as c, c.cursor() as cur:  # 연결 하나·트랜잭션 하나 (executemany는 파이프라인으로 보낸다)
            cur.executemany(f"INSERT INTO {self._t('docs')}(kind, id, parent, body) VALUES(%s,%s,%s,%s) "
                            f"ON CONFLICT(kind, id) DO UPDATE SET body=excluded.body, parent=excluded.parent, updated_at={_NOW}",
                            [(kind, i, parent, Json(b)) for i, b in items])

    def put(self, kind: str, id_: str, body: dict[str, Any], parent: str | None = None) -> dict[str, Any]:
        self._run(f"INSERT INTO {self._t('docs')}(kind, id, parent, body) VALUES(%s,%s,%s,%s) "
                  f"ON CONFLICT(kind, id) DO UPDATE SET body=excluded.body, parent=excluded.parent, updated_at={_NOW}",
                  (kind, id_, parent, Json(body)))
        return body

    def replace_project_version(self, pid: str, body: dict[str, Any], expected_version: int) -> bool:
        return self._run(f"UPDATE {self._t('docs')} SET body=%s, updated_at={_NOW} "
                         "WHERE kind='project' AND id=%s AND body->>'version'=%s",
                         (Json(body), pid, str(expected_version))) == 1

    def put_if_absent(self, kind: str, id_: str, body: dict[str, Any], parent: str | None = None) -> bool:
        return self._run(f"INSERT INTO {self._t('docs')}(kind, id, parent, body) VALUES(%s,%s,%s,%s) "
                         "ON CONFLICT(kind, id) DO NOTHING", (kind, id_, parent, Json(body))) == 1

    def get(self, kind: str, id_: str) -> dict[str, Any] | None:
        row = self._run(f"SELECT body FROM {self._t('docs')} WHERE kind=%s AND id=%s", (kind, id_), "one")
        return None if row is None else row[0]

    def list(self, kind: str, parent: str | None = None) -> list[dict[str, Any]]:
        q, args = f"SELECT body FROM {self._t('docs')} WHERE kind=%s", [kind]
        if parent is not None:
            q += " AND parent=%s"
            args.append(parent)
        return [r[0] for r in self._run(q + " ORDER BY seq", args, "all")]

    def delete(self, kind: str, id_: str) -> bool:
        return self._run(f"DELETE FROM {self._t('docs')} WHERE kind=%s AND id=%s", (kind, id_)) > 0

    def delete_by_parent(self, kind: str, parent: str) -> int:
        return self._run(f"DELETE FROM {self._t('docs')} WHERE kind=%s AND parent=%s", (kind, parent))

    def purge_expired_sessions(self, now_iso: str) -> int:
        # SQLite 쪽과 같은 규칙: expires_at이 있고 지났거나, body가 객체가 아니면 지운다. 글자 순 비교라 COLLATE "C"
        return self._run(f"DELETE FROM {self._t('docs')} WHERE kind='session' AND "
                         "(json_typeof(body) <> 'object' OR (coalesce(body->>'expires_at', '') <> '' "
                         "AND body->>'expires_at' COLLATE \"C\" < %s COLLATE \"C\"))", (now_iso,))

    def audit(self, event: str, actor: str | None = None, detail: dict[str, Any] | None = None) -> None:
        ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self._run(f"INSERT INTO {self._t('audit_logs')}(ts, event, actor, detail) VALUES(%s,%s,%s,%s)",
                  (ts, event, actor, Json(detail or {})))

    def list_audits(self, limit: int = 100) -> list[dict[str, Any]]:
        rows = self._run(f"SELECT ts, event, actor, detail FROM {self._t('audit_logs')} ORDER BY id DESC LIMIT %s",
                         (limit,), "all")
        return [{"ts": r[0], "event": r[1], "actor": r[2], "detail": r[3]} for r in rows]
