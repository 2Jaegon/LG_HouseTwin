-- 2026-11-24 규칙·추출 지시를 바꾸면 저장된 데이터에도 자동 반영 (멱등)
--  1) 다시 읽을 때 지금 규칙으로 계산한 규칙 경고(lint_warnings)를 저장 (apply_verification)
--     (11/24: 대상 132모델로 확정된 카드 혜택에 '대상 가전이 비어 있음' 경고가 남아 있었음 — 경고를 대상 확정 전에 한 번만 계산)
--  2) LLM 추출 지시 버전(지시문·스키마 해시)을 페이지마다 저장하고 대기열이 돌려준다 → 버전이 바뀌면 예산 절반 안에서 다시 추출
set search_path = lgb, public;

alter table url_queue add column if not exists extract_version text;

create or replace function apply_verification(p jsonb) returns int
language plpgsql as $$
declare x record; v benefit_versions%rowtype; n int := 0; ok boolean; why text;
begin
  for x in select e->>'program_id' as program_id, e->'verification' as ver, e->'lint_warnings' as lint from jsonb_array_elements(coalesce(p, '[]'::jsonb)) e loop
    select * into v from benefit_versions b where b.program_id = x.program_id and b.status <> 'REJECTED'
     order by b.created_at desc, b.id desc limit 1 for update;
    if not found or x.ver is null then continue; end if;
    ok := coalesce((x.ver->>'verified')::boolean, false);
    select string_agg((c->>'name') || coalesce('(' || (c->>'detail') || ')', ''), ' · ') into why
      from jsonb_array_elements(coalesce(x.ver->'checks', '[]'::jsonb)) c where not coalesce((c->>'ok')::boolean, false);
    update benefit_versions set payload = payload || jsonb_build_object('verification', x.ver) where id = v.id;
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

-- 대기열: 추출 지시 버전도 돌려준다 (반환 열이 바뀌므로 다시 만든다)
drop function if exists claim_queue(int);
create function claim_queue(p_limit int default 5)
returns table(url text, source_id text, prev_hash text, prev_facts text, last_extracted_at timestamptz, extract_version text, existing jsonb)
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
    returning q.url, q.source_id, q.content_hash, q.facts_hash, q.last_extracted_at, q.extract_version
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
            where p.source_url = upd.url), '[]'::jsonb)
    from upd;
end $$;

-- apply_page_result (014 과 같음) + LLM 으로 추출했으면 그 지시 버전 저장
create or replace function apply_page_result(p jsonb)
returns table(version_id bigint, program_id text, title text, decision text, reason text, review_token uuid, diff jsonb)
language plpgsql as $$
declare n_products int := 0; n_backfill int := 0; n_targets int := 0; n_verified int := 0; n_rule int := 0; n_pdp int := 0; n_pairs int := null;
begin
  if p ? 'products' then
    n_products := upsert_page_products(p->>'url', p->'products');
    n_pdp := enqueue_bundle_pdps();
  end if;
  if p ? 'bundle_pairs' then n_pairs := save_bundle_pairs(p->>'url', p->'bundle_pairs'); end if;
  if p ? 'backfill' then n_backfill := apply_backfill(p->'backfill'); end if;
  if p ? 'targets' then n_targets := apply_targets(p->'targets'); end if;
  if jsonb_array_length(coalesce(p->'detail_links', '[]'::jsonb)) > 0 then
    perform enqueue_urls((select jsonb_agg(jsonb_build_object('url', l, 'source_id', (select source_id from url_queue where url = p->>'url')))
                            from jsonb_array_elements_text(p->'detail_links') l));
  end if;
  if jsonb_array_length(coalesce(p->'rule_items', '[]'::jsonb)) > 0 then
    n_rule := save_rule_items(p->>'url', p->>'trust', p->>'content_hash', p->'rule_items');
  end if;
  if p ? 'verify' then n_verified := apply_verification(p->'verify'); end if;
  insert into crawl_runs (workflow, url, ok, null_ratio, detail)
  values ('extract', p->>'url', p->>'action' not in ('fail', 'retry'), nullif(p->>'null_ratio','')::numeric,
          jsonb_build_object('action', p->>'action', 'error', p->>'error', 'page_status', p->>'page_status',
                             'items', jsonb_array_length(coalesce(p->'items','[]'::jsonb)), 'usage', p->'usage',
                             'skip_reason', p->>'skip_reason', 'input_chars', p->'input_chars',
                             'products', n_products, 'backfill', n_backfill, 'targets', n_targets,
                             'detail_links', jsonb_array_length(coalesce(p->'detail_links', '[]'::jsonb)), 'verify_changed', n_verified,
                             'rule_items', jsonb_array_length(coalesce(p->'rule_items', '[]'::jsonb)), 'rule_saved', n_rule,
                             'pdp_queued', n_pdp, 'bundle_pairs', n_pairs, 'extract_version', p->>'extract_version'));
  if p->>'action' = 'touch' then
    perform touch_url(p->>'url', p->>'content_hash', p->>'facts_hash');
  elsif p->>'action' = 'defer' then
    perform defer_url(p->>'url');
  elsif p->>'action' = 'retry' then
    perform retry_url(p->>'url', p->>'error');
  elsif p->>'action' = 'fail' then
    perform fail_url(p->>'url', coalesce(p->>'error', 'unknown'));
  else
    return query select * from save_extraction(p);
    if coalesce(p->>'extract_version', '') <> '' and p ? 'usage' and p->'usage' <> 'null'::jsonb then
      update url_queue set extract_version = p->>'extract_version' where url = p->>'url';
    end if;
  end if;
  if p->>'action' <> 'fail' and exists (
       select 1 from benefit_versions v join benefit_programs bp on bp.id = v.program_id
        where bp.source_url = p->>'url' and v.valid_until is null and v.status in ('ACTIVE','EXPIRING_SOON') and v.review_status = 'AUTO') then
    update url_queue set next_fetch_at = least(next_fetch_at, now() + interval '20 hours') where url = p->>'url';
  end if;
end $$;

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
