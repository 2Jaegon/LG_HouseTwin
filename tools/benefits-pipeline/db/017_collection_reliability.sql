-- 2026-11-24 수집 신뢰성 (멱등)
--  1) 분류 제약에 PROMOTION(제휴·회원·이벤트) 추가 — 없으면 새 혜택이 PROMOTION 일 때 그 페이지 저장 전체가 실패했다
--  2) 프로그램 분류를 최신 버전의 분류로 맞춘다 (외부에서 읽는 분류가 버전과 어긋나지 않게)
--  3) 게시 뷰는 원문 확인 시각이 신선한 것만 (상시 24시간, 종료일 있음 48시간) — 수집이 멈춰도 오래된 값이 나가지 않게
--  4) 만료 처리: 종료일 있는 혜택도 48시간 넘게 원문 재확인이 없으면 내리고, 게시 중인 페이지는 20시간 안에 다시 수집
--  5) 대기열: 같은 시각이면 게시 혜택이 있는 페이지 먼저 (LLM 하루 예산이 그 페이지 변경에 먼저 쓰이게)
--  6) 수집 상태 요약 collection_health() — Slack 없이 현황 페이지·외부 API 에서 확인
set search_path = lgb, public;

-- ---------------------------------------------------------------- 1) 분류 제약
alter table benefit_programs drop constraint if exists benefit_programs_category_check;
alter table benefit_programs add constraint benefit_programs_category_check
  check (category = any (array['BUNDLE','SINGLE','SUBSCRIPTION','PAYMENT','SPECIAL_GOV','USAGE_REWARD','PROMOTION']));

-- ---------------------------------------------------------------- 2) 프로그램 분류 = 최신 버전 분류
create or replace function sync_program_category() returns trigger
language plpgsql as $$
begin
  if new.payload->>'category' = any (array['BUNDLE','SINGLE','SUBSCRIPTION','PAYMENT','SPECIAL_GOV','USAGE_REWARD','PROMOTION'])
     and new.id = (select b.id from benefit_versions b where b.program_id = new.program_id order by b.created_at desc, b.id desc limit 1) then
    update benefit_programs set category = new.payload->>'category'
     where id = new.program_id and category is distinct from new.payload->>'category';
  end if;
  return new;
end $$;
drop trigger if exists benefit_versions_category on benefit_versions;
create trigger benefit_versions_category after insert or update of payload on benefit_versions
  for each row execute function sync_program_category();

update benefit_programs p set category = lv.cat
  from (select distinct on (program_id) program_id, payload->>'category' cat from benefit_versions order by program_id, created_at desc, id desc) lv
 where lv.program_id = p.id and lv.cat = any (array['BUNDLE','SINGLE','SUBSCRIPTION','PAYMENT','SPECIAL_GOV','USAGE_REWARD','PROMOTION'])
   and p.category is distinct from lv.cat;

-- 잘못된 시각 문자열 하나가 뷰 전체를 깨지 않게
create or replace function try_ts(s text) returns timestamptz
language plpgsql immutable as $$
begin
  return nullif(s, '')::timestamptz;
exception when others then
  return null;
end $$;

-- ---------------------------------------------------------------- 3) 게시 뷰 (외부 제공 기준)
create or replace view published_benefits as
  select distinct on (v.program_id) v.id as version_id, v.program_id,
         coalesce(nullif(v.payload->>'category', ''), p.category) as category,
         p.acquisition_type, v.valid_from, v.valid_until, v.status, v.payload, v.rules, v.trust, v.last_verified_at, p.source_url,
         try_ts(v.payload->'verification'->>'seen_at') as seen_at
    from benefit_versions v join benefit_programs p on p.id = v.program_id
   where v.status in ('ACTIVE','EXPIRING_SOON') and v.review_status in ('APPROVED','AUTO')
     and (v.valid_until is null or v.valid_until >= (now() at time zone 'Asia/Seoul')::date)
     and try_ts(v.payload->'verification'->>'seen_at') >= now() - case when v.valid_until is null then interval '24 hours' else interval '48 hours' end
   order by v.program_id, v.created_at desc, v.id desc;

-- ---------------------------------------------------------------- 4) 만료 처리 + 게시 페이지 재수집
create or replace function sweep_expiry()
returns table(expired int, expiring_soon int)
language plpgsql as $$
declare today date := (now() at time zone 'Asia/Seoul')::date; e int; s int;
begin
  update benefit_versions set status = 'EXPIRED'
   where status in ('ACTIVE','EXPIRING_SOON') and valid_until < today;
  get diagnostics e = row_count;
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
  -- 게시 중이거나 '원문 일치' 실패로 내린(아직 기간 안) 혜택이 있는 페이지는 20시간 안에 다시 수집
  update url_queue q set next_fetch_at = coalesce(q.last_fetched_at, now()) + interval '20 hours'
   where q.next_fetch_at > coalesce(q.last_fetched_at, now()) + interval '20 hours'
     and q.url in (select bp.source_url from benefit_versions v join benefit_programs bp on bp.id = v.program_id
                    where (v.status in ('ACTIVE','EXPIRING_SOON') and v.review_status in ('AUTO','APPROVED'))
                       or (v.status = 'NEEDS_REVIEW' and v.review_reason like '%원문 일치%' and (v.valid_until is null or v.valid_until >= today)));
  return query select e, s;
