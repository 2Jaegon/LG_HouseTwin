// 직접 설계하기 패널 머리의 '스타일: … [바꾸기]' (docs/hauni-flow/PLAN.md 2-C). 실행: node --test tests/web/*.test.mjs
// 하우니와 패널은 집 스타일(project.style) 하나를 같이 쓴다. 사진 고르기는 단계 안이 아니라 머리의 [바꾸기] 안으로.
import test from "node:test";
import assert from "node:assert/strict";
import { newFlow, setScope, setWall, setWallRange, flowHtml } from "../../apps/web/js/planflow.js";

const helpers = { products: () => [{ sku: "A", name: "냉장고 A" }], product: () => null, nameOf: (s) => s, wallNo: () => 3 };
const REFS = [{ id: "ref_k03_charcoal_wood", title: "차콜 + 우드" }, { id: "ref_k06_white_smoked_oak", title: "화이트 + 스모크 오크" }];

test("집 스타일로 시작하고, 처음부터 머리에 '스타일: … 바꾸기'를 보여 준다", () => {
  const fs = newFlow({ reference_id: "ref_k03_charcoal_wood", style_label: "다크" });
  assert.equal(fs.reference_id, "ref_k03_charcoal_wood");   // 배치안 요청에 같은 사진이 들어간다
  const h = flowHtml(fs, helpers);
  assert.match(h, /스타일: <b>다크<\/b>/);
  assert.match(h, /바꾸기/);
  assert.doesNotMatch(h, /data-pf-reference/);               // 어디를 설계할지 고르기 전에는 사진 목록을 펼치지 않는다
});

test("스타일을 아직 정하지 않았으면 그렇게 쓴다", () => {
  assert.match(flowHtml(newFlow(), helpers), /스타일: <b>정하지 않음<\/b>/);
});

test("사진 고르기는 단계 사이가 아니라 머리의 접힌 [바꾸기] 안에 있다", () => {
  const fs = newFlow({ style_label: "다크" });
  setScope(fs, "wall"); setWall(fs, "w3"); setWallRange(fs, [0, 3000]);
  fs.references = REFS;
  const h = flowHtml(fs, helpers);
  const head = h.indexOf("<details class=\"pfl-style\""), gallery = h.indexOf("data-pf-reference"), scope = h.indexOf("data-pf-scope");
  assert.ok(head >= 0 && head < scope, "머리가 맨 위");
  assert.ok(gallery > head && gallery < scope, "사진 목록은 머리 안에");
  assert.equal((h.match(/class="reference-gallery"/g) || []).length, 1);   // 단계 끝의 사진 고르기는 없앴다
  assert.match(h.slice(head, scope), /<details class="pfl-style"(?![^>]*open)/);   // 접혀 있다
});
