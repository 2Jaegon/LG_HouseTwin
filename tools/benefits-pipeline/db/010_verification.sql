-- 2026-11-23 엄격 검증: 검증된 혜택만 노출 (멱등)
-- apply_verification([{program_id, verification:{verified, checks, ...}}])
--   각 혜택의 최신 버전에 검증 결과를 저장하고
--   · 통과 + 검증 대기(NEEDS_REVIEW/PENDING) → 자동 게시(ACTIVE/AUTO), 같은 혜택의 이전 게시 버전은 대체
--   · 실패 + 자동 게시(ACTIVE/AUTO) → 검증 대기로 내림 (사람이 승인한 APPROVED 는 건드리지 않음)
set search_path = lgb, public;

create or replace function apply_verification(p jsonb) returns int
language plpgsql as $$
declare x record; v benefit_versions%rowtype; n int := 0; ok boolean; why text;
begin
  for x in select e->>'program_id' as program_id, e->'verification' as ver from jsonb_array_elements(coalesce(p, '[]'::jsonb)) e loop
    select * into v from benefit_versions b where b.program_id = x.program_id and b.status <> 'REJECTED'
     order by b.created_at desc, b.id desc limit 1 for update;
    if not found or x.ver is null then continue; end if;
    ok := coalesce((x.ver->>'verified')::boolean, false);
    select string_agg((c->>'name') || coalesce('(' || (c->>'detail') || ')', ''), ' · ') into why
      from jsonb_array_elements(coalesce(x.ver->'checks', '[]'::jsonb)) c where not coalesce((c->>'ok')::boolean, false);
    update benefit_versions set payload = payload || jsonb_build_object('verification', x.ver) where id = v.id;
    if ok and v.review_status = 'PENDING' and v.status = 'NEEDS_REVIEW' then
      update benefit_versions set review_status = 'AUTO', status = 'ACTIVE', review_reason = '검증 통과: 자동 게시' where id = v.id;
      update benefit_versions set status = 'EXPIRED' where program_id = v.program_id and id <> v.id and status in ('ACTIVE','EXPIRING_SOON');
      n := n + 1;
    elsif not ok and v.review_status = 'AUTO' and v.status in ('ACTIVE','EXPIRING_SOON') then
      update benefit_versions set review_status = 'PENDING', status = 'NEEDS_REVIEW', review_reason = '검증 대기: ' || coalesce(why, '') where id = v.id;
      n := n + 1;
    elsif not ok and v.status = 'NEEDS_REVIEW' then
      update benefit_versions set review_reason = '검증 대기: ' || coalesce(why, '') where id = v.id;
    end if;
  end loop;
  return n;
end $$;

create or replace function apply_page_result(p jsonb)
returns table(version_id bigint, program_id text, title text, decision text, reason text, review_token uuid, diff jsonb)
language plpgsql as $$
declare n_products int := 0; n_backfill int := 0; n_targets int := 0; n_verified int := 0;
begin
  if p ? 'products' then n_products := upsert_page_products(p->>'url', p->'products'); end if;
  if p ? 'backfill' then n_backfill := apply_backfill(p->'backfill'); end if;
  if p ? 'targets' then n_targets := apply_targets(p->'targets'); end if;
  if jsonb_array_length(coalesce(p->'detail_links', '[]'::jsonb)) > 0 then
    perform enqueue_urls((select jsonb_agg(jsonb_build_object('url', l, 'source_id', (select source_id from url_queue where url = p->>'url')))
                            from jsonb_array_elements_text(p->'detail_links') l));
  end if;
  -- 기존 혜택 재검증 (새로 추출된 혜택은 save_extraction 에서 결정)
  if p ? 'verify' then n_verified := apply_verification(p->'verify'); end if;
  insert into crawl_runs (workflow, url, ok, null_ratio, detail)
  values ('extract', p->>'url', p->>'action' not in ('fail', 'retry'), nullif(p->>'null_ratio','')::numeric,
          jsonb_build_object('action', p->>'action', 'error', p->>'error', 'page_status', p->>'page_status',
                             'items', jsonb_array_length(coalesce(p->'items','[]'::jsonb)), 'usage', p->'usage',
                             'skip_reason', p->>'skip_reason', 'input_chars', p->'input_chars',
                             'products', n_products, 'backfill', n_backfill, 'targets', n_targets,
                             'detail_links', jsonb_array_length(coalesce(p->'detail_links', '[]'::jsonb)), 'verify_changed', n_verified));
  if p->>'action' = 'touch' then
    perform touch_url(p->>'url', p->>'content_hash', p->>'facts_hash');
  elsif p->>'action' = 'defer' then
    perform defer_url(p->>'url');
  elsif p->>'action' = 'retry' then
    perform retry_url(p->>'url', p->>'error');
  elsif p->>'action' = 'fail' then
    perform fail_url(p->>'url', coalesce(p->>'error', 'unknown'));
  else
    return query select * from save_extraction(p);
  end if;
end $$;

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
