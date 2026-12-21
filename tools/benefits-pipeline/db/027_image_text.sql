-- 027: 이미지 판독문 저장 (11/30, 멱등)
--  글에 금액이 없는 이미지 페이지(베스트샵 이벤트 등)는 두 번 읽는다: ① 이미지로 혜택 추출 ② 이미지 글자를 그대로 옮긴 판독문.
--  이미지에서 읽은 값은 ② 판독문에 같은 인용이 있어야 통과한다. 판독문은 페이지마다 남겨, 이미지가 그대로인 동안
--  다시 읽을 때(LLM 없이) 원문처럼 써서 '원문 일치'·원문 확인 시각을 이어 간다.
set search_path = lgb, public;

alter table url_queue add column if not exists image_text text;
alter table url_queue add column if not exists image_hash text;

-- Apply result 가 apply_page_result 에 넘기기 전에 부른다: 결과에 판독문이 있으면 저장하고 그대로 돌려준다
create or replace function with_image_text(p jsonb) returns jsonb
language plpgsql as $$
begin
  if p ? 'image_hash' then
    update url_queue set image_text = p->>'image_text', image_hash = p->>'image_hash' where url = p->>'url';
  end if;
  return p;
end $$;

-- claim_queue (020 과 같음) + 저장된 판독문·이미지 해시
drop function if exists claim_queue(int);
create function claim_queue(p_limit int default 5)
returns table(url text, source_id text, prev_hash text, prev_facts text, last_extracted_at timestamptz, extract_version text, existing jsonb, image_text text, image_hash text)
language plpgsql as $$
begin
  return query
  with picked as (
    select q.url from url_queue q
     where (q.status in ('pending','done','error') and q.next_fetch_at <= now() and q.attempts < 5)
        or (q.status = 'processing' and q.locked_at < now() - interval '30 minutes')
     order by (not exists (select 1 from benefit_programs bp join benefit_versions v on v.program_id = bp.id
                            where bp.source_url = q.url and v.status in ('ACTIVE','EXPIRING_SOON') and v.review_status in ('AUTO','APPROVED'))),
              q.priority, q.next_fetch_at
     limit p_limit
     for update skip locked
  ), upd as (
    update url_queue q set status = 'processing', locked_at = now()
      from picked where q.url = picked.url
    returning q.url, q.source_id, q.content_hash, q.facts_hash, q.last_extracted_at, q.extract_version, q.image_text, q.image_hash
  )
  select upd.url, upd.source_id, upd.content_hash, upd.facts_hash, upd.last_extracted_at, upd.extract_version,
         coalesce((
           select jsonb_agg(jsonb_build_object('program_id', p.id, 'title', p.title, 'payload', lv.payload, 'rules', lv.rules,
                                               'status', lv.status, 'evidence', lv.evidence))
             from benefit_programs p
             left join lateral (
               select v.payload, v.rules, v.status, v.evidence from benefit_versions v
                where v.program_id = p.id and v.status <> 'REJECTED'
                order by v.created_at desc, v.id desc limit 1) lv on true
            where p.source_url = upd.url), '[]'::jsonb),
         upd.image_text, upd.image_hash
    from upd;
end $$;

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
