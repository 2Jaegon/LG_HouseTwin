"""SQLite 저장소. 행마다 JSON 문서 1개. api와 mcp-server가 같은 파일을 공유한다 (plan.md ADR-7).

DATABASE_URL이 있으면 같은 모양의 Postgres 저장소(store_pg.PgStore)를 쓴다.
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

    def put(self, kind: str, id_: str, body: dict[str, Any], parent: str | None = None) -> dict[str, Any]:
        with self._conn(immediate=True) as c:
            c.execute(
                "INSERT INTO docs(kind, id, parent, body) VALUES(?,?,?,?) ON CONFLICT(kind, id) DO UPDATE SET "
                "body=excluded.body, parent=excluded.parent, updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')",
                (kind, id_, parent, json.dumps(body, ensure_ascii=False)),
            )
        return body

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


def open_store(root: Path):
    """DATABASE_URL이 있으면 Postgres(Supabase), 없으면 root/app.sqlite3."""
    from core import config
    url = config.database_url()
    if url:
        from core import store_pg
        return store_pg.PgStore(url)
    return Store(Path(root) / "app.sqlite3")
