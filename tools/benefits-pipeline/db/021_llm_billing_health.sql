-- 2026-11-24 LLM 계정 크레딧 소진을 수집 상태에 표시 (멱등)
--  11/24 17시: OpenAI 크레딧 소진으로 22페이지가 '실패'로 쌓였다(5번이면 영구 포기). 코드는 이제 미룸(skip_reason llm_billing)으로 저장하고,
--  마지막 LLM 시도가 결제 문제면 collection_health 가 llm_billing=true · status=warn → 현황 페이지·외부 API·Slack 알림.
set search_path = lgb, public;

create or replace function collection_health() returns jsonb
language sql stable as $$
  with h as (
    select
      (select max(created_at) from crawl_runs where ok) as last_success_at,
      (select count(*) from crawl_runs where created_at > now() - interval '24 hours') as runs_24h,
      (select count(*) from crawl_runs where not ok and created_at > now() - interval '24 hours') as errors_24h,
      (select count(*) from url_queue where status in ('pending','done','error') and attempts < 5 and next_fetch_at < now() - interval '6 hours') as overdue_pages,
      (select count(*) from url_queue where attempts >= 5 or (status = 'processing' and locked_at < now() - interval '30 minutes')) as stuck_pages,
      (select count(*) from (select distinct on (url) url, detail->>'skip_reason' sr from crawl_runs order by url, id desc) x where x.sr = 'daily_budget') as deferred_pages,
      (select count(*) from url_queue where last_fetched_at is null) as never_fetched_pages,
      llm_tokens_today() as tokens_today,
      (select count(*) from published_benefits) as published,
      (select count(*) from benefit_versions where status = 'NEEDS_REVIEW') as waiting_verification,
      -- 마지막 LLM 시도(성공 = usage 있음, 결제 문제 = llm_billing)가 결제 문제인가
      coalesce((select c.detail->>'skip_reason' = 'llm_billing' from crawl_runs c
                 where c.detail->>'skip_reason' = 'llm_billing' or (c.detail ? 'usage' and c.detail->'usage' <> 'null'::jsonb)
                 order by c.id desc limit 1), false) as llm_billing
  )
  select to_jsonb(h) || jsonb_build_object('checked_at', now(),
           'status', case when h.stuck_pages > 0 or h.overdue_pages > 0 or h.llm_billing then 'warn' else 'ok' end)
    from h;
$$;

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
