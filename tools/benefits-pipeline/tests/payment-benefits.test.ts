import { describe, expect, it } from "vitest";
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { readPurchaseBenefits } from "../n8n/browserless/render.js";

const require = createRequire(import.meta.url);
const L = require("../n8n/lib/benefit-lib.cjs");

// 12/02 상품 상세 '구매 혜택 안내' (페이지 HTML 에 들어 있는 구조 데이터, 이미지·HTML 조각 일부 뺌)
//  · T876MQQ041(260만원 냉장고): 결제일 할인 7% 5개 카드 + 현대카드M 특별 캐시백 + LGE.COM 신한카드 + 무이자 + 간편결제
//  · 22U401A(13.8만원 모니터): 무이자 + 간편결제만 (결제일 할인·제휴카드 없음) → 카드 혜택은 모델마다 다르다
const fx = (name: string) => JSON.parse(readFileSync(join(process.cwd(), "tests", "fixtures", name), "utf8"));
const T876 = fx("pdp-t876mqq041-purchase.json");
const MONITOR = fx("pdp-22u401a-purchase.json");

describe("상품 상세 '구매 혜택 안내' → 모델별 결제 혜택 (LLM 없음)", () => {
  const rows = L.parsePurchaseBenefits(T876);

  it("결제일 할인: 카드사마다 원문 그대로 + 원문에 적힌 율·한도·최소 결제액", () => {
    const bill = rows.filter((r: any) => r.kind === "결제일 할인");
    expect(bill.map((r: any) => r.card)).toEqual(["신한카드", "현대카드", "롯데카드", "KB국민카드", "우리카드"]);
    expect(bill[0]).toEqual({ kind: "결제일 할인", card: "신한카드", benefit: "7% (최대 100만 원) 결제일 할인", condition: "50만 원 이상 결제 시 적용",
      rate: 7, cap: 1000000, min_spend: 500000, months: null });
  });

  it("특별 캐시백 문구는 원문 그대로만 (금액을 나눠 해석하지 않음)", () => {
    expect(rows.filter((r: any) => r.kind === "특별 캐시백")).toEqual([{ kind: "특별 캐시백", card: null,
      benefit: "현대카드M 최대 30만원 + 30만 M포인트 사용 혜택", condition: null, rate: null, cap: null, min_spend: null, months: null }]);
  });

  it("제휴카드: 카드 이름은 안내 제목에서, 캐시백·조건은 표 값 그대로", () => {
    expect(rows.filter((r: any) => r.kind === "제휴카드")).toEqual([{ kind: "제휴카드", card: "LGE.COM 신한카드",
      benefit: "[플러스 서비스 캐시백] 10% (최대 100만 원)", condition: "50만 원 이상 결제 시 적용", rate: 10, cap: 1000000, min_spend: 500000, months: null }]);
  });

  it("무이자 할부: 카드·개월 구간마다 한 줄", () => {
    const fi = rows.filter((r: any) => r.kind === "무이자 할부");
    expect(fi.length).toBe(17);
    expect(fi[0]).toEqual({ kind: "무이자 할부", card: "LGE.COM 신한카드", benefit: "12개월 무이자 카드 할부", condition: "100만 원 이상 결제 시 적용",
      rate: null, cap: null, min_spend: 1000000, months: "12" });
    expect(fi.find((r: any) => r.card === "NH농협카드")).toMatchObject({ months: "2~6", min_spend: 50000 });
  });

  it("간편결제: 결제수단 이름과 혜택 문구", () => {
    expect(rows.filter((r: any) => r.kind === "간편결제")).toEqual([
      { kind: "간편결제", card: "카카오페이", benefit: "8% 즉시할인(최대 100만원)", condition: null, rate: 8, cap: 1000000, min_spend: null, months: null },
      { kind: "간편결제", card: "토스페이", benefit: "1% 포인트 적립 (최대 2만원)", condition: null, rate: 1, cap: 20000, min_spend: null, months: null },
    ]);
  });

  it("모델마다 다르다: 저가 모니터에는 결제일 할인·제휴카드가 없다 (이벤트·결합할인은 결제 혜택이 아니라 뺌)", () => {
    const m = L.parsePurchaseBenefits(MONITOR);
    expect([...new Set(m.map((r: any) => r.kind))]).toEqual(["무이자 할부", "간편결제"]);
  });

  it("구조를 못 알아보면 null (저장하지 않음), 혜택 칸이 모두 비면 빈 목록", () => {
    expect(L.parsePurchaseBenefits(null)).toBeNull();
    expect(L.parsePurchaseBenefits({ title: "다른 팝업" })).toBeNull();
    expect(L.parsePurchaseBenefits({ title: "구매 혜택 안내", point: "$undefined", paymentDiscount: "$undefined" })).toEqual([]);
  });
});

describe("렌더: 페이지 script 태그의 데이터 조각에서 '구매 혜택 안내' 객체 찾기", () => {
  // Next.js 는 데이터를 self.__next_f.push([1,"..."]) 조각으로 나눠 싣는다. 객체가 두 조각에 걸쳐도 읽어야 한다
  const whole = "8:[\"$\",\"$La3\",null,{\"modelId\":\"MD1\",\"prefetchedData\":" + JSON.stringify(T876) + "}]";
  const cut = whole.indexOf("무이자");
  const scripts = ["self.__next_f.push([0])", "self.__next_f.push(" + JSON.stringify([1, whole.slice(0, cut)]) + ")",
    "var x = 1;", "self.__next_f.push(" + JSON.stringify([1, whole.slice(cut)]) + ")"];
  it("조각을 이어 붙여 객체를 꺼낸다", () => {
    expect(readPurchaseBenefits(scripts)).toEqual(T876);
  });
  it("없으면 null", () => {
    expect(readPurchaseBenefits(["self.__next_f.push([1,\"abc\"])"])).toBeNull();
    expect(readPurchaseBenefits([])).toBeNull();
  });
});

