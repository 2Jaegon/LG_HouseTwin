-- 029: 3단계 위생·만료 정리 및 대기 카운트 정확화 (12/02, 멱등)
--  1) sweep_expiry() 가 종료일이 지난 NEEDS_REVIEW 도 EXPIRED 로 내리고,
--     24/48시간 원문 재확인 만료로 내려간 살아있는 혜택 페이지도 6시간 재수집 대상에 포함
--  2) collection_health().waiting_verification 을 프로그램 최신 버전 기준(distinct on program_id)으로 계산
--  3) 기존 종료일 지난 NEEDS_REVIEW 만료 정리 + 경품/퀴즈 네이버페이 포인트 혜택의 PAYMENT 오분류 복구
set search_path = lgb, public;

create or replace function sweep_expiry() returns table(expired int, expiring_soon int)
language plpgsql as $$
declare today date := (now() at time zone 'Asia/Seoul')::date; e int; s int;
begin
  update benefit_versions set status = 'EXPIRED'
   where status in ('ACTIVE','EXPIRING_SOON') and valid_until < today;
  get diagnostics e = row_count;
  update benefit_versions set status = 'EXPIRED'
   where status = 'NEEDS_REVIEW' and valid_until < today;
  update benefit_versions set status = 'EXPIRING_SOON'
   where status = 'ACTIVE' and valid_until is not null and valid_until <= today + 7;
  get diagnostics s = row_count;
  -- 상시 혜택(종료일 없음): 24시간 안에 원문에서 다시 확인되지 않으면 내린다 (사람이 승인한 APPROVED 는 그대로)
  update benefit_versions set status = 'NEEDS_REVIEW', review_status = 'PENDING',
         review_reason = '검증 대기: 기간(종료일 없음(상시) · 24시간 안에 원문 재확인 안 됨)'
   where status in ('ACTIVE','EXPIRING_SOON') and review_status = 'AUTO' and valid_until is null
     and coalesce(try_ts(payload->'verification'->>'seen_at'), '-infinity'::timestamptz) < now() - interval '24 hours';
  -- 종료일 있는 혜택: 48시간 안에 원문에서 다시 확인되지 않으면 내린다 (조기 종료·금액 변경을 놓치지 않게)
  update benefit_versions set status = 'NEEDS_REVIEW', review_status = 'PENDING',
         review_reason = '검증 대기: 원문 확인(종료일 있음 · 48시간 안에 원문 재확인 안 됨)'
   where status in ('ACTIVE','EXPIRING_SOON') and review_status = 'AUTO' and valid_until is not null
     and coalesce(try_ts(payload->'verification'->>'seen_at'), '-infinity'::timestamptz) < now() - interval '48 hours';
  -- 게시 중이거나 '원문 일치'·'재확인 안 됨' 으로 내린(아직 기간 안) 혜택이 있는 페이지는 마지막 렌더부터 6시간 안에 다시 수집
  update url_queue q set next_fetch_at = r.last_render + interval '6 hours'
    from (select q2.url, greatest(q2.last_fetched_at, (select max(c.created_at) from crawl_runs c where c.url = q2.url)) as last_render
            from url_queue q2) r
   where r.url = q.url
     and q.next_fetch_at > coalesce(r.last_render, now()) + interval '6 hours'
     and q.url in (select bp.source_url from benefit_versions v join benefit_programs bp on bp.id = v.program_id
                    where (v.status in ('ACTIVE','EXPIRING_SOON') and v.review_status in ('AUTO','APPROVED'))
                       or (v.status = 'NEEDS_REVIEW' and (v.review_reason like '%원문 일치%' or v.review_reason like '%원문 재확인 안 됨%')
                           and (v.valid_until is null or v.valid_until >= today)));
  -- (026) 월·반월 출처(카드·결제·구독·안내 페이지)는 매월 1일 02시(KST) 뒤 한 번 다시 읽는다.
  update url_queue q set next_fetch_at = now()
    from sources src
   where src.url = q.url and src.cadence in ('SEMIMONTHLY', 'MONTHLY') and q.status <> 'gone'
     and q.next_fetch_at > now()
     and now() >= (date_trunc('month', now() at time zone 'Asia/Seoul') + interval '2 hours') at time zone 'Asia/Seoul'
     and coalesce(q.last_fetched_at, '-infinity'::timestamptz) < (date_trunc('month', now() at time zone 'Asia/Seoul') + interval '2 hours') at time zone 'Asia/Seoul';
  return query select e, s;
end $$;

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
      (select count(*) from (select distinct on (program_id) status from benefit_versions where status <> 'REJECTED' order by program_id, created_at desc, id desc) lv where lv.status = 'NEEDS_REVIEW') as waiting_verification,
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

-- 기존 종료일 지난 NEEDS_REVIEW 만료 정리
update benefit_versions
   set status = 'EXPIRED'
 where status = 'NEEDS_REVIEW'
   and valid_until < (now() at time zone 'Asia/Seoul')::date;

-- 경품/퀴즈 포인트 이벤트가 결제(PAYMENT)로 잘못 분류되어 '카드 혜택 항목 없음' 에 걸린 건을 PROMOTION 으로 복구
update benefit_versions
   set payload = jsonb_set(payload, '{category}', '"PROMOTION"')
 where status = 'NEEDS_REVIEW'
   and payload->>'category' = 'PAYMENT'
   and jsonb_array_length(coalesce(rules->'card_offers', '[]'::jsonb)) = 0
   and (
     (payload->>'title') ~* 'QUIZ|퀴즈|응모|추첨|리뷰|후기|설문'
     or ((payload->>'title') like '%포인트%' and (payload->>'title') not like '%결제%')
   );

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
