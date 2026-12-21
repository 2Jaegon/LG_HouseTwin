// 검증 대기(NEEDS_REVIEW) 혜택 전체를 자체 2차 검증(LGB.selfVerify)으로 자동 승인/만료/제외 판정한다.
//   node n8n/tools/self-verify.mjs            (미리 보기)
//   node n8n/tools/self-verify.mjs --apply    (DB 반영)
import { execFileSync } from "node:child_process";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const L = require("../lib/benefit-lib.cjs");
const apply = process.argv.includes("--apply");
const psql = (sql, input) =>
  execFileSync("docker", ["exec", "-i", "lgb-postgres", "psql", "-U", "lgb", "-d", "lgb", "-At", "-v", "ON_ERROR_STOP=1", ...(sql ? ["-c", sql] : [])],
    { input, encoding: "utf8", env: { ...process.env, MSYS_NO_PATHCONV: "1" }, maxBuffer: 64 * 1024 * 1024 });

const rows = JSON.parse(psql(`select coalesce(json_agg(x), '[]') from (
  select v.id as version_id, v.program_id, v.payload, v.rules, v.evidence, v.trust,
         v.created_at, bp.source_url as url, q.last_fetched_at,
         coalesce((select jsonb_agg(to_jsonb(pp)) from lgb.page_products pp where pp.url = bp.source_url), '[]'::jsonb) as page_products
    from (select distinct on (program_id) *
            from lgb.benefit_versions
           where status <> 'REJECTED'
           order by program_id, created_at desc, id desc) v
    join lgb.benefit_programs bp on bp.id = v.program_id
    left join lgb.url_queue q on q.url = bp.source_url
   where v.status = 'NEEDS_REVIEW'
   order by v.created_at desc, v.id desc
) x`) || "[]");

const counts = { APPROVE: 0, REJECT: 0, EXPIRE: 0, KEEP_PENDING: 0 };
const byReason = {};
const decisions = [];

for (const r of rows) {
  const res = L.selfVerify({
    payload: r.payload,
    rules: r.rules,
    evidence: r.evidence,
    trust: r.trust,
    url: r.url,
    pageProducts: r.page_products || [],
    lastFetchedAt: r.last_fetched_at,
    createdAt: r.created_at,
  });
  counts[res.action] = (counts[res.action] || 0) + 1;
  const key = `${res.action}: ${res.reason}`;
  byReason[key] = (byReason[key] || 0) + 1;
  if (res.action !== "KEEP_PENDING") {
    decisions.push({ version_id: r.version_id, program_id: r.program_id, ...res });
  }
}

console.log(`NEEDS_REVIEW ${rows.length}건 → APPROVE ${counts.APPROVE} · REJECT ${counts.REJECT} · EXPIRE ${counts.EXPIRE} · KEEP_PENDING ${counts.KEEP_PENDING}`);
for (const [k, n] of Object.entries(byReason).sort((a, b) => b[1] - a[1])) {
  console.log(`  [${n}] ${k}`);
}

if (apply && decisions.length) {
  const res = psql(null, `select lgb.apply_self_verification($j$${JSON.stringify(decisions)}$j$::jsonb);`).trim().split("\n").pop();
  console.log("DB 반영 결과:", res);
}
