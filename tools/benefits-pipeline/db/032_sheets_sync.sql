-- 032: Google Sheets 자동 동기화 이력 및 변경 감지용 해시 저장 (멱등)
--  crawl_runs 와 분리해 Sheets 전송 오류가 수집 건강도(collection_health)를 오염시키지 않게 한다.
set search_path = lgb, public;

create table if not exists sheets_sync_runs (
  id           bigserial primary key,
  content_hash text not null,
  ok           boolean not null,
  skipped      boolean not null default false,
  row_counts   jsonb not null default '{}'::jsonb,
  error        text,
  created_at   timestamptz not null default now()
);

create index if not exists sheets_sync_runs_ok_idx
  on sheets_sync_runs (ok, skipped, id desc);
