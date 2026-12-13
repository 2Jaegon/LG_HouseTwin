// 우리 집 정보 화면 도우미: 3D 표시용 변환과 설치 전 확인 목록 글 (판정은 서버가 한다)
import { test } from "node:test";
import assert from "node:assert/strict";

globalThis.localStorage ??= { getItem: () => null, setItem: () => {}, removeItem: () => {} };
globalThis.window ??= globalThis;
globalThis.location ??= { hash: "", origin: "http://localhost", search: "" };
globalThis.document ??= { getElementById: () => null, querySelector: () => null, addEventListener: () => {} };
const { homeMarks, checklistText, utilityQuestion, utilitySideHtml, undoTarget } = await import("../../apps/web/js/homeinfo.js");
test('구형 인원 칩은 변경했을 때만 정확 인원을 함께 바꾸고 미확정 4인 이상을 4명으로 확정하지 않는다',async()=>{
  const {homePeoplePatch}=await import('../../apps/web/js/homeinfo.js');
  assert.equal(typeof homePeoplePatch,'function');
  assert.deepEqual(homePeoplePatch('4인 이상',false),{});
  assert.deepEqual(homePeoplePatch('2인',true),{people_count:2});
  assert.deepEqual(homePeoplePatch('4인 이상',true),{people_count:null});
  assert.deepEqual(homePeoplePatch('unknown',true),{people_count:null});
});

test("위치를 모르는 보유 가전은 3D에 그리지 않는다", () => {
  const m = homeMarks({ owned: [{ id: "o1", category: "refrigerator", place: null, size_m: [0.9, 1.8, 0.7], keep: true },
    { id: "o2", category: "dishwasher", keep: false, size_m: [0.6, 0.85, 0.6], place: { center_xz: [1, 1], yaw_rad: 0, precision: "approx" } }], pins: [] });
  assert.equal(m.owned.length, 1);
  assert.match(m.owned[0].label, /대략/);
  assert.match(m.owned[0].label, /이동 가능/);
});

test("핀 이름표는 종류와 상태를 같이 적는다", () => {
  const m = homeMarks({ owned: [], pins: [{ pin_id: "p", kind: "power", status: "candidate", xz: [0, 0] }] });
  assert.equal(m.pins[0].label, "콘센트 · 신설 후보");
});

test("설치 전 확인 목록에는 제품별 판정과 위치 미확인 가전이 들어가고 성공 확률은 없다", () => {
  const chk = { owned_unlocated: [{ label: "기존 냉장고 위치 확인 필요" }], products: [{ sku: "A", name: "공기청정기", headline: "공간 배치 가능 · 전원 확인 필요",
    utility: { summary: "필수 2항목 중 0항목 확인 완료", plan_kind: "unknown", work_ko: [], missing: [],
      items: [{ status_ko: "현장 확인 필요", label: "콘센트 위치", why: "미확인" }] } }] };
  const t = checklistText(chk, () => null);
  assert.match(t, /기존 냉장고 위치 확인 필요/);
  assert.match(t, /필수 2항목 중 0항목 확인 완료/);
  assert.doesNotMatch(t, /성공|%|급배수/);
});


const NEEDS = { dishwasher: ["power", "water", "drain"], refrigerator: ["power"], air_purifier: ["power"], washer: ["power", "water", "drain"], tv: ["power"] };
const SPACE_CATS = { kitchen: ["refrigerator", "dishwasher"], veranda: ["washer"] };

test("관련 가전을 고르지 않은 공간은 연결점 질문을 하지 않는다", () => {
  assert.equal(utilityQuestion("kitchen", ["tv"], NEEDS, SPACE_CATS), null);
  assert.equal(utilityQuestion("veranda", [], NEEDS, SPACE_CATS), null);
});

test("전원만 필요한 가전이면 급배수 문구를 뺀다", () => {
  assert.equal(utilityQuestion("kitchen", ["refrigerator"], NEEDS, SPACE_CATS), "기존 콘센트를 그대로 사용할 예정인가요?");
  assert.equal(utilityQuestion("living", ["air_purifier", "dishwasher"], NEEDS, SPACE_CATS), "기존 콘센트를 그대로 사용할 예정인가요?");
});

