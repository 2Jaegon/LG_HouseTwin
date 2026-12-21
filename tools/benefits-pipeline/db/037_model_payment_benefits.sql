-- 037: 상품 상세 '구매 혜택 안내'의 모델별 결제 혜택 (12/02, 멱등)
--  결제일 할인·제휴카드·무이자·간편결제는 모델마다 다르다 (T876MQQ041 냉장고엔 결제일 7%·현대카드M 특별 캐시백이 있고,
--  22U401A 모니터엔 무이자·간편결제만). 상세 페이지(lge_pdp) 렌더 때 규칙으로 읽어 모델 단위로 저장한다 (LLM 없음).
--  모델은 상세 페이지 주소를 상품 정보(page_products.flags.url)와 맞춰 찾는다 — 맞는 모델이 없으면 저장하지 않음(추측 없음).
--  결과에 payment_benefits 칸이 없으면(구조를 못 읽음) 저장값을 그대로 두고, 빈 목록이면 '표시된 결제 혜택 없음'으로 바꾼다.
set search_path = lgb, public;

create table if not exists model_payment_benefits (
  model_code text primary key,
  url        text not null,
  rows       jsonb not null default '[]'::jsonb,
  seen_at    timestamptz not null default now()
);
create index if not exists model_payment_benefits_seen_idx on model_payment_benefits (seen_at desc);

create or replace function save_payment_benefits(p_url text, p jsonb) returns int
language plpgsql as $$
declare n int;
begin
  insert into model_payment_benefits (model_code, url, rows, seen_at)
  select distinct pp.model_code, p_url, coalesce(p, '[]'::jsonb), now()
    from page_products pp
   where pp.flags->>'url' is not null
     and (pp.flags->>'url' = p_url or 'https://www.lge.co.kr' || (pp.flags->>'url') = p_url)
  on conflict (model_code) do update set url = excluded.url, rows = excluded.rows, seen_at = now();
  get diagnostics n = row_count;
  return n;
end $$;

create or replace function apply_page_result(p jsonb)
returns table(version_id bigint, program_id text, title text, decision text, reason text, review_token uuid, diff jsonb)
language plpgsql as $$
declare n_products int := 0; n_backfill int := 0; n_targets int := 0; n_verified int := 0; n_rule int := 0; n_pdp int := 0; n_pairs int := null; n_pay int := null;
begin
  if p ? 'products' then
    n_products := upsert_page_products(p->>'url', p->'products');
    n_pdp := enqueue_bundle_pdps();
  end if;
  if p ? 'bundle_pairs' then n_pairs := save_bundle_pairs(p->>'url', p->'bundle_pairs'); end if;
  if p ? 'payment_benefits' then n_pay := save_payment_benefits(p->>'url', p->'payment_benefits'); end if;
  if p ? 'backfill' then n_backfill := apply_backfill(p->'backfill'); end if;
  if p ? 'targets' then n_targets := apply_targets(p->'targets'); end if;
  if jsonb_array_length(coalesce(p->'detail_links', '[]'::jsonb)) > 0 then
    perform enqueue_urls((select jsonb_agg(jsonb_build_object('url', l, 'source_id', (select source_id from url_queue where url = p->>'url')))
                            from jsonb_array_elements_text(p->'detail_links') l));
  end if;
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
                             'pdp_queued', n_pdp, 'bundle_pairs', n_pairs, 'payment_models', n_pay, 'extract_version', p->>'extract_version'));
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
    if coalesce(p->>'extract_version', '') <> '' and p ? 'usage' and p->'usage' <> 'null'::jsonb then
      update url_queue set extract_version = p->>'extract_version' where url = p->>'url';
    end if;
  end if;
  if p->>'action' <> 'fail' and exists (
       select 1 from benefit_versions v join benefit_programs bp on bp.id = v.program_id
        where bp.source_url = p->>'url' and v.valid_until is null and v.status in ('ACTIVE','EXPIRING_SOON') and v.review_status = 'AUTO') then
    update url_queue set next_fetch_at = least(next_fetch_at, now() + interval '20 hours') where url = p->>'url';
  end if;
end $$;
