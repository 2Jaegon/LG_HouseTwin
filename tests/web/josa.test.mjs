// 이름 뒤 조사 (apps/web/js/josa.js). 실행: node --test tests/web/
import test from "node:test";
import assert from "node:assert/strict";
import { josa } from "../../apps/web/js/josa.js";

test("빌트인 제품 이름처럼 괄호로 끝나면 괄호 앞 마지막 글자로 조사를 고른다", () => {
  const name = "LG 디오스 오브제컬렉션 식기세척기 (빌트인/14인용)";
  assert.equal(josa(name, "과"), "와");
  assert.equal(josa(name, "을"), "를");
  assert.equal(josa("디오스 냉장고 (매직스페이스)", "과"), "와");
  assert.equal(josa("광파오븐 (빌트인)", "을"), "을");
});