test("급배수가 필요한 가전이 있으면 전원·급배수를 같이 묻는다", () => {
  assert.equal(utilityQuestion("kitchen", ["refrigerator", "dishwasher"], NEEDS, SPACE_CATS), "기존 전원·급배수 연결점을 그대로 사용할 예정인가요?");
  assert.equal(utilityQuestion("other", ["washer"], NEEDS, SPACE_CATS), "기존 전원·급배수 연결점을 그대로 사용할 예정인가요?");
});

test("모델을 아는 보유 가전은 3D에 그 모델로, 이름표에 '보유'를 붙인다", () => {
  const m = homeMarks({ owned: [{ id: "o1", category: "refrigerator", sku: "G646MEE021", keep: true, size_m: [0.9, 1.8, 0.7],
    place: { center_xz: [1, 1], yaw_rad: 0, precision: "exact" } }], pins: [] });
  assert.equal(m.owned[0].sku, "G646MEE021");
  assert.match(m.owned[0].label, /^보유 /);
});


test("배치 화면에는 제품마다 남은 설비 확인 항목만, 공기청정기는 콘센트만", () => {
  const chk = { owned_unlocated: [], products: [
    { placement_id: "a", sku: "AIR", name: "공기청정기", headline: "공간 배치 가능 · 전원 확인 필요",
      utility: { summary: "필수 2항목 중 0항목 확인 완료", items: [
        { status: "site", label: "콘센트 위치" }, { status: "site", label: "전원 연결 조건 (회로·접지)" }] } },
    { placement_id: "b", sku: "DW", name: "식기세척기", headline: "공간 배치 가능 · 연결 조건 확인 완료",
      utility: { summary: "필수 4항목 중 4항목 확인 완료", items: [{ status: "met", label: "급수 위치" }] } }] };
  chk.products[0].utility.needs = ["power"];
  chk.products[1].utility.needs = ["power", "water", "drain"];
  const air = utilitySideHtml({ ...chk, products: [chk.products[0]] }, () => null);
  assert.match(air, /공기청정기/);
  assert.match(air, /콘센트 위치/);
  assert.doesNotMatch(air, /급배수|급수/);
  const both = utilitySideHtml(chk, () => null);
  assert.match(both, /전원·급배수/);
  assert.doesNotMatch(both, /급수 위치/); // 다 확인한 항목은 다시 늘어놓지 않는다
  assert.match(both, /필수 4항목 중 4항목 확인 완료/);
  const h = both;
  assert.doesNotMatch(h, /%/);
  assert.equal(utilitySideHtml({ products: [], owned_unlocated: [] }, () => null), "");
});

test("되돌리기: 그리던 영역의 점이 있으면 점 하나, 없으면 이 창에서 마지막으로 한 일, 없으면 아무것도", () => {
  const hist = [{ type: "pin", id: "pin_1" }, { type: "zone", id: "z_1" }];
  assert.deepEqual(undoTarget([[0, 0]], hist), { type: "point" });
  assert.deepEqual(undoTarget([], hist), { type: "zone", id: "z_1" });
  assert.equal(undoTarget([], []), null);
});

test("핀을 고친 것은 바꾼 칸만 원래 값으로 돌린다 (비어 있던 칸은 null로 지운다)", async () => {
  const { pinBack } = await import("../../apps/web/js/homeinfo.js");
  const p = { pin_id: "p1", kind: "water", xz: [1, 2], wall_id: "w1", height_m: null, route: { length_m: 2, note: null }, conn_checked: false };
  assert.deepEqual(pinBack(p, { height_m: 0.9 }), { height_m: null });
  assert.deepEqual(pinBack(p, { route: null }), { route: { length_m: 2, note: null } });
  assert.deepEqual(pinBack(p, { conn_checked: true }), { conn_checked: false });
  assert.deepEqual(pinBack(p, { xz: [3, 3], wall_id: null }), { xz: [1, 2], wall_id: "w1" });
});

