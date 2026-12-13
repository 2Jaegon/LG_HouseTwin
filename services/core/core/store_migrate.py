"""storage/app.sqlite3 → Postgres(Supabase) 복사.

    uv run python -m core.store_migrate              # .env의 DATABASE_URL로, storage/app.sqlite3를 복사
    uv run python -m core.store_migrate --sqlite 경로

- SQLite 파일은 지우거나 고치지 않는다. 시작 전에 같은 폴더에 app.sqlite3.pre-postgres-<시각> 백업을 만든다.
- 대상 Postgres에 문서가 이미 있으면 멈춘다. 전환한 뒤 다시 돌리면 운영에서 새로 고친 내용을 옛 SQLite 값으로 덮기 때문이다.
  전환 전에 다시 넣고 싶을 때만 --force (문서는 덮어쓰고, 번호는 큰 쪽, 감사 기록은 비었을 때만).
- 연결 문자열은 출력하지 않는다.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from psycopg.types.json import Json


def backup_sqlite(path: Path) -> Path:
    path = Path(path)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = path.with_name(f"{path.name}.pre-postgres-{stamp}")
    src = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    dst = sqlite3.connect(out)
    try:
        src.backup(dst)  # WAL에만 있는 최근 쓰기까지 담는다
    finally:
        dst.close()
        src.close()
    return out


class TargetNotEmpty(RuntimeError):
    pass


def migrate(sqlite_path: Path, dst, force: bool = False) -> dict:
    """dst는 core.store_pg.PgStore. 돌려주는 값: 표마다 (원본 수, 대상 수)와 백업 경로."""
    t = dst._t
    if not force:
        with dst._pool.connection() as c:
            (n,) = c.execute(f"SELECT count(*) FROM {t('docs')}").fetchone()
        if n:
            raise TargetNotEmpty(f"Postgres에 문서가 이미 {n}개 있습니다. 전환 전에 다시 넣을 때만 --force")
    backup = backup_sqlite(sqlite_path)
    src = sqlite3.connect(f"file:{Path(backup).as_posix()}?mode=ro", uri=True)  # 백업에서 읽어 운영 파일엔 손대지 않음
    try:
        docs = src.execute("SELECT kind, id, parent, body, updated_at FROM docs ORDER BY rowid").fetchall()
        counters = src.execute("SELECT name, value FROM counters").fetchall()
        audits = src.execute("SELECT ts, event, actor, detail FROM audit_logs ORDER BY id").fetchall()
    finally:
        src.close()

    with dst._pool.connection() as c:  # 한 트랜잭션: 중간에 실패하면 아무것도 안 남는다
        with c.cursor() as cur:
            cur.executemany(
                f"INSERT INTO {t('docs')}(kind, id, parent, body, updated_at) VALUES(%s,%s,%s,%s,%s) "
                "ON CONFLICT(kind, id) DO UPDATE SET body=excluded.body, parent=excluded.parent, "
                "updated_at=excluded.updated_at",
                [(k, i, p, Json(json.loads(b)), u or "") for k, i, p, b, u in docs])
            cur.executemany(
                f"INSERT INTO {t('counters')}(name, value) VALUES(%s,%s) "
                f"ON CONFLICT(name) DO UPDATE SET value=GREATEST({t('counters')}.value, excluded.value)", counters)
            (n_audit,) = c.execute(f"SELECT count(*) FROM {t('audit_logs')}").fetchone()
            if n_audit == 0 and audits:
                cur.executemany(f"INSERT INTO {t('audit_logs')}(ts, event, actor, detail) VALUES(%s,%s,%s,%s)",
                                [(ts, e, a, Json(json.loads(d))) for ts, e, a, d in audits])
        (n_docs,) = c.execute(f"SELECT count(*) FROM {t('docs')}").fetchone()
        (n_audit,) = c.execute(f"SELECT count(*) FROM {t('audit_logs')}").fetchone()
        (n_cnt,) = c.execute(f"SELECT count(*) FROM {t('counters')}").fetchone()
    return {"docs": (len(docs), n_docs), "counters": (len(counters), n_cnt),
            "audit_logs": (len(audits), n_audit), "backup": str(backup)}


def main(argv: list[str] | None = None) -> int:
    from core import config
    from core.store_pg import PgStore

    ap = argparse.ArgumentParser(description="storage/app.sqlite3를 DATABASE_URL의 Postgres로 복사")
    ap.add_argument("--sqlite", type=Path, default=config.storage_dir() / "app.sqlite3")
    ap.add_argument("--force", action="store_true", help="대상에 문서가 있어도 덮어쓴다 (전환 전에만)")
    a = ap.parse_args(argv)
    if not a.sqlite.exists():
        print(f"SQLite 파일이 없습니다: {a.sqlite}")
        return 2
    from core.store_pg import DatabaseSetupError, conninfo, schema_name
    try:  # 서버와 같은 연결 정보(DATABASE_PASSWORD 포함)·스키마(DB_SCHEMA)
        dst = PgStore(conninfo(), schema=schema_name())
    except DatabaseSetupError as e:
        print(e)
        return 2
    try:
        r = migrate(a.sqlite, dst, force=a.force)
    except TargetNotEmpty as e:
        print(e)
        return 1
    finally:
        dst.close()
    for k in ("docs", "counters", "audit_logs"):
        print(f"{k}: 원본 {r[k][0]} → Postgres {r[k][1]}")
    print(f"백업: {r['backup']}")
    ok = r["docs"][1] >= r["docs"][0] and r["counters"][1] >= r["counters"][0]
    print("끝" if ok else "개수가 모자랍니다. 확인이 필요합니다")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
