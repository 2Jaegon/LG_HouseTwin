import { describe, expect, it } from "vitest";
import { collectLinks, isLoadMore, shouldCaptureShots, fetchTabProducts } from "../n8n/browserless/render.js";

// 11/30 누락 점검: 일반 링크(a[href])만 모아서 놓친 페이지들
//  - 베스트샵 이벤트 목록: <a href="javascript:void(0)" data-event-no="EV11089001"> (21개 중 4개만 수집)
//  - LG.com 혜택 메인: <div data-href="/benefits/exhibitions/detail-PE00360001"> (정수기 기획전)
const el = (attrs: Record<string, string>, href?: string) => ({
  href,
  getAttribute: (k: string) => (k in attrs ? attrs[k] : null),
});
const fakeDoc = (origin: string, nodes: { a?: any[]; dataHref?: any[]; eventNo?: any[] }) => ({
  location: { href: origin + "/list", origin },
  querySelectorAll: (sel: string) =>
    sel === "a[href]" ? nodes.a || [] : sel === "[data-href]" ? nodes.dataHref || [] : sel === "a[data-event-no]" ? nodes.eventNo || [] : [],
});

describe("render collectLinks", () => {
  it("keeps normal anchors", () => {
    const doc = fakeDoc("https://www.lge.co.kr", { a: [el({}, "https://www.lge.co.kr/benefits/exhibitions/detail-PE1")] });
    expect(collectLinks(doc)).toEqual(["https://www.lge.co.kr/benefits/exhibitions/detail-PE1"]);
  });

  it("adds data-href targets resolved against the page", () => {
    const doc = fakeDoc("https://www.lge.co.kr", { dataHref: [el({ "data-href": "/benefits/exhibitions/detail-PE00360001" }), el({ "data-href": "javascript:void(0)" })] });
    expect(collectLinks(doc)).toEqual(["https://www.lge.co.kr/benefits/exhibitions/detail-PE00360001"]);
  });

  it("turns BestShop event cards (data-event-no) into detail URLs", () => {
    const doc = fakeDoc("https://bestshop.lge.co.kr", { eventNo: [el({ "data-event-no": "EV11089001" }), el({ "data-event-no": "bad id" })] });
    expect(collectLinks(doc)).toEqual(["https://bestshop.lge.co.kr/event/detail/EV11089001"]);
  });
});

// '더보기' 는 같은 자리에 항목을 더 붙이는 버튼만 누른다.
// 11/30: 라이브 허브의 '더보기' 는 <a href="javascript:crossDomainGl.goUrl('/livecommerce/replay')"> — 누르면 다른 페이지로 가서 링크 0개
describe("render isLoadMore", () => {
  const btn = (tag: string, text: string, href: string | null = null, inChrome = false) => ({
    tagName: tag, innerText: text, offsetParent: {},
    getAttribute: (k: string) => (k === "href" ? href : null),
    closest: () => (inChrome ? {} : null),
  });
  it("clicks a plain 더보기 button (BestShop #moreBtn)", () => {
    expect(isLoadMore(btn("BUTTON", "더보기"))).toBe(true);
  });
  it("clicks a link that stays on the page", () => {
    expect(isLoadMore(btn("A", " 더보기 ", "#"))).toBe(true);
    expect(isLoadMore(btn("A", "더보기", "javascript:void(0);"))).toBe(true);
  });
  it("never clicks a link that navigates", () => {
    expect(isLoadMore(btn("A", "더보기", "javascript:crossDomainGl.goUrl('/livecommerce/replay');"))).toBe(false);
    expect(isLoadMore(btn("A", "더보기", "/benefits/exhibitions"))).toBe(false);
  });
  it("ignores menus and other labels", () => {
    expect(isLoadMore(btn("BUTTON", "더보기", null, true))).toBe(false);
    expect(isLoadMore(btn("BUTTON", "혜택 더보기"))).toBe(false);
  });
});

