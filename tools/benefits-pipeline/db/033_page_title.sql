-- 033: 페이지 제목(기획전·이벤트 이름) 저장 (12/02, 멱등)
--  시트·API 에서 혜택이 어느 기획전에서 나왔는지 URL 대신 이름으로 보이게 한다 ('LG 모니터 통합 기획전').
--  렌더 결과의 페이지 제목에서 ' | 혜택/이벤트 | LG전자' 꼬리를 뗀 값(pageTitleOf)을 Apply result 가 넘긴다.
set search_path = lgb, public;

alter table url_queue add column if not exists page_title text;

-- Apply result 가 apply_page_result 에 넘기기 전에 부른다: 결과에 제목이 있으면 저장하고 그대로 돌려준다
create or replace function with_page_title(p jsonb) returns jsonb
language plpgsql as $$
begin
  if coalesce(p->>'page_title', '') <> '' then
    update url_queue set page_title = p->>'page_title' where url = p->>'url';
  end if;
  return p;
end $$;
