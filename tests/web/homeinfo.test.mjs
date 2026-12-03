// 우리 집 정보 화면 도우미: 3D 표시용 변환과 설치 전 확인 목록 글 (판정은 서버가 한다)
import { test } from "node:test";
import assert from "node:assert/strict";

globalThis.localStorage ??= { getItem: () => null, setItem: () => {}, removeItem: () => {} };
globalThis.window ??= globalThis;
globalThis.location ??= { hash: "", origin: "http://localhost", search: "" };
globalThis.document ??= { getElementById: () => null, querySelector: () => null, addEventListener: () => {} };
const { homeMarks, checklistText } = await import("../../apps/web/js/homeinfo.js");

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
