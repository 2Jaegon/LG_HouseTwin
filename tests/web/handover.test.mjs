// 함께 보는 기준본 화면 도우미 (apps/web/js/handover.js): 항목 묶기, 남은 수, 역할별 탭, 확인 글
import test from "node:test";
import assert from "node:assert/strict";
import { STATE, groupItems, remaining, counts, roleTabs, confirmLine, verDate } from "../../apps/web/js/handover.js";

const it = (id, state, placement_id = null, kind = "check") => ({ id, state, placement_id, kind, label: id });
const products = [{ placement_id: "pl_1", name: "냉장고" }, { placement_id: "pl_2", name: "식기세척기" }];

test("제품마다 한 묶음, 집 항목은 맨 뒤 '집' 묶음", () => {
  const g = groupItems([it("a", "open", "pl_2"), it("h", "ok", null, "schedule"), it("b", "ok", "pl_1"), it("c", "issue", "pl_2")], products);
  assert.deepEqual(g.map((x) => x.title), ["식기세척기", "냉장고", "집"]);
  assert.deepEqual(g[0].items.map((x) => x.id), ["a", "c"]);
});

test("사라진 제품 항목은 모델 이름 대신 '빠진 제품'", () => {
  const g = groupItems([it("a", "gone", "pl_9")], products);
  assert.equal(g[0].title, "빠진 제품");
});

test("남은 수는 아직 안 본 것과 다시 확인할 것만", () => {
  const xs = [it("a", "open"), it("b", "recheck"), it("c", "ok"), it("d", "issue"), it("e", "gone")];
  assert.equal(remaining(xs), 2);
  assert.deepEqual(counts(xs), { open: 1, ok: 1, issue: 1, recheck: 1 });
});

test("놓은 제품이 없으면 제품 탭이 없고, 집 정보가 없으면 집 정보 탭도 없다", () => {
  assert.deepEqual(roleTabs({ role: "designer", products: [], profile: { journey: null, move_date: "2027-01-10" } }).map((t) => t[0]), ["todo", "plan", "home"]);
  assert.deepEqual(roleTabs({ role: "designer", products, profile: { journey: "remodel", access: null } }).map((t) => t[0]), ["todo", "plan", "products"]);
});

test("상태 다섯 가지 모두 글자와 색이 있다", () => {
  for (const k of ["open", "ok", "issue", "recheck", "gone"]) assert.ok(STATE[k][0] && STATE[k][1], k);
});

test("설치 전 확인 줄 옆 글: 누가·어느 기준본", () => {
  assert.equal(confirmLine({ role_name: "설치기사", state: "ok", n: 2 }), "설치기사 확인함 v2");
  assert.equal(confirmLine({ role_name: "설치기사", state: "issue", n: 2 }), "설치기사 문제 있어요 v2");
  assert.equal(confirmLine({ role_name: "설계·시공", state: "recheck", n: 1 }), "설계·시공 다시 확인 (v1에서 확인)");
});

test("기준본 날짜는 몇 월 며칠", () => {
  assert.equal(verDate("2026-12-19T03:10:00+00:00"), "12월 19일");
});
