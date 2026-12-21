-- 2026-11-23 페이지 '대상 제품' 안내 칸 원문·모델 계열 저장 (멱등)
-- 추출 결과에 targets: [{program_id, target_text[], target_heading, target_families[], target_models[], target_products[]}] 가 오면
-- 그 혜택의 최신 버전 payload 에 넣는다 (페이지 원문 기준이라 매번 최신으로 덮어씀).
set search_path = lgb, public;

create or replace function apply_targets(p jsonb) returns int
language plpgsql as $$
declare n int;
begin
  with t as (select x->>'program_id' as program_id, x - 'program_id' as patch from jsonb_array_elements(coalesce(p, '[]'::jsonb)) x),
  latest as (select distinct on (v.program_id) v.id, v.program_id from benefit_versions v
              where v.program_id in (select program_id from t) and v.status <> 'REJECTED'
              order by v.program_id, v.created_at desc, v.id desc)
  update benefit_versions v set payload = v.payload || t.patch
    from latest l join t on t.program_id = l.program_id
   where v.id = l.id;
  get diagnostics n = row_count;
  return n;
end $$;

create or replace function apply_page_result(p jsonb)
returns table(version_id bigint, program_id text, title text, decision text, reason text, review_token uuid, diff jsonb)
language plpgsql as $$
declare n_products int := 0; n_backfill int := 0; n_targets int := 0;
begin
  if p ? 'products' then n_products := upsert_page_products(p->>'url', p->'products'); end if;
  if p ? 'backfill' then n_backfill := apply_backfill(p->'backfill'); end if;
  if p ? 'targets' then n_targets := apply_targets(p->'targets'); end if;
  insert into crawl_runs (workflow, url, ok, null_ratio, detail)
  values ('extract', p->>'url', p->>'action' <> 'fail', nullif(p->>'null_ratio','')::numeric,
          jsonb_build_object('action', p->>'action', 'error', p->>'error', 'page_status', p->>'page_status',
                             'items', jsonb_array_length(coalesce(p->'items','[]'::jsonb)), 'usage', p->'usage',
                             'skip_reason', p->>'skip_reason', 'input_chars', p->'input_chars',
                             'products', n_products, 'backfill', n_backfill, 'targets', n_targets));
  if p->>'action' = 'touch' then
    perform touch_url(p->>'url', p->>'content_hash', p->>'facts_hash');
  elsif p->>'action' = 'defer' then
    perform defer_url(p->>'url');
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
