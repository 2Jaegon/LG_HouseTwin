-- 2026-11-23 홍보 카드만 있는 혜택의 상세 링크(LG 사이트 안)를 수집 대기열에 넣는다 (멱등)
-- 추출 결과에 detail_links: [url, ...] 가 오면 현재 페이지와 같은 출처(source_id)로 enqueue_urls.
set search_path = lgb, public;

create or replace function apply_page_result(p jsonb)
returns table(version_id bigint, program_id text, title text, decision text, reason text, review_token uuid, diff jsonb)
language plpgsql as $$
declare n_products int := 0; n_backfill int := 0; n_targets int := 0;
begin
  if p ? 'products' then n_products := upsert_page_products(p->>'url', p->'products'); end if;
  if p ? 'backfill' then n_backfill := apply_backfill(p->'backfill'); end if;
  if p ? 'targets' then n_targets := apply_targets(p->'targets'); end if;
  -- 홍보 카드의 LG 사이트 안 상세 링크는 같은 출처로 수집 대기열에 넣는다 (상세 조건까지 수집)
  if jsonb_array_length(coalesce(p->'detail_links', '[]'::jsonb)) > 0 then
    perform enqueue_urls((select jsonb_agg(jsonb_build_object('url', l, 'source_id', (select source_id from url_queue where url = p->>'url')))
                            from jsonb_array_elements_text(p->'detail_links') l));
  end if;
  insert into crawl_runs (workflow, url, ok, null_ratio, detail)
  values ('extract', p->>'url', p->>'action' not in ('fail', 'retry'), nullif(p->>'null_ratio','')::numeric,
          jsonb_build_object('action', p->>'action', 'error', p->>'error', 'page_status', p->>'page_status',
                             'items', jsonb_array_length(coalesce(p->'items','[]'::jsonb)), 'usage', p->'usage',
                             'skip_reason', p->>'skip_reason', 'input_chars', p->'input_chars',
                             'products', n_products, 'backfill', n_backfill, 'targets', n_targets,
                             'detail_links', jsonb_array_length(coalesce(p->'detail_links', '[]'::jsonb))));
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
