// 저장된 혜택 전체를 엄격 검증(verifyBenefit)으로 다시 판정한다 (OpenAI·렌더 없이, 저장된 안내 칸·상품 목록 기준).
// 통과하면 자동 게시, 실패하면 검증 대기로 내린다 (사람이 승인한 APPROVED 는 그대로). 판정 규칙을 바꾼 뒤 기존 데이터에 맞출 때 쓴다.
// 평소에는 수집 워크플로우가 페이지를 렌더할 때마다 같은 판정을 자동으로 한다.
//   node n8n/tools/reverify.mjs            (미리 보기)
//   node n8n/tools/reverify.mjs --apply    (반영)
import { execFileSync } from "node:child_process";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const L = require("../lib/benefit-lib.cjs");
const apply = process.argv.includes("--apply");
const psql = (sql, input) =>
  execFileSync("docker", ["exec", "-i", "lgb-postgres", "psql", "-U", "lgb", "-d", "lgb", "-At", "-v", "ON_ERROR_STOP=1", ...(sql ? ["-c", sql] : [])],
    { input, encoding: "utf8", env: { ...process.env, MSYS_NO_PATHCONV: "1" }, maxBuffer: 64 * 1024 * 1024 });

const rows = JSON.parse(psql(`select coalesce(json_agg(x), '[]') from (
  select distinct on (v.program_id) v.id, v.program_id, v.status, v.review_status, v.payload, v.rules, v.evidence, v.trust, p.source_url as url
    from lgb.benefit_versions v join lgb.benefit_programs p on p.id = v.program_id
   where v.status <> 'REJECTED'
   order by v.program_id, v.created_at desc, v.id desc) x
 where x.status in ('ACTIVE','EXPIRING_SOON','NEEDS_REVIEW')`) || "[]");
const products = JSON.parse(psql(`select coalesce(json_agg(to_jsonb(pp)), '[]') from lgb.page_products pp`) || "[]");
const byUrl = new Map();
for (const x of products) { if (!byUrl.has(x.url)) byUrl.set(x.url, []); byUrl.get(x.url).push(x); }

const out = [];
const failCount = {};
let verified = 0;
for (const r of rows) {
  const seenAt = (r.payload && r.payload.verification && r.payload.verification.seen_at) || null;
  const v = L.verifyBenefit({ payload: r.payload, rules: r.rules || {}, evidence: r.evidence || [], trust: r.trust, pageProducts: byUrl.get(r.url) || [], url: r.url, seenAt });
  if (v.verified) verified++;
  for (const c of v.checks) if (!c.ok) failCount[c.name] = (failCount[c.name] || 0) + 1;
  out.push({ program_id: r.program_id, verification: { verified: v.verified, checks: v.checks, target_basis: v.target.basis, target_models: v.target.models.slice(0, 300), target_products: v.target.products, seen_at: seenAt } });
}
console.log(`혜택 ${rows.length}건 → 검증 통과 ${verified} · 검증 대기 ${rows.length - verified}`);
console.log("실패 항목별:", Object.entries(failCount).sort((a, b) => b[1] - a[1]).map(([k, n]) => `${k} ${n}`).join(" · "));
if (apply) console.log("상태 바뀐 혜택:", psql(null, `select lgb.apply_verification($j$${JSON.stringify(out)}$j$::jsonb);`).trim().split("\n").pop());
