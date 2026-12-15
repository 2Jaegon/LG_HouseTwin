// 하우니 배치 추천 카드: 맞는 영역에 자리가 없어 다른 곳에 놓은 가전 안내 (apps/web/js/comboaway.js)
import test from "node:test";
import assert from "node:assert/strict";
import { awayHtml } from "../../apps/web/js/comboaway.js";

test("주방에 자리가 없어 다른 곳에 놓은 가전을 영역별로 한 줄씩 알린다", () => {
  const html = awayHtml([{ name: "식기세척기", area: "주방" }, { name: "냉장고", area: "주방" }]);
  assert.equal(html, `<p class="hint-sm">주방 영역에 자리가 없어 식기세척기, 냉장고는 다른 곳에 놓았어요.</p>`);
  assert.match(awayHtml([{ name: "정수기", area: "주방" }]), /정수기는 다른 곳에/);
});

test("다른 곳에 놓은 것이 없으면 아무것도 안 띄운다", () => {
  assert.equal(awayHtml([]), "");
  assert.equal(awayHtml(undefined), "");
});
