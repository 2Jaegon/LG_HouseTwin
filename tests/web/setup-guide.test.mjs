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

test("막 만든 집(설문 안 함)은 안내가 뜨고 세 단계가 차례로 있다", () => {
  const g = guideState({}, { pending: true });
  assert.equal(g.show, true);
  assert.deepEqual(g.steps.map((s) => s.key), ["wall", "zone", "survey"]);
  assert.equal(g.next, "wall");
});

test("한 단계를 마치면 다음 단계가 '다음'이 된다. 설문은 집 정보로 끝났는지 본다", () => {
  assert.equal(guideState({ setup: { open: true, wall: true } }, { pending: true }).next, "zone");
  const g = guideState({ setup: { open: true, wall: true, zone: true } }, { pending: false });
  assert.equal(g.steps.find((s) => s.key === "survey").done, true);
  assert.equal(g.next, null);
});

test("닫았거나 예전 집(설문을 이미 함, 안내를 연 적 없음)은 안내를 띄우지 않는다", () => {
  assert.equal(guideState({ setup: { open: true, closed: true } }, { pending: true }).show, false);
  assert.equal(guideState({}, { pending: false }).show, false);
  assert.equal(guideState({}, null).show, false);
  assert.equal(guideState({ setup: { open: true } }, { pending: false }).show, true); // 설문만 하고 나머지는 남았다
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

test("새 집 설문은 혼자 뜨지 않고 안내 카드에서 연다", () => {
  const src = read("remodel.js");
  assert.doesNotMatch(src, /homeInfo\?\.pending && !onbShown[^\n]*openOnb\(\)/);
});

// 지예(12-15): 도면 없이 스캔만으로 시작하면 벽 치수 입력·수정부터. 잰 값으로 집 전체 크기를 먼저 맞춘 뒤 영역을 찍는다
test("스캔만 있는 집은 첫 단계가 '벽 치수 입력'이다", () => {
  const g = guideState({}, { pending: true }, { scanOnly: true });
  assert.deepEqual(g.steps.map((s) => s.key), ["wall", "zone", "survey"]);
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
