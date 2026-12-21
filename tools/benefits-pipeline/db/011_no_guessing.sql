-- 2026-11-23 추측 금지: 대상 가전은 검증으로 확정된 값만 (멱등)
--  · apply_verification: 통과면 대상 가전을 확정 대상으로 교체, 실패면 규칙 추정값 삭제
--  · 한 번만: 지금까지 규칙 추정으로 채운 값(eligible_products_source = rule) 모두 삭제
set search_path = lgb, public;

create or replace function apply_verification(p jsonb) returns int
language plpgsql as $$
declare x record; v benefit_versions%rowtype; n int := 0; ok boolean; why text;
begin
  for x in select e->>'program_id' as program_id, e->'verification' as ver from jsonb_array_elements(coalesce(p, '[]'::jsonb)) e loop
    select * into v from benefit_versions b where b.program_id = x.program_id and b.status <> 'REJECTED'
     order by b.created_at desc, b.id desc limit 1 for update;
    if not found or x.ver is null then continue; end if;
    ok := coalesce((x.ver->>'verified')::boolean, false);
    select string_agg((c->>'name') || coalesce('(' || (c->>'detail') || ')', ''), ' · ') into why
      from jsonb_array_elements(coalesce(x.ver->'checks', '[]'::jsonb)) c where not coalesce((c->>'ok')::boolean, false);
    update benefit_versions set payload = payload || jsonb_build_object('verification', x.ver) where id = v.id;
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

update benefit_versions set payload = payload - 'eligible_products' - 'eligible_products_note' - 'eligible_products_source'
 where payload->>'eligible_products_source' = 'rule';

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
