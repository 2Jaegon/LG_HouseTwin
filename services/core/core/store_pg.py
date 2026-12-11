"""Postgres 저장소 (Supabase). store.Store와 똑같은 메서드·동작.

- 표는 `lgb` 스키마에 둔다. Supabase가 public 스키마를 웹 API(anon 키)로 열어 두기 때문이다.
- body는 JSONB가 아니라 JSON으로 둔다. SQLite처럼 키 순서를 그대로 지키기 위해서다.
- Supabase 연결은 pooler(pgbouncer)를 거칠 수 있어 prepared statement를 끈다.
- 연결 문자열은 예외 메시지·로그에 넣지 않는다.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

import psycopg
from psycopg.types.json import Json
from psycopg_pool import ConnectionPool

_NOW = """to_char(now() at time zone 'utc', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"')"""


def _schema_sql(s: str) -> str:
    return f"""
CREATE SCHEMA IF NOT EXISTS "{s}";
CREATE TABLE IF NOT EXISTS "{s}".docs (
  kind TEXT NOT NULL,
  id TEXT NOT NULL,
  parent TEXT,
  body JSON NOT NULL,
  seq BIGSERIAL NOT NULL,
  updated_at TEXT NOT NULL DEFAULT {_NOW},
  PRIMARY KEY (kind, id)
);
CREATE INDEX IF NOT EXISTS docs_kind_parent_seq ON "{s}".docs (kind, parent, seq);
CREATE TABLE IF NOT EXISTS "{s}".counters (name TEXT PRIMARY KEY, value BIGINT NOT NULL);
CREATE TABLE IF NOT EXISTS "{s}".audit_logs (
  id BIGSERIAL PRIMARY KEY,
  ts TEXT NOT NULL,
  event TEXT NOT NULL,
  actor TEXT,
  detail JSON NOT NULL
);
"""


class PgStore:
    def __init__(self, url: str, schema: str = "lgb", max_size: int = 4):
        if not re.fullmatch(r"[a-z_][a-z0-9_]*", schema):
            raise ValueError("schema 이름이 올바르지 않습니다")
        self.schema = schema
        self.path = None  # SQLite 파일 경로 자리. Postgres에는 없다
        # 먼저 한 번만 붙어 본다. 주소가 틀렸을 때 풀이 계속 다시 붙으면 Supabase가 이 IP를 잠시 막는다
        try:
            with psycopg.connect(url, prepare_threshold=None, connect_timeout=10, autocommit=True) as c:
                c.execute(_schema_sql(schema))
        except psycopg.Error as e:
            raise RuntimeError(f"Postgres에 연결하지 못했습니다 ({type(e).__name__}). DATABASE_URL을 확인하세요") from None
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

    def put(self, kind: str, id_: str, body: dict[str, Any], parent: str | None = None) -> dict[str, Any]:
        self._run(f"INSERT INTO {self._t('docs')}(kind, id, parent, body) VALUES(%s,%s,%s,%s) "
                  f"ON CONFLICT(kind, id) DO UPDATE SET body=excluded.body, parent=excluded.parent, updated_at={_NOW}",
                  (kind, id_, parent, Json(body)))
        return body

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
