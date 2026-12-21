-- 2026-11-23 완전 자동 등록 (멱등)
-- auto_publish([{id, confidence, reasons}]) : 검토 대기 버전을 신뢰도와 함께 자동 게시한다.
--   review_status = AUTO, 종료일이 지났으면 EXPIRED 아니면 ACTIVE, 같은 혜택의 이전 게시 버전은 대체(EXPIRED).
set search_path = lgb, public;

create or replace function auto_publish(p jsonb) returns int
language plpgsql as $$
declare x record; n int := 0; today date := (now() at time zone 'Asia/Seoul')::date; v benefit_versions%rowtype;
begin
  for x in select * from jsonb_to_recordset(coalesce(p, '[]'::jsonb)) as r(id bigint, confidence text, reasons jsonb) loop
    select * into v from benefit_versions where id = x.id and review_status = 'PENDING' and status = 'NEEDS_REVIEW' for update;
    if not found then continue; end if;
    update benefit_versions
       set review_status = 'AUTO',
           status = case when valid_until is not null and valid_until < today then 'EXPIRED' else 'ACTIVE' end,
           review_reason = '자동 등록(신뢰도 ' || coalesce(x.confidence, '?') || ')',
           payload = payload || jsonb_build_object('confidence', x.confidence, 'confidence_reasons', coalesce(x.reasons, '[]'::jsonb))
     where id = x.id;
    update benefit_versions set status = 'EXPIRED'
     where program_id = v.program_id and id <> x.id and status in ('ACTIVE','EXPIRING_SOON');
    n := n + 1;
  end loop;
  return n;
end $$;

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
