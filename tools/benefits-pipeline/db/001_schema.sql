-- LG 가전 할인혜택 수집 파이프라인 스키마 (PostgreSQL 14+)
-- 원칙: 혜택은 '프로그램'(정체성) + '버전'(기간별 회차)으로 나눠 저장하고, 버전은 절대 덮어쓰지 않는다.
-- 카드 혜택도 같은 버전 테이블에 rules.card_offers 로 들어가며, 기간별 카드 비교는 card_offers_on(날짜) 로 한다.

create schema if not exists lgb;
set search_path = lgb, public;

-- 수집 대상 허브/상세 소스
create table if not exists sources (
  id            text primary key,
  url           text not null unique,
  kind          text not null check (kind in ('HUB','DETAIL','NEWS','GOV','PARTNER')),
  group_name    text not null,             -- LGECOM_HUB, LGECOM_CARD, BESTSHOP, GOV, PARTNER ...
  fetch_strategy text not null default 'RENDER' check (fetch_strategy in ('RENDER','HTTP_STATIC')),
  cadence       text not null default 'DAILY' check (cadence in ('DAILY','SEMIMONTHLY','MONTHLY','WEEKLY','MANUAL')),
  link_pattern  text,                      -- HUB에서 상세 URL을 고를 정규식
  active        boolean not null default true,
  note          text
);

-- 시즌 캘린더: 기간 안이면 Discovery를 하루 3회로 올린다
create table if not exists campaign_calendar (
  id         bigserial primary key,
  name       text not null,
  start_date date not null,
  end_date   date not null
);

-- 발견된 상세 URL 큐
create table if not exists url_queue (
  url             text primary key,
  source_id       text references sources(id),
  status          text not null default 'pending'
                  check (status in ('pending','processing','done','error','gone')),
  priority        int  not null default 5,          -- 낮을수록 먼저
  attempts        int  not null default 0,
  last_error      text,
  content_hash    text,
  first_seen_at   timestamptz not null default now(),
  last_seen_at    timestamptz not null default now(),
  disappeared_at  timestamptz,
  last_fetched_at timestamptz,
  next_fetch_at   timestamptz not null default now(),
  locked_at       timestamptz
);
create index if not exists url_queue_due on url_queue (status, next_fetch_at, priority);

-- 혜택 프로그램 (안 바뀌는 정체성)
create table if not exists benefit_programs (
  id               text primary key,             -- lge_card_7pct_billing 등
  source_url       text not null,
  title            text not null,
  category         text not null check (category in ('BUNDLE','SINGLE','SUBSCRIPTION','PAYMENT','SPECIAL_GOV','USAGE_REWARD')),
  acquisition_type text not null check (acquisition_type in ('DIRECT_ONLINE','AUTH_GATED','OFFLINE_VISIT','EXTERNAL_PARTNER','POST_PURCHASE_CLAIM')),
  created_at       timestamptz not null default now()
);
create index if not exists benefit_programs_src on benefit_programs (source_url);

-- 혜택 버전 (기간별 회차). update 는 status/review/last_verified_at 만 허용하는 운영 규칙.
create table if not exists benefit_versions (
  id               bigserial primary key,
  program_id       text not null references benefit_programs(id),
  valid_from       date,
  valid_until      date,
  payload          jsonb not null,               -- 명세서 §2 표준 레코드 전체
  rules            jsonb not null default '{}',  -- 계산용 정형 규칙(card_offers, stack 등)
  evidence         jsonb not null default '[]',  -- [{field, quote, ok}]
  trust            text not null check (trust in ('OFFICIAL','PRESS','UNOFFICIAL')),
  content_hash     text not null,
  status           text not null check (status in ('ACTIVE','EXPIRING_SOON','EXPIRED','NEEDS_REVIEW','BROKEN_LINK','REJECTED')),
  review_status    text not null default 'PENDING' check (review_status in ('PENDING','APPROVED','REJECTED','AUTO')),
  review_token     uuid not null default gen_random_uuid(),
  review_reason    text,
  supersedes_id    bigint references benefit_versions(id),
  last_verified_at timestamptz not null default now(),
  created_at       timestamptz not null default now()
);
create index if not exists benefit_versions_prog on benefit_versions (program_id, created_at desc);
create index if not exists benefit_versions_status on benefit_versions (status);

-- 카드 상품 마스터 (연회비·발급 링크: 카드사 페이지에서 반자동 관리)
create table if not exists card_products (
  id                  text primary key,          -- shinhan_lgecom 등
  issuer              text not null,             -- SHINHAN, HYUNDAI, KB, LOTTE, HANA, WOORI, NH, SAMSUNG, BC ...
  name                text not null,
  annual_fee_domestic int,
  annual_fee_intl     int,
  is_check_card       boolean not null default false,
  apply_url           text,
  source_url          text,
  last_verified_at    timestamptz
);

