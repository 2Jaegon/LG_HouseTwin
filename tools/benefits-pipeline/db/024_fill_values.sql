-- 2026-11-26 다시 읽을 때 제목에만 있던 값(금액·율)을 원문으로 확인해 채우면 저장된 혜택에도 넣는다 (멱등)
--  11/26 표본 20건 중 9건이 값이 제목에만 있고 금액·율 칸이 비어 있었다 → 받는 쪽이 계산 못 함 + '숫자 근거' 검사가 그냥 통과.
--  이제 검증에 '혜택 값' 이 필수이고, prepare-page 가 원문에서 같은 표기를 찾으면 filled {fields, evidence} 로 보낸다.
set search_path = lgb, public;

create or replace function apply_verification(p jsonb) returns int
language plpgsql as $$
declare x record; v benefit_versions%rowtype; n int := 0; ok boolean; why text;
begin
  for x in select e->>'program_id' as program_id, e->'verification' as ver, e->'lint_warnings' as lint, e->'filled' as filled from jsonb_array_elements(coalesce(p, '[]'::jsonb)) e loop
    select * into v from benefit_versions b where b.program_id = x.program_id and b.status <> 'REJECTED'
     order by b.created_at desc, b.id desc limit 1 for update;
    if not found or x.ver is null then continue; end if;
    ok := coalesce((x.ver->>'verified')::boolean, false);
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
    elsif not ok and v.review_status = 'AUTO' and v.status in ('ACTIVE','EXPIRING_SOON') then
      update benefit_versions set review_status = 'PENDING', status = 'NEEDS_REVIEW', review_reason = '검증 대기: ' || coalesce(why, '') where id = v.id;
      n := n + 1;
    elsif not ok and v.status = 'NEEDS_REVIEW' then
      update benefit_versions set review_reason = '검증 대기: ' || coalesce(why, '') where id = v.id;
    end if;
  end loop;
  return n;
end $$;


do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
