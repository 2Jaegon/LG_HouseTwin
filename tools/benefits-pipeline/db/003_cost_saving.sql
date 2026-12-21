-- 2026-11-23 토큰 절약: OpenAI 없이 검증하는 단계와 하루 예산.
--  - url_queue.facts_hash: 페이지의 '사실'(금액·할인율·날짜·카드사) 지문. 같으면 문구만 바뀐 것으로 보고 LLM 을 부르지 않는다.
--  - action 'defer': 하루 토큰 예산을 넘으면 LLM 없이 다음 날로 미룬다.
--  - 혜택이 0건인 페이지는 14일 뒤에 다시 본다.
-- 이미 돌고 있는 DB 에도 그대로 실행할 수 있다 (멱등).
set search_path = lgb, public;

alter table url_queue add column if not exists facts_hash text;

drop function if exists claim_queue(int);
create function claim_queue(p_limit int default 5)
returns table(url text, source_id text, prev_hash text, prev_facts text, existing jsonb)
language plpgsql as $$
begin
  return query
  with picked as (
    select q.url from url_queue q
     where (q.status in ('pending','done','error') and q.next_fetch_at <= now() and q.attempts < 5)
        or (q.status = 'processing' and q.locked_at < now() - interval '30 minutes')
     order by q.priority, q.next_fetch_at
     limit p_limit
     for update skip locked
  ), upd as (
    update url_queue q set status = 'processing', locked_at = now()
      from picked where q.url = picked.url
    returning q.url, q.source_id, q.content_hash, q.facts_hash
  )
  select upd.url, upd.source_id, upd.content_hash, upd.facts_hash,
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

-- 내용(또는 사실)이 그대로일 때: 검증 시각만 갱신
create or replace function touch_url(p_url text, p_hash text, p_facts text)
returns int language plpgsql as $$
declare n int;
begin
  update url_queue set status = 'done', attempts = 0, last_error = null, content_hash = p_hash,
         facts_hash = coalesce(p_facts, facts_hash),
         last_fetched_at = now(), locked_at = null, next_fetch_at = next_fetch_for(source_id)
   where url = p_url;
  update benefit_versions v set last_verified_at = now()
    from benefit_programs p
   where v.program_id = p.id and p.source_url = p_url and v.status in ('ACTIVE','EXPIRING_SOON','NEEDS_REVIEW');
  get diagnostics n = row_count;
  return n;
end $$;

-- 예산 초과: 잠금만 풀고 다음 날 00:10(KST) 이후로 미룬다 (실패 횟수는 늘리지 않음)
create or replace function defer_url(p_url text) returns void
language sql as $$
  update url_queue
     set status = case when last_fetched_at is null then 'pending' else 'done' end, locked_at = null,
         next_fetch_at = ((date_trunc('day', now() at time zone 'Asia/Seoul') + interval '1 day 10 minutes') at time zone 'Asia/Seoul')
   where url = p_url;
$$;

-- save_extraction 끝부분만 바뀜: facts_hash 저장, 혜택 0건 페이지는 14일 뒤
create or replace function save_extraction(p jsonb)
returns table(version_id bigint, program_id text, title text, decision text, reason text, review_token uuid, diff jsonb)
language plpgsql as $$
declare
  it jsonb; v_prev bigint; v_new bigint; v_status text; v_review text; v_url text := p->>'url';
begin
  if p->>'page_status' = 'ENDED' then
    update benefit_versions v set status = 'EXPIRED', last_verified_at = now()
      from benefit_programs bp
     where v.program_id = bp.id and bp.source_url = v_url and v.status in ('ACTIVE','EXPIRING_SOON','NEEDS_REVIEW');
  end if;

  for it in select * from jsonb_array_elements(coalesce(p->'items', '[]'::jsonb)) loop
    insert into benefit_programs (id, source_url, title, category, acquisition_type)
    values (it->>'program_id', v_url, it->>'title', it->>'category', it->>'acquisition_type')
    on conflict (id) do update set title = excluded.title;

    select v.id into v_prev from benefit_versions v
     where v.program_id = it->>'program_id' and v.status <> 'REJECTED'
     order by v.created_at desc, v.id desc limit 1;

    if it->>'decision' = 'UNCHANGED' then
      update benefit_versions set last_verified_at = now() where id = v_prev;
      continue;
    end if;

    v_status := case it->>'decision'
      when 'AUTO' then 'ACTIVE' when 'REVIEW' then 'NEEDS_REVIEW'
      when 'REJECTED' then 'REJECTED' when 'EXPIRED' then 'EXPIRED' end;
    v_review := case it->>'decision' when 'AUTO' then 'AUTO' when 'REJECTED' then 'REJECTED' else 'PENDING' end;

    insert into benefit_versions (program_id, valid_from, valid_until, payload, rules, evidence, trust,
                                  content_hash, status, review_status, review_reason, supersedes_id)
    values (it->>'program_id', nullif(it->>'valid_from','')::date, nullif(it->>'valid_until','')::date,
            it->'payload', coalesce(it->'rules','{}'::jsonb), coalesce(it->'evidence','[]'::jsonb),
            p->>'trust', p->>'content_hash', v_status, v_review, it->>'reason', v_prev)
    returning id into v_new;

    if it->>'decision' = 'AUTO' and v_prev is not null then
      update benefit_versions set status = 'EXPIRED'
       where id = v_prev and status in ('ACTIVE','EXPIRING_SOON');
    end if;

    if it->>'decision' = 'REVIEW' then
      return query select v_new, it->>'program_id', it->>'title', it->>'decision', it->>'reason',
                          (select bv.review_token from benefit_versions bv where bv.id = v_new), it->'diff';
    end if;
  end loop;

  update url_queue set status = 'done', attempts = 0, last_error = null, content_hash = p->>'content_hash',
         facts_hash = coalesce(p->>'facts_hash', facts_hash),
         last_fetched_at = now(), locked_at = null,
         next_fetch_at = case when jsonb_array_length(coalesce(p->'items','[]'::jsonb)) = 0 and coalesce(p->>'page_status','') <> 'ENDED'
                              then now() + interval '14 days' else next_fetch_for(source_id) end
   where url = v_url;
end $$;

create or replace function apply_page_result(p jsonb)
returns table(version_id bigint, program_id text, title text, decision text, reason text, review_token uuid, diff jsonb)
language plpgsql as $$
begin
  insert into crawl_runs (workflow, url, ok, null_ratio, detail)
  values ('extract', p->>'url', p->>'action' <> 'fail', nullif(p->>'null_ratio','')::numeric,
          jsonb_build_object('action', p->>'action', 'error', p->>'error', 'page_status', p->>'page_status',
                             'items', jsonb_array_length(coalesce(p->'items','[]'::jsonb)), 'usage', p->'usage',
                             'skip_reason', p->>'skip_reason', 'input_chars', p->'input_chars'));
  if p->>'action' = 'touch' then
    perform touch_url(p->>'url', p->>'content_hash', p->>'facts_hash');
  elsif p->>'action' = 'defer' then
    perform defer_url(p->>'url');
  elsif p->>'action' = 'fail' then
    perform fail_url(p->>'url', coalesce(p->>'error', 'unknown'));
  else
    return query select * from save_extraction(p);
  end if;
end $$;

-- 오늘(KST) 쓴 LLM 토큰
create or replace function llm_tokens_today() returns bigint
language sql stable as $$
  select coalesce(sum((detail->'usage'->>'total_tokens')::bigint), 0) from crawl_runs
   where (created_at at time zone 'Asia/Seoul')::date = (now() at time zone 'Asia/Seoul')::date;
$$;

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
