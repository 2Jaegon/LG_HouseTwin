-- 2026-11-24 사람 확인 라벨: 게시된 혜택을 사람이 원문과 대조해 맞음/틀림을 남긴다 → 정확도 (멱등)
set search_path = lgb, public;

create table if not exists qa_labels (
  id          bigserial primary key,
  version_id  bigint not null references benefit_versions(id) on delete cascade,
  label       text not null check (label in ('correct', 'wrong')),
  note        text,
  created_at  timestamptz not null default now()
);
create index if not exists qa_labels_version on qa_labels (version_id, id desc);

-- 버전마다 가장 최근 라벨
create or replace view qa_latest as
  select distinct on (version_id) version_id, label, note, created_at
    from qa_labels order by version_id, id desc;

create or replace function add_qa_label(p_version_id bigint, p_label text, p_note text)
returns table(ok boolean, message text)
language plpgsql as $$
begin
  if p_label not in ('correct', 'wrong') then
    return query select false, 'label 은 correct 또는 wrong'; return;
  end if;
  if not exists (select 1 from benefit_versions where id = p_version_id) then
    return query select false, '없는 버전'; return;
  end if;
  insert into qa_labels (version_id, label, note) values (p_version_id, p_label, nullif(left(coalesce(p_note, ''), 500), ''));
  return query select true, '저장됨';
end $$;

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
