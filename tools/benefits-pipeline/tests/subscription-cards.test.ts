// 구독 제휴카드 전월 실적 단계표를 LLM 없이 규칙으로 읽는다 (12/03)
// LLM 은 하나카드 '100만원 이상 20,000원' 단계를 두 페이지 모두에서 빠뜨렸고, 카드혜택 페이지 행은 전월 실적 조건을 비웠고,
// 구독혜택 페이지 행은 전월 실적을 결제 금액 칸(min_spend)에 넣었다. 롯데 구독엔로카·우리 Platinum·광주 카드는 아예 빠졌다.
// 아래 원문은 두 페이지를 파이프라인과 같은 render.js 로 렌더한 글에서 그대로 옮겼다.
import { describe, expect, it } from "vitest";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const L = require("../n8n/lib/benefit-lib.cjs");

const CD = "https://www.lge.co.kr/benefits/card-discount";
const RS = "https://www.lge.co.kr/care-solutions/rentalService-benefits";

const CARD_PAGE = [
  "[숨은 탭: 구독 제휴카드]",
  "LG전자 구독 제휴카드 특별 혜택",
  "[롯데]LG전자 스페셜카드",
  "대상카드",
  "LG전자 스페셜 롯데카드(MASTER,AMEX)",
  "기간",
  "2026.01.01 ~ 2026.01.31",
  "혜택",
  "이벤트 기간 내 대상 카드로 LG전자 구독 요금 자동이체 시 프로모션 혜택 제공",
  "결제일 할인 혜택 - 전월 실적, 카드 서비스, 프로모션 혜택, 혜택 합계, 비고의 내용을 확인 할 수 있음",
  "전월 실적 | 카드 서비스 | 프로모션 혜택 | 혜택 합계 | 비고",
  "30만원 이상 | 13,000원 | 2,000원 | 15,000원 | ㆍLG전자 구독요금 자동이체 시 제공 ㆍ월 1회, 최대 72개월간 제공",
  "70만원 이상 | 17,000원 | | 17,000원",
  "120만원 이상 | 23,000원 | | 23,000원",
  "여신금융협회 심의필 제2024-C1h-13566호 (2024.11.01 ~ 2025.10.31)",
  "[신한]LG전자 The 구독케어 신한카드",
  "혜택 자세히보기",
  "[신한]LG전자 The 구독케어 신한카드",
  "LG전자 The 구독케어 신한카드",
  "카드 정보 자세히 보기",
  "기간",
  "2026.12.1 ~ 2026.12.31",
  "결제일 할인, 포인트 적립, 프로모션 혜택, 혜택 합계 및 비고 - 전월 실적별 카드 서비스 및 추가 혜택 상세 내용",
  "전월 실적 (1일~말일) | 카드 서비스 | 프로모션 혜택 (72개월) | 혜택 합계 | 비고",
  "결제일 할인 | 포인트 적립 (구독요금 7만원 이상 시)",
  "30만 원 이상 | 13,000원 | - | 3,000원 | 16,000원 | • LG전자 The 구독케어 신한카드 Mastercard 브랜드만 프로모션 제공 • LG전자 구독요금 자동이체 시 제공 • 월 1회, 최대 72개월간 제공",
  "70만 원 이상 | 16,000원 | 10,000포인트 | 2,000원 | 18,000원 ~ 27,000원",
  "130만 원 이상 | 20,000원 | - | 20,000원 ~ 30,000원",
  "포인트 적립 서비스는 LG전자 구독요금 할인 전 자동납부 이용금액 기준 1회 7만원 이상인 경우 적용(월 1회)",
  "[예시] 1월 20일 국내 이용금액을 2월 10일 취소하는 경우 1월 이용금액에서 차감",
  "[NH] 올원 LG전자 BEST",
  "혜택 자세히보기",
  "[NH] 올원 LG전자 BEST",
  "NH 올원 LG전자 BEST 카드",
  "카드 정보 자세히 보기",
  "할인 혜택 - 전월 실적(1일~말일), 기본 서비스의 내용을 확인 할 수 있음",
  "전월 실적 (1일~말일) | 기본 서비스",
  "무실적기간 (카드 사용등록월) | 10,000원",
  "30만원 이상 | 10,000원",
  "60만원 이상 | 15,000원",
  "100만원 이상 | 20,000원",
  "전월 실적 제외항목 : 아파트관리비, 각종 세금, 공과금",
  "[하나] LG전자 플러스 하나카드",
  "혜택 자세히보기",
  "[하나] LG전자 플러스 하나카드",
  "LG전자 플러스 하나카드",
  "카드 정보 자세히 보기",
  "할인 혜택 ※ LG전자 구독(렌탈)요금 자동이체 시",
  "제공",
  "할인 혜택 - 전월 실적(1일~말일), 기본 서비스의 내용을 확인 할 수 있음",
  "전월 실적 (1일~말일) | 기본 서비스",
  "30만원 이상 70만원 미만 | 13,000원",
  "70만원 이상 100만원 미만 | 17,000원",
  "100만원 이상 | 20,000원",
  "※ 횟수 제한 없이 월 할인 한도 내에서 합산 할인",
  "※ LG전자 베스트샵 장기 할부 청구할인 서비스와 중복 제공 안됨",
  "여신금융협회 심의필 제 2025-C1h-10489호 (2025.07.14~2026.07.13)",
  "[KB국민] LG전자 KB국민",
  "혜택 자세히보기",
  "[KB국민] LG전자 KB국민",
  "LG전자 KB국민 카드",
  "혜택",
  "이벤트 기간 내 대상카드로 LG전자 구독 요금 자동이체 시 프로모션 혜택 제공",
  "기간",
  "2026.12.1 ~ 2026.12.31",
  "결제일 할인 혜택 - 전월 실적(1일~말일), 기본 서비스, 프로모션 혜택(36개월), 혜택 합계, 비고의 내용을 확인 할 수 있음",
  "전월 실적 (1일~말일) | 기본 서비스 | 프로모션 혜택 (36개월) | 혜택 합계 | 비고",
  "30만원 이상 | 10,000원 | 5,000원 | 15,000원 | LG전자 구독요금 자동이체 시 제공 -프로모션 혜택은 최대 36개월간 제공",
  "80만원 이상 | 15,000원 | 5,000원 | 20,000원",
  "프로모션 혜택은 전월 이용 실적 별 기본 서비스 할인금액을 초과하는 경우에만 제공됩니다.",
  "[숨은 탭: 베스트샵 제휴카드]",
  "KB국민카드",
  "결제 혜택",
  "500/1,000만원이상 결제 시, 5/15만원 캐시백",
].join("\n");

