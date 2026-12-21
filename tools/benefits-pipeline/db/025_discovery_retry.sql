-- 025: 발견이 실패한 허브만 15분마다 다시 시도한다 (멱등)
--  11/26 13:11 렌더 서버(browserless)가 몇 분 멈춘 사이 발견이 돌아 허브 5곳이 모두 실패했고,
--  다음 발견(19시)까지 6시간 동안 새 혜택 페이지를 못 찾았다.
--  재시도 대상: 가장 최근 발견 기록의 failed·empty_hubs 허브. 마지막 정규 발견 뒤 재시도가 3번이면 멈춘다
--  (구조가 바뀐 허브에 렌더를 낭비하지 않게 — 그때는 수집 상태 '확인 필요'로 사람이 본다).
--  재시도 기록은 log_discovery 에 detail.retry = true 로 남는다 (build.mjs '발견 재시도 15분마다').
set search_path = lgb, public;

create or replace function retry_hubs() returns setof sources
language sql stable as $$
  with last as (
    select id, ok, detail from crawl_runs where workflow = 'discover' order by id desc limit 1
  ), tries as (
    select count(*) n from crawl_runs
     where workflow = 'discover' and coalesce((detail->>'retry')::boolean, false)
       and id > coalesce((select max(id) from crawl_runs where workflow = 'discover' and not coalesce((detail->>'retry')::boolean, false)), 0)
  ), names as (
    select split_part(f, ':', 1) as id from last, jsonb_array_elements_text(coalesce(last.detail->'failed', '[]'::jsonb)) f
    union
    select e from last, jsonb_array_elements_text(coalesce(last.detail->'empty_hubs', '[]'::jsonb)) e
  )
  select s.* from sources s
   where s.active and s.kind in ('HUB','NEWS')
     and s.id in (select id from names)
     and not (select ok from last)
     and (select n from tries) < 3;
$$;
