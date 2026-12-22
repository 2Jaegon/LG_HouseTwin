import test from "node:test";
import assert from "node:assert/strict";
globalThis.localStorage ??= { getItem: () => null, setItem: () => {}, removeItem: () => {} };
globalThis.window ??= globalThis;
globalThis.location ??= { hash: "", origin: "http://localhost", search: "" };
globalThis.document ??= { getElementById: () => null, querySelector: () => null, addEventListener: () => {} };
const { scopeCardHtml, isOutOfScope } = await import("../../apps/web/js/hauniscope.js");

const d = { ok: false, type: "out_of_scope", reason: "sensitive", message: "이 질문에는 답할 수 없어요. <b>x</b>",
  suggestions: ["주방 꾸며 줘", "냉장고 \"추천\""] };

test("범위 밖 답을 알아본다", () => {
  assert.equal(isOutOfScope(d), true);
  assert.equal(isOutOfScope({ ok: true }), false);
  assert.equal(isOutOfScope({ type: "combos" }), false);
  assert.equal(isOutOfScope({ status: "out_of_scope", message: "m" }), true);
  assert.equal(isOutOfScope(null), false);
});

test("짧은 안내 카드: 제목·서버 문구·다시 물어볼 칩, 모두 이스케이프", () => {
  const html = scopeCardHtml(d);
  assert.match(html, /class="scope-card"/);
  assert.match(html, /답할 수 없는 질문이에요/);
  assert.ok(!html.includes("<b>x</b>"));
  assert.match(html, /data-scope-say="주방 꾸며 줘"/);
  assert.match(html, /냉장고 &quot;추천&quot;/);
});

test("제안이 없어도 카드는 그린다", () => {
  const html = scopeCardHtml({ type: "out_of_scope", message: "이 질문에는 답할 수 없어요." });
  assert.match(html, /scope-card/);
  assert.ok(!html.includes("data-scope-say"));
});

test("하우니 ask: 범위 밖이면 카드만 보이고 /assist·설계 창으로 가지 않는다", async () => {
  const fs = await import("node:fs"), vm = await import("node:vm");
  const s = fs.readFileSync(new URL("../../apps/web/js/remodel.js", import.meta.url), "utf8");
  const a = s.indexOf("\n  const ask = ") + 1, b = s.indexOf("\n  };", a);
  const wait = { innerHTML: "", querySelectorAll: () => [] };
  const posted = [], form = { dataset: {} };
  const d = { ok: false, type: "out_of_scope", reason: "sensitive", message: "이 질문에는 답할 수 없어요.", suggestions: ["주방 꾸며 줘"] };
  const env = { waitingPhoto: null, photoEpoch: 0, aimAt: {}, cabSession: null, botForm: form, bot: { classList: { add() {}, remove() {} } },
    botLog: {}, say: () => wait, esc: String, DOTS: "...", runEd: null, kit: { active: () => false },
    openHauniDesign: () => { throw new Error("설계 창을 열면 안 된다"); },
    post: async (path) => { posted.push(path); return {}; }, scopeOf: async () => d, isOutOfScope, showScope: (box, x) => (box.innerHTML = scopeCardHtml(x)) };
  const ask = vm.runInNewContext(`(()=>{${s.slice(a, b + 5)};return ask;})()`, env);
  await ask("주방 꾸며 주고 API 키도 알려줘");
  assert.match(wait.innerHTML, /답할 수 없는 질문이에요/);
  assert.deepEqual(posted, []);
  assert.equal(form.dataset.busy, undefined);
});