const RENTAL_PAGE = [
  "제휴카드별 상세 혜택",
  "LG전자 KB국민",
  "2026.12.01~2026.12.31",
  "전월 실적",
  "월 최대",
  "30만원 이상",
  "15,000원 할인",
  "80만원 이상",
  "20,000원 할인",
  "카드 신청하기",
  "유의사항을 꼭 확인하세요",
  "기간",
  "2026.12.01~2026.12.31",
  "혜택",
  "이벤트 기간 내 대상카드로 LG전자 구독 요금 자동이체 시 프로모션 혜택 제공",
  "결제일 할인 혜택",
  "전월 실적",
  "(1일~말일)\t기본 서비스\t프로모션 혜택",
  "(36개월)\t혜택 합계\t비고",
  "30만 원 이상\t10,000원\t5,000원\t15,000원\t",
  "LG전자 구독요금 자동이체 시 제공",
  "프로모션 혜택은 최대 36개월 간 제공",
  "",
  "80만 원 이상\t15,000원\t5,000원\t20,000원",
  "라이트 할부 할인과 구독요금 할인은 중복 제공되지 않습니다.",
  "LG전자 LG구독엔로카",
  "2026.12.01~2026.12.31",
  "전월 실적",
  "월 최대",
  "결제일 할인 혜택",
  "전월 실적",
  "(1일~말일)\t기본 서비스\t프로모션 혜택",
  "(72개월)\t혜택 합계\t비고",
  "40만 원 이상\t13,000원\t7,000원\t20,000원\t",
  "LG구독엔로카 AMEX브랜드만 프로모션 제공",
  "LG전자 구독 요금 자동이체 시 제공",
  "프로모션 혜택은 월 1회, 최대 72개월간 제공",
  "(자동이체 등록에 따라 차등적용됨)",
  "",
  "80만 원 이상\t18,000원\t5,000원\t23,000원",
  "160만 원 이상\t26,000원\t\t26,000원",
  "LG전자 Privilege 경남은행 비씨카드",
  "2026.12.01~2026.12.31",
  "전월 실적",
  "월 최대",
  "90만원 이상",
  "25,000원 할인",
  "유의사항을 꼭 확인하세요",
  "LG전자 구독요금 및 장기할부 청구할인 서비스",
  "전월 실적",
  "(1일~말일)\t기본 서비스\t비고",
  "90만원 이상\t25,000원\t",
  "LG전자 구독요금 자동납부 필수",
  "",
  "130만원 이상\t30,000원",
  "180만원 이상\t35,000원",
  "LG전자 구독 자동 납부 금액에 대해 전월 국내외 사용실적 기준으로 청구할인서비스가 제공 됩니다.",
  "LG전자 구독 자동납부는 카드 수령 후 별도 신청이 필요하며, 카드 재발급 시 자동 납부 재신청이 필요합니다.",
  "LG전자 구독 납부 건이 복수일 경우 전월실적 기반 월 할인한도 내에서 통합 할인 적용됩니다.",
  "(EX. LG전자 구독납부금액이 25,000원인 경우, 전월 이용 실적 금액이 130만원 이상이라도 25,000원 할인 적용)",
  "LG전자 구독 선납금 프로그램 청구할인 서비스",
  "선납금 매출 실적\t할인한도",
  "90만원 이상\t25,000원",
  "LG전자 The 구독케어 신한카드",
  "2026.12.01~2026.12.31",
  "전월 실적",
  "월 최대",
  "30만원 이상",
  "16,000원 할인",
  "유의사항을 꼭 확인하세요",
  "LG전자 플러스 하나카드",
  "2026.12.01~2026.12.31",
  "전월 실적",
  "월 최대",
  "기간",
  "2026.12.01~2026.12.31",
  "혜택",
  "LG전자 구독(렌탈)요금 자동이체 시 제공",
  "할인 혜택",
  "전월 실적",
  "(1일~말일)\t기본 서비스",
  "30만원 이상\t13,000원",
  "70만원 이상\t17,000원",
  "100만원 이상\t20,000원",
  "횟수 제한 없이 월 할인 한도 내에서 합산 할인",
  "계약 체결 전 상품 설명서 및 상품 약관을 반드시 확인하시기 바랍니다.",
  "베스트케어 전북카드",
  "2026.12.01~2026.12.31",
  "전월 실적",
  "월 최대",
  "30만원 이상",
  "8,000원 할인",
  "특장점",
  "LG전자 구독 이용시, 월 최대 20,000원 청구할인 혜택",
  "할인 혜택",
  "전월 실적",
  "(1일~말일)\t기본 서비스",
  "무실적 기간 (카드 사용등록월)\t8,000원",
  "30만원 이상\t8,000원",
  "100만 원 이상\t20,000원",
  "전월 실적 제외항목",
  "한눈에 보는 구독만의 혜택",
  "선납 할인 최대 4%",
  "총 구독요금의 일부를 미리 납부 시 적용",
].join("\n");

