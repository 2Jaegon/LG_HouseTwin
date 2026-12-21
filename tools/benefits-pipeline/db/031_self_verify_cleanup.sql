-- 031: 자체 2차 검증(selfVerify) 제외 시 과거 NEEDS_REVIEW 잔존 방지 (12/02, 멱등)
--  REJECT 반영 시 같은 program_id 의 과거 NEEDS_REVIEW 버전만 함께 REJECTED 로 정리한다.
--  ACTIVE / EXPIRING_SOON 버전은 절대 건드리지 않는다.
set search_path = lgb, public;

create or replace function apply_self_verification(p jsonb) returns jsonb
language plpgsql as $$
declare
  x record;
  v benefit_versions%rowtype;
  n_app int := 0;
  n_rej int := 0;
  n_exp int := 0;
  next_traps jsonb;
  next_ver jsonb;
  next_payload jsonb;
begin
  for x in
    select nullif(e->>'version_id', '')::bigint as version_id,
           e->>'program_id' as program_id,
           e->>'action' as action,
           e->>'reason' as reason,
           coalesce((e->>'self_verified')::boolean, false) as self_verified,
           coalesce(e->'cautions', '[]'::jsonb) as cautions,
           e->'target_products' as target_products,
           e->>'target_basis' as target_basis
      from jsonb_array_elements(coalesce(p, '[]'::jsonb)) e
  loop
    select * into v
      from benefit_versions
     where (x.version_id is not null and id = x.version_id or x.version_id is null and program_id = x.program_id)
       and status = 'NEEDS_REVIEW'
     order by created_at desc, id desc
     limit 1
     for update;
    if not found then continue; end if;

    if x.action = 'EXPIRE' then
      update benefit_versions
         set status = 'EXPIRED',
             review_reason = x.reason
       where id = v.id;
      n_exp := n_exp + 1;
    elsif x.action = 'REJECT' then
      update benefit_versions
         set status = 'REJECTED',
             review_status = 'REJECTED',
             review_reason = x.reason
       where id = v.id;
      update benefit_versions
         set status = 'REJECTED',
             review_status = 'REJECTED',
             review_reason = '최신 버전 제외로 정리'
       where program_id = v.program_id
         and id <> v.id
         and status = 'NEEDS_REVIEW';
      n_rej := n_rej + 1;
    elsif x.action = 'APPROVE' then
      select coalesce(jsonb_agg(distinct val), '[]'::jsonb) into next_traps
        from (
          select val from jsonb_array_elements_text(coalesce(v.payload->'trap_warnings', '[]'::jsonb)) val
          union
          select val from jsonb_array_elements_text(x.cautions) val
        ) t;
      next_ver := coalesce(v.payload->'verification', '{}'::jsonb) || jsonb_build_object(
        'verified', true,
        'self_verified', x.self_verified,
        'self_verify_reason', x.reason
      );
      if jsonb_typeof(x.target_products) = 'array' and jsonb_array_length(x.target_products) > 0 then
        next_ver := next_ver || jsonb_build_object(
          'target_products', x.target_products,
          'target_basis', coalesce(x.target_basis, '자체검증')
        );
      end if;
      next_payload := v.payload || jsonb_build_object(
        'trap_warnings', next_traps,
        'verification', next_ver
      );
      if jsonb_typeof(x.target_products) = 'array' and jsonb_array_length(x.target_products) > 0 then
        next_payload := next_payload || jsonb_build_object(
          'eligible_products', x.target_products,
          'eligible_products_source', 'self_verified',
          'eligible_products_note', coalesce(x.target_basis, '자체검증')
        );
      end if;
      update benefit_versions
         set payload = next_payload,
             status = 'ACTIVE',
             review_status = 'AUTO',
             review_reason = x.reason
       where id = v.id;
      update benefit_versions
         set status = 'EXPIRED'
       where program_id = v.program_id
         and id <> v.id
         and status in ('ACTIVE', 'EXPIRING_SOON');
      n_app := n_app + 1;
    end if;
  end loop;
  return jsonb_build_object('approved', n_app, 'rejected', n_rej, 'expired', n_exp);
end $$;

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
