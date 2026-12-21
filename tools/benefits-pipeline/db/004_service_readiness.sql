-- 2026-11-23 서비스 준비 개선 (멱등)
--  1) 같은 혜택의 예전 검토 대기 버전은 새 버전이 들어오면 자동 정리, 일괄 검토 함수
--  2) 기획전 상품 목록(모델·가격·혜택가)을 규칙으로 저장하는 page_products
--  6) 마지막 LLM 추출 시각(주 1회 강제 재추출용)
--  8) URL 종류별 수집 우선순위
set search_path = lgb, public;

-- ---------------------------------------------------------------- 2) 상품 목록
create table if not exists page_products (
  url                   text not null,
  model_code            text not null,
  display_name          text,
  category              text,
  sub_category          text,
  product               text,          -- 가전 종류 코드 (REFRIGERATOR 등, 규칙으로 분류)
  model_status          text,
  original_price        int,
  selling_price         int,
  coupon_amount         int,
  bundle_discount_amount int,
  card_name             text,
  card_rate             numeric,
  card_discount_amount  int,
  last_benefit_price    int,           -- LGE.COM 이 보여 주는 최대 혜택가
  flags                 jsonb not null default '{}'::jsonb,
  seen_at               timestamptz not null default now(),
  primary key (url, model_code)
);
create index if not exists page_products_model on page_products (model_code);

-- 한 페이지의 상품 목록을 통째로 바꾼다 (그 페이지에서 사라진 모델은 지움)
create or replace function upsert_page_products(p_url text, p jsonb) returns int
language plpgsql as $$
declare n int;
begin
  if p is null or jsonb_typeof(p) <> 'array' or jsonb_array_length(p) = 0 then return 0; end if;
  delete from page_products where url = p_url
     and model_code not in (select x->>'model_code' from jsonb_array_elements(p) x);
  insert into page_products (url, model_code, display_name, category, sub_category, product, model_status, original_price,
                             selling_price, coupon_amount, bundle_discount_amount, card_name, card_rate, card_discount_amount,
                             last_benefit_price, flags, seen_at)
  select p_url, x->>'model_code', x->>'display_name', x->>'category', x->>'sub_category', x->>'product', x->>'model_status',
         nullif(x->>'original_price','')::int, nullif(x->>'selling_price','')::int, nullif(x->>'coupon_amount','')::int,
         nullif(x->>'bundle_discount_amount','')::int, x->>'card_name', nullif(x->>'card_rate','')::numeric,
         nullif(x->>'card_discount_amount','')::int, nullif(x->>'last_benefit_price','')::int, coalesce(x->'flags','{}'::jsonb), now()
    from jsonb_array_elements(p) x
   where coalesce(x->>'model_code','') <> ''
  on conflict (url, model_code) do update set
    display_name = excluded.display_name, category = excluded.category, sub_category = excluded.sub_category,
    product = excluded.product, model_status = excluded.model_status, original_price = excluded.original_price,
    selling_price = excluded.selling_price, coupon_amount = excluded.coupon_amount,
    bundle_discount_amount = excluded.bundle_discount_amount, card_name = excluded.card_name, card_rate = excluded.card_rate,
    card_discount_amount = excluded.card_discount_amount, last_benefit_price = excluded.last_benefit_price,
    flags = excluded.flags, seen_at = now();
  get diagnostics n = row_count;
  return n;
end $$;

-- 모델별 최신 정보 (여러 기획전에 나오면 가장 최근에 본 것)
create or replace view products_latest as
  select distinct on (model_code) * from page_products order by model_code, seen_at desc;

-- ---------------------------------------------------------------- 6) 마지막 LLM 추출 시각
alter table url_queue add column if not exists last_extracted_at timestamptz;

-- ---------------------------------------------------------------- 8) 우선순위 (작을수록 먼저)
create or replace function url_priority(p_url text, p_source text) returns int
language sql immutable as $$
  select case
    when p_url ~* 'card-discount|paymentDiscount|/card' then 1
    when p_url ~* 'multiple-products|bundle|combo|exhibitions/detail-PE|exhibition/detail' then 2
    when p_url ~* 'benefits|benefit/' then 3
    when p_url ~* 'story/insight' then 5
    when p_url ~* 'livecommerce|liveshow' then 7
    when p_url ~* 'newsroom' then 8
    else 5 end;
$$;
create or replace function url_queue_set_priority() returns trigger
language plpgsql as $$
begin
  if new.priority = 5 then new.priority := url_priority(new.url, new.source_id); end if;
  return new;
end $$;
drop trigger if exists url_queue_priority on url_queue;
create trigger url_queue_priority before insert on url_queue for each row execute function url_queue_set_priority();
update url_queue set priority = url_priority(url, source_id) where priority = 5;

