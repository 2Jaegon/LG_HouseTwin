"""Alembic 실행 환경. 대상은 .env의 Postgres(Supabase)뿐이다. SQLite에는 쓰지 않는다.

표는 lgb 스키마에 두고, 적용한 버전도 lgb.alembic_version에 적어 같은 변경을 두 번 돌리지 않는다.
연결 문자열은 SQLAlchemy URL로 바꾸지 않고 psycopg에 그대로 넘긴다 (비밀번호의 %가 설정 파일 문법과 부딪히지 않게).
"""
from __future__ import annotations

from logging.config import fileConfig

import psycopg
from alembic import context
from sqlalchemy import create_engine, text

from core import store_pg

cfg = context.config
if cfg.config_file_name and not cfg.attributes.get("conninfo"):
    fileConfig(cfg.config_file_name)

if context.is_offline_mode():
    raise SystemExit("--sql(오프라인) 모드는 쓰지 않습니다. uv run alembic upgrade head 로 실행하세요")

SCHEMA = cfg.attributes.get("schema") or store_pg.schema_name()  # .env의 DB_SCHEMA (비우면 lgb). 테스트는 따로 넘긴다
if not __import__("re").fullmatch(r"[a-z_][a-z0-9_]*", SCHEMA):
    raise SystemExit("DB_SCHEMA는 영문 소문자·숫자·_만 (예: lgb_pc)")


def run() -> None:
    try:
        info = cfg.attributes.get("conninfo") or store_pg.conninfo()
    except store_pg.DatabaseSetupError as e:
        raise SystemExit(str(e)) from None
    engine = create_engine("postgresql+psycopg://",
                           creator=lambda: psycopg.connect(info, prepare_threshold=None, connect_timeout=10))
    try:
        conn = engine.connect()
    except Exception as e:  # 원래 메시지에는 주소가 들어 있어 확인할 점으로 바꿔 낸다
        raise SystemExit(str(store_pg.explain(getattr(e, "orig", e)))) from None
    with conn:
        conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{SCHEMA}"'))
        conn.commit()
        context.configure(connection=conn, version_table_schema=SCHEMA, transaction_per_migration=True)
        with context.begin_transaction():
            context.run_migrations(schema=SCHEMA)
    engine.dispose()


run()
