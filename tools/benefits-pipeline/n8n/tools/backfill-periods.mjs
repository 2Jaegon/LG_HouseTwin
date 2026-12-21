// 같은 기획전 URL 내 다른 검증 통과 혜택들이 만장일치로 동일 기간을 가리킬 때만,
// 기간이 비어 있는(valid_from/valid_until NULL) 형제 혜택에 기간을 반영한다(추측 금지).
// 아울러 제목 앞의 내부 스크래퍼 표기 '(숨은 탭)' / '[숨은 탭: ...]' 도 정리한다.
//   node n8n/tools/backfill-periods.mjs            (미리 보기)
//   node n8n/tools/backfill-periods.mjs --apply    (DB 반영)
import { execFileSync } from "node:child_process";

const apply = process.argv.includes("--apply");
const psql = (input) =>
  execFileSync(
    "docker",
    ["exec", "-i", "lgb-postgres", "psql", "-U", "lgb", "-d", "lgb", "-At", "-v", "ON_ERROR_STOP=1"],
    { input, encoding: "utf8", env: { ...process.env, MSYS_NO_PATHCONV: "1" }, maxBuffer: 64 * 1024 * 1024 },
  );

const previewSql = `
with latest as (
  select distinct on (v.program_id) v.id, v.program_id, v.status, v.valid_from, v.valid_until, v.payload, p.source_url
    from lgb.benefit_versions v
    join lgb.benefit_programs p on p.id = v.program_id
   where v.status <> 'REJECTED'
   order by v.program_id, v.created_at desc, v.id desc
),
unanimous as (
  select source_url,
         min(valid_from::text)::date as u_from,
         min(valid_until::text)::date as u_until
    from latest
   where status in ('ACTIVE', 'EXPIRING_SOON')
     and valid_until is not null
     and valid_until >= (now() AT TIME ZONE 'Asia/Seoul')::date
   group by source_url
  having count(distinct coalesce(valid_from::text, '') || '|' || valid_until::text) = 1
),
period_targets as (
  select l.id, l.program_id, l.payload->>'title' as title, l.source_url, u.u_from, u.u_until
    from latest l
    join unanimous u on u.source_url = l.source_url
   where l.status in ('ACTIVE', 'EXPIRING_SOON')
     and l.valid_from is null
     and l.valid_until is null
),
title_targets as (
  select l.id, l.program_id, l.payload->>'title' as title
    from latest l
   where l.status in ('ACTIVE', 'EXPIRING_SOON', 'NEEDS_REVIEW')
     and (l.payload->>'title') ~ '^\\s*[\\[(]숨은\\s*탭'
)
select jsonb_build_object(
  'period_updates', (select count(*) from period_targets),
  'title_cleanups', (select count(*) from title_targets),
  'sample_periods', coalesce((select jsonb_agg(jsonb_build_object('program_id', program_id, 'title', title, 'from', u_from, 'until', u_until)) from (select * from period_targets limit 10) s), '[]'::jsonb),
  'sample_titles', coalesce((select jsonb_agg(jsonb_build_object('program_id', program_id, 'title', title)) from (select * from title_targets limit 10) s), '[]'::jsonb)
)::text;
`;

const preview = JSON.parse(psql(previewSql).trim().split("\n").pop() || "{}");
console.log("기간 백필 대상:", preview.period_updates, "건 · '(숨은 탭)' 제목 정리 대상:", preview.title_cleanups, "건");
if (preview.sample_periods?.length) console.log("기간 샘플:", JSON.stringify(preview.sample_periods, null, 2));
if (preview.sample_titles?.length) console.log("제목 샘플:", JSON.stringify(preview.sample_titles, null, 2));

if (apply) {
  const applySql = `
begin;
with latest as (
  select distinct on (v.program_id) v.id, v.program_id, v.status, v.valid_from, v.valid_until, v.payload, p.source_url
    from lgb.benefit_versions v
    join lgb.benefit_programs p on p.id = v.program_id
   where v.status <> 'REJECTED'
   order by v.program_id, v.created_at desc, v.id desc
),
unanimous as (
  select source_url,
         min(valid_from::text)::date as u_from,
         min(valid_until::text)::date as u_until
    from latest
   where status in ('ACTIVE', 'EXPIRING_SOON')
     and valid_until is not null
     and valid_until >= (now() AT TIME ZONE 'Asia/Seoul')::date
   group by source_url
  having count(distinct coalesce(valid_from::text, '') || '|' || valid_until::text) = 1
),
upd_period as (
  update lgb.benefit_versions v
     set valid_from = u.u_from,
         valid_until = u.u_until,
         payload = v.payload || jsonb_build_object('valid_from', u.u_from::text, 'valid_until', u.u_until::text)
    from latest l
    join unanimous u on u.source_url = l.source_url
   where v.id = l.id
     and l.status in ('ACTIVE', 'EXPIRING_SOON')
     and l.valid_from is null
     and l.valid_until is null
  returning v.id
),
upd_title as (
  update lgb.benefit_versions v
     set payload = jsonb_set(
       v.payload,
       '{title}',
       to_jsonb(regexp_replace(v.payload->>'title', '^\\s*[\\[(]숨은\\s*탭(?:\\s*[:：][^\\]\\)]*)?[\\])]\\s*', '', 'g'))
     )
    from latest l
   where v.id = l.id
     and l.status in ('ACTIVE', 'EXPIRING_SOON', 'NEEDS_REVIEW')
     and (v.payload->>'title') ~ '^\\s*[\\[(]숨은\\s*탭'
  returning v.id
)
select jsonb_build_object(
  'updated_periods', (select count(*) from upd_period),
  'cleaned_titles', (select count(*) from upd_title)
)::text;
commit;
`;
  console.log("DB 반영 완료:", psql(applySql).trim().split("\n").pop());
}
