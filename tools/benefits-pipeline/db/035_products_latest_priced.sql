-- 035: 모델별 최신 상품 정보는 '가격이 있는 최근(3일 안) 줄'을 먼저 고른다 (12/02, 멱등)
--  기획전 페이지의 상품 카드는 모델코드만 있고 가격이 없는 경우가 있는데, 이 줄이 가장 최근이면
--  카테고리 목록에서 읽은 판매가·쿠폰·카드·최대혜택가가 시트 상품_카탈로그에서 빈칸이 됐다 (G646GBB021·Z386GBB221).
--  가격 줄이 3일보다 오래됐으면 예전처럼 가장 최근 줄 (옛 가격을 내보내지 않음).
set search_path = lgb, public;

create or replace view products_latest as
  select distinct on (model_code) * from page_products
   order by model_code,
            (selling_price is not null and seen_at > now() - interval '3 days') desc,
            seen_at desc;
