-- 2026-11-24 규칙으로 읽은 카드·간편결제 혜택 + 상시 혜택 24시간 재확인 (멱등)
--  · save_rule_items: 페이지 결과가 touch·defer·retry 여도 규칙 항목(LLM 없음)은 저장한다 (url_queue 는 건드리지 않음)
--  · apply_page_result: 규칙 항목 저장 → 재검증 → 기존 처리. 상시 게시 혜택이 있는 페이지는 20시간 안에 다시 수집
--  · sweep_expiry: 종료일 없는 자동 게시 혜택이 24시간 넘게 원문에서 재확인되지 않으면 검증 대기로 내림
set search_path = lgb, public;

create or replace function save_rule_items(p_url text, p_trust text, p_hash text, p_items jsonb) returns int
language plpgsql as $$
declare it jsonb; v_prev bigint; v_new bigint; n int := 0;
begin
  for it in select * from jsonb_array_elements(coalesce(p_items, '[]'::jsonb)) loop
    insert into benefit_programs (id, source_url, title, category, acquisition_type)
    values (it->>'program_id', p_url, it->>'title', it->>'category', it->>'acquisition_type')
    on conflict (id) do update set title = excluded.title;

    select v.id into v_prev from benefit_versions v
     where v.program_id = it->>'program_id' and v.status <> 'REJECTED'
     order by v.created_at desc, v.id desc limit 1;

    if it->>'decision' = 'UNCHANGED' then
      update benefit_versions set last_verified_at = now() where id = v_prev;
      continue;
    end if;
    if it->>'decision' not in ('AUTO', 'REVIEW') then continue; end if;

    insert into benefit_versions (program_id, valid_from, valid_until, payload, rules, evidence, trust,
                                  content_hash, status, review_status, review_reason, supersedes_id)
    values (it->>'program_id', nullif(it->>'valid_from','')::date, nullif(it->>'valid_until','')::date,
            it->'payload', coalesce(it->'rules','{}'::jsonb), coalesce(it->'evidence','[]'::jsonb), coalesce(p_trust, 'UNOFFICIAL'),
            -- defer·retry·fail 결과에는 페이지 해시가 없다 → 규칙 항목 내용으로 만든 해시
            coalesce(p_hash, 'rule:' || md5(coalesce(it->'payload'->>'title', '') || coalesce(it->>'rules', ''))),
            case when it->>'decision' = 'AUTO' then 'ACTIVE' else 'NEEDS_REVIEW' end,
            case when it->>'decision' = 'AUTO' then 'AUTO' else 'PENDING' end, it->>'reason', v_prev)
    returning id into v_new;
    n := n + 1;

    update benefit_versions set review_status = 'REJECTED', status = 'REJECTED', review_reason = '새 버전으로 대체'
     where benefit_versions.program_id = it->>'program_id' and id <> v_new and review_status = 'PENDING' and status = 'NEEDS_REVIEW';
    if it->>'decision' = 'AUTO' and v_prev is not null then
      update benefit_versions set status = 'EXPIRED' where id = v_prev and status in ('ACTIVE','EXPIRING_SOON');
    end if;
  end loop;
  return n;
end $$;

create or replace function apply_page_result(p jsonb)
returns table(version_id bigint, program_id text, title text, decision text, reason text, review_token uuid, diff jsonb)
language plpgsql as $$
declare n_products int := 0; n_backfill int := 0; n_targets int := 0; n_verified int := 0; n_rule int := 0;
begin
  if p ? 'products' then n_products := upsert_page_products(p->>'url', p->'products'); end if;
  if p ? 'backfill' then n_backfill := apply_backfill(p->'backfill'); end if;
  if p ? 'targets' then n_targets := apply_targets(p->'targets'); end if;
  if jsonb_array_length(coalesce(p->'detail_links', '[]'::jsonb)) > 0 then
    perform enqueue_urls((select jsonb_agg(jsonb_build_object('url', l, 'source_id', (select source_id from url_queue where url = p->>'url')))
                            from jsonb_array_elements_text(p->'detail_links') l));
  end if;
  -- 규칙 항목(카드·간편결제)은 LLM 결과와 관계없이 먼저 저장, 그다음 재검증(원문 확인 시각 갱신 포함)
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
                             'rule_items', jsonb_array_length(coalesce(p->'rule_items', '[]'::jsonb)), 'rule_saved', n_rule));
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
  end if;
  -- 종료일 없는 게시 혜택이 있는 페이지는 24시간 규칙에 걸리기 전에 다시 수집
  if p->>'action' <> 'fail' and exists (
       select 1 from benefit_versions v join benefit_programs bp on bp.id = v.program_id
        where bp.source_url = p->>'url' and v.valid_until is null and v.status in ('ACTIVE','EXPIRING_SOON') and v.review_status = 'AUTO') then
    update url_queue set next_fetch_at = least(next_fetch_at, now() + interval '20 hours') where url = p->>'url';
  end if;
end $$;

create or replace function sweep_expiry()
returns table(expired int, expiring_soon int)
language plpgsql as $$
declare today date := (now() at time zone 'Asia/Seoul')::date; e int; s int;
begin
  update benefit_versions set status = 'EXPIRED'
   where status in ('ACTIVE','EXPIRING_SOON') and valid_until < today;
  get diagnostics e = row_count;
  update benefit_versions set status = 'EXPIRING_SOON'
   where status = 'ACTIVE' and valid_until is not null and valid_until <= today + 7;
  get diagnostics s = row_count;
  -- 상시 혜택(종료일 없음): 24시간 안에 원문에서 다시 확인되지 않으면 내린다 (사람이 승인한 APPROVED 는 그대로)
  update benefit_versions set status = 'NEEDS_REVIEW', review_status = 'PENDING',
         review_reason = '검증 대기: 기간(종료일 없음(상시) · 24시간 안에 원문 재확인 안 됨)'
   where status in ('ACTIVE','EXPIRING_SOON') and review_status = 'AUTO' and valid_until is null
     and coalesce(nullif(payload->'verification'->>'seen_at', '')::timestamptz, '-infinity'::timestamptz) < now() - interval '24 hours';
  return query select e, s;
end $$;

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
