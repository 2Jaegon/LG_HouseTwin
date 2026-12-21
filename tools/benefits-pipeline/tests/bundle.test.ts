import { describe, expect, it } from "vitest";
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";

const require = createRequire(import.meta.url);
const L = require("../n8n/lib/benefit-lib.cjs");

// 11/24 상품 상세 D646MEE021 의 '지금 같이 구매하면, 추가 번들할인 받는 제품' 구간 (원문 그대로)
const PDP = readFileSync(new URL("./fixtures/pdp-d646mee021-bundle.txt", import.meta.url), "utf8").split("\n").filter((l) => !l.startsWith("#")).join("\n");
const URL_PDP = "https://www.lge.co.kr/refrigerators/d646mee021";

describe("bundle partners read from the product page (LLM 없음)", () => {
  const pairs = L.parseBundleSection(PDP, URL_PDP);
  it("reads the main model's bundle discount and each listed partner", () => {
    expect(pairs.map((p: any) => p.partner_model)).toEqual(["FM-KIT1", "FM-KIT2", "Z386MEE221", "W0082GLE"]);
    expect(pairs[0]).toMatchObject({ main_model: "D646MEE021", main_discount: 317000, main_price: 2853000, url: URL_PDP });
    expect(pairs[2]).toMatchObject({ partner_model: "Z386MEE221", partner_discount: 250800, partner_price: 1839200, partner_name: "LG 디오스 AI 오브제컬렉션 김치톡톡 Fit & Max386L1등급" });
  });
  it("keeps the verbatim lines as evidence", () => {
    for (const p of pairs) {
      expect(PDP.includes(p.main_quote)).toBe(true);
      expect(PDP.includes(p.partner_quote)).toBe(true);
    }
    expect(pairs[2].partner_quote).toBe("250,800원번들할인 적용됨");
  });
  it("짝 제품 이름 앞의 '+' 연결 기호는 이름에 넣지 않는다 (12/03 TV 상세 '+ LG 스탠바이미 스피커68cm')", () => {
    const plus = L.parseBundleSection(PDP.replace("LG 디오스 AI 오브제컬렉션 김치톡톡", "+ LG 디오스 AI 오브제컬렉션 김치톡톡"), URL_PDP);
    expect(plus[2].partner_name).toBe("LG 디오스 AI 오브제컬렉션 김치톡톡 Fit & Max386L1등급");
  });
  it("returns nothing for pages without the bundle section", () => {
    expect(L.parseBundleSection("카드 결제일 할인 7%", URL_PDP)).toEqual([]);
  });
});