-- 링크 생존 검사 기록
create table if not exists link_checks (
  id          bigserial primary key,
  url         text not null,
  http_status int,
  final_url   text,
  verdict     text not null check (verdict in ('OK','ENDED','REDIRECT_HOME','HTTP_ERROR','FETCH_FAILED')),
  matched     text,
  checked_at  timestamptz not null default now()
);

-- 실행 관측 (사이트 구조 변경 감지용)
create table if not exists crawl_runs (
  id          bigserial primary key,
  workflow    text not null,
  url         text,
  ok          boolean not null,
  null_ratio  numeric,
  detail      jsonb,
  created_at  timestamptz not null default now()
);

-- 블랙리스트: 종료 사업, 오정보 패턴
create table if not exists blacklist_patterns (
  id      bigserial primary key,
  pattern text not null unique,     -- JS RegExp source (대소문자 무시)
  reason  text not null,
  active  boolean not null default true
);

-- =====================================================================
-- 함수: n8n 노드에서 한 줄로 호출하도록 로직을 DB에 둔다
-- =====================================================================

-- [WF-1] 허브에서 찾은 URL 등록. 입력: [{url, source_id}]
create or replace function enqueue_urls(p jsonb) returns table(inserted int, seen int)
language plpgsql as $$
declare v_ins int; v_seen int;
begin
  with rows as (
    select distinct on (r.url) r.url, r.source_id from jsonb_to_recordset(p) as r(url text, source_id text)
  ), up as (
    insert into url_queue (url, source_id)
    select url, source_id from rows
    on conflict (url) do update
      set last_seen_at = now(),
          disappeared_at = null,
          status = case when url_queue.status = 'gone' then 'pending' else url_queue.status end
    returning (xmax = 0) as is_insert
  )
  select count(*) filter (where is_insert), count(*) filter (where not is_insert) into v_ins, v_seen from up;
  return query select v_ins, v_seen;
end $$;

-- [WF-1] 허브에서 이번에 안 보인 URL 표시 (해당 소스 기준, 6시간 이상 안 보인 것)
create or replace function mark_disappeared(p_source_ids text[]) returns int
language sql as $$
  with u as (
    update url_queue set disappeared_at = coalesce(disappeared_at, now()), priority = 1, next_fetch_at = now()
     where source_id = any(p_source_ids) and last_seen_at < now() - interval '6 hours' and disappeared_at is null
    returning 1)
  select count(*)::int from u;
$$;

-- [WF-2] 처리할 URL 가져오기 (동시 실행 안전). 이전 버전 정보도 같이 돌려준다.
create or replace function claim_queue(p_limit int default 5)
returns table(url text, source_id text, prev_hash text, existing jsonb)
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
    returning q.url, q.source_id, q.content_hash
  )
  select upd.url, upd.source_id, upd.content_hash,
         coalesce((
           select jsonb_agg(jsonb_build_object('program_id', p.id, 'title', p.title, 'payload', lv.payload, 'rules', lv.rules, 'status', lv.status))
             from benefit_programs p
             left join lateral (
               select v.payload, v.rules, v.status from benefit_versions v
                where v.program_id = p.id and v.status <> 'REJECTED'
                order by v.created_at desc, v.id desc limit 1) lv on true
            where p.source_url = upd.url), '[]'::jsonb)
    from upd;
end $$;

-- 소스 주기 → 다음 수집 시각
create or replace function next_fetch_for(p_source_id text) returns timestamptz
language sql stable as $$
  select now() + case coalesce((select cadence from sources where id = p_source_id), 'DAILY')
    when 'DAILY' then interval '20 hours'
    when 'SEMIMONTHLY' then interval '14 days'
    when 'MONTHLY' then interval '28 days'
    when 'WEEKLY' then interval '6 days'
    else interval '3650 days' end;
$$;

-- [WF-2] 페이지 내용이 그대로일 때: 검증 시각만 갱신
create or replace function touch_url(p_url text, p_hash text) returns int
language plpgsql as $$
declare n int;
begin
  update url_queue set status = 'done', attempts = 0, last_error = null, content_hash = p_hash,
         last_fetched_at = now(), locked_at = null, next_fetch_at = next_fetch_for(source_id)
   where url = p_url;
  update benefit_versions v set last_verified_at = now()
    from benefit_programs p
   where v.program_id = p.id and p.source_url = p_url and v.status in ('ACTIVE','EXPIRING_SOON','NEEDS_REVIEW');
  get diagnostics n = row_count;
  return n;
