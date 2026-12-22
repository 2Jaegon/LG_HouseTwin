"""SQLite 저장소. 행마다 JSON 문서 1개. api와 mcp-server가 같은 파일을 공유한다 (plan.md ADR-7).

DB_BACKEND=postgres이거나 DATABASE_URL이 있으면 같은 모양의 Postgres 저장소(store_pg.PgStore)를 쓴다.
"""
from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

_SCHEMA = """
CREATE TABLE IF NOT EXISTS docs (
  kind TEXT NOT NULL,
  id TEXT NOT NULL,
  parent TEXT,
  body TEXT NOT NULL,
  updated_at TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  PRIMARY KEY (kind, id)
);
CREATE TABLE IF NOT EXISTS counters (name TEXT PRIMARY KEY, value INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS audit_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  event TEXT NOT NULL,
  actor TEXT,
  detail TEXT NOT NULL
);
"""


def atomic_write_bytes(path: str | Path, data: bytes) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{out.name}.", suffix=".tmp", dir=out.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
        os.replace(tmp_name, out)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return out


def atomic_write_text(path: str | Path, text: str, encoding: str = "utf-8") -> Path:
    return atomic_write_bytes(path, text.encode(encoding))


class Store:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        with self._conn(init_pragmas=True) as c:
            c.executescript(_SCHEMA)

    @contextmanager
    def _conn(self, *, immediate: bool = False, init_pragmas: bool = False) -> Iterator[sqlite3.Connection]:
        with self._lock:
            c = sqlite3.connect(self.path, timeout=10, isolation_level=None)
            c.execute("PRAGMA busy_timeout=10000")
            if init_pragmas:
                c.execute("PRAGMA journal_mode=WAL")
                c.execute("PRAGMA synchronous=NORMAL")
            try:
                if immediate:
                    c.execute("BEGIN IMMEDIATE")
                yield c
                if immediate or c.in_transaction:
                    c.commit()
            except Exception:
                if c.in_transaction:
                    c.rollback()
                raise
            finally:
                c.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._conn(immediate=True) as c:
            yield c

    def next_id(self, prefix: str) -> str:
        with self._conn(immediate=True) as c:
            c.execute("INSERT INTO counters(name, value) VALUES(?, 1) ON CONFLICT(name) DO UPDATE SET value = value + 1",
                      (prefix,))
            (v,) = c.execute("SELECT value FROM counters WHERE name=?", (prefix,)).fetchone()
        return f"{prefix}_{v:03d}"

    def next_ids(self, prefix: str, n: int) -> list[str]:
        """번호 n개를 한 번에 (여럿 만들 때 왕복을 줄인다)"""
        with self._conn(immediate=True) as c:
            c.execute("INSERT INTO counters(name, value) VALUES(?, ?) ON CONFLICT(name) DO UPDATE SET value = value + ?",
                      (prefix, n, n))
            (v,) = c.execute("SELECT value FROM counters WHERE name=?", (prefix,)).fetchone()
        return [f"{prefix}_{i:03d}" for i in range(v - n + 1, v + 1)]

    def put_many(self, kind: str, items: list[tuple[str, dict[str, Any]]], parent: str | None = None) -> None:
        """여럿을 한 트랜잭션에 (차례대로)"""
        if not items:
            return
        with self._conn(immediate=True) as c:
            c.executemany(
                "INSERT INTO docs(kind, id, parent, body) VALUES(?,?,?,?) ON CONFLICT(kind, id) DO UPDATE SET "
                "body=excluded.body, parent=excluded.parent, updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')",
                [(kind, i, parent, json.dumps(b, ensure_ascii=False)) for i, b in items],
            )

    def put(self, kind: str, id_: str, body: dict[str, Any], parent: str | None = None) -> dict[str, Any]:
        with self._conn(immediate=True) as c:
            c.execute(
                "INSERT INTO docs(kind, id, parent, body) VALUES(?,?,?,?) ON CONFLICT(kind, id) DO UPDATE SET "
                "body=excluded.body, parent=excluded.parent, updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')",
                (kind, id_, parent, json.dumps(body, ensure_ascii=False)),
            )
        return body

    def replace_project_version(self, pid: str, body: dict[str, Any], expected_version: int) -> bool:
        with self._conn(immediate=True) as c:
            cur = c.execute(
                "UPDATE docs SET body=?, updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') "
                "WHERE kind='project' AND id=? AND json_extract(body, '$.version')=?",
                (json.dumps(body, ensure_ascii=False), pid, expected_version),
            )
            return cur.rowcount == 1

    def put_if_absent(self, kind: str, id_: str, body: dict[str, Any], parent: str | None = None) -> bool:
        with self._conn(immediate=True) as c:
            cur = c.execute(
                "INSERT OR IGNORE INTO docs(kind, id, parent, body) VALUES(?,?,?,?)",
                (kind, id_, parent, json.dumps(body, ensure_ascii=False)),
            )
            return cur.rowcount == 1

    def get(self, kind: str, id_: str) -> dict[str, Any] | None:
        with self._conn() as c:
            row = c.execute("SELECT body FROM docs WHERE kind=? AND id=?", (kind, id_)).fetchone()
        return None if row is None else json.loads(row[0])

    def list(self, kind: str, parent: str | None = None) -> list[dict[str, Any]]:
        q, args = "SELECT body FROM docs WHERE kind=?", [kind]
        if parent is not None:
            q += " AND parent=?"
            args.append(parent)
        with self._conn() as c:
            rows = c.execute(q + " ORDER BY rowid", args).fetchall()
        return [json.loads(r[0]) for r in rows]

    def delete(self, kind: str, id_: str) -> bool:
        with self._conn(immediate=True) as c:
            cur = c.execute("DELETE FROM docs WHERE kind=? AND id=?", (kind, id_))
        return cur.rowcount > 0

    def delete_by_parent(self, kind: str, parent: str) -> int:
        with self._conn(immediate=True) as c:
            cur = c.execute("DELETE FROM docs WHERE kind=? AND parent=?", (kind, parent))
            return cur.rowcount

    def purge_expired_sessions(self, now_iso: str) -> int:
        with self._conn(immediate=True) as c:
            rows = c.execute("SELECT id, body FROM docs WHERE kind='session'").fetchall()
            expired = []
            for sid, raw in rows:
                try:
                    exp = json.loads(raw).get("expires_at") or ""
                    if exp and exp < now_iso:
                        expired.append((sid,))
                except Exception:
                    expired.append((sid,))
            if expired:
                c.executemany("DELETE FROM docs WHERE kind='session' AND id=?", expired)
            return len(expired)

    def audit(self, event: str, actor: str | None = None, detail: dict[str, Any] | None = None) -> None:
        ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._conn(immediate=True) as c:
            c.execute(
                "INSERT INTO audit_logs(ts, event, actor, detail) VALUES(?,?,?,?)",
                (ts, event, actor, json.dumps(detail or {}, ensure_ascii=False)),
            )

    def list_audits(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._conn() as c:
            rows = c.execute("SELECT ts, event, actor, detail FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{"ts": r[0], "event": r[1], "actor": r[2], "detail": json.loads(r[3])} for r in rows]


_PG: dict[tuple[str, str], Any] = {}  # (연결 정보, 스키마)별 PgStore. api는 요청마다 Service()를 만들어서 풀을 프로세스에 하나만 둔다
_ANNOUNCED: set[str] = set()


def _announce(line: str) -> None:
    """어느 저장소를 쓰는지 프로세스마다 한 번 stderr에 (MCP stdio는 stdout을 쓰므로)."""
    if line not in _ANNOUNCED:
        _ANNOUNCED.add(line)
        import sys
        print(line, file=sys.stderr, flush=True)


def open_store(root: Path):
    """DB_BACKEND=postgres이거나 DATABASE_URL이 있으면 Postgres(Supabase), 아니면 root/app.sqlite3.

    Postgres를 고른 뒤 설정이 비었거나 틀리면 SQLite로 넘어가지 않고 확인할 점을 담아 멈춘다.
    DB_BACKEND를 비워 두고 DATABASE_URL도 없으면 예전처럼 SQLite (팀 PC·테스트·아직 안 옮긴 서버).
    """
    from core import config
    backend = os.getenv("DB_BACKEND", "").strip().lower()
    if backend not in ("", "postgres", "sqlite"):
        from core.store_pg import _fail
        raise _fail(f"DB_BACKEND 값 '{backend}'을 모릅니다", "postgres 로 쓰거나, SQLite를 쓰려면 비우기")
    if backend == "postgres" or (backend == "" and config.database_url()):
        from core import store_pg
        info, schema = store_pg.conninfo(), store_pg.schema_name()
        if (info, schema) not in _PG:
            _PG[info, schema] = store_pg.PgStore(info, schema=schema)
            _announce(f"[저장소] Postgres {store_pg.describe(info)} (스키마 {schema})")
        return _PG[info, schema]
    path = Path(root) / "app.sqlite3"
    _announce(f"[저장소] SQLite {path}")
    return Store(path)
