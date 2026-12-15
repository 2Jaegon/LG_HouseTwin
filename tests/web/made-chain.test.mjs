// 만들기가 끝나 MADE가 먼저 오면 onMade가 아직 선언 전인 chain을 써서 ReferenceError가 나고 집이 안 그려졌다 (운영 12-15)
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

const src = fs.readFileSync(new URL("../../apps/web/js/remodel.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");

test("다시 읽기 차례(chain)는 MADE를 듣는 onMade보다 먼저 선언한다", () => {
  const decl = src.indexOf("let chain = Promise.resolve();"), made = src.indexOf("const onMade = async () => {");
  assert.ok(decl > 0 && made > 0, "둘 다 있어야 한다");
  assert.ok(decl < made, "chain 선언이 onMade 앞에 있어야 한다");
  assert.equal(src.split("let chain = Promise.resolve();").length, 2, "한 번만 선언");
});