end $$;

-- [WF-2] 실패 기록 (지수 백오프)
create or replace function fail_url(p_url text, p_error text) returns void
language sql as $$
  update url_queue set status = 'error', attempts = attempts + 1, last_error = left(p_error, 1000), locked_at = null,
         next_fetch_at = now() + (interval '30 minutes' * power(2, least(attempts, 6)))
   where url = p_url;
$$;

-- [WF-2] 추출 결과 저장. 입력:
-- {url, content_hash, page_status, trust,
--  items: [{program_id, decision: AUTO|REVIEW|UNCHANGED|REJECTED|EXPIRED, reason, title, category, acquisition_type,
--           valid_from, valid_until, payload, rules, evidence}]}
-- 반환: 검토가 필요한 버전 목록 (알림용)
create or replace function save_extraction(p jsonb)
returns table(version_id bigint, program_id text, title text, decision text, reason text, review_token uuid, diff jsonb)
language plpgsql as $$
declare
  it jsonb; v_prev bigint; v_new bigint; v_status text; v_review text; v_url text := p->>'url';
begin
  -- 페이지 자체가 종료 → 해당 URL의 살아있는 버전 모두 EXPIRED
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

    -- 자동 반영이면 이전 게시 버전은 대체됨 (행은 이력으로 남고, 기간 조회 card_offers_on 에서 계속 쓰인다)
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
         last_fetched_at = now(), locked_at = null, next_fetch_at = next_fetch_for(source_id)
   where url = v_url;
end $$;

-- [WF-2] n8n 한 노드에서 결과 종류별로 분기: {action: touch|fail|save, ...}
create or replace function apply_page_result(p jsonb)
returns table(version_id bigint, program_id text, title text, decision text, reason text, review_token uuid, diff jsonb)
language plpgsql as $$
begin
  insert into crawl_runs (workflow, url, ok, null_ratio, detail)
  values ('extract', p->>'url', p->>'action' <> 'fail', nullif(p->>'null_ratio','')::numeric,
          jsonb_build_object('action', p->>'action', 'error', p->>'error', 'page_status', p->>'page_status',
                             'items', jsonb_array_length(coalesce(p->'items','[]'::jsonb)), 'usage', p->'usage'));
  if p->>'action' = 'touch' then
    perform touch_url(p->>'url', p->>'content_hash');
  elsif p->>'action' = 'fail' then
    perform fail_url(p->>'url', coalesce(p->>'error', 'unknown'));
  else
    return query select * from save_extraction(p);
  end if;
end $$;

-- [WF-4] 승인/반려. 토큰이 맞아야 처리.
create or replace function apply_review(p_version_id bigint, p_token uuid, p_action text)
returns table(ok boolean, message text)
language plpgsql as $$
declare v benefit_versions%rowtype;
begin
  select * into v from benefit_versions where id = p_version_id for update;
  if not found or v.review_token <> p_token then
    return query select false, '유효하지 않은 링크입니다.'; return;
  end if;
  if v.review_status <> 'PENDING' then
    return query select false, '이미 처리된 항목입니다: ' || v.review_status; return;
  end if;
  if p_action = 'approve' then
    update benefit_versions set review_status = 'APPROVED',
           status = case when valid_until is not null and valid_until < (now() at time zone 'Asia/Seoul')::date then 'EXPIRED' else 'ACTIVE' end
     where id = p_version_id;
    -- 같은 프로그램의 이전 게시 버전은 대체
    update benefit_versions set status = 'EXPIRED'
     where program_id = v.program_id and id <> p_version_id and status in ('ACTIVE','EXPIRING_SOON');
    return query select true, '승인되어 게시되었습니다.';
  elsif p_action = 'reject' then
    update benefit_versions set review_status = 'REJECTED', status = 'REJECTED' where id = p_version_id;
    return query select true, '반려되었습니다. 기존 게시 버전이 유지됩니다.';
  else
    return query select false, '알 수 없는 동작입니다.';
  end if;
end $$;

