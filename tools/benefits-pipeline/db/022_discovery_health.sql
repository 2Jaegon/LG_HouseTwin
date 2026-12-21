-- 022: 발견(허브 → 상세 URL) 결과를 수집 기록에 남기고, 수집 상태가 발견 문제를 '확인 필요'로 본다.
-- 11/24 19시 ~ 11/26: 발견이 매번 0건이었는데(링크를 모두 robots 금지로 판정) 수집 기록에는 추출만 남아 상태가 '정상'이었다.
set search_path = lgb, public;

-- p: {hubs, found, failed:[...], empty_hubs:[...], inserted, seen, disappeared}
create or replace function log_discovery(p jsonb) returns bigint
language sql as $$
  insert into crawl_runs (workflow, url, ok, detail)
  values ('discover', null,
          coalesce((p->>'found')::int, 0) > 0
            and jsonb_array_length(coalesce(p->'failed', '[]'::jsonb)) = 0
            and jsonb_array_length(coalesce(p->'empty_hubs', '[]'::jsonb)) = 0,
          p)
  returning id;
$$;

-- 발견 문제: no_links(상세 링크 0건) / hub_failed(렌더 실패·링크 없는 허브) / stale(30시간 넘게 발견 안 돎 — 평시 하루 1번)
-- 발견 기록이 아직 없으면(새로 설치) 판단하지 않는다
create or replace function collection_health() returns jsonb
language sql stable as $$
  with d as (
    select created_at, detail from crawl_runs where workflow = 'discover' order by id desc limit 1
  ), h as (
    select
      (select max(created_at) from crawl_runs where ok) as last_success_at,
      (select count(*) from crawl_runs where created_at > now() - interval '24 hours') as runs_24h,
      (select count(*) from crawl_runs where not ok and created_at > now() - interval '24 hours') as errors_24h,
      (select count(*) from url_queue where status in ('pending','done','error') and attempts < 5 and next_fetch_at < now() - interval '6 hours') as overdue_pages,
      (select count(*) from url_queue where attempts >= 5 or (status = 'processing' and locked_at < now() - interval '30 minutes')) as stuck_pages,
      (select count(*) from (select distinct on (url) url, detail->>'skip_reason' sr from crawl_runs where url is not null order by url, id desc) x where x.sr = 'daily_budget') as deferred_pages,
      (select count(*) from url_queue where last_fetched_at is null) as never_fetched_pages,
      llm_tokens_today() as tokens_today,
      (select count(*) from published_benefits) as published,
      (select count(*) from benefit_versions where status = 'NEEDS_REVIEW') as waiting_verification,
      coalesce((select c.detail->>'skip_reason' = 'llm_billing' from crawl_runs c
                 where c.detail->>'skip_reason' = 'llm_billing' or (c.detail ? 'usage' and c.detail->'usage' <> 'null'::jsonb)
                 order by c.id desc limit 1), false) as llm_billing,
      (select created_at from d) as discover_last_at,
      (select (detail->>'found')::int from d) as discover_found,
      (select case
                when coalesce((detail->>'found')::int, 0) = 0 then 'no_links'
                when jsonb_array_length(coalesce(detail->'failed', '[]'::jsonb)) > 0
                  or jsonb_array_length(coalesce(detail->'empty_hubs', '[]'::jsonb)) > 0 then 'hub_failed'
                when created_at < now() - interval '30 hours' then 'stale'
              end from d) as discover_problem
  )
  select to_jsonb(h) || jsonb_build_object('checked_at', now(),
           'status', case when h.stuck_pages > 0 or h.overdue_pages > 0 or h.llm_billing or h.discover_problem is not null then 'warn' else 'ok' end)
    from h;
$$;

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
