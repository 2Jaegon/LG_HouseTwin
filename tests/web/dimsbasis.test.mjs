// 고른 가전·장의 '검사 치수'와 화면에 그린 모델이 어떻게 다른지 (apps/web/js/dimsbasis.js, PROGRESS.md 2026-12-04 ⑥)
import test from "node:test";
import assert from "node:assert/strict";
import { cabExtras, dimsBasis, dimsHtml } from "../../apps/web/js/dimsbasis.js";

const fridge = { placement_id: "p1", sku: "G646MEE021", size_m: [0.914, 1.86, 0.709], base_m: 0, center_xz: [0, 0], yaw_rad: 0 };
const cook = { placement_id: "p2", sku: "BEI3HRBLE", size_m: [0.575, 0.059, 0.515], base_m: 0.91, drop_m: 0.055, center_xz: [0, 0], yaw_rad: 0 };
const LG = { source_url: "https://www.lge.co.kr/x" };

test("검사 상자는 배치 크기와 놓는 면에서 잰 높이 (상판에 묻힌 인덕션은 아래로)", () => {
  const b = dimsBasis(cook, LG, { w: 0.575, h: 0.059, d: 0.515, y0: 0.855, y1: 0.914 });
  assert.deepEqual(b.check, { w: 575, h: 59, d: 515, y0: 855, y1: 914 });
  assert.equal(b.source, "LGE.COM 공식 치수");
  assert.deepEqual(b.diffs, []);
  assert.equal(b.same, true);
});

test("화면 모델이 공식 치수보다 크면 축마다 짚고, 겹침 검사는 그 외곽(env_m)으로 본다고 적는다", () => {
  const x321 = { ...fridge, sku: "X321GB3S", size_m: [0.595, 1.86, 0.67], env_m: { front: 0.037 } };
  const b = dimsBasis(x321, LG, { w: 0.596, h: 1.86, d: 0.707, y0: 0, y1: 1.86 }); // 모델 표현 오차 3 mm 안(폭 +1)은 같다고 본다
  assert.deepEqual(b.diffs, [{ axis: "d", mm: 37 }]);
  assert.deepEqual(b.outer, { w: 595, h: 1860, d: 707, y0: 0, y1: 1860 });
  assert.equal(b.same, true);
  assert.match(dimsHtml(b), /깊이 37 mm 더 커요/);
  assert.match(dimsHtml(b), /겹침·통로 검사는 이 크기로, 설치 규격은 공식 치수로/);
});

test("화면 모델이 겹침 검사 외곽과 다르면 경고한다 (같은 데이터가 아니라는 뜻)", () => {
  const b = dimsBasis({ ...fridge, size_m: [0.595, 1.86, 0.67] }, LG, { w: 0.595, h: 1.86, d: 0.707, y0: 0, y1: 1.86 });
  assert.equal(b.same, false);
  assert.match(dimsHtml(b), /겹침 검사 외곽\(595 × 1,860 × 670 mm\)과 달라요/);
});

test("화면을 아직 못 재면 검사 치수만 보여 준다", () => {
  const b = dimsBasis(fridge, LG, null);
  assert.equal(b.same, null);
  assert.match(dimsHtml(b), /914 × 1,860 × 709 mm/);
  assert.doesNotMatch(dimsHtml(b), /화면 모델/);
});

test("장: 본체 밖으로 나온 손잡이·천장 마감판·수전을 따로 적는다", () => {
  const base = { kind: "base", outer_mm: { w: 600, h: 910, d: 600 }, parts: { doors: 1, counter: 30, toe_kick: 80 }, finish: { handle: "steel" } };
  const ex = cabExtras(base);
  assert.deepEqual(ex.map((e) => [e.label, e.side]), [["손잡이", "front"]]);
  assert.ok(ex[0].mm > 0 && ex[0].mm <= 30);
  assert.deepEqual(cabExtras({ ...base, finish: { handle: "push" } }), []); // 누름 문은 손잡이가 없다
  const fr = cabExtras({ kind: "fridge", outer_mm: { w: 994, h: 2269, d: 720 }, parts: {}, top_fill_mm: 131, finish: { handle: "steel" } });
  assert.deepEqual(fr.find((e) => e.label === "천장 마감판"), { label: "천장 마감판", side: "top", mm: 131 });
  const sink = cabExtras({ kind: "sink", outer_mm: { w: 800, h: 910, d: 600 }, parts: { doors: 2, counter: 30, toe_kick: 80, bowl: true }, finish: { handle: "steel" } });
  assert.ok(sink.some((e) => e.label === "수전" && e.side === "top" && e.mm > 0));
});

test("치수가 같으면 검사 치수 한 줄만 보이고, 풀이(폭 × 높이 × 깊이·출처)는 title로", () => {
  const h = dimsHtml({ check: { w: 598, h: 815, d: 567, y0: 0, y1: 815 }, source: "LGE.COM 공식 치수", diffs: [], same: true, drawn: null, outer: null });
  const shown = h.replace(/\stitle="[^"]*"/g, "").replace(/<[^>]+>/g, " ");
  assert.doesNotMatch(shown, /화면 모델도 같은|폭 × 높이 × 깊이|공식 치수/);
  assert.match(shown, /598 × 815 × 567 mm/);
  assert.match(h, /title="[^"]*폭 × 높이 × 깊이[^"]*LGE.COM 공식 치수/);
});