end $$;

-- ---------------------------------------------------------------- 5) 대기열: 게시 혜택이 있는 페이지 먼저
create or replace function claim_queue(p_limit int default 5)
returns table(url text, source_id text, prev_hash text, prev_facts text, last_extracted_at timestamptz, existing jsonb)
language plpgsql as $$
begin
  return query
  with picked as (
    select q.url from url_queue q
     where (q.status in ('pending','done','error') and q.next_fetch_at <= now() and q.attempts < 5)
        or (q.status = 'processing' and q.locked_at < now() - interval '30 minutes')
     order by (not exists (select 1 from benefit_programs bp join benefit_versions v on v.program_id = bp.id
                            where bp.source_url = q.url and v.status in ('ACTIVE','EXPIRING_SOON') and v.review_status in ('AUTO','APPROVED'))),
              q.priority, q.next_fetch_at
     limit p_limit
     for update skip locked
  ), upd as (
    update url_queue q set status = 'processing', locked_at = now()
      from picked where q.url = picked.url
    returning q.url, q.source_id, q.content_hash, q.facts_hash, q.last_extracted_at
  )
  select upd.url, upd.source_id, upd.content_hash, upd.facts_hash, upd.last_extracted_at,
         coalesce((
           select jsonb_agg(jsonb_build_object('program_id', p.id, 'title', p.title, 'payload', lv.payload, 'rules', lv.rules,
                                               'status', lv.status, 'evidence', lv.evidence))
             from benefit_programs p
             left join lateral (
               select v.payload, v.rules, v.status, v.evidence from benefit_versions v
                where v.program_id = p.id and v.status <> 'REJECTED'
                order by v.created_at desc, v.id desc limit 1) lv on true
            where p.source_url = upd.url), '[]'::jsonb)
    from upd;
end $$;

-- ---------------------------------------------------------------- 6) 수집 상태 요약
create index if not exists crawl_runs_url on crawl_runs (url, id desc);
create index if not exists crawl_runs_created on crawl_runs (created_at);

create or replace function collection_health() returns jsonb
language sql stable as $$
  with h as (
    select
      (select max(created_at) from crawl_runs where ok) as last_success_at,
      (select count(*) from crawl_runs where created_at > now() - interval '24 hours') as runs_24h,
      (select count(*) from crawl_runs where not ok and created_at > now() - interval '24 hours') as errors_24h,
      -- 실행이 밀림: 수집 시각이 6시간 넘게 지났는데 아직 안 가져감
      (select count(*) from url_queue where status in ('pending','done','error') and attempts < 5 and next_fetch_at < now() - interval '6 hours') as overdue_pages,
      -- 포기됨(5번 실패) 또는 30분 넘게 처리 중에 멈춤
      (select count(*) from url_queue where attempts >= 5 or (status = 'processing' and locked_at < now() - interval '30 minutes')) as stuck_pages,
      -- LLM 하루 예산 때문에 다음 날로 미룬 페이지 (마지막 결과가 미룸)
      (select count(*) from (select distinct on (url) url, detail->>'skip_reason' sr from crawl_runs order by url, id desc) x where x.sr = 'daily_budget') as deferred_pages,
      (select count(*) from url_queue where last_fetched_at is null) as never_fetched_pages,
      llm_tokens_today() as tokens_today,
      (select count(*) from published_benefits) as published,
      (select count(*) from benefit_versions where status = 'NEEDS_REVIEW') as waiting_verification
  )
  select to_jsonb(h) || jsonb_build_object('checked_at', now(),
           -- 대기열이 비면 실행 기록이 안 남으므로 '마지막 성공 시각'으로는 판단하지 않는다. 멈추면 밀린 페이지가 생긴다
           'status', case when h.stuck_pages > 0 or h.overdue_pages > 0 then 'warn' else 'ok' end)
    from h;
$$;

-- 원문 확인 시각이 없거나 오래된 게시 혜택의 페이지는 바로 다시 수집 (새 신선도 기준에 걸리기 전에 원문 재확인)
update url_queue set next_fetch_at = now()
 where next_fetch_at > now() and url in (
   select bp.source_url from benefit_versions v join benefit_programs bp on bp.id = v.program_id
    where v.status in ('ACTIVE','EXPIRING_SOON') and v.review_status in ('AUTO','APPROVED')
      and coalesce(try_ts(v.payload->'verification'->>'seen_at'), '-infinity'::timestamptz) < now() - interval '12 hours');

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
