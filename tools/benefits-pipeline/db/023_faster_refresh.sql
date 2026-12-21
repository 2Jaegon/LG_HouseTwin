-- 2026-11-26 게시 혜택이 있는 페이지는 마지막 렌더부터 6시간 안에 다시 확인 (멱등)
--  019 는 20시간이라 사이트에서 혜택이 바뀌거나 끝나도 고객 데이터에 최대 20시간 늦게 반영됐다.
--  내용이 같으면 LLM 없이 확인 시각만 갱신하므로 비용은 렌더뿐(하루 약 250회 증가). 추출은 3분마다(build.mjs).
set search_path = lgb, public;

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
  -- 게시 중이거나 '원문 일치' 실패로 내린(아직 기간 안) 혜택이 있는 페이지는 마지막 렌더부터 6시간 안에 다시 수집
  update url_queue q set next_fetch_at = r.last_render + interval '6 hours'
    from (select q2.url, greatest(q2.last_fetched_at, (select max(c.created_at) from crawl_runs c where c.url = q2.url)) as last_render
            from url_queue q2) r
   where r.url = q.url
     and q.next_fetch_at > coalesce(r.last_render, now()) + interval '6 hours'
     and q.url in (select bp.source_url from benefit_versions v join benefit_programs bp on bp.id = v.program_id
                    where (v.status in ('ACTIVE','EXPIRING_SOON') and v.review_status in ('AUTO','APPROVED'))
                       or (v.status = 'NEEDS_REVIEW' and v.review_reason like '%원문 일치%' and (v.valid_until is null or v.valid_until >= today)));
  return query select e, s;
end $$;

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
