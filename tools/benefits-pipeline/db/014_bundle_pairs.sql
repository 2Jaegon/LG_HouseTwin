-- 2026-11-24 LGE.COM 번들(짝 제품) 할인 — 상품 상세 '지금 같이 구매하면, 추가 번들할인 받는 제품' 원문 (멱등)
--  · bundle_pairs: 본품 + 짝 제품 + 각자의 번들 할인 금액 + 원문 줄
--  · 기획전 상품 정보에 번들 할인이 있는 모델의 상세 페이지를 주 1회 수집(source lge_pdp, LLM 없음)
--  · apply_page_result: 상품 목록 저장 때 상세 페이지 등록, 상세 페이지 결과의 bundle_pairs 저장(페이지 단위로 교체)
set search_path = lgb, public;

create table if not exists bundle_pairs (
  main_model       text not null,
  partner_model    text not null,
  main_name        text,
  partner_name     text,
  main_discount    int not null,
  partner_discount int not null,
  partner_price    int,
  main_quote       text not null,
  partner_quote    text not null,
  url              text not null,
  seen_at          timestamptz not null default now(),
  primary key (main_model, partner_model)
);
create index if not exists bundle_pairs_url on bundle_pairs (url);

insert into sources (id, url, kind, group_name, fetch_strategy, cadence, note)
values ('lge_pdp', 'https://www.lge.co.kr/#product-detail-bundles', 'DETAIL', 'LGECOM_PDP', 'RENDER', 'WEEKLY',
        '상품 상세의 번들 짝 제품 (번들 할인이 있는 모델만, 규칙으로 읽음)')
on conflict (id) do nothing;

create or replace function save_bundle_pairs(p_url text, p jsonb) returns int
language plpgsql as $$
declare n int;
begin
  delete from bundle_pairs where url = p_url;
  insert into bundle_pairs (main_model, partner_model, main_name, partner_name, main_discount, partner_discount, partner_price, main_quote, partner_quote, url, seen_at)
  select upper(x->>'main_model'), upper(x->>'partner_model'), x->>'main_name', x->>'partner_name', (x->>'main_discount')::int, (x->>'partner_discount')::int,
         nullif(x->>'partner_price','')::int, x->>'main_quote', x->>'partner_quote', p_url, now()
    from jsonb_array_elements(coalesce(p, '[]'::jsonb)) x
   where x->>'main_model' is not null and x->>'partner_model' is not null
  on conflict (main_model, partner_model) do update set
    main_name = excluded.main_name, partner_name = excluded.partner_name, main_discount = excluded.main_discount,
    partner_discount = excluded.partner_discount, partner_price = excluded.partner_price, main_quote = excluded.main_quote,
    partner_quote = excluded.partner_quote, url = excluded.url, seen_at = now();
  get diagnostics n = row_count;
  return n;
end $$;

-- 번들 할인이 표시된 모델의 상세 페이지를 대기열에 (이미 있으면 그대로)
create or replace function enqueue_bundle_pdps() returns int
language plpgsql as $$
declare n int;
begin
  insert into url_queue (url, source_id)
  select distinct 'https://www.lge.co.kr' || (flags->>'url'), 'lge_pdp'
    from page_products
   where coalesce(bundle_discount_amount, 0) > 0 and flags->>'url' like '/%'
  on conflict (url) do nothing;
  get diagnostics n = row_count;
  return n;
end $$;

create or replace function apply_page_result(p jsonb)
returns table(version_id bigint, program_id text, title text, decision text, reason text, review_token uuid, diff jsonb)
language plpgsql as $$
declare n_products int := 0; n_backfill int := 0; n_targets int := 0; n_verified int := 0; n_rule int := 0; n_pdp int := 0; n_pairs int := null;
begin
  if p ? 'products' then
    n_products := upsert_page_products(p->>'url', p->'products');
    n_pdp := enqueue_bundle_pdps();
  end if;
  if p ? 'bundle_pairs' then n_pairs := save_bundle_pairs(p->>'url', p->'bundle_pairs'); end if;
  if p ? 'backfill' then n_backfill := apply_backfill(p->'backfill'); end if;
  if p ? 'targets' then n_targets := apply_targets(p->'targets'); end if;
  if jsonb_array_length(coalesce(p->'detail_links', '[]'::jsonb)) > 0 then
    perform enqueue_urls((select jsonb_agg(jsonb_build_object('url', l, 'source_id', (select source_id from url_queue where url = p->>'url')))
                            from jsonb_array_elements_text(p->'detail_links') l));
  end if;
  -- 규칙 항목(카드·간편결제)은 LLM 결과와 관계없이 먼저 저장, 그다음 재검증(원문 확인 시각 갱신 포함)
  if jsonb_array_length(coalesce(p->'rule_items', '[]'::jsonb)) > 0 then
    n_rule := save_rule_items(p->>'url', p->>'trust', p->>'content_hash', p->'rule_items');
  end if;
  if p ? 'verify' then n_verified := apply_verification(p->'verify'); end if;
  insert into crawl_runs (workflow, url, ok, null_ratio, detail)
  values ('extract', p->>'url', p->>'action' not in ('fail', 'retry'), nullif(p->>'null_ratio','')::numeric,
          jsonb_build_object('action', p->>'action', 'error', p->>'error', 'page_status', p->>'page_status',
                             'items', jsonb_array_length(coalesce(p->'items','[]'::jsonb)), 'usage', p->'usage',
                             'skip_reason', p->>'skip_reason', 'input_chars', p->'input_chars',
                             'products', n_products, 'backfill', n_backfill, 'targets', n_targets,
                             'detail_links', jsonb_array_length(coalesce(p->'detail_links', '[]'::jsonb)), 'verify_changed', n_verified,
                             'rule_items', jsonb_array_length(coalesce(p->'rule_items', '[]'::jsonb)), 'rule_saved', n_rule,
                             'pdp_queued', n_pdp, 'bundle_pairs', n_pairs));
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
  -- 종료일 없는 게시 혜택이 있는 페이지는 24시간 규칙에 걸리기 전에 다시 수집
  if p->>'action' <> 'fail' and exists (
       select 1 from benefit_versions v join benefit_programs bp on bp.id = v.program_id
        where bp.source_url = p->>'url' and v.valid_until is null and v.status in ('ACTIVE','EXPIRING_SOON') and v.review_status = 'AUTO') then
    update url_queue set next_fetch_at = least(next_fetch_at, now() + interval '20 hours') where url = p->>'url';
  end if;
end $$;

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
