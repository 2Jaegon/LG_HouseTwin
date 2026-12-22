// 기사 화면 목록 탭 나누기 (지예 12-22: 한 화면에 몰지 말고 기능별로). 실행: node --test tests/web/
import test from "node:test";
import assert from "node:assert/strict";
import { registerHooks } from "node:module";
import { readFileSync } from "node:fs";

const VENDOR = new URL("../../apps/web/vendor/three/", import.meta.url);
registerHooks({
  resolve(specifier, context, next) {
    if (specifier === "three") return { url: new URL("three.module.min.js", VENDOR).href, shortCircuit: true };
    if (specifier.startsWith("three/addons/")) return { url: new URL(specifier.slice(6), VENDOR).href, shortCircuit: true };
    return next(specifier, context);
  },
});
globalThis.document ??= { getElementById: () => null, querySelector: () => null, addEventListener() {} };
globalThis.window ??= globalThis;
globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {}, key: () => null, length: 0 };
globalThis.location ??= { hash: "", search: "", pathname: "/" };
const { techLists, homeTab, splitWhen, dayGroup, groupNotes } = await import("../../apps/web/js/techpages.js");

const me = { user_id: "u_1", role: "technician" };
const R = (id, o) => ({ request_id: id, customer: { name: "고객", contact: "010" }, address: "주소", status: "requested", technician_id: null, ...o });
const reqs = [
  R("r_1", { status: "scheduled", technician_id: "u_1", visit_at: "2026-12-24T14:00" }),
  R("r_2", { status: "assigned", technician_id: "u_1", preferred_date: "2026-12-23" }),
  R("r_3", {}),
  R("r_4", { status: "assigned", technician_id: "u_9" }),
  R("r_5", { status: "scanned", technician_id: "u_1", project_id: "p_1" }),
  R("r_6", { status: "canceled", technician_id: "u_1" }),
  R("r_7", { kind: "install", project_id: "p_1" }),
  R("r_8", { kind: "install", project_id: "p_2", status: "scheduled", technician_id: "u_1", visit_at: "2026-12-23T09:00" }),
  R("r_9", { kind: "install", project_id: "p_3", status: "installed", technician_id: "u_1", visit_at: "2026-12-20T09:00" }),
];

test("내 일정은 방문·설치를 날짜순으로 함께, 남의 배정·취소는 빠지고 끝난 건 따로", () => {
  const L = techLists(reqs, me);
  assert.deepEqual(L.mine.map((r) => r.request_id), ["r_2", "r_8", "r_1"]);
  assert.deepEqual(L.done.map((r) => r.request_id), ["r_9", "r_5"]); // 최근 것 먼저, 날짜 없는 건 끝
  assert.deepEqual(L.free.map((r) => r.request_id), ["r_7", "r_3"]);
  assert.deepEqual(L.pickable.map((r) => r.request_id), ["r_2", "r_1", "r_3"]); // 스캔은 방문 신청으로만 올린다
});

test("관리자는 열린 방문 신청을 모두 스캔에 고를 수 있다", () => {
  const L = techLists(reqs, { user_id: "a", role: "admin" });
  assert.deepEqual(L.pickable.map((r) => r.request_id).sort(), ["r_1", "r_2", "r_3", "r_4"]);
});

test("처음 열 탭: 주소 > 신청 번호 > 할 일이 있는 첫 탭", () => {
  const L = techLists(reqs, me), none = techLists([], me);
  assert.equal(homeTab(L, "sent", ""), "sent");
  assert.equal(homeTab(L, "엉뚱", "r_2"), "scan");
  assert.equal(homeTab(L, null, ""), "visits");
  assert.equal(homeTab({ ...none, free: [1] }, null, ""), "new");
  assert.equal(homeTab(none, null, "", 1), "sent");
  assert.equal(homeTab(none, null, ""), "visits");
});

test("일정 묶음: 오늘·내일·이후·지난 날·날짜 미정", () => {
  const today = "2026-12-22";
  assert.equal(dayGroup({ visit_at: "2026-12-22T15:00" }, today), "오늘");
  assert.equal(dayGroup({ preferred_date: "2026-12-23" }, today), "내일");
  assert.equal(dayGroup({ preferred_at: "2026-12-30T14:00:00+09:00" }, today), "이후");
  assert.equal(dayGroup({ visit_at: "2026-12-20T09:00" }, today), "지난 날");
  assert.equal(dayGroup({}, today), "날짜 미정");
});

test("메모는 요소마다 묶고, 안 끝낸 메모가 있는 요소가 먼저·최근 것 먼저", () => {
  const N = (nid, kind, id, o) => ({ nid, kind, id, label: id, at: nid, done_at: null, gone: false, ...o });
  const g = groupNotes([N("1", "wall", "w1", { done_at: "x" }), N("2", "placement", "pl_1"), N("3", "wall", "w1"), N("4", "wall", "w9", { gone: true, done_at: "x" })]);
  assert.deepEqual(g.map((x) => [x.key, x.open, x.notes.map((n) => n.nid)]), [["wall:w1", 1, ["3", "1"]], ["placement:pl_1", 1, ["2"]], ["wall:w9", 0, ["4"]]]);
  assert.equal(g[2].gone, true);
});

test("시간 칸: 날짜와 시각을 나누고 희망 시간은 '희망'", () => {
  assert.deepEqual(splitWhen(reqs[0]), ["12월 24일 (목)", "오후 2:00"]);
  assert.deepEqual(splitWhen({ preferred_date: "2026-12-23", preferred_slot: "am" }), ["12월 23일 (수)", "오전 희망"]);
  assert.deepEqual(splitWhen({}), ["날짜 미정", ""]);
});

test("기사 화면에 설명 문단을 그대로 두지 않는다 (설명은 title)", () => {
  const src = readFileSync(new URL("../../apps/web/js/techpages.js", import.meta.url), "utf8");
  assert.doesNotMatch(src, /class="sub">[^<$]*[요다]\.?</);
  assert.doesNotMatch(src, /class="notice"/);
});
