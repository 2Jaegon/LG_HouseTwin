import { describe, expect, it } from "vitest";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const L = require("../n8n/lib/benefit-lib.cjs");

// 11/24 실제로 '정부·공공'으로 게시된 제휴·학생·앱 쿠폰·리뷰 이벤트 (분류 목록에 맞는 자리가 없어 몰렸다)
describe("정부·공공(SPECIAL_GOV) needs public-sector evidence", () => {
  const b = (title: string, extra: any = {}) => ({ title, category: "SPECIAL_GOV", benefit_summary: "", conditions: "", sub_category: "", landing_url: "https://www.lge.co.kr/benefits/x", ...extra });
  it("moves partner, student, app-coupon and review events to 제휴·회원·이벤트", () => {
    for (const t of ["꾸까 제휴 혜택", "학생 할인 스토어", "LGE.COM 앱전용 쿠폰", "포토리뷰 · 드로어 포토리뷰 혜택", "사연 응모 · 우리 집 드로어 활용법 자랑"]) {
      const r = L.fixCategory(b(t));
      expect(r.category, t).toBe("PROMOTION");
      expect(r.normalize_fixes.join(), t).toContain("정부·공공 근거 없음");
    }
  });
  it("keeps real public programs", () => {
    expect(L.fixCategory(b("으뜸효율 가전제품 구매비용 환급")).category).toBe("SPECIAL_GOV");
    expect(L.fixCategory(b("에너지캐시백", { conditions: "한국전력 에너지캐시백 신청" })).category).toBe("SPECIAL_GOV");
    expect(L.fixCategory(b("가전 구매 지원", { landing_url: "https://www.bokjiro.go.kr/x" })).category).toBe("SPECIAL_GOV");
  });
  it("leaves other categories alone and has a label for the new one", () => {
    expect(L.fixCategory({ ...b("꾸까 제휴 혜택"), category: "SINGLE" }).category).toBe("SINGLE");
    expect(L.LABELS.category.PROMOTION).toBe("제휴·회원·이벤트");
  });
});
