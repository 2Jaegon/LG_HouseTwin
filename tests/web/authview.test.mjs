// 로그인·회원가입 창에 무엇이 보이는가 (apps/web/js/authview.js). 실행: node --test tests/web/*.test.mjs
// 지예 (2026-12-07): 로그인 화면이 어색하다, 고객·기사 고르는 것도. 로그인은 서버가 계정 종류를 알아서 고를 게 없다.
import test from "node:test";
import assert from "node:assert/strict";
import { authHtml, checkAuth } from "../../apps/web/js/authview.js";

const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const html = (o) => authHtml({ mode: "login", role: "customer", ...o }, esc);
const names = (h) => [...h.matchAll(/<input [^>]*name="([a-z_]+)"/g)].map((m) => m[1]);
const links = (h) => [...h.matchAll(/data-go="([a-z]+:[a-z]+)"/g)].map((m) => m[1]);
const title = (h) => h.match(/<h2 id="authH">([^<]+)<\/h2>/)[1];

test("로그인 창에는 고객·기사 고르기가 없고 이메일과 비밀번호만 묻는다", () => {
  const h = html({});
  assert.doesNotMatch(h, /role="radio"|role-pick|data-role=/);
  assert.deepEqual(names(h), ["email", "password"]);
  assert.equal(title(h), "로그인");
  assert.match(h, /autocomplete="current-password"/);
  assert.deepEqual(links(h), ["signup:customer", "signup:designer", "signup:technician"]); // 가입은 고객이 기본, 설계·기사 가입은 그 아래
});

test("기사 화면에서 연 로그인 창은 '기사 로그인'이고 가입 링크도 기사가 먼저다", () => {
  const h = html({ role: "technician" });
  assert.equal(title(h), "기사 로그인");
  assert.deepEqual(names(h), ["email", "password"]);
  assert.deepEqual(links(h), ["signup:technician", "signup:customer"]);
});

test("고객 가입은 이름까지만 묻고, 설계·기사 가입으로 갈 수 있다", () => {
  const h = html({ mode: "signup" });
  assert.equal(title(h), "회원가입");
  assert.deepEqual(names(h), ["email", "password", "name"]);
  assert.match(h, /autocomplete="new-password"[^>]*minlength="8"/);
  assert.deepEqual(links(h), ["login:customer", "signup:designer", "signup:technician"]);
});

test("설계 가입은 고객처럼 이름까지만 묻고 승인 없이 쓴다", () => {
  const h = html({ mode: "signup", role: "designer" });
  assert.equal(title(h), "설계 회원가입");
  assert.deepEqual(names(h), ["email", "password", "name"]);
  assert.doesNotMatch(h, /승인/);
  assert.deepEqual(links(h), ["login:designer", "signup:customer"]);
  assert.equal(title(html({ role: "designer" })), "설계 로그인");
});

test("기사 가입은 서비스센터·사번·연락처를 더 묻고 승인이 필요하다고 알린다", () => {
  const h = html({ mode: "signup", role: "technician" });
  assert.equal(title(h), "기사 회원가입");
  assert.deepEqual(names(h), ["email", "password", "name", "center", "employee_no", "phone"]);
  assert.match(h, /승인/);
  assert.deepEqual(links(h), ["login:technician", "signup:customer"]);
});

test("왜 로그인해야 하는지 보여 주고, 글자는 그대로 넣지 않고 바꿔서 넣는다", () => {
  const h = html({ reason: "<b>저장하려면</b> 로그인해 주세요." });
  assert.match(h, /&lt;b&gt;저장하려면&lt;\/b&gt; 로그인해 주세요\./);
  assert.doesNotMatch(html({}), /class="auth-reason"/);
});

test("보내기 전에 빠진 칸을 칸 순서대로 알려 준다 (조사는 받침에 맞게)", () => {
  const v = { email: "", password: "", name: "" };
  assert.deepEqual(checkAuth(v, true), { field: "email", msg: "이메일을 넣어 주세요" });
  assert.deepEqual(checkAuth({ ...v, email: "a@b.co" }, true), { field: "password", msg: "비밀번호를 넣어 주세요" });
  assert.deepEqual(checkAuth({ ...v, email: "a@b.co", password: "12345678" }, true), { field: "name", msg: "이름을 넣어 주세요" });
  assert.deepEqual(checkAuth({ email: "a@b.co", password: "12345678", name: "지", center: "", employee_no: "", phone: "" }, true),
    { field: "center", msg: "서비스센터를 넣어 주세요" });
  // 구글 기사 가입 창에는 소속 칸만 있다
  assert.deepEqual(checkAuth({ center: "강남", employee_no: " ", phone: "" }, true), { field: "employee_no", msg: "사번을 넣어 주세요" });
  assert.equal(checkAuth({ email: " a@b.co ", password: "12345678", name: "지" }, true), null);
});

test("이메일 모양과 비밀번호 길이는 가입에서만 본다 (서버가 모양을 안 보는 관리자 계정의 로그인을 막지 않게)", () => {
  assert.deepEqual(checkAuth({ email: "bad", password: "12345678", name: "지" }, true), { field: "email", msg: "이메일 주소를 확인해 주세요" });
  assert.deepEqual(checkAuth({ email: "a@b.co", password: "123", name: "지" }, true), { field: "password", msg: "비밀번호는 8자 이상이어야 해요" });
  assert.equal(checkAuth({ email: "admin@local", password: "123" }, false), null);
});

test("비밀번호는 눌러서 볼 수 있고, 오류 글은 칸에 이을 수 있게 이름표가 있다", () => {
  for (const mode of ["login", "signup"]) {
    const h = html({ mode });
    assert.match(h, /<button type="button" class="pw-see" aria-controls="aPw">보기<\/button>/);
    assert.match(h, /<p class="auth-err" id="authErr" role="alert" hidden><\/p>/);
  }
});

test("옆 사진은 꾸밈이라 읽어 주지 않고 설명 글도 달지 않는다", () => {
  const h = html({});
  assert.match(h, /<div class="auth-pic" aria-hidden="true"><img src="img\/hero-kitchen\.webp" alt=""[^>]*><\/div>/);
  assert.doesNotMatch(h, /figcaption/);
});
