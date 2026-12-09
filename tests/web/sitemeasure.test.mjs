// 가전 자리 실측 칸: 잴 수 있는 축만, 지금 값은 흐리게(placeholder), 잰 값은 칸에
import test from "node:test";
import assert from "node:assert/strict";
import { readSite, siteHtml } from "../../apps/web/js/sitemeasure.js";

const niche = { niche: true, can: { w_mm: true, h_mm: true, d_mm: true }, before: { w_mm: 900, h_mm: 2400, d_mm: 700 }, measured: null };

test("벽감은 폭·높이·깊이, 벽 구간은 깊이 칸이 없다", () => {
  assert.equal((siteHtml(niche).match(/data-site=/g) || []).length, 3);
  const span = siteHtml({ ...niche, niche: false, can: { w_mm: true, h_mm: true, d_mm: false } });
  assert.ok(!span.includes('data-site="d_mm"') && span.includes("벽 구간"));
});

test("지금 값은 placeholder, 잰 값이 있으면 칸에 넣고 처음 값으로 버튼", () => {
  assert.ok(siteHtml(niche).includes('placeholder="900"') && !siteHtml(niche).includes("data-site-undo"));
  const done = siteHtml({ ...niche, measured: { w_mm: 940, h_mm: null, d_mm: null } });
  assert.ok(done.includes('value="940"') && done.includes("data-site-undo"));
});

test("입력 읽기: 쉼표·mm 허용, 비우면 null, 숫자 아니면 undefined", () => {
  assert.equal(readSite("1,234 mm"), 1234);
  assert.equal(readSite(""), null);
  assert.equal(readSite("abc"), undefined);
  assert.equal(readSite("-5"), undefined);
});
