// 로그인·회원가입 창에 무엇이 보이는가 (apps/web/js/authview.js). 실행: node --test tests/web/*.test.mjs
// 지예 (2026-12-07): 로그인 화면이 어색하다, 고객·기사 고르는 것도. 로그인은 서버가 계정 종류를 알아서 고를 게 없다.
import test from "node:test";
import assert from "node:assert/strict";
import { authHtml } from "../../apps/web/js/authview.js";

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
  assert.deepEqual(links(h), ["signup:customer", "signup:technician"]); // 가입은 고객이 기본, 기사 가입은 그 아래
});

test("기사 화면에서 연 로그인 창은 '기사 로그인'이고 가입 링크도 기사가 먼저다", () => {
  const h = html({ role: "technician" });
  assert.equal(title(h), "기사 로그인");
  assert.deepEqual(names(h), ["email", "password"]);
  assert.deepEqual(links(h), ["signup:technician", "signup:customer"]);
});

test("고객 가입은 이름까지만 묻고, 기사 가입으로 갈 수 있다", () => {
  const h = html({ mode: "signup" });
  assert.equal(title(h), "회원가입");
  assert.deepEqual(names(h), ["email", "password", "name"]);
  assert.match(h, /autocomplete="new-password"[^>]*minlength="8"/);
  assert.deepEqual(links(h), ["login:customer", "signup:technician"]);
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

test("옆 사진은 꾸밈이라 읽어 주지 않고 설명 글도 달지 않는다", () => {
  const h = html({});
  assert.match(h, /<div class="auth-pic" aria-hidden="true"><img src="img\/hero-kitchen\.webp" alt=""[^>]*><\/div>/);
  assert.doesNotMatch(h, /figcaption/);
});
