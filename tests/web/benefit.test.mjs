// 할인 표시 (apps/web/js/benefit.js). 실행: node --test tests/web/*.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { priceTagHtml, cartOf, cartHtml } from "../../apps/web/js/benefit.js";

const ON = { status: "적용", coupon_krw: 150000, price_after_coupon_krw: 1790000, card_krw: 125300, max_benefit_price_krw: 1664700 };
const CHECK = { status: "확인 필요", coupon_krw: 0, price_after_coupon_krw: 2190000, card_krw: 0, reason: "할인 시트 판매가(2,250,000원)가 지금 판매가와 달라요" };
const row = (method, kind, rate, cap, min) => ({ method, kind, rate, cap_krw: cap, min_krw: min, label: "" });
const META = {
  checked_at: "2026-12-02 15:28:06 KST", notice: "최종 혜택은 결제 시점의 LGE.COM·카드사 안내가 우선이에요.",
  card: { monthly_cap_krw: 1000000, issuers: ["신한", "현대", "우리카드"], rate: 7 },
  payments: { COOK: [row("신한", "결제일 할인", 7, 1000000, 500000), row("현대", "결제일 할인", 7, 1000000, 500000),
    row("카카오페이", "간편결제", 8, 1000000, null), row("토스페이", "간편결제", 1, 20000, null), row("LGE.COM 신한카드", "제휴카드", 10, 1000000, 500000)] },
  bundles: [{ a: "COOK", b: "DISH", a_bundle_krw: 1700000, a_discount_krw: 240000, b_bundle_krw: 900000, b_discount_krw: 100000, source_url: "https://www.lge.co.kr/x" }],
  offers: [
    { id: "m", title: "캐시백 지급(다품목)", kind: "다품목", cats: [], max_krw: 6250000, end: "2026-12-23", condition: "간편 결제 시 다품목 캐시백 적용 제외", source_url: "https://www.lge.co.kr/m" },
    { id: "w", title: "웨딩 인증 쿠폰", kind: "조건부", cats: ["cooktop"], max_krw: 300000, end: "2026-12-31", condition: "웨딩 인증", source_url: "https://www.lge.co.kr/w" },
    { id: "t", title: "TV 이벤트", kind: "조건부", cats: ["tv"], max_krw: 100000, end: "상시", condition: "", source_url: "https://www.lge.co.kr/t" },
  ],
};
const COOK = { sku: "COOK", price: 1940000, b: ON, cat: "cooktop" };
const DISH = { sku: "DISH", price: 1000000, b: { ...ON, coupon_krw: 50000, price_after_coupon_krw: 950000, card_krw: 0 }, cat: "dishwasher" };

test("제품 가격 한 줄: 쿠폰, 확인 필요, 할인 없음", () => {
  assert.match(priceTagHtml(1940000, ON), /<s>1,940,000원<\/s>.*1,790,000원/);
  assert.match(priceTagHtml(2190000, CHECK), /할인 확인 필요/);
  assert.equal(priceTagHtml(450000, null), `<span class="bn-now">450,000원</span>`);
  assert.equal(priceTagHtml(null, null), "");
});

test("합계: 쿠폰은 확정 할인으로 빼고, 판매가가 다른 제품과 가격 없는 제품은 따로 센다", () => {
  const c = cartOf([COOK, { sku: "X", price: 2190000, b: CHECK }, { sku: "Y", price: null, b: null }], META);
  assert.equal(c.list, 1940000 + 2190000);
  assert.equal(c.coupon, 150000);
  assert.equal(c.after, c.list - 150000);
  assert.equal(c.check, 1);
  assert.equal(c.unknown, 1);
});

test("단짝 번들: 두 제품을 같이 놓고 쿠폰가보다 쌀 때만 번들가로 합계를 낸다", () => {
  const c = cartOf([COOK, DISH], META);
  assert.equal(c.after, 1700000 + 900000); // 쿠폰가 1,790,000+950,000보다 140,000원 싸다
  assert.equal(c.coupon, 0);
  assert.equal(c.bundle, 340000);
  assert.deepEqual(c.pairs.map((p) => [p.a, p.b]), [["COOK", "DISH"]]);
  // 한쪽만 있으면 번들 없음
  assert.equal(cartOf([COOK], META).bundle, 0);
  // 번들가가 쿠폰가보다 비싸면 쿠폰
  const dear = { ...META, bundles: [{ ...META.bundles[0], a_bundle_krw: 1900000, a_discount_krw: 40000 }] };
  assert.equal(cartOf([COOK, DISH], dear).bundle, 0);
  // 시트 판매가가 지금 판매가와 다르면 번들도 안 쓴다
  assert.equal(cartOf([COOK, { ...DISH, price: 990000 }], META).bundle, 0);
});

test("결제 수단: 자동이면 할인이 가장 큰 수단, 금액은 결제 금액 × 할인율에서 100원 미만 버림", () => {
  const c = cartOf([COOK], META);
  assert.equal(c.pay.method, "카카오페이");
  assert.equal(c.pay.amount, 143200); // 1,790,000 × 8%
  assert.equal(c.pay.auto, true);
  const s = cartOf([COOK], META, { method: "신한" });
  assert.equal(s.pay.amount, 125300); // 시트 카드할인액과 같다
  assert.equal(s.pay.auto, false);
  assert.match(cartHtml(s, META), /신한으로 결제 시/);
});