-- ---------------------------------------------------------------- claim_queue: 마지막 추출 시각도 돌려준다
drop function if exists claim_queue(int);
create function claim_queue(p_limit int default 5)
returns table(url text, source_id text, prev_hash text, prev_facts text, last_extracted_at timestamptz, existing jsonb)
language plpgsql as $$
begin
  return query
  with picked as (
    select q.url from url_queue q
     where (q.status in ('pending','done','error') and q.next_fetch_at <= now() and q.attempts < 5)
        or (q.status = 'processing' and q.locked_at < now() - interval '30 minutes')
     order by q.priority, q.next_fetch_at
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

-- ---------------------------------------------------------------- save_extraction: 예전 대기 버전 정리 + 추출 시각
create or replace function save_extraction(p jsonb)
returns table(version_id bigint, program_id text, title text, decision text, reason text, review_token uuid, diff jsonb)
language plpgsql as $$
declare
  it jsonb; v_prev bigint; v_new bigint; v_status text; v_review text; v_url text := p->>'url';
begin
  if p->>'page_status' = 'ENDED' then
    update benefit_versions v set status = 'EXPIRED', last_verified_at = now()
      from benefit_programs bp
     where v.program_id = bp.id and bp.source_url = v_url and v.status in ('ACTIVE','EXPIRING_SOON','NEEDS_REVIEW');
  end if;

  for it in select * from jsonb_array_elements(coalesce(p->'items', '[]'::jsonb)) loop
    insert into benefit_programs (id, source_url, title, category, acquisition_type)
    values (it->>'program_id', v_url, it->>'title', it->>'category', it->>'acquisition_type')
    on conflict (id) do update set title = excluded.title;

    select v.id into v_prev from benefit_versions v
     where v.program_id = it->>'program_id' and v.status <> 'REJECTED'
     order by v.created_at desc, v.id desc limit 1;

    if it->>'decision' = 'UNCHANGED' then
      update benefit_versions set last_verified_at = now() where id = v_prev;
      continue;
    end if;

    v_status := case it->>'decision'
      when 'AUTO' then 'ACTIVE' when 'REVIEW' then 'NEEDS_REVIEW'
      when 'REJECTED' then 'REJECTED' when 'EXPIRED' then 'EXPIRED' end;
    v_review := case it->>'decision' when 'AUTO' then 'AUTO' when 'REJECTED' then 'REJECTED' else 'PENDING' end;

    insert into benefit_versions (program_id, valid_from, valid_until, payload, rules, evidence, trust,
                                  content_hash, status, review_status, review_reason, supersedes_id)
    values (it->>'program_id', nullif(it->>'valid_from','')::date, nullif(it->>'valid_until','')::date,
            it->'payload', coalesce(it->'rules','{}'::jsonb), coalesce(it->'evidence','[]'::jsonb),
            p->>'trust', p->>'content_hash', v_status, v_review, it->>'reason', v_prev)
    returning id into v_new;

    -- 같은 혜택의 예전 검토 대기 버전은 새 버전으로 대체 (검토 목록이 쌓이지 않게)
    update benefit_versions set review_status = 'REJECTED', status = 'REJECTED', review_reason = '새 버전으로 대체'
     where benefit_versions.program_id = it->>'program_id' and id <> v_new and review_status = 'PENDING' and status = 'NEEDS_REVIEW';

    if it->>'decision' = 'AUTO' and v_prev is not null then
      update benefit_versions set status = 'EXPIRED'
       where id = v_prev and status in ('ACTIVE','EXPIRING_SOON');
    end if;

    if it->>'decision' = 'REVIEW' then
      return query select v_new, it->>'program_id', it->>'title', it->>'decision', it->>'reason',
                          (select bv.review_token from benefit_versions bv where bv.id = v_new), it->'diff';
    end if;
  end loop;

  update url_queue set status = 'done', attempts = 0, last_error = null, content_hash = p->>'content_hash',
         facts_hash = coalesce(p->>'facts_hash', facts_hash),
         last_extracted_at = case when p ? 'usage' and p->'usage' <> 'null'::jsonb then now() else last_extracted_at end,
         last_fetched_at = now(), locked_at = null,
         next_fetch_at = case when jsonb_array_length(coalesce(p->'items','[]'::jsonb)) = 0 and coalesce(p->>'page_status','') <> 'ENDED'
                              then now() + interval '14 days' else next_fetch_for(source_id) end
   where url = v_url;
end $$;

-- apply_page_result: 상품 목록은 어떤 결과든(검증만 갱신해도) 저장
create or replace function apply_page_result(p jsonb)
returns table(version_id bigint, program_id text, title text, decision text, reason text, review_token uuid, diff jsonb)
language plpgsql as $$
declare n_products int := 0;
begin
  if p ? 'products' then n_products := upsert_page_products(p->>'url', p->'products'); end if;
  insert into crawl_runs (workflow, url, ok, null_ratio, detail)
  values ('extract', p->>'url', p->>'action' <> 'fail', nullif(p->>'null_ratio','')::numeric,
          jsonb_build_object('action', p->>'action', 'error', p->>'error', 'page_status', p->>'page_status',
                             'items', jsonb_array_length(coalesce(p->'items','[]'::jsonb)), 'usage', p->'usage',
                             'skip_reason', p->>'skip_reason', 'input_chars', p->'input_chars', 'products', n_products));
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

-- ---------------------------------------------------------------- 1) 일괄 검토
create or replace function apply_review_bulk(p jsonb, p_action text)
returns table(id bigint, ok boolean, message text)
language sql as $$
  select x.v, r.ok, r.message
    from jsonb_to_recordset(coalesce(p, '[]'::jsonb)) as x(v bigint, t uuid)
    cross join lateral apply_review(x.v, x.t, p_action) r;
$$;

-- 한 번만: 같은 혜택의 예전 검토 대기 버전 정리 (가장 최근 것만 남김)
update benefit_versions v set review_status = 'REJECTED', status = 'REJECTED', review_reason = '새 버전으로 대체'
 where v.review_status = 'PENDING' and v.status = 'NEEDS_REVIEW'
   and exists (select 1 from benefit_versions n where n.program_id = v.program_id and n.status <> 'REJECTED'
                 and (n.created_at, n.id) > (v.created_at, v.id));

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