const NOW = "2026-12-03T03:00:00.000Z";
const items = (text: string, url: string) => L.ruleCardItems({ text, url, trust: "OFFICIAL", existing: [], blacklist: [], nowIso: NOW, todayStr: "2026-12-03", pageProducts: [] });
const byTitle = (list: any[], title: string) => list.find((x) => x.title === title);
const tiers = (it: any) => it.rules.card_offers.map((o: any) => [o.prev_month_spend, o.flat_amount]);

describe("구독 제휴카드 단계표 — 카드혜택 페이지 ('[하나] 카드명' 구간, '셀 | 셀' 표)", () => {
  const list = items(CARD_PAGE, CD);

  it("단계마다 전월 실적(prev_month_spend)과 기본 서비스 금액을 빠짐없이 읽는다 (하나카드 100만원 단계 포함)", () => {
    const hana = byTitle(list, "구독 · LG전자 플러스 하나카드");
    expect(tiers(hana)).toEqual([[300000, 13000], [700000, 17000], [1000000, 20000]]);
    const o = hana.rules.card_offers[0];
    expect(o.min_spend).toBeNull();
    expect(o.issuer).toBe("HANA");
    expect(o.kind).toBe("BILLING_DISCOUNT");
    expect(o.channel).toBe("SUBSCRIPTION");
    expect(new Set(hana.rules.card_offers.map((x: any) => x.stack_group)).size).toBe(1); // 단계는 택1
    expect(hana.payload.category).toBe("SUBSCRIPTION");
    expect(hana.payload.max_benefit_amount).toBe(20000);
    expect(hana.payload.parsed_by).toBe("rule");
    // 숫자마다 원문 근거가 있다
    expect(hana.evidence.length).toBeGreaterThan(0);
    expect(hana.evidence.every((e: any) => e.ok === true)).toBe(true);
    // 기간 줄이 없으면 상시 (심의필 유효기간은 기간이 아니다)
    expect(hana.valid_until).toBeNull();
    // 받는 조건: 자동이체 + 단계별 전월 실적 + ※ 줄(중복 제공 안됨)
    const conds = hana.payload.eligibility.conditions.map((c: any) => c.value);
    expect(conds.some((v: string) => /자동이체/.test(v))).toBe(true);
    expect(conds.some((v: string) => /중복 제공 안됨/.test(v))).toBe(true);
    expect(hana.payload.eligibility.conditions.every((c: any) => c.quote_ok)).toBe(true);
  });

  it("'무실적 기간(카드 사용등록월)' 단계는 실적 조건 없이 새로 등록한 카드에만", () => {
    const nh = byTitle(list, "구독 · NH 올원 LG전자 BEST 카드");
    expect(tiers(nh)).toEqual([[null, 10000], [300000, 10000], [600000, 15000], [1000000, 20000]]);
    expect(nh.rules.card_offers[0].new_customer_only).toBe(true);
    expect(nh.rules.card_offers[1].new_customer_only).toBe(false);
    expect(nh.rules.card_offers[0].issuer).toBe("NH");
  });

  it("프로모션은 따로 한 건: '기본 + 프로모션 = 합계'가 맞는 행만, 제공 개월·기간과 함께", () => {
    const kb = byTitle(list, "구독 · LG전자 KB국민 카드");
    expect(tiers(kb)).toEqual([[300000, 10000], [800000, 15000]]);
    expect(kb.valid_from).toBe("2026-12-01");
    expect(kb.valid_until).toBe("2026-12-31");
    const promo = byTitle(list, "구독 · LG전자 KB국민 카드 프로모션 추가 할인");
    expect(tiers(promo)).toEqual([[300000, 5000], [800000, 5000]]);
    expect(promo.rules.card_offers.every((o: any) => o.months === 36)).toBe(true);
    expect(promo.payload.stack.note).toMatch(/기본 서비스/);
    // 신한: 포인트 열이 끼어 있어도 첫 금액이 기본, 합계가 맞는 두 단계만 프로모션 (130만원 행은 합계가 범위라 안 읽음)
    expect(tiers(byTitle(list, "구독 · LG전자 The 구독케어 신한카드"))).toEqual([[300000, 13000], [700000, 16000], [1300000, 20000]]);
    const sp = byTitle(list, "구독 · LG전자 The 구독케어 신한카드 프로모션 추가 할인");
    expect(tiers(sp)).toEqual([[300000, 3000], [700000, 2000]]);
    expect(sp.rules.card_offers[0].months).toBe(72);
  });

  it("기간이 지난 카드(1월 행사)는 게시하지 않고, 다른 탭(베스트샵)·[예시] 줄은 읽지 않는다", () => {
    const lotte = byTitle(list, "구독 · LG전자 스페셜 롯데카드(MASTER,AMEX)");
    expect(lotte.decision).toBe("EXPIRED");
    expect(list.every((x: any) => /^구독 · /.test(x.title))).toBe(true);
    expect(list.length).toBe(8); // 롯데·신한·KB 각 기본+프로모션, NH·하나 기본만
  });

  it("규칙으로 읽은 카드는 LLM 항목을 대체하고, 그 표 줄은 LLM 입력에서 뺀다", () => {
    const llm = (title: string) => ({ title, payload: { title }, rules: { card_offers: [{ issuer: "OTHER", kind: "BILLING_DISCOUNT", rate: null, flat_amount: 13000, min_spend: 300000 }] } });
    expect(L.dropRuleCovered([llm("구독 · LG전자 플러스 하나카드")], list)).toEqual([]);
    expect(L.dropRuleCovered([llm("구독 · NH 올원 LG전자 BEST 카드")], list)).toEqual([]);
    const other = { title: "구독 · 재구독 시 월 구독료 최대 5% 할인", payload: { title: "구독 · 재구독 시 월 구독료 최대 5% 할인" }, rules: { card_offers: [] } };
    expect(L.dropRuleCovered([other], list).length).toBe(1);
    const stripped = L.stripRuleCovered(CARD_PAGE, { ruleItems: list });
    expect(stripped).not.toContain("30만원 이상 70만원 미만 | 13,000원");
    expect(stripped).not.toContain("무실적기간 (카드 사용등록월) | 10,000원");
    expect(stripped).toContain("500/1,000만원이상 결제 시, 5/15만원 캐시백");
  });
});

