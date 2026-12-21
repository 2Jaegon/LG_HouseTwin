// 이미 저장된 혜택에 규칙을 다시 적용한다 (OpenAI 를 다시 부르지 않음).
//  - 대상 제품·받는 조건 바로잡기(normalizeEligibility) — 대상 제품·조건이 있는 혜택만
//  - '최대 N원' 을 확정 캐시백으로 저장한 카드 혜택 → 한도로 (fixMaxOnlyOffers) — payload 와 rules 모두
//  - 정부·공공 근거 없는 SPECIAL_GOV → 제휴·회원·이벤트(PROMOTION) (fixCategory)
//  - 규칙 검사 경고(lintBenefit: 홍보 문구만·단계 합침·최대 값 확정 저장 등) 다시 계산
//   node n8n/tools/renormalize.mjs            (바뀌는 내용만 출력)
//   node n8n/tools/renormalize.mjs --apply    (DB 에 반영)
// DB 는 docker 컨테이너 lgb-postgres 에 psql 로 접속한다.
import { execFileSync } from "node:child_process";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const L = require("../lib/benefit-lib.cjs");
const apply = process.argv.includes("--apply");
const psql = (sql, input) =>
  execFileSync("docker", ["exec", "-i", "lgb-postgres", "psql", "-U", "lgb", "-d", "lgb", "-At", "-v", "ON_ERROR_STOP=1", ...(sql ? ["-c", sql] : [])],
    { input, encoding: "utf8", env: { ...process.env, MSYS_NO_PATHCONV: "1" }, maxBuffer: 64 * 1024 * 1024 });

const rows = JSON.parse(psql(`select coalesce(json_agg(json_build_object('id', v.id, 'payload', v.payload, 'rules', v.rules, 'evidence', v.evidence, 'url', p.source_url)), '[]')
  from lgb.benefit_versions v join lgb.benefit_programs p on p.id = v.program_id
 where v.status in ('NEEDS_REVIEW','ACTIVE','EXPIRING_SOON')`) || "[]");
const products = JSON.parse(psql(`select coalesce(json_agg(to_jsonb(pp)), '[]') from lgb.page_products pp`) || "[]");
const byUrl = new Map();
for (const x of products) { if (!byUrl.has(x.url)) byUrl.set(x.url, []); byUrl.get(x.url).push(x); }

const same = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
const updates = [];
for (const r of rows) {
  const p = r.payload || {};
  const rules = r.rules || {};
  const fixes = [];
  let b = { ...p, card_offers: rules.card_offers || p.card_offers || [], bundle_rules: rules.bundle_rules || p.bundle_rules || [], evidence: r.evidence || [] };
  if (p.eligibility) {
    const n = L.normalizeEligibility(b, byUrl.get(r.url) || []);
    fixes.push(...(n.normalize_fixes || []).filter((f) => !(p.normalize_fixes || []).includes(f)));
    b = { ...n, normalize_fixes: [] };
  }
  const m = L.fixCategory(L.fixMaxOnlyOffers(b));
  fixes.push(...(m.normalize_fixes || []).filter((f) => !(p.normalize_fixes || []).includes(f)));
  b = m;
  const warnings = L.lintBenefit(b);
  const patch = { lint_warnings: warnings, normalize_fixes: [...new Set([...(p.normalize_fixes || []), ...fixes])] };
  const categoryChanged = b.category !== p.category;
  if (categoryChanged) patch.category = b.category;
  if (p.eligibility) Object.assign(patch, { eligibility: b.eligibility, eligible_products: b.eligible_products });
  const offersChanged = !same(b.card_offers, rules.card_offers || p.card_offers || []);
  if (offersChanged) patch.card_offers = b.card_offers;
  const changed = offersChanged || categoryChanged || !same(patch.lint_warnings, p.lint_warnings) ||
    (p.eligibility && (!same(patch.eligibility, p.eligibility) || !same(patch.eligible_products, p.eligible_products)));
  if (!changed) continue;
  const newWarn = warnings.filter((w) => !(p.lint_warnings || []).includes(w));
  updates.push({ id: r.id, patch, rulesOffers: offersChanged ? b.card_offers : null });
  console.log(`#${r.id} ${p.title}` + [...fixes, ...newWarn.map((w) => "경고: " + w)].map((x) => "\n   - " + x).join(""));
}
console.log(`\n바뀌는 혜택 ${updates.length}건${apply ? " → 반영" : " (반영하려면 --apply)"}`);
if (apply && updates.length) {
  const sql = updates.map((u) =>
    `update lgb.benefit_versions set payload = payload || $j$${JSON.stringify(u.patch)}$j$::jsonb` +
    (u.rulesOffers ? `, rules = jsonb_set(rules, '{card_offers}', $j$${JSON.stringify(u.rulesOffers)}$j$::jsonb)` : "") +
    ` where id = ${u.id};`).join("\n");
  psql(null, sql);
  console.log("반영 완료");
}
