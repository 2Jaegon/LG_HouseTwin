import { describe, expect, it } from "vitest";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const L = require("../n8n/lib/benefit-lib.cjs");

// www.lge.co.kr/robots.txt 'User-agent: *' (2026-11-24 확인). 헤드리스 크롬은 이름 있는 봇이 아니므로 * 규칙을 따른다
describe("robots.txt compliance", () => {
  it("blocks paths disallowed for User-agent * on www.lge.co.kr", () => {
    for (const u of [
      "https://www.lge.co.kr/shop/cart", "https://www.lge.co.kr/add-to-cart/x", "https://www.lge.co.kr/my-page/orders",
      "https://www.lge.co.kr/mkt/ajax/benefit.json", "https://www.lge.co.kr/mkt/commonModule/x", "https://www.lge.co.kr/mkt/event/list.lgajax",
      "https://www.lge.co.kr/mkt/review/1", "https://www.lge.co.kr/search/result?q=tv", "https://www.lge.co.kr/sch?q=1", "https://www.lge.co.kr/m/search",
      "https://www.lge.co.kr/category/ricecooker", "https://www.lge.co.kr/business/my-page",
    ]) expect(L.robotsAllowed(u), u).toBe(false);
  });
  it("allows benefit pages, product pages, the product API host and bestshop", () => {
    for (const u of [
      "https://www.lge.co.kr/benefits/exhibitions/detail-PE00980007", "https://www.lge.co.kr/tvs/oled65c5ena", "https://www.lge.co.kr/mkt/event/detail",
      "https://apiv2.lge.co.kr/model/retrieveMultipleModelInfo", "https://bestshop.lge.co.kr/counselReserve/main/MC11420001",
    ]) expect(L.robotsAllowed(u), u).toBe(true);
  });
  it("drops disallowed links and XHR bodies before they are queued or read", () => {
    const links = L.extractLinks(["https://www.lge.co.kr/benefits/exhibitions/detail-PE1", "https://www.lge.co.kr/mkt/review/3"], "https://www.lge.co.kr/benefits/exhibitions", ".*");
    expect(links).toEqual(["https://www.lge.co.kr/benefits/exhibitions/detail-PE1"]);
    const xhr = L.prepareXhr([{ url: "https://www.lge.co.kr/mkt/ajax/x.json", body: '{"price":1000000}' }, { url: "https://apiv2.lge.co.kr/model/a", body: '{"price":2000000}' }], 1000);
    expect(xhr.forLlm).not.toContain("1000000");
    expect(xhr.forLlm).toContain("2000000");
  });
});

