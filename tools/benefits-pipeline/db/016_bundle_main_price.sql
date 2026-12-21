-- 2026-11-24 번들 계산은 상세 페이지에 적힌 번들가(본품·짝 제품)로 한다 (멱등)
--  11/24 장바구니 확인: 같은 두 제품도 어느 상세 페이지에서 담느냐에 따라 번들가가 다르고,
--  기획전 판매가가 상세 페이지 판매가와 달라 '할인액'만 빼면 실제보다 싸게 계산될 수 있었다.
set search_path = lgb, public;

alter table bundle_pairs add column if not exists main_price int;

create or replace function save_bundle_pairs(p_url text, p jsonb) returns int
language plpgsql as $$
declare n int;
begin
  delete from bundle_pairs where url = p_url;
  insert into bundle_pairs (main_model, partner_model, main_name, partner_name, main_price, main_discount, partner_discount, partner_price, main_quote, partner_quote, url, seen_at)
  select upper(x->>'main_model'), upper(x->>'partner_model'), x->>'main_name', x->>'partner_name', nullif(x->>'main_price','')::int,
         (x->>'main_discount')::int, (x->>'partner_discount')::int, nullif(x->>'partner_price','')::int, x->>'main_quote', x->>'partner_quote', p_url, now()
    from jsonb_array_elements(coalesce(p, '[]'::jsonb)) x
   where x->>'main_model' is not null and x->>'partner_model' is not null
  on conflict (main_model, partner_model) do update set
    main_name = excluded.main_name, partner_name = excluded.partner_name, main_price = excluded.main_price, main_discount = excluded.main_discount,
    partner_discount = excluded.partner_discount, partner_price = excluded.partner_price, main_quote = excluded.main_quote,
    partner_quote = excluded.partner_quote, url = excluded.url, seen_at = now();
  get diagnostics n = row_count;
  return n;
end $$;

-- 번들가가 없는 예전 행은 계산에 쓰지 않으므로, 그 상세 페이지를 바로 다시 수집한다
update url_queue set next_fetch_at = now(), priority = 1
 where source_id = 'lge_pdp' and url in (select distinct url from bundle_pairs where main_price is null);

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