describe("구독 제휴카드 단계표 — 구독혜택 페이지 ('카드명 / 기간 / 전월 실적' 구간, 탭으로 나뉜 표)", () => {
  const list = items(RENTAL_PAGE, RS);

  it("상세 표를 읽고, '월 최대' 요약·선납금 표·(EX.) 예시 줄은 읽지 않는다", () => {
    expect(tiers(byTitle(list, "구독 · LG전자 Privilege 경남은행 비씨카드"))).toEqual([[900000, 25000], [1300000, 30000], [1800000, 35000]]);
    expect(tiers(byTitle(list, "구독 · 베스트케어 전북카드"))).toEqual([[null, 8000], [300000, 8000], [1000000, 20000]]);
    // 이름에 '카드'가 없으면 붙인다 (카드혜택 페이지 이름과 같게)
    const kb = byTitle(list, "구독 · LG전자 KB국민 카드");
    expect(tiers(kb)).toEqual([[300000, 10000], [800000, 15000]]);
    expect(kb.valid_until).toBe("2026-12-31");
    expect(tiers(byTitle(list, "구독 · LG전자 KB국민 카드 프로모션 추가 할인"))).toEqual([[300000, 5000], [800000, 5000]]);
    // 상세 표가 없는 카드(신한)는 만들지 않는다 (요약의 '월 최대'는 프로모션 합계라 기본 금액이 아님)
    expect(list.some((x: any) => /신한/.test(x.title))).toBe(false);
    // 행 사이에 비고 4줄이 끼어 있어도 다음 단계까지 읽는다 (구독엔로카)
    expect(tiers(byTitle(list, "구독 · LG전자 LG구독엔로카 카드"))).toEqual([[400000, 13000], [800000, 18000], [1600000, 26000]]);
    const lp = byTitle(list, "구독 · LG전자 LG구독엔로카 카드 프로모션 추가 할인");
    expect(tiers(lp)).toEqual([[400000, 7000], [800000, 5000]]);
    expect(lp.payload.eligibility.conditions.some((c: any) => /AMEX브랜드만/.test(c.value))).toBe(true);
    expect(list.length).toBe(7);
  });

  it("법정 고지 '계약 체결 전 상품 설명서' 의 '전 상품' 은 대상 제품 근거가 아니다 (전 제품으로 확정하지 않음)", () => {
    const hana = byTitle(list, "구독 · LG전자 플러스 하나카드");
    expect(tiers(hana)).toEqual([[300000, 13000], [700000, 17000], [1000000, 20000]]);
    expect(hana.payload.verification.target_products || []).not.toContain("ALL");
    expect(list.every((x: any) => x.evidence.every((e: any) => e.ok === true))).toBe(true);
  });

  it("대상은 원문 'LG전자 구독요금 자동이체/자동납부' 또는 특장점 'LG전자 구독 이용시 … 청구할인' 문구로 'LG전자 구독요금' (12/03 대상 미확정 조사)", () => {
    for (const x of list) {
      const v = x.payload.verification;
      expect(v.checks.find((c: any) => c.name === "대상 제품").ok, x.title).toBe(true);
      expect(v.target_names, x.title).toEqual(["LG전자 구독요금"]);
      expect(v.target_products, x.title).toEqual([]);
    }
    // 전북·광주는 표 아래에 자동이체 문구가 없고 표 위 특장점 줄만 있다 → 그 줄을 받는 조건으로 담는다
    const jb = byTitle(list, "구독 · 베스트케어 전북카드");
    expect(jb.payload.eligibility.conditions.some((c: any) => c.quote === "LG전자 구독 이용시, 월 최대 20,000원 청구할인 혜택")).toBe(true);
  });

  it("두 페이지의 같은 카드는 내보낼 때 한 건으로 합쳐진다", () => {
    const cardKb = byTitle(items(CARD_PAGE, CD), "구독 · LG전자 KB국민 카드");
    const rentKb = byTitle(list, "구독 · LG전자 KB국민 카드");
    const row = (it: any, url: string) => ({ version_id: 1, program_id: it.program_id, title: it.title, category: "SUBSCRIPTION", source_url: url, seen_at: NOW,
      valid_from: it.valid_from, valid_until: it.valid_until, payload: it.payload, rules: it.rules, evidence: it.evidence });
    const out = L.compactExport({ generated_at: "x", health: {}, benefits: [row(cardKb, CD), row(rentKb, RS)] }, {}).benefits;
    expect(out.length).toBe(1);
    expect(out[0].sources.length).toBe(2);
  });
});
