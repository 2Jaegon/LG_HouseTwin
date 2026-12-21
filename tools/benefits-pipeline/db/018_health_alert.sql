-- 2026-11-24 수집 상태 Slack 알림 (멱등)
--  추출 줄(10분마다)이 health_alert() 를 부르고, 돌려준 행이 있을 때만 Slack 으로 보낸다.
--  알림: 정상 → 확인 필요, 확인 필요 → 정상, 확인 필요가 6시간 넘게 이어지면 다시 한 번. 같은 상태로는 반복하지 않는다.
set search_path = lgb, public;

create table if not exists health_alert_state (
  id         int primary key default 1 check (id = 1),
  status     text not null,
  alerted_at timestamptz not null default now()
);

create or replace function health_alert()
returns table(alert_status text, prev_status text, health jsonb)
language plpgsql as $$
declare h jsonb := collection_health(); s text := h->>'status'; prev health_alert_state%rowtype;
begin
  select * into prev from health_alert_state where id = 1 for update;
  if not found then
    insert into health_alert_state (id, status, alerted_at) values (1, s, now());
    if s = 'warn' then return query select s, null::text, h; end if;
    return;
  end if;
  if prev.status is distinct from s or (s = 'warn' and prev.alerted_at < now() - interval '6 hours') then
    update health_alert_state set status = s, alerted_at = now() where id = 1;
    return query select s, prev.status, h;
  end if;
end $$;

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'lgb' loop
    execute format('alter function %s set search_path = lgb, public', f.sig);
  end loop;
end $$;