test("결제 수단: 제휴카드는 켰을 때만 고른다", () => {
  assert.notEqual(cartOf([COOK], META).pay.method, "LGE.COM 신한카드");
  const c = cartOf([COOK], META, { affiliate: true });
  assert.equal(c.pay.method, "LGE.COM 신한카드");
  assert.equal(c.pay.amount, 179000);
  const off = cartOf([COOK], META, { method: "LGE.COM 신한카드" }); // 꺼져 있으면 고를 수 없어 자동으로
  assert.equal(off.pay.auto, true);
  assert.equal(off.pay.method, "카카오페이");
});

test("결제 수단: 최소 결제 금액에 못 미치면 0원과 모자란 금액, 한도를 넘으면 자른다", () => {
  const small = { sku: "COOK", price: 400000, b: null, cat: "cooktop" };
  const c = cartOf([small], META, { method: "신한" });
  assert.equal(c.pay.amount, 0);
  assert.equal(c.pay.short, 100000);
  const big = Array.from({ length: 10 }, () => COOK);
  const t = cartOf(big, META, { method: "토스페이" });
  assert.equal(t.pay.amount, 20000);
  assert.equal(t.pay.capped, true);
});

test("결제 수단: 결제혜택 표가 없는 제품은 카드 결제일 할인 규칙(대상 카드사)으로, 그마저 없으면 빠진 개수", () => {
  const solo = { sku: "SOLO", price: 1000000, b: { ...ON, coupon_krw: 0, price_after_coupon_krw: 1000000, card_krw: 70000 }, cat: "tv" };
  const c = cartOf([solo, { sku: "NO", price: 500000, b: null, cat: "tv" }], META, { method: "우리" });
  assert.equal(c.pay.amount, 70000);
  assert.equal(c.pay.missing, 1);
  assert.ok(cartOf([solo], META).methods.includes("우리"));
});

test("조건부 혜택: 금액 없이 목록만, 다품목은 서로 다른 제품군 2개 이상일 때", () => {
  const one = cartOf([COOK], META);
  assert.deepEqual(one.multi, []);
  assert.deepEqual(one.others.map((o) => o.id), ["w"]); // TV 이벤트는 놓은 제품과 상관없다
  assert.deepEqual(cartOf([COOK, DISH], META).multi.map((o) => o.id), ["m"]);
  assert.deepEqual(cartOf([COOK, COOK], META).multi, []);
});

test("합계 HTML: 간단히(오른쪽 합계)는 합계와 결제 수단 한 줄만", () => {
  const h = cartHtml(cartOf([COOK, DISH], META), META);
  assert.match(h, /2,600,000원/);
  assert.match(h, /단짝 번들 -340,000원/);
  assert.match(h, /카카오페이로 결제 시.*최대 136,000원 더/);
  assert.doesNotMatch(h, /<select/);
  assert.doesNotMatch(h, /다품목/);
  assert.match(h, /12\/2 15:28 기준/);
});

test("합계 HTML: 신청 창은 결제 수단 고르기·제휴카드·다품목 안내·확인 필요 목록까지", () => {
  const c = cartOf([COOK, DISH], META, { method: "카카오페이" });
  const h = cartHtml(c, META, { full: true });
  assert.match(h, /<select[^>]*data-bn-method/);
  assert.match(h, /<option value="카카오페이" selected>/);
  assert.match(h, /data-bn-aff/);
  assert.match(h, /캐시백 지급\(다품목\)/);
  assert.match(h, /간편 결제 시 다품목 캐시백 적용 제외/);
  assert.match(h, /<details[^>]*>.*확인 필요 혜택 1개/s);
  assert.match(h, /rel="noopener noreferrer"/);
});

test("합계 HTML: 간편결제를 고르면 다품목 캐시백이 빠질 수 있다고 알린다", () => {
  const kakao = cartHtml(cartOf([COOK, DISH], META, { method: "카카오페이" }), META, { full: true });
  assert.match(kakao, /간편결제로 내면 다품목 캐시백은 빠질 수 있어요/);
  const card = cartHtml(cartOf([COOK, DISH], META, { method: "신한" }), META, { full: true });
  assert.doesNotMatch(card, /빠질 수 있어요/);
});

test("합계 HTML: 할인도 결제 수단도 없으면 아무것도 안 붙인다", () => {
  assert.equal(cartHtml(cartOf([{ sku: "Z", price: 450000, b: null, cat: "tv" }], { ...META, offers: [] }), META), "");
});

test("합계 HTML: 글자는 이스케이프한다", () => {
  const m = { ...META, offers: [{ ...META.offers[1], title: "<b>x</b>" }] };
  assert.doesNotMatch(cartHtml(cartOf([COOK], m), m, { full: true }), /<b>x<\/b>/);
});
