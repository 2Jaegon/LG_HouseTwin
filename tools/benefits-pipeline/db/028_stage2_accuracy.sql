-- 028: 2단계 정확도·정규화 개선 (12/02, 멱등)
--  1) claim_queue 에 최근 14일 안에 같은 URL 에서 확인된 상품 목록(stored_products)을 함께 반환
--     → 일시적인 빈 XHR 렌더 때 확정 혜택이 '대상 제품 미확인'으로 떨어지지 않게 보완
--  2) apply_verification 이 '중복' 검사 실패(규칙 항목으로 대체된 옛 LLM 혜택)를 자동으로 REJECTED 정리
--  3) 오수집된 단축URL('kJPV') 가짜 상품 행 정리 + 기존 '중복' 검증 대기 건 정리
set search_path = lgb, public;

drop function if exists claim_queue(int);
create function claim_queue(p_limit int default 5)
returns table(
  url text,
  source_id text,
  prev_hash text,
  prev_facts text,
  last_extracted_at timestamptz,
  extract_version text,
  existing jsonb,
  image_text text,
  image_hash text,
  stored_products jsonb
)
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
         upd.image_text,
         upd.image_hash,
         coalesce((
           select jsonb_agg(jsonb_build_object(
                    'model_code', pp.model_code,
                    'display_name', pp.display_name,
                    'category', pp.category,
                    'sub_category', pp.sub_category,
                    'product', pp.product,
                    'url', pp.url,
                    'flags', pp.flags))
             from page_products pp
            where pp.url = upd.url
              and pp.seen_at > now() - interval '14 days'), '[]'::jsonb)
    from upd;
end $$;

create or replace function apply_verification(p jsonb) returns integer
language plpgsql as $$
declare x record; v benefit_versions%rowtype; n int := 0; ok boolean; is_dup boolean; why text;
begin
  for x in select e->>'program_id' as program_id, e->'verification' as ver, e->'lint_warnings' as lint, e->'filled' as filled from jsonb_array_elements(coalesce(p, '[]'::jsonb)) e loop
    select * into v from benefit_versions b where b.program_id = x.program_id and b.status <> 'REJECTED'
     order by b.created_at desc, b.id desc limit 1 for update;
    if not found or x.ver is null then continue; end if;
    ok := coalesce((x.ver->>'verified')::boolean, false);
    is_dup := exists (select 1 from jsonb_array_elements(coalesce(x.ver->'checks', '[]'::jsonb)) c
                       where c->>'name' = '중복' and not coalesce((c->>'ok')::boolean, false));
    select string_agg((c->>'name') || coalesce('(' || (c->>'detail') || ')', ''), ' · ') into why
      from jsonb_array_elements(coalesce(x.ver->'checks', '[]'::jsonb)) c where not coalesce((c->>'ok')::boolean, false);
    update benefit_versions set payload = payload || jsonb_build_object('verification', x.ver) where id = v.id;
    -- 제목에만 있던 값을 원문으로 확인해 채운 경우: 값과 그 근거(원문 줄)를 저장. 같은 필드의 예전 근거는 바꾼다
    if jsonb_typeof(x.filled) = 'object' and jsonb_typeof(x.filled->'fields') = 'object' then
      update benefit_versions set
          payload = payload || (x.filled->'fields'),
          evidence = coalesce((select jsonb_agg(e) from jsonb_array_elements(coalesce(evidence, '[]'::jsonb)) e
                                where not exists (select 1 from jsonb_object_keys(x.filled->'fields') k where k = e->>'field')), '[]'::jsonb)
                     || coalesce(x.filled->'evidence', '[]'::jsonb)
       where id = v.id;
    end if;
    -- 지금 규칙으로 다시 계산한 규칙 경고 (보낸 경우만)
    if jsonb_typeof(x.lint) = 'array' then
      update benefit_versions set payload = payload || jsonb_build_object('lint_warnings', x.lint) where id = v.id;
    end if;
    -- 대상 가전: 통과면 검증으로 확정된 대상으로 교체, 아니면 규칙 추정(추측)값을 지운다
    if ok and jsonb_array_length(coalesce((select jsonb_agg(t) from jsonb_array_elements_text(coalesce(x.ver->'target_products', '[]'::jsonb)) t where t <> 'OTHER'), '[]'::jsonb)) > 0 then
      update benefit_versions set payload = payload || jsonb_build_object(
          'eligible_products', (select jsonb_agg(t) from jsonb_array_elements_text(x.ver->'target_products') t where t <> 'OTHER'),
          'eligible_products_source', 'verified',
          'eligible_products_note', '확정(' || coalesce(x.ver->>'target_basis', '검증') || ')')
       where id = v.id;
    elsif v.payload->>'eligible_products_source' = 'rule' then
      update benefit_versions set payload = payload - 'eligible_products' - 'eligible_products_note' - 'eligible_products_source' where id = v.id;
    end if;
    if ok and v.review_status = 'PENDING' and v.status = 'NEEDS_REVIEW' then
      update benefit_versions set review_status = 'AUTO', status = 'ACTIVE', review_reason = '검증 통과: 자동 게시' where id = v.id;
      update benefit_versions set status = 'EXPIRED' where program_id = v.program_id and id <> v.id and status in ('ACTIVE','EXPIRING_SOON');
      n := n + 1;
    elsif not ok and is_dup and v.review_status <> 'APPROVED' then
      update benefit_versions set review_status = 'REJECTED', status = 'REJECTED', review_reason = '중복 대체: ' || coalesce(why, '') where id = v.id;
      n := n + 1;
    elsif not ok and v.review_status = 'AUTO' and v.status in ('ACTIVE','EXPIRING_SOON') then
      update benefit_versions set review_status = 'PENDING', status = 'NEEDS_REVIEW', review_reason = '검증 대기: ' || coalesce(why, '') where id = v.id;
      n := n + 1;
    elsif not ok and v.status = 'NEEDS_REVIEW' then
      update benefit_versions set review_reason = '검증 대기: ' || coalesce(why, '') where id = v.id;
    end if;
  end loop;
  return n;
end $$;

-- 오수집된 단축URL('kJPV') 가짜 상품 행 정리
delete from page_products where category = 'kJPV';

-- 이미 규칙 항목으로 대체된 '중복' 검증 대기 건 자동 REJECTED 정리
update benefit_versions
   set status = 'REJECTED',
       review_status = 'REJECTED',
       review_reason = coalesce(review_reason, '중복 대체')
 where status = 'NEEDS_REVIEW'
   and review_status <> 'APPROVED'
   and exists (
     select 1 from jsonb_array_elements(coalesce(payload->'verification'->'checks', '[]'::jsonb)) c
      where c->>'name' = '중복' and not coalesce((c->>'ok')::boolean, false)
   );

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