describe("render shouldCaptureShots", () => {
  it("returns false when shotsFlag is false", () => {
    expect(shouldCaptureShots(false, "이벤트 안내")).toBe(false);
  });
  it("returns false when text already contains 3+ price or percent numbers", () => {
    expect(shouldCaptureShots(true, "10만원 할인 5% 적립 20,000원 쿠폰")).toBe(false);
  });
  it("returns true for image-only event pages with shotsFlag true", () => {
    expect(shouldCaptureShots(true, "베스트샵 단독 오픈 이벤트 안내 배너")).toBe(true);
  });
});

// 12/03 다품목 혜택관(PE00356001): 상품 탭 28개를 누를 때마다 exhibitionDetailMltpl 로 목록을 따로 불러와
//  화면(첫 탭 TV)만 읽던 수집기는 TV 36개만 저장했다. 탭 onclick 에 적힌 실제 분류 이름으로 같은 요청을 보내 모두 모은다
//  (탭 글자 '청소기 A9' 이 아니라 onclick 의 '청소기' 여야 상품이 온다)
describe("render fetchTabProducts", () => {
  const tab = (onclick: string) => ({ getAttribute: (k: string) => (k === "onclick" ? onclick : null) });
  const doc = (path: string, tabs: any[]) => ({
    location: { pathname: path },
    querySelectorAll: (sel: string) => (sel.includes("categoryProductListAjax") ? tabs : []),
  });
  const model = (code: string, eng: string) => ({ modelName: code, modelDisplayName: "LG " + code, categoryName: "탭", subCategoryName: "", categoryEngName: eng,
    modelUrlPath: "https://www.lge.co.kr/product/" + eng + "/" + code.toLowerCase(), obsSellingPrice: 1000000, obsOriginalPrice: "1,200,000", modelStatusCode: "ACTIVE", bulletFeatures: [{ x: 1 }] });

  it("sends one list request per tab with the onclick category name and returns compact rows", async () => {
    const asked: string[] = [];
    const data: Record<string, any[]> = { TV: [model("OLED65C6ENA", "tvs")], "청소기": [model("AS527WA", "vacuum_cleaners")] };
    const fetchFn = async (u: string) => { asked.push(u); const n = decodeURIComponent((u.match(/categoryName=([^&]*)/) || [])[1] || ""); return { json: async () => ({ data: data[n] || [] }) }; };
    const d = doc("/benefits/exhibitions/detail-PE00356001", [tab("categoryProductListAjax(0, 'TV')"), tab("categoryProductListAjax(4, '청소기')"), tab("categoryProductListAjax(9, 'TV')")]);
    const rows = await fetchTabProducts(d, fetchFn);
    expect(asked).toEqual([
      "/benefits/exhibitions/exhibitionDetailMltpl.lgajax?planEventId=PE00356001&categoryName=TV&partnerType=B2C",
      "/benefits/exhibitions/exhibitionDetailMltpl.lgajax?planEventId=PE00356001&categoryName=" + encodeURIComponent("청소기") + "&partnerType=B2C",
    ]);
    expect(rows.map((r: any) => [r.model_code, r.category_eng, r.tab])).toEqual([["OLED65C6ENA", "tvs", "TV"], ["AS527WA", "vacuum_cleaners", "청소기"]]);
    expect(rows[0]).not.toHaveProperty("bulletFeatures");
  });

  it("does nothing on pages without list tabs or without an exhibition id", async () => {
    let called = 0;
    const fetchFn = async () => { called++; return { json: async () => ({ data: [] }) }; };
    expect(await fetchTabProducts(doc("/benefits/exhibitions/detail-PE00356001", []), fetchFn)).toEqual([]);
    expect(await fetchTabProducts(doc("/care-solutions/rentalService-benefits", [tab("categoryProductListAjax(0, 'TV')")]), fetchFn)).toEqual([]);
    expect(called).toBe(0);
  });

  it("keeps going when one tab request fails", async () => {
    const fetchFn = async (u: string) => { if (u.includes("categoryName=TV")) throw new Error("timeout"); return { json: async () => ({ data: [model("F904ND79E", "refrigerators")] }) }; };
    const d = doc("/benefits/exhibitions/detail-PE00356001", [tab("categoryProductListAjax(0, 'TV')"), tab("categoryProductListAjax(1, '냉장고')")]);
    expect((await fetchTabProducts(d, fetchFn)).map((r: any) => r.model_code)).toEqual(["F904ND79E"]);
  });
});
