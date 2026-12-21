-- 036: 상품 상세(번들 짝 제품 수집, source lge_pdp)를 매일 다시 읽는다 (12/02, 멱등)
--  주 1회(6일)였을 때 LGE.COM 에서 번들이 끝나도 최대 8일 동안 번들 짝이 내보내졌다 (T876MQQ041 + 김치냉장고 5쌍).
--  LLM 없이 규칙으로만 읽는 페이지라 비용은 렌더뿐. 내보내기 기간도 8일 → 2일로 줄였다 (build.mjs).
set search_path = lgb, public;

update sources set cadence = 'DAILY' where id = 'lge_pdp' and cadence <> 'DAILY';
-- 이미 6일 뒤로 잡힌 다음 수집 시각을 20시간 안으로 당긴다 (한꺼번에 몰리지 않게 고르게 흩음)
update url_queue set next_fetch_at = now() + random() * interval '20 hours'
 where source_id = 'lge_pdp' and status <> 'GONE' and next_fetch_at > now() + interval '20 hours';
