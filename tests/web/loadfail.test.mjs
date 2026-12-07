import test from "node:test";
import assert from "node:assert/strict";
import { loadFailInfo } from "../../apps/web/js/loadfail.js";

const err = (status, message = "x") => Object.assign(new Error(message), status ? { status } : {});

test("권한이 없으면(401·403) 받은 링크 전체로 다시 열라고 하고, 다시 시도는 권하지 않는다", () => {
  for (const s of [401, 403]) {
    const f = loadFailInfo(err(s, "Unauthorized"));
    assert.equal(f.title, "집을 불러오지 못했어요");
    assert.match(f.reason, /이 집을 볼 권한이 없어요\. 받은 링크 전체\(…\?t=…\)로 다시 열어 주세요/);
    assert.match(f.reason, new RegExp(`${s}`));
    assert.equal(f.retry, false);
  }
});

test("서버 오류(5xx)는 잠시 뒤 다시 시도하게 하고 코드를 같이 보인다", () => {
  const f = loadFailInfo(err(502, "Bad Gateway"));
  assert.match(f.reason, /서버에 연결하지 못했어요\. 잠시 뒤 다시 시도해 주세요/);
  assert.match(f.reason, /502/);
  assert.equal(f.retry, true);
});

test("연결 자체가 안 되면(상태 코드 없음) 같은 안내, 코드는 붙이지 않는다", () => {
  const f = loadFailInfo(new TypeError("Failed to fetch"));
  assert.equal(f.reason, "서버에 연결하지 못했어요. 잠시 뒤 다시 시도해 주세요");
  assert.equal(f.retry, true);
});

test("그 밖의 오류는 서버가 준 까닭과 코드를 보이고 다시 시도할 수 있다", () => {
  const f = loadFailInfo(err(422, "잘못된 요청"));
  assert.match(f.reason, /잘못된 요청/);
  assert.match(f.reason, /422/);
  assert.equal(f.retry, true);
});
