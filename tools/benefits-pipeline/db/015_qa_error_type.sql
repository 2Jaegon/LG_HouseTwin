-- 2026-11-24 사람 확인 '틀림'의 오류 유형 (멱등)
--   amount 금액·율 / period 기간 / target 대상 제품 / condition 조건 누락·다름 / ended 이미 종료 / other 기타
set search_path = lgb, public;

alter table qa_labels add column if not exists error_type text;
do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'qa_labels_error_type_check') then
    alter table qa_labels add constraint qa_labels_error_type_check
      check (error_type is null or error_type in ('amount', 'period', 'target', 'condition', 'ended', 'other'));
  end if;
end $$;

create or replace view qa_latest as
  select distinct on (version_id) version_id, label, note, created_at, error_type
    from qa_labels order by version_id, id desc;

drop function if exists add_qa_label(bigint, text, text);
create or replace function add_qa_label(p_version_id bigint, p_label text, p_note text, p_error_type text default null)
returns table(ok boolean, message text)
language plpgsql as $$
declare t text := case when p_label = 'wrong' then coalesce(nullif(p_error_type, ''), 'other') end;
begin
  if p_label not in ('correct', 'wrong') then
    return query select false, 'label 은 correct 또는 wrong'; return;
  end if;
  if t is not null and t not in ('amount', 'period', 'target', 'condition', 'ended', 'other') then
    return query select false, 'error_type 은 amount·period·target·condition·ended·other'; return;
  end if;
  if not exists (select 1 from benefit_versions where id = p_version_id) then
    return query select false, '없는 버전'; return;
  end if;
  insert into qa_labels (version_id, label, note, error_type) values (p_version_id, p_label, nullif(left(coalesce(p_note, ''), 500), ''), t);
  return query select true, '저장됨';
end $$;

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
