// API 호출이 실패했을 때 화면에 보일 말: 브라우저 영어 오류("Failed to fetch")나 빈 말이 그대로 뜨지 않게
import test from "node:test";
import assert from "node:assert/strict";

globalThis.window = {};
globalThis.location = { hash: "" };
globalThis.document = { getElementById: () => null };
globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
const { api } = await import("../../apps/web/js/core.js");

const failWith = async (fetchImpl) => {
  globalThis.fetch = fetchImpl;
  try { await api("/api/projects/p_1/finishes", { method: "POST", body: "{}" }); } catch (e) { return e; }
  assert.fail("실패해야 한다");
};

test("서버에 닿지 못하면(fetch 실패) 영어 오류 대신 우리말 안내를 낸다", async () => {
  const e = await failWith(async () => { throw new TypeError("Failed to fetch"); });
  assert.equal(e.message, "서버에 연결하지 못했어요. 잠시 뒤 다시 시도해 주세요");
  assert.equal(e.status, undefined); // 상태 코드가 없어야 loadFailInfo가 '연결 안 됨'으로 본다
});

test("서버 오류(5xx)에 까닭이 없으면 빈 말 대신 안내와 코드를 낸다", async () => {
  const e = await failWith(async () => ({ ok: false, status: 502, statusText: "", json: async () => { throw new SyntaxError("not json"); } }));
  assert.equal(e.message, "서버에 연결하지 못했어요. 잠시 뒤 다시 시도해 주세요 (오류 502)");
  assert.equal(e.status, 502);
});

test("형식 검사 오류(422 목록)는 원본 JSON 대신 우리말로: 넣은 값(비밀번호)이 화면에 나오면 안 된다", async () => {
  const detail = [{ type: "string_too_short", loc: ["body", "password"], msg: "String should have at least 8 characters", input: "123secret" }];
  const e = await failWith(async () => ({ ok: false, status: 422, statusText: "", json: async () => ({ detail }) }));
  assert.equal(e.message, "입력한 값을 다시 확인해 주세요");
  assert.equal(e.status, 422);
});

test("서버가 까닭(detail)을 주면 그 말을 그대로 쓴다", async () => {
  const e = await failWith(async () => ({ ok: false, status: 422, statusText: "", json: async () => ({ detail: "색을 찾을 수 없어요" }) }));
  assert.equal(e.message, "색을 찾을 수 없어요");
  assert.equal(e.status, 422);
});
