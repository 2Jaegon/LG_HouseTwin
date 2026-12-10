// 하우니 꾸미기 설계안 카드 (apps/web/js/designplan.js). 실행: node --test tests/web/*.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { designHtml, editHtml } from "../../apps/web/js/designplan.js";

const plan = (over = {}) => ({
  plan_id: "d_1", style: "nordic", style_label: "북유럽",
  reference: { id: "ref_k06_white_smoked_oak", title: "화이트 + 스모크 오크", image: "/img/kitchen-references/ref_k06_white_smoked_oak.webp" },
  parts: [{ space: "kitchen", status: "check", layout_ko: "일자형", apps: [{ category: "dishwasher", name: "LG 디오스 식기세척기", price_krw: 710000 }] },
          { space: "living", status: "ok", label: "TV 하부장 1800" }],
  points: ["마감 조합: 화이트 + 스모크 오크", "주방 일자형에 식기세척기 빌트인", "벽 회벽 · 바닥 오크"],
  left_out: ["아일랜드형: 11평이라 일자형, 아일랜드 없이"], dining: { seats: 2, width_mm: 800 },
  price: { total_krw: 710000, budget_krw: 5000000, within_budget: true }, can_apply: true, ...over,
});
const design = (plans) => ({ known: { text: "2인 가구로 알고 있어요" }, basis: { line: "2인 · 11평 기준으로 일자형 + 2인 식탁을 골랐어요" }, plans });

test("안마다 참고 사진·반영한 점 3개·넣지 못한 것과 까닭을 보여 준다", () => {
  const h = designHtml(design([plan(), plan({ plan_id: "d_2", style_label: "지중해", reference: { id: "ref_k04", title: "미장", image: null } })]), "메시지");
  assert.match(h, /ref_k06_white_smoked_oak\.webp/);
  assert.equal((h.match(/class="dz-point"/g) || []).length, 6);
  assert.match(h, /넣지 못한 것/);
  assert.match(h, /11평이라 일자형/);
  assert.match(h, /2인 · 11평 기준으로/);              // 근거 한 줄
  assert.match(h, /2인 가구로 알고 있어요/);             // 온보딩 답은 다시 묻지 않고 보여 준다
  assert.match(h, /data-pv="d_1"/);
  assert.match(h, /주방<\/b> 일자형/);
  assert.match(h, /거실<\/b> TV 하부장 1800/);
  assert.match(h, /710,000원/);
  assert.doesNotMatch(h, /<img[^>]+null/);              // 사진 없는 안은 그림을 비운다
});

test("막힌 공간은 까닭을 보여 주고, 적용할 수 없는 안은 미리 보기 버튼이 없다", () => {
  const blocked = plan({ parts: [{ space: "kitchen", status: "blocked", reasons: ["주방 벽을 찾지 못했어요"] },
                                 { space: "living", status: "blocked", reasons: ["TV 벽을 찾지 못했어요"] }], can_apply: false });
  const h = designHtml(design([blocked]), "");
  assert.match(h, /주방 벽을 찾지 못했어요/);
  assert.doesNotMatch(h, /data-pv=/);
});

test("가격은 서버 값 그대로, 예산을 넘으면 넘는다고 쓴다", () => {
  const over = plan({ price: { total_krw: 6200000, budget_krw: 5000000, within_budget: false } });
  assert.match(designHtml(design([over]), ""), /예산 5,000,000원을 넘어요/);
});

test("고치기 미리 보기는 바뀌는 것만 목록으로 보여 주고 세 버튼을 둔다", () => {
  const h = editHtml({ message: "디자인만 화이트 우드로 바꿀게요", changes: [
    { kind: "finish.change", label: "장 문 색: 웜화이트 → 화이트 우드" },
    { kind: "appliance.add", label: "식기세척기 넣기" }] });
  assert.match(h, /장 문 색: 웜화이트 → 화이트 우드/);
  assert.match(h, /식기세척기 넣기/);
  assert.match(h, /이대로 바꾸기/);
  assert.match(h, /하나씩 고르기/);
  assert.match(h, /취소/);
});

test("안내(notes)는 '넣지 못한 것'과 따로, 근거 한 줄·스타일 이름은 두 번 쓰지 않는다 (브라우저 점검)", () => {
  const line = "2인 · 11평 기준으로 일자형 + 2인 식탁을 골랐어요";
  const p = plan({ style_label: "화이트", reference: { id: "r", title: "화이트 · 일체형 가전장과 타일 바닥", image: null },
                   left_out: [], notes: ["살 주방 가전을 몰라 냉장고·인덕션으로 골랐어요"] });
  const h = designHtml(design([p]), `화이트 느낌으로 주방·거실 1안을 만들었어요. ${line}.`);
  assert.equal(h.split(line).length - 1, 1);                // 메시지에 있으면 근거 줄을 또 쓰지 않는다
  assert.doesNotMatch(h, /화이트 · 화이트/);
  assert.match(h, /<b>화이트 · 일체형 가전장과 타일 바닥<\/b>/);
  assert.doesNotMatch(h, /넣지 못한 것/);                   // 빠진 것이 없으면 접는 칸도 없다
  assert.match(h, /class="kit-note dz-notes"[^>]*>살 주방 가전을 몰라/);
  assert.match(designHtml(design([plan()]), "메시지"), /2인 · 11평 기준으로/); // 메시지에 없으면 근거 줄을 보인다
});
