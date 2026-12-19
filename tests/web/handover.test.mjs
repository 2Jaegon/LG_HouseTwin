// 함께 보는 기준본 화면 도우미 (apps/web/js/handover.js): 항목 묶기, 남은 수, 역할별 탭, 확인 글
import test from "node:test";
import assert from "node:assert/strict";
import { STATE, groupItems, remaining, counts, roleTabs, confirmLine, verDate, isPro, codeText, inboxHtml, follow, edited } from "../../apps/web/js/handover.js";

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
  assert.equal(confirmLine({ role_name: "시공·설치", state: "ok", n: 2 }), "시공·설치 확인함 v2");
  assert.equal(confirmLine({ role_name: "시공·설치", state: "issue", n: 2 }), "시공·설치 문제 있어요 v2");
  assert.equal(confirmLine({ role_name: "설계", state: "recheck", n: 1 }), "설계 다시 확인 (v1에서 확인)");
});

test("기준본 날짜는 몇 월 며칠", () => {
  assert.equal(verDate("2026-12-19T03:10:00+00:00"), "12월 19일");
});

test("받은 집이 있는 계정은 설계와 기사뿐", () => {
  assert.deepEqual(["customer", "designer", "technician", "admin"].map((role) => isPro({ role })), [false, true, true, false]);
  assert.equal(isPro(null), false);
});

test("받는 사람 코드는 부르기 쉽게 세 글자씩", () => assert.equal(codeText("K7M4QX"), "K7M 4QX"));

const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/"/g, "&quot;");
const got = (o) => ({ url_hash: "#/s/tok", project_name: "우리 <집>", role_name: "설계", n: 2, at: "2026-12-19T05:00:00Z", counts: { open: 3, ok: 1, issue: 1, recheck: 2 }, ...o });

test("받은 집 한 줄: 집 이름, 기준본, 남은 확인과 다시 확인", () => {
  const h = inboxHtml([got()], esc);
  assert.match(h, /href="#\/s\/tok"/);
  assert.match(h, /우리 &lt;집>/);
  assert.match(h, /v2/);
  assert.match(h, /남은 확인 5/);
  assert.match(h, /다시 확인 2/);
  assert.match(inboxHtml([got({ counts: { open: 0, ok: 4, issue: 0, recheck: 0 } })], esc), /모두 봤어요/);
  assert.match(inboxHtml([], esc), /아직 받은 집이 없어요/);
});

const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const until = async (ok) => { for (let i = 0; i < 200 && !ok(); i += 1) await wait(10); }; // 느린 PC에서도 기다린다

test("바뀐 게 있을 때만 다시 그리고, 쓰는 중이면 다 쓸 때까지 미룬다", async () => {
  let server = "1", shown = "1", typing = false, drawn = 0;
  const stop = follow({ ask: async () => server, rev: () => shown, busy: () => typing, hidden: () => false, every: 5,
    onNew: async () => { shown = server; drawn += 1; } });
  await wait(40);
  assert.equal(drawn, 0);
  typing = true; server = "2";
  await wait(40);
  assert.equal(drawn, 0, "쓰던 글이 지워지면 안 된다");
  typing = false;
  await until(() => drawn);
  assert.equal(drawn, 1);
  stop(); server = "3";
  await wait(40);
  assert.equal(drawn, 1, "화면을 떠나면 묻지 않는다");
});

test("묻는 사이 쓰기 시작하면 다시 그리지 않고, 쓰는 중에도 실패해도 묻기는 계속한다", async () => {
  let typing = false, drawn = 0, fails = 0, calls = 0;
  const stop = follow({ ask: async () => { calls += 1; if (calls === 1) throw new Error("끊김"); typing = true; await wait(5); return "2"; }, rev: () => "1",
    busy: () => typing, hidden: () => false, every: 5, onNew: () => { drawn += 1; }, onFail: () => { fails += 1; } });
  await until(() => calls > 2);
  stop();
  assert.equal(fails, 1);
  assert.ok(calls > 2, "쓰던 중이어도 끊긴 링크는 알아야 한다");
  assert.equal(drawn, 0);
});

test("바로 묻기(now)는 기다리지 않고 한 번 묻는다", async () => {
  let drawn = 0;
  const stop = follow({ now: true, ask: async () => "1", rev: () => (drawn ? "1" : "null"), hidden: () => false, every: 10000, onNew: () => { drawn += 1; } });
  await until(() => drawn);
  stop();
  assert.equal(drawn, 1);
});

test("고쳐 놓고 안 보낸 칸: 글, 체크, 고르기(모름으로 되돌린 것도)", () => {
  const sel = (value, def) => ({ tagName: "SELECT", value, options: ["", "stairs"].map((v) => ({ value: v, defaultSelected: v === def })) });
  assert.deepEqual([sel("", "stairs"), sel("stairs", "stairs"), sel("", null), sel("stairs", null)].map(edited), [true, false, false, true]);
  assert.deepEqual([{ value: "9", defaultValue: "" }, { value: "9", defaultValue: "9" }].map(edited), [true, false]);
  assert.deepEqual([{ type: "checkbox", checked: false, defaultChecked: true }, { type: "checkbox", checked: true, defaultChecked: true }].map(edited), [true, false]);
});
