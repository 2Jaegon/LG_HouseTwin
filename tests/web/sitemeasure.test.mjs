// 가전 자리 실측 칸: 잴 수 있는 축만, 지금 값은 흐리게(placeholder), 잰 값은 칸에
import test from "node:test";
import assert from "node:assert/strict";
import { readSite, siteBody, siteHtml, wallSpot } from "../../apps/web/js/sitemeasure.js";

const niche = { niche: true, can: { w_mm: true, h_mm: true, d_mm: true }, before: { w_mm: 900, h_mm: 2400, d_mm: 700 }, measured: null };

test("벽감은 폭·높이·깊이, 벽 구간은 깊이 칸이 없다", () => {
  assert.equal((siteHtml(niche).match(/data-site=/g) || []).length, 3);
  const span = siteHtml({ ...niche, niche: false, can: { w_mm: true, h_mm: true, d_mm: false } });
  assert.ok(!span.includes('data-site="d_mm"') && span.includes('data-site="w_mm"')); // 설명 글 없이 입력 칸만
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

test("지금 값은 칸 위에도 보인다 (입력하면 placeholder가 사라지므로)", () => {
  const h = siteHtml(niche);
  assert.ok(h.includes("지금 900") && h.includes("지금 700"));
});

test("틀린 값 안내는 칸 바로 아래에, 화면 읽기 프로그램도 듣게", () => {
  const h = siteHtml(niche);
  assert.ok(/class="site-err"[^>]*role="alert"/.test(h) || /role="alert"[^>]*class="site-err"/.test(h));
  assert.ok(h.includes('aria-describedby="'));
});

test("상태 줄은 가운뎃점으로 잇지 않는다", () => {
  const done = siteHtml({ ...niche, measured: { w_mm: 940, h_mm: null, d_mm: null } });
  assert.ok(!done.includes(" · "));
});

test("가전 없이 벽으로 고른 자리는 제목이 다르고, 보낼 때 벽 앞 점을 같이 보낸다", () => {
  const h = siteHtml({ ...niche, wall_id: "nb", at: [1.5, -0.3] });
  assert.ok(h.includes("이 벽 앞 자리"));
  assert.deepEqual(siteBody({ wall: "nb", at: [1.5, -0.3] }, { w_mm: 940 }), { w_mm: 940, at: [1.5, -0.3] });
  assert.deepEqual(siteBody({ plid: "pl_1" }, { w_mm: 940 }), { w_mm: 940 });
});

test("벽 앞 점: 벽 가운데에서 카메라 쪽으로 0.3 m", () => {
  const [x, y] = wallSpot({ start: [0, 0], end: [2, 0] }, [1, 5]);
  assert.ok(Math.abs(x - 1) < 1e-9 && Math.abs(y - 0.3) < 1e-9);
  const [, y2] = wallSpot({ start: [0, 0], end: [2, 0] }, [1, -4]);
  assert.ok(Math.abs(y2 + 0.3) < 1e-9);
});
