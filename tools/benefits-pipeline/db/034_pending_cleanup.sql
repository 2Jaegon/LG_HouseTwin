-- 034: 검증 대기에 남는 항목 정리 (12/02, 멱등)
--  1) apply_verification: 다시 읽을 때 원문으로 다시 확인한 날짜(filled 의 valid_from·valid_until)를 날짜 칸에도 반영
--     (prepare-page 의 recheckStoredDates: 인용이 원문 그대로가 아니던 날짜는 원문 기간 줄로 되살리고, 원문에 없는 날짜는 비움)
--  2) sweep_expiry: 같은 혜택(program)에 더 새 버전이 있는데 검증 대기로 남은 옛 버전을 '새 버전으로 대체'로 정리
--     (자체검증·재검증은 혜택마다 최신 버전만 보므로 옛 버전은 영영 대기에 남았다. 12/02 3건)
set search_path = lgb, public;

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
      -- (034) 다시 확인한 날짜는 날짜 칸에도 (게시 뷰·만료 정리는 날짜 칸을 본다)
      update benefit_versions set
          valid_from = case when x.filled->'fields' ? 'valid_from' then (x.filled->'fields'->>'valid_from')::date else valid_from end,
          valid_until = case when x.filled->'fields' ? 'valid_until' then (x.filled->'fields'->>'valid_until')::date else valid_until end
       where id = v.id and (x.filled->'fields' ? 'valid_from' or x.filled->'fields' ? 'valid_until');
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

create or replace function sweep_expiry() returns table(expired int, expiring_soon int)
language plpgsql as $$
declare today date := (now() at time zone 'Asia/Seoul')::date; e int; s int;
begin
  update benefit_versions set status = 'EXPIRED'
   where status in ('ACTIVE','EXPIRING_SOON') and valid_until < today;
  get diagnostics e = row_count;
  update benefit_versions set status = 'EXPIRED'
   where status = 'NEEDS_REVIEW' and valid_until < today;
  -- (034) 같은 혜택에 더 새 버전(제외 아님)이 있는 옛 검증 대기 버전은 새 버전으로 대체
  update benefit_versions o set status = 'REJECTED', review_status = 'REJECTED', review_reason = '새 버전으로 대체'
   where o.status = 'NEEDS_REVIEW'
     and exists (select 1 from benefit_versions n
                  where n.program_id = o.program_id and n.status <> 'REJECTED'
                    and (n.created_at, n.id) > (o.created_at, o.id));
  update benefit_versions set status = 'EXPIRING_SOON'
   where status = 'ACTIVE' and valid_until is not null and valid_until <= today + 7;
  get diagnostics s = row_count;
  -- 상시 혜택(종료일 없음): 24시간 안에 원문에서 다시 확인되지 않으면 내린다 (사람이 승인한 APPROVED 는 그대로)
  update benefit_versions set status = 'NEEDS_REVIEW', review_status = 'PENDING',
         review_reason = '검증 대기: 기간(종료일 없음(상시) · 24시간 안에 원문 재확인 안 됨)'
   where status in ('ACTIVE','EXPIRING_SOON') and review_status = 'AUTO' and valid_until is null
     and coalesce(try_ts(payload->'verification'->>'seen_at'), '-infinity'::timestamptz) < now() - interval '24 hours';
  -- 종료일 있는 혜택: 48시간 안에 원문에서 다시 확인되지 않으면 내린다 (조기 종료·금액 변경을 놓치지 않게)
  update benefit_versions set status = 'NEEDS_REVIEW', review_status = 'PENDING',
         review_reason = '검증 대기: 원문 확인(종료일 있음 · 48시간 안에 원문 재확인 안 됨)'
   where status in ('ACTIVE','EXPIRING_SOON') and review_status = 'AUTO' and valid_until is not null
     and coalesce(try_ts(payload->'verification'->>'seen_at'), '-infinity'::timestamptz) < now() - interval '48 hours';
  -- 게시 중이거나 '원문 일치'·'재확인 안 됨' 으로 내린(아직 기간 안) 혜택이 있는 페이지는 마지막 렌더부터 6시간 안에 다시 수집
  update url_queue q set next_fetch_at = r.last_render + interval '6 hours'
    from (select q2.url, greatest(q2.last_fetched_at, (select max(c.created_at) from crawl_runs c where c.url = q2.url)) as last_render
            from url_queue q2) r
   where r.url = q.url
     and q.next_fetch_at > coalesce(r.last_render, now()) + interval '6 hours'
     and q.url in (select bp.source_url from benefit_versions v join benefit_programs bp on bp.id = v.program_id
                    where (v.status in ('ACTIVE','EXPIRING_SOON') and v.review_status in ('AUTO','APPROVED'))
                       or (v.status = 'NEEDS_REVIEW' and (v.review_reason like '%원문 일치%' or v.review_reason like '%원문 재확인 안 됨%')
                           and (v.valid_until is null or v.valid_until >= today)));
  -- (026) 월·반월 출처(카드·결제·구독·안내 페이지)는 매월 1일 02시(KST) 뒤 한 번 다시 읽는다.
  update url_queue q set next_fetch_at = now()
    from sources src
   where src.url = q.url and src.cadence in ('SEMIMONTHLY', 'MONTHLY') and q.status <> 'gone'
     and q.next_fetch_at > now()
     and now() >= (date_trunc('month', now() at time zone 'Asia/Seoul') + interval '2 hours') at time zone 'Asia/Seoul'
     and coalesce(q.last_fetched_at, '-infinity'::timestamptz) < (date_trunc('month', now() at time zone 'Asia/Seoul') + interval '2 hours') at time zone 'Asia/Seoul';
  return query select e, s;
end $$;

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
