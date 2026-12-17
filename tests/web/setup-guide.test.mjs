// 지예(12-15): '3D로 만들기' 뒤 본 화면 전에 나오던 세 단계(벽 수정·영역/설비·설문)를 없애고,
// 3D가 다 그려진 본 화면에서 안내 카드로 하나씩 하게 한다. 영역은 3D가 아니라 2D 평면도에서만 찍는다.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

globalThis.localStorage ??= { getItem: () => null, setItem: () => {}, removeItem: () => {} };
globalThis.window ??= globalThis;
globalThis.location ??= { hash: "", origin: "http://localhost", search: "" };
globalThis.document ??= { getElementById: () => null, querySelector: () => null, addEventListener: () => {} };
const { guideState } = await import("../../apps/web/js/setupguide.js");
const read = (f) => fs.readFileSync(new URL(`../../apps/web/js/${f}`, import.meta.url), "utf8").replace(/\r\n/g, "\n");

test("막 만든 집은 안내가 뜨고 벽·영역 두 단계만 있다 (우리 집 질문은 뺐다, 지예 12-17)", () => {
  const g = guideState({}, { pending: true });
  assert.equal(g.show, true);
  assert.deepEqual(g.steps.map((s) => s.key), ["wall", "zone"]);
  assert.equal(g.next, "wall");
});

test("한 단계를 마치면 다음 단계가 '다음'이 되고, 벽·영역을 마치면 끝난다", () => {
  assert.equal(guideState({ setup: { open: true, wall: true } }, { pending: true }).next, "zone");
  assert.equal(guideState({ setup: { open: true, wall: true, zone: true } }, { pending: true }).next, null);
});

test("닫았거나 예전 집(안내를 연 적 없음)은 안내를 띄우지 않는다", () => {
  assert.equal(guideState({ setup: { open: true, closed: true } }, { pending: true }).show, false);
  assert.equal(guideState({}, { pending: false }).show, false);
  assert.equal(guideState({}, null).show, false);
  assert.equal(guideState({ setup: { open: true } }, { pending: false }).show, true); // 연 안내는 닫을 때까지 남는다
});

test("'3D로 만들기' 흐름에는 벽 확인·영역/설비·설문 창이 없다", () => {
  const src = read("makeflow.js");
  assert.doesNotMatch(src, /openWallCheck\(/);
  assert.doesNotMatch(src, /openHomePanel\(/);
  assert.doesNotMatch(src, /openOnboarding\(/);
});

test("편집기 '영역·설비'는 2D 평면도 창을 연다 (3D 오른쪽 창 dock으로 열지 않는다)", () => {
  const src = read("remodel.js");
  const click = src.split("\n").find((l) => l.includes("pinBtn.onclick")) || "";
  assert.match(click, /openPlanPanel\(\)/);
  const panel = src.slice(src.indexOf("const openPlanPanel = "), src.indexOf("pinBtn.onclick"));
  assert.match(panel, /openHomePanel\(/);
  assert.doesNotMatch(panel, /dock:\s*true/);
  assert.doesNotMatch(src, /homeDock/); // 3D에서 영역을 찍던 길은 없다
});

// 지예(12-17): 우리 집 질문(식구 수·가진 가전·살 가전·공사 계획)을 모두 뺀다. 여는 곳도 남기지 않는다
test("우리 집 질문 창과 그 창을 여는 버튼이 어디에도 없다", () => {
  assert.doesNotMatch(read("homeinfo.js"), /openOnboarding|id="onbSkip"/);
  const remodel = read("remodel.js");
  assert.doesNotMatch(remodel, /openOnboarding|openOnb\b|id="homeBtn"|editHome/);
  assert.doesNotMatch(read("designplan.js"), /data-edit-home|editHome/);
  assert.doesNotMatch(read("kitchenplan.js"), /data-edit-home|editHome/);
  assert.doesNotMatch(read("kitchenrecommendations.js"), /data-pf-household-edit/);
  assert.doesNotMatch(read("wallrun.js"), /data-pf-household-edit|editHome/);
});

test("둘러보기 안내는 맞추기 카드가 떠 있을 때만 미룬다 (질문이 없어도 pending인 집에서 둘러보기가 사라지지 않게)", () => {
  const src = read("remodel.js");
  assert.match(src, /guideState\([^\n]*\)\.show\) tourLater = runTour/);
  assert.doesNotMatch(src, /homeInfo\?\.pending\) tourLater/);
});

// 지예(12-15): 도면 없이 스캔만으로 시작하면 벽 치수 입력·수정부터. 잰 값으로 집 전체 크기를 먼저 맞춘 뒤 영역을 찍는다
test("스캔만 있는 집은 첫 단계가 '벽 치수 입력'이다", () => {
  const g = guideState({}, { pending: true }, { scanOnly: true });
  assert.deepEqual(g.steps.map((s) => s.key), ["wall", "zone"]);
  assert.equal(g.steps[0].label, "벽 치수 입력");
  assert.match(g.steps[0].text, /줄자/);
  assert.equal(guideState({}, { pending: true }).steps[0].label, "벽 수정");
});

test("스캔 집 '벽 치수 입력'은 평면도 치수 재기 창을 연다", () => {
  const src = read("remodel.js");
  const at = src.indexOf('if (k === "wall")');
  assert.ok(at > 0);
  assert.match(src.slice(at, at + 400), /openMeasureView\(/);
});

// 지예(12-15): 영역·설비 창에 '건너뛰기' 버튼은 두지 않는다 (안 하고 싶으면 안내 카드의 '나중에', 창은 '다 했어요'로 닫는다)
test("영역·설비 창에 건너뛰기 버튼이 없다", () => {
  const src = read("homeinfo.js");
  assert.doesNotMatch(src, /id="hpSkip"/);
  assert.doesNotMatch(src, />건너뛰기</);
  assert.match(src, /id="hpDone"/);
});

test("영역·설비 창을 처음 열면 어디서 열든 도면 방 이름으로 영역을 채우고, 한 번 채운 뒤엔 다시 안 채운다", async () => {
  const { autoFillZones } = await import("../../apps/web/js/setupguide.js");
  assert.equal(autoFillZones({}), true);
  assert.equal(autoFillZones(null), true);
  assert.equal(autoFillZones({ zoneFill: true }), false);
  assert.equal(autoFillZones({ setup: { zone: true } }), false); // 안내 카드로 이미 영역 단계를 끝냈다
});
