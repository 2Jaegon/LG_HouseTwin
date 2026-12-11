"""처음 표: docs(집·계정·세션·저장본 등 문서), counters(번호), audit_logs(기록)

SQLite(storage/app.sqlite3)와 같은 모양. body는 JSONB가 아니라 JSON으로 둬 키 순서를 지킨다.
PR #144 때 서버가 직접 만든 표가 이미 있을 수 있어 IF NOT EXISTS로 만든다 (있으면 그대로 두고 버전만 적힌다).

Revision ID: 0001
Revises:
"""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

_NOW = """to_char(now() at time zone 'utc', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"')"""


def upgrade(schema: str = "lgb") -> None:
    s = schema
    # text()로 넘기면 :MI 같은 글자를 변수로 읽어서 드라이버에 그대로 보낸다
    op.get_bind().exec_driver_sql(f"""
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
""")


def downgrade(schema: str = "lgb") -> None:
    raise NotImplementedError("데이터가 지워지는 되돌리기는 두지 않습니다. 표를 지우려면 Supabase에서 직접")