test("지운 핀은 같은 내용으로 다시 만든다 (직접 확인한 출처는 user로)", async () => {
  const { pinBody } = await import("../../apps/web/js/homeinfo.js");
  const p = { pin_id: "p1", kind: "drain", status: "existing", source: "user_confirmed", xz: [1, 2], wall_id: null, height_m: 0.4,
    route: null, conn_checked: true, for_id: null, from_pin: null, zone_id: null, space: "veranda" };
  assert.deepEqual(pinBody(p), { kind: "drain", status: "existing", source: "user", xz: [1, 2], wall_id: null, height_m: 0.4, route: null,
    conn_checked: true, space: "veranda" });
  assert.equal(pinBody({ ...p, zone_id: "z1", from_pin: "p0", status: "candidate", source: "user" }).from_pin, "p0");
  assert.equal("space" in pinBody({ ...p, zone_id: "z1" }), false); // 영역 안 공간은 서버가 다시 정한다
});

test("다시 만들어 번호가 바뀌면 남은 되돌리기 기록도 새 번호를 가리킨다", async () => {
  const { remapHist } = await import("../../apps/web/js/homeinfo.js");
  const h = [{ type: "pin", id: "p1", back: { xz: [0, 0] } }, { type: "pin", id: "p2", make: { from_pin: "p1" } }, { type: "zone", id: "p1" }];
  remapHist(h, "pin", "p1", "p9");
  assert.deepEqual(h.map((t) => t.id), ["p9", "p2", "p1"]);
  assert.equal(h[1].make.from_pin, "p9");
});

test("같은 값으로 다시 저장한 것은 되돌리기에 남기지 않는다", async () => {
  const { sameValues } = await import("../../apps/web/js/homeinfo.js");
  assert.equal(sameValues({ height_m: 0.9 }, { height_m: 0.9 }), true);
  assert.equal(sameValues({ height_m: 0.9 }, { height_m: null }), false);
  assert.equal(sameValues({ name: "창고" }, { purpose: "other", name: "창고" }), true);
  assert.equal(sameValues({ place: null }, { place: null }), true);
});

test("영역·설비 창 탭: 영역·배수·급수·콘센트 차례, 기존 가전은 있을 때만 끝에", async () => {
  const { hpTabs } = await import("../../apps/web/js/homeinfo.js");
  const keys = (h) => [...h.matchAll(/data-tab="(\w+)"/g)].map((m) => m[1]);
  assert.deepEqual(keys(hpTabs("zone", { owned: true })), ["zone", "drain", "water", "power", "owned"]);
  assert.deepEqual(keys(hpTabs("zone", { owned: false })), ["zone", "drain", "water", "power"]);
  const h = hpTabs("water", { owned: false });
  assert.match(h, /role="tablist"/);
  assert.match(h, /data-tab="water"[^>]*aria-selected="true"/);
  assert.match(h, /data-tab="zone"[^>]*aria-selected="false"/);
});

test("고른 것이 속한 탭: 영역·핀 종류·기존 가전", async () => {
  const { tabOf } = await import("../../apps/web/js/homeinfo.js");
  const pins = [{ pin_id: "p1", kind: "drain" }];
  assert.equal(tabOf({ type: "zone", id: "z1" }, pins), "zone");
  assert.equal(tabOf({ type: "pin", id: "p1" }, pins), "drain");
  assert.equal(tabOf({ type: "owned", id: "o1" }, pins), "owned");
  assert.equal(tabOf(null, pins), null);
});

test("영역 용도는 드롭다운이 아니라 늘 보이는 칩, 고른 용도만 눌린 상태", async () => {
  const { purposeChips } = await import("../../apps/web/js/homeinfo.js");
  const h = purposeChips("bathroom");
  assert.doesNotMatch(h, /<select/);
  for (const k of ["kitchen", "living", "bedroom", "room", "bathroom", "dressroom", "utility", "veranda", "other"]) assert.match(h, new RegExp(`data-purpose="${k}"`));
  assert.match(h, /data-purpose="bathroom"[^>]*aria-pressed="true"/);
  assert.equal((h.match(/aria-pressed="true"/g) || []).length, 1);
  assert.equal((purposeChips(null).match(/aria-pressed="true"/g) || []).length, 0);
});