describe("시트 '모델_결제혜택' 탭 + API products[].payment_benefits", () => {
  const snap = {
    generated_at: "2026-12-02T08:00:00Z", health: { status: "ok" }, benefits: [], bundle_pairs: [], card_products: [],
    products: [
      { model_code: "T876MQQ041", display_name: "LG 디오스 냉장고", product: "REFRIGERATOR", selling_price: 2600000, flags: { url: "/refrigerators/t876mqq041" },
        payment_benefits: { url: "https://www.lge.co.kr/refrigerators/t876mqq041", seen_at: "2026-12-02T07:00:00Z", rows: L.parsePurchaseBenefits(T876) } },
      { model_code: "22U401A", display_name: "LG PC 모니터", product: "PC_MONITOR", selling_price: 138000, flags: { url: "/monitors/22u401a" },
        payment_benefits: { url: "https://www.lge.co.kr/monitors/22u401a", seen_at: "2026-12-02T07:00:00Z", rows: L.parsePurchaseBenefits(MONITOR) } },
      { model_code: "Z386GBB221", display_name: "김치냉장고", product: "KIMCHI_REFRIGERATOR", selling_price: 1800000, flags: {} },
    ],
  };
  const t = L.buildNormalizedTables(snap);
  it("탭 순서에 들어가고, 모델·결제 혜택 한 줄씩", () => {
    expect(L.SHEET_ORDER).toContain("모델_결제혜택");
    const tab = t["모델_결제혜택"];
    expect(tab[0]).toEqual(["모델코드", "제품명", "종류", "카드·결제수단", "혜택", "조건", "할인율(%)", "최대한도", "최소결제", "무이자개월", "확인시각", "출처_URL"]);
    expect(tab.length - 1).toBe(26 + 6);
    expect(tab[1]).toEqual(["22U401A", "LG PC 모니터", "무이자 할부", "LGE.COM 신한카드", "12개월 무이자 카드 할부", "100만 원 이상 결제 시 적용", "", "", 1000000, "12",
      "2026-12-02 16:00:00 KST", "https://www.lge.co.kr/monitors/22u401a"]);
    expect(tab.find((r: any[]) => r[0] === "T876MQQ041" && r[2] === "결제일 할인")).toEqual(["T876MQQ041", "LG 디오스 냉장고", "결제일 할인", "신한카드",
      "7% (최대 100만 원) 결제일 할인", "50만 원 이상 결제 시 적용", 7, 1000000, 500000, "", "2026-12-02 16:00:00 KST", "https://www.lge.co.kr/refrigerators/t876mqq041"]);
    // 상세 페이지를 아직 못 읽은 모델은 행이 없다 (빈칸 = 확인 안 됨, '혜택 없음' 아님)
    expect(tab.some((r: any[]) => r[0] === "Z386GBB221")).toBe(false);
  });
  it("요약_현황에 행 수", () => {
    expect(t["요약_현황"].find((r: any[]) => r[0] === "모델_결제혜택_행수")[1]).toBe(32);
  });
  // 12/03 RED팀: 시트 변경 해시에 이 탭이 빠져 있어 결제 혜택만 바뀌면 시트가 갱신되지 않았다
  it("결제 혜택이 바뀌면 시트 해시가 바뀌고, 확인시각만 바뀌면 그대로", () => {
    const h = L.sheetsContentHash(t);
    const withPay = (rows: any[], seen: string) => ({ ...snap, products: snap.products.map((p: any) => p.model_code === "22U401A" ? { ...p, payment_benefits: { ...p.payment_benefits, seen_at: seen, rows } } : p) });
    const monitorRows = L.parsePurchaseBenefits(MONITOR);
    expect(L.sheetsContentHash(L.buildNormalizedTables(withPay(monitorRows, "2026-12-03T01:00:00Z")))).toBe(h);
    expect(L.sheetsContentHash(L.buildNormalizedTables(withPay(monitorRows.slice(1), "2026-12-02T07:00:00Z")))).not.toBe(h);
  });
});

describe("시트로 보내는 값: 수식으로 읽히지 않게", () => {
  // Google Sheets 는 '=' 로 시작하는 문자열을 수식으로 실행한다 (원문·상품명에서 온 글자는 글자로만 남아야 함)
  it("=, +, -, @ 로 시작하는 글자 앞에 ' 를 붙이고 숫자·다른 글자는 그대로", () => {
    const safe = L.sheetSafeTables({ T: [["a", "b"], ["=IMPORTXML(\"http://x\")", "+ LG 스탠바이미"], ["-5% 쿠폰", "@멘션"], [-5, "정상 글자"], [null, ""]] });
    expect(safe.T).toEqual([["a", "b"], ["'=IMPORTXML(\"http://x\")", "'+ LG 스탠바이미"], ["'-5% 쿠폰", "'@멘션"], [-5, "정상 글자"], [null, ""]]);
  });
});