-- [WF-6] 링크 검사 결과 반영. 입력: [{url, http_status, final_url, verdict, matched}]
create or replace function record_health(p jsonb)
returns table(url text, verdict text, affected int)
language plpgsql as $$
declare r record; n int;
begin
  for r in select * from jsonb_to_recordset(p) as x(url text, http_status int, final_url text, verdict text, matched text) loop
    insert into link_checks (url, http_status, final_url, verdict, matched)
    values (r.url, r.http_status, r.final_url, r.verdict, r.matched);
    n := 0;
    if r.verdict in ('ENDED','REDIRECT_HOME','HTTP_ERROR') then
      update benefit_versions v set
             status = case when r.verdict = 'ENDED' then 'EXPIRED' else 'BROKEN_LINK' end,
             last_verified_at = now()
       where v.status in ('ACTIVE','EXPIRING_SOON') and v.payload->>'landing_url' = r.url;
      get diagnostics n = row_count;
    elsif r.verdict = 'OK' then
      update benefit_versions v set last_verified_at = now()
       where v.status in ('ACTIVE','EXPIRING_SOON') and v.payload->>'landing_url' = r.url;
      -- 일시 오류로 BROKEN_LINK 가 됐던 버전 복구
      update benefit_versions v set status = 'ACTIVE', last_verified_at = now()
       where v.status = 'BROKEN_LINK' and v.payload->>'landing_url' = r.url
         and v.review_status in ('APPROVED','AUTO')
         and (v.valid_until is null or v.valid_until >= (now() at time zone 'Asia/Seoul')::date);
    end if;
    if r.verdict <> 'OK' then
      return query select r.url, r.verdict, n;
    end if;
  end loop;
end $$;

-- [WF-7] 만료 처리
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
  return query select e, s;
end $$;

-- 링크 검사 대상
create or replace view health_targets as
  select distinct v.payload->>'landing_url' as url
    from benefit_versions v
   where v.status in ('ACTIVE','EXPIRING_SOON','BROKEN_LINK')
     and coalesce(v.payload->>'landing_url','') like 'http%';

-- 오늘 Discovery 를 돌릴 허브 (평시 09시 1회, 시즌 중 09/13/19시)
create or replace function due_hubs() returns setof sources
language sql stable as $$
  select s.* from sources s
   where s.active and s.kind in ('HUB','NEWS')
     and (extract(hour from now() at time zone 'Asia/Seoul') = 9
          or exists (select 1 from campaign_calendar c
                      where (now() at time zone 'Asia/Seoul')::date between c.start_date and c.end_date));
$$;

-- =====================================================================
-- 서비스가 읽는 게시 뷰 (WF-5 Publish 대체)
-- =====================================================================
create or replace view published_benefits as
  select distinct on (v.program_id)
         v.id as version_id, v.program_id, p.category, p.acquisition_type,
         v.valid_from, v.valid_until, v.status, v.payload, v.rules, v.trust, v.last_verified_at,
         p.source_url
    from benefit_versions v
    join benefit_programs p on p.id = v.program_id
   where v.status in ('ACTIVE','EXPIRING_SOON')
     and v.review_status in ('APPROVED','AUTO')
   order by v.program_id, v.created_at desc, v.id desc;

-- 기간별 카드 혜택: '특정 날짜에 유효한' 카드 혜택만 펼쳐서 돌려준다.
-- 이력 전체(EXPIRED 포함)에서 기간으로 고르므로 과거/미래 날짜 비교도 가능하다.
create or replace function card_offers_on(p_date date default (now() at time zone 'Asia/Seoul')::date)
returns table(version_id bigint, program_id text, channel text, valid_from date, valid_until date,
              offer jsonb, annual_fee int, is_check_card boolean, apply_url text, last_verified_at timestamptz)
language sql stable as $$
  select v.id, v.program_id,
         coalesce(o->>'channel', (v.payload->'channels'->>0)),
         v.valid_from, v.valid_until, o,
         cp.annual_fee_domestic, coalesce(cp.is_check_card, false), cp.apply_url, v.last_verified_at
    from benefit_versions v
    cross join lateral jsonb_array_elements(coalesce(v.rules->'card_offers','[]'::jsonb)) o
    left join card_products cp on cp.id = o->>'card_product_id'
   where v.review_status in ('APPROVED','AUTO')
     and v.status <> 'REJECTED'
     and (v.valid_from is null or v.valid_from <= p_date)
     and (v.valid_until is null or v.valid_until >= p_date)
     -- 같은 프로그램에 그 날짜를 덮는 버전이 여럿이면 가장 최신 것만
     and v.id = (select v2.id from benefit_versions v2
                  where v2.program_id = v.program_id and v2.review_status in ('APPROVED','AUTO') and v2.status <> 'REJECTED'
                    and (v2.valid_from is null or v2.valid_from <= p_date)
                    and (v2.valid_until is null or v2.valid_until >= p_date)
                  order by v2.created_at desc, v2.id desc limit 1);
$$;

-- 모든 lgb 함수는 호출자의 search_path 와 무관하게 lgb 스키마를 본다 (n8n 접속 기본값은 public)
do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
