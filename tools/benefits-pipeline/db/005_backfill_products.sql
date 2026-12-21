-- 2026-11-23 대상 가전 규칙 추정값 채우기 (멱등)
-- 추출 결과에 backfill: [{program_id, eligible_products, eligible_products_note, eligible_products_source}] 가 오면
-- 그 혜택의 최신 버전 중 대상 가전이 비어 있는 것에만 넣는다 (LLM 이 채운 값은 덮어쓰지 않음).
set search_path = lgb, public;

create or replace function apply_backfill(p jsonb) returns int
language plpgsql as $$
declare n int;
begin
  with b as (select * from jsonb_to_recordset(coalesce(p, '[]'::jsonb))
               as x(program_id text, eligible_products jsonb, eligible_products_note text, eligible_products_source text)),
  latest as (select distinct on (v.program_id) v.id, v.program_id from benefit_versions v
              where v.program_id in (select program_id from b) and v.status <> 'REJECTED'
              order by v.program_id, v.created_at desc, v.id desc)
  update benefit_versions v
     set payload = v.payload || jsonb_build_object('eligible_products', b.eligible_products,
                                                   'eligible_products_note', b.eligible_products_note,
                                                   'eligible_products_source', b.eligible_products_source)
    from latest l join b on b.program_id = l.program_id
   where v.id = l.id and jsonb_array_length(coalesce(v.payload->'eligible_products', '[]'::jsonb)) = 0;
  get diagnostics n = row_count;
  return n;
end $$;

create or replace function apply_page_result(p jsonb)
returns table(version_id bigint, program_id text, title text, decision text, reason text, review_token uuid, diff jsonb)
language plpgsql as $$
declare n_products int := 0; n_backfill int := 0;
begin
  if p ? 'products' then n_products := upsert_page_products(p->>'url', p->'products'); end if;
  if p ? 'backfill' then n_backfill := apply_backfill(p->'backfill'); end if;
  insert into crawl_runs (workflow, url, ok, null_ratio, detail)
  values ('extract', p->>'url', p->>'action' <> 'fail', nullif(p->>'null_ratio','')::numeric,
          jsonb_build_object('action', p->>'action', 'error', p->>'error', 'page_status', p->>'page_status',
                             'items', jsonb_array_length(coalesce(p->'items','[]'::jsonb)), 'usage', p->'usage',
                             'skip_reason', p->>'skip_reason', 'input_chars', p->'input_chars',
                             'products', n_products, 'backfill', n_backfill));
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
