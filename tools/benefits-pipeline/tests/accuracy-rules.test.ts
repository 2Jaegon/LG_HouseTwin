// 11/26 표본 점검(게시 20건 중 틀림 3·값 누락 9)에서 나온 실제 사례로 만든 테스트. docs/sample-check-2026-11-26.md
import { describe, expect, it } from "vitest";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const L = require("../n8n/lib/benefit-lib.cjs");

const URL1 = "https://www.lge.co.kr/benefits/exhibitions/detail-PE01028013";
const products = [{ model_code: "W123ABC", product: "AIR_CONDITIONER", display_name: "휘센 에어컨", url: URL1 }];
const base = (over: Record<string, unknown>) => ({
  title: "", benefit_summary: "", category: "PROMOTION", acquisition_type: "DIRECT_ONLINE", channels: ["LGE.COM"],
  max_benefit_amount: null, discount_rate_max: null, valid_from: "2026-11-01", valid_until: "2026-11-30",
  card_offers: [], bundle_rules: [], eligibility: { products: [], excluded: [], conditions: [] }, eligible_products: ["AIR_CONDITIONER"], ...over,
});
const settle = (payload: any, evidence: any[], sourceText: string) =>
  L.verifyAndSettle({ payload, evidence, rules: {}, trust: "OFFICIAL", pageProducts: products, url: URL1, today: "2026-11-26", now: "2026-11-26T03:00:00Z", seenAt: "2026-11-26T03:00:00Z", sourceText });
const periodEv = [
  { field: "valid_from", value: "2026-11-01", quote: "11.1(일) ~ 11.30(월)", ok: true, why: "ok" },
  { field: "valid_until", value: "2026-11-30", quote: "11.1(일) ~ 11.30(월)", ok: true, why: "ok" },
];
const page = "포토리뷰 작성 시 LGE.COM 멤버십 포인트\n최대 3만P\n구매 기간 2026.11.1(일) ~ 11.30(월)\n11.1(일) ~ 11.30(월)\nLGE.COM 회원전용 5% 할인\n카카오페이 결제 시 7% 할인";

describe("① 혜택 값이 원문으로 확인돼야 게시", () => {
  it("금액·율·카드 할인 값이 하나도 없으면 '혜택 값' 검사 실패 (11/26 웰컴 쿠폰: 값·근거 0개로 게시)", () => {
    const p = base({ title: "쿠폰 · 신규 회원 가전 웰컴 쿠폰" });
    const v = settle(p, periodEv, page);
    expect(v.verified).toBe(false);
    expect(v.checks.find((c: any) => c.name === "혜택 값").ok).toBe(false);
  });

  it("제목에만 있는 값은 원문에 같은 값이 있을 때 채우고 근거를 붙인다 (포토리뷰 3만P)", () => {
    const p: any = base({ title: "포토리뷰 3만P 증정" });
    const ev = [...periodEv];
    const v = settle(p, ev, page);
    expect(p.max_benefit_amount).toBe(30000);
    expect(ev.find((e) => e.field === "max_benefit_amount")).toMatchObject({ ok: true, quote: "최대 3만P" });
    expect(v.filled).toMatchObject({ fields: { max_benefit_amount: 30000 } });
    expect(v.checks.find((c: any) => c.name === "혜택 값").ok).toBe(true);
  });

  it("'50만원 이상 결제' 같은 조건 금액은 혜택 금액으로 채우지 않는다 (12/02 신한카드 10% 캐시백이 최대 50만원으로 보임)", () => {
    const p: any = base({ title: "LGE.COM 신한카드 플러스 서비스 이용 및 50만원 이상 결제 시 10% 캐시백 혜택" });
    settle(p, [...periodEv], page + "\nLGE.COM 신한카드 플러스 서비스 이용 및 50만원 이상 결제 시 10% 캐시백 혜택");
    expect(p.max_benefit_amount).toBeNull();
    // 조건 금액을 빼고 남은 혜택 금액은 그대로 채운다
    const q: any = base({ title: "현대카드M 20만원 이상 결제 시 18만 캐시백 혜택" });
    settle(q, [...periodEv], page + "\n현대카드M 20만원 이상 결제 시 18만 캐시백 혜택");
    expect(q.max_benefit_amount).toBe(180000);
  });

  it("원문에 없는 값은 채우지 않는다 (추측 금지)", () => {
    const p: any = base({ title: "포토리뷰 5만P 증정" });
    settle(p, [...periodEv], page);
    expect(p.max_benefit_amount).toBeNull();
  });

  it("제목에 값이 두 개 이상이면 채우지 않는다 (어느 쪽인지 모름)", () => {
    const p: any = base({ title: "포토리뷰 최대 3만P / 1만P" });
    settle(p, [...periodEv], page + "\n1만P");
    expect(p.max_benefit_amount).toBeNull();
  });

  it("제목에 '30만 캐시백'처럼 '만'만 있어도 원문에 같은 값이 있으면 채우고 '30만명'은 금액으로 오인하지 않는다", () => {
    const p: any = base({ title: "워시콤보set 30만 캐시백" });
    const ev = [...periodEv];
    const v = settle(p, ev, page + "\n워시콤보set 구매 시 캐시백 30만");
    expect(p.max_benefit_amount).toBe(300000);
    expect(v.checks.find((c: any) => c.name === "혜택 값").ok).toBe(true);

    const pCount: any = base({ title: "선착순 30만명 참여 이벤트" });
    settle(pCount, [...periodEv], page + "\n선착순 30만명 참여 이벤트");
    expect(pCount.max_benefit_amount).toBeNull();
  });

  it("제목의 카드사·간편결제 이름이 원문에 없으면 '제목 근거' 실패 (11/26 'LGE.COM 신한카드' — 실제는 회원 5% 할인)", () => {
    const p: any = base({ title: "LGE.COM 신한카드", benefit_summary: "LGE.COM 회원에게 5% 할인을 제공.", discount_rate_max: 5 });
    const ev = [...periodEv, { field: "discount_rate_max", value: 5, quote: "LGE.COM 회원전용 5% 할인", ok: true, why: "ok" }];
    const v = settle(p, ev, page);
    const c = v.checks.find((x: any) => x.name === "제목 근거");
    expect(c.ok).toBe(false);
    expect(c.detail).toContain("신한카드");
  });

  it("원문을 주지 않으면 제목 검사는 하지 않는다", () => {
    const p: any = base({ title: "LGE.COM 신한카드", discount_rate_max: 5 });
    const v = L.verifyAndSettle({ payload: p, evidence: [...periodEv, { field: "discount_rate_max", value: 5, quote: "5%", ok: true }], rules: {}, trust: "OFFICIAL", pageProducts: products, url: URL1, today: "2026-11-26" });
    expect(v.checks.find((x: any) => x.name === "제목 근거")).toBeUndefined();
  });
});

describe("② 혜택이 아닌 안내 문구", () => {
  it("값 없는 '…중복 적용 불가 안내' 는 규칙 검사 경고 (11/26 PE01031002)", () => {
    const w = L.lintBenefit(base({ title: "구독 · 결합 할인/재구독 할인 등 중복 적용 불가 안내", benefit_summary: "일부 할인 혜택은 다른 혜택과 중복 적용 불가." }));
    expect(w.some((x: string) => x.includes("혜택이 아닌 안내 문구"))).toBe(true);
  });
  it("LLM 이 '(중복 점검)'·'이미 … 존재' 처럼 중복 메모를 단 항목은 규칙 검사 경고 → 자체검증 제외 (12/02 PE00923012 포토리뷰)", () => {
    const p = base({ title: "(중복 점검) 포토리뷰 작성 · 최대 3만P 증정", benefit_summary: "이미 상단 항목으로 동일 혜택이 존재합니다.", max_benefit_amount: 30000 });
    const w = L.lintBenefit(p);
    expect(w.some((x: string) => x.includes("중복 메모"))).toBe(true);
    expect(L.selfVerify({ payload: { ...p, lint_warnings: w }, today: "2026-11-26" }).action).toBe("REJECT");
    // 원문의 '중복 적용 불가' 같은 조건 문구에는 붙이지 않는다
    const ok = L.lintBenefit(base({ title: "포토리뷰 작성 · 최대 3만P 증정", benefit_summary: "다른 리뷰 이벤트와 중복 지급 불가", max_benefit_amount: 30000 }));
    expect(ok.some((x: string) => x.includes("중복 메모"))).toBe(false);
  });
  it("값이 있는 혜택 제목에는 붙이지 않는다", () => {
    const w = L.lintBenefit(base({ title: "재구독 시 월 구독료 최대 5% 할인 안내", discount_rate_max: 5 }));
    expect(w.some((x: string) => x.includes("혜택이 아닌 안내 문구"))).toBe(false);
  });
});

describe("③ 간편결제·무이자 할부는 결제 분류", () => {
  it("사용 보상·구독으로 잘못 분류된 결제 혜택을 결제(PAYMENT)로", () => {
    expect(L.fixCategory({ title: "카카오페이 결제 7% 할인", category: "USAGE_REWARD" }).category).toBe("PAYMENT");
    expect(L.fixCategory({ title: "최대 무이자 할부 12개월", category: "SUBSCRIPTION" }).category).toBe("PAYMENT");
  });
  it("구독 혜택의 제휴카드 할인은 구독 그대로", () => {
    expect(L.fixCategory({ title: "구독 · 제휴카드 적용 시 월 구독료 2만원 할인", category: "SUBSCRIPTION" }).category).toBe("SUBSCRIPTION");
  });
  it("네이버페이 포인트 경품·퀴즈 이벤트는 결제(PAYMENT)로 옮기지 않고, 실제 결제 적립은 결제로 분류", () => {
    expect(L.fixCategory({ title: "LGE.COM 연말결산 QUIZ · 네이버페이 포인트 최대 50만P", category: "PROMOTION" }).category).toBe("PROMOTION");
    expect(L.fixCategory({ title: "네이버페이 결제 시 7% 적립", category: "PROMOTION" }).category).toBe("PAYMENT");
    expect(L.fixCategory({ title: "카카오페이 결제 7% 할인", category: "USAGE_REWARD" }).category).toBe("PAYMENT");
  });
});

describe("④ 이벤트 안내 블록 기간·대상 + 규칙 항목 ID 보호", () => {
  // PE01018004 실제 블록 (11/26 렌더)
  const block = {
    title: "LGE.COM 멤버십 포인트 최대 3만P 증정",
    pairs: [
      { label: "구매 및 배송 기간", value: "11.1(일) ~ 11.30(월)", items: [] },
      { label: "포토리뷰 작성", value: "12.15(화)까지 설치 및 포토리뷰 작성 완료", items: [] },
      { label: "대상 제품", value: "기획전 대상 모델", items: ["LG 스마트 도어락 (TZCDP14B) 1만P", "LG ThinQ ON AI + LG 스마트 도어락 (HMWTZCD) 3만P"] },
      { label: "지급 일자", value: "12월 말까지 순차 지급", items: [] },
    ],
    notes: ["리뷰 이벤트 모델 별 1인 1회 한정 지급"],
  };
  const url = "https://www.lge.co.kr/benefits/exhibitions/detail-PE01018004";
  const pp = [
    { model_code: "TZCDP14B", product: "OTHER", display_name: "LG 스마트 도어락", url },
    { model_code: "HMWTZCD", product: "OTHER", display_name: "LG ThinQ ON AI + LG 스마트 도어락", url },
    { model_code: "XYZ999", product: "TV", display_name: "다른 상품", url },
  ];
  const text = [block.title, "구매 및 배송 기간", "11.1(일) ~ 11.30(월)", "LG 스마트 도어락 (TZCDP14B) 1만P", "네이버페이 프로모션 기간 (2026.11.1(일) ~ 11.30(월))"].join("\n");
  const run = (t: string) => L.eventBlockItems({ blocks: [block], text: t, url, trust: "OFFICIAL", existing: [], blacklist: [], nowIso: "2026-11-26T03:00:00Z", todayStr: "2026-11-26", pageProducts: pp })[0];

  it("블록에 연도가 없어도 같은 페이지에 같은 월·일이 연도와 함께 있으면 그 연도", () => {
    const it = run(text);
    expect(it.payload.valid_from).toBe("2026-11-01");
    expect(it.payload.valid_until).toBe("2026-11-30");
  });
  it("페이지 어디에도 연도가 없으면 기간을 비우고 대기 (추측 금지)", () => {
    const it = run(text.replace("2026.", ""));
    expect(it.payload.valid_until).toBeNull();
    expect(it.decision).toBe("REVIEW");
  });
  it("'대상 제품' 행의 값이 '기획전 대상 모델' 이면 아래 목록의 모델코드로 대상을 정한다", () => {
    const it = run(text);
    expect(it.payload.target_models).toEqual(["TZCDP14B", "HMWTZCD"]);
  });

  it("LLM 이 규칙 항목의 ID(evt_·card_)를 가져가지 못한다 (11/25 도어락: LLM 버전이 규칙 버전을 덮어씀)", () => {
    const llm = [
      { program_id: "evt_pe01018004_17e90813", payload: { id: "evt_pe01018004_17e90813" } },
      { program_id: "card_pe01036002_70000004", payload: { id: "card_pe01036002_70000004" } },
      { program_id: "card_pe01028012_old_llm", payload: { id: "card_pe01028012_old_llm" } },
      { program_id: "lgb_pe01018004_b1", payload: { id: "lgb_pe01018004_b1" } },
    ];
    const rule = [{ program_id: "evt_pe01018004_17e90813" }];
    const existing = [{ program_id: "card_pe01028012_old_llm", payload: {} }, { program_id: "card_pe01036002_x", payload: { parsed_by: "rule" } }];
    const out = L.keepRuleIds(llm, rule, existing);
    expect(out.map((x: any) => x.program_id)).toEqual(["lgb_card_pe01036002_70000004", "card_pe01028012_old_llm", "lgb_pe01018004_b1"]);
    expect(out[0].payload.id).toBe("lgb_card_pe01036002_70000004");
  });

  it("카드 할인 값이 없는 LLM 결제 혜택도 규칙 카드 혜택과 제목이 겹치면 중복으로 뺀다 (카카오페이 7%)", () => {
    const llm = [{ title: "카카오페이 결제 7% 할인", payload: { title: "카카오페이 결제 7% 할인", card_offers: [] }, rules: {} }];
    const rule = [{ title: "카카오페이 결제 시 7% 할인", payload: { title: "카카오페이 결제 시 7% 할인" }, rules: { card_offers: [{ issuer: "KAKAOPAY", kind: "INSTANT", rate: 0.07 }] } }];
    expect(L.dropRuleCovered(llm, rule)).toEqual([]);
  });
});

describe("⑤ 검증 대기에 걸리지 않게 — 날짜 근거·옛 항목 (12/02 대기 14건)", () => {
  const range = "이벤트 기간\n2026년 12월 1일(화) ~ 12월 31일(목)\n추천 받은 지인이 12월 31일(목)까지 상담예약한 경우";

  it("인용이 원문 그대로가 아니어도 같은 날짜가 원문 기간 줄에 있으면 그 줄로 확인한다 (베스트샵 바스에어)", () => {
    const b = { title: "바스에어 친구 추천", valid_from: "2026-12-01", valid_until: "2026-12-31",
      evidence: [{ field: "valid_from", quote: "2026년 12월 1일" }, { field: "valid_until", quote: "2026년 12월 31일" }] };
    const v = L.verifyEvidence(b, range);
    expect(v.failed).toEqual([]);
    expect(v.benefit.valid_until).toBe("2026-12-31");
    expect(v.evidence.find((e: any) => e.field === "valid_until").quote).toContain("12월 31일");
  });

  it("원문 어디에도 없는 날짜는 지어낸 값이라 버리고(빈칸), 대기 사유로 남기지 않는다", () => {
    const b = { title: "다품목 구독 시 최대 20만P", valid_from: "2026-12-01", valid_until: "2026-12-31",
      evidence: [{ field: "valid_from", quote: "행사 기간내 LGE.COM에서 구독" }, { field: "valid_until", quote: "행사 기간내 LGE.COM에서 구독" }] };
    const v = L.verifyEvidence(b, "행사 기간내 LGE.COM에서 구독 시 최대 20만P 증정");
    expect(v.failed).toEqual([]);
    expect(v.benefit.valid_from).toBeNull();
    expect(v.benefit.valid_until).toBeNull();
    expect(v.evidence.every((e: any) => e.ok !== false)).toBe(true);
  });

  it("심의필 줄에만 있는 날짜도 혜택 기간이 아니므로 버린다", () => {
    const b = { title: "x", valid_until: "2027-09-09", evidence: [{ field: "valid_until", quote: "2027.09.09" }] };
    const v = L.verifyEvidence(b, "포토리뷰 3만P\n심의필 제2026-0001호 (2027.09.09)");
    expect(v.failed).toEqual([]);
    expect(v.benefit.valid_until).toBeNull();
  });

  it("날짜가 원문에 있긴 한데 기간 줄로 확인되지 않으면 보수적으로 실패로 둔다", () => {
    const b = { title: "x", valid_until: "2026-12-31", evidence: [{ field: "valid_until", quote: "12월 말" }] };
    const v = L.verifyEvidence(b, "12월 말 종료\n모델 AB12.31CD");
    expect(v.failed).toEqual(["valid_until"]);
  });

  it("다시 읽을 때 저장된 날짜 근거 실패도 원문으로 다시 확인해 고친다 (LLM 없이)", () => {
    const p: any = base({ title: "포토리뷰 작성 시 최대 3만P", max_benefit_amount: 30000, valid_from: null, valid_until: null });
    const ev = [
      { field: "max_benefit_amount", value: 30000, quote: "최대 3만P", ok: true, why: "ok" },
      { field: "valid_from", value: "2026-11-01", quote: "2026년 11월 1일", ok: false, why: "quote_not_in_page" },
      { field: "valid_until", value: "2026-12-25", quote: "행사 기간", ok: false, why: "value_not_in_quote" },
    ];
    const v = settle(p, ev, page);
    expect(p.valid_from).toBe("2026-11-01");
    expect(p.valid_until).toBeNull();
    expect(v.checks.find((c: any) => c.name === "숫자 근거").ok).toBe(true);
    expect(v.filled.fields).toMatchObject({ valid_from: "2026-11-01", valid_until: null });
  });

  it("인용할 숫자 칸이 없는 항목(무이자 할부)은 제목의 숫자 표기가 원문에 모두 있으면 다시 확인된 것으로 본다", () => {
    const x = [{ payload: { title: "무이자 · 최대 12개월 무이자 할부" }, evidence: [] }];
    expect(L.evidenceStillPresent(x, "신한카드 최대 12개월 무이자 할부")).toBe(true);
    expect(L.evidenceStillPresent(x, "신한카드 최대 6개월 무이자 할부")).toBe(false);
    // 제목에 숫자 표기가 없으면 확인할 수 없어 그대로 false
    expect(L.evidenceStillPresent([{ payload: { title: "무이자 할부" }, evidence: [] }], "무이자 할부")).toBe(false);
    // 다시 읽을 때의 '원문 일치' 검사도 같은 기준 (12/02 무이자 12개월이 다시 읽을 때마다 대기로 내려감)
    const v = L.verifyBenefit({ payload: { title: "무이자 · 최대 12개월 무이자 할부" }, evidence: [], trust: "OFFICIAL", pageText: "신한카드 최대 12개월 무이자 할부" });
    expect(v.checks.find((c: any) => c.name === "원문 일치").ok).toBe(true);
  });

  it("페이지를 다시 읽은 지 24시간이 넘도록 원문에서 안 보인 옛 항목은 검사가 통과로 남아 있어도 만료 (이름 바뀐 카드 혜택)", () => {
    const p = { title: "카드 결제일 할인 7%", verification: { verified: true, seen_at: "2026-11-25T11:21:22Z", checks: [{ name: "공식 출처", ok: true }] } };
    const r = L.selfVerify({ payload: p, lastFetchedAt: "2026-12-02T06:22:27+09:00", createdAt: "2026-11-24T16:09:00+09:00", today: "2026-12-02" });
    expect(r.action).toBe("EXPIRE");
    // 최근에 원문에서 본 항목은 그대로 승인
    const fresh = { ...p, verification: { ...p.verification, seen_at: "2026-12-01T23:00:00Z" } };
    expect(L.selfVerify({ payload: fresh, lastFetchedAt: "2026-12-02T09:00:00+09:00", today: "2026-12-02" }).action).toBe("APPROVE");
  });
});

describe("⑥ 상품 목록 없는 페이지의 대상 제품 — 혜택 주변 원문으로 확인 (12/02 대상 미확인 36건)", () => {
  const EV = "https://bestshop.lge.co.kr/event/detail/EV11076007";
  const nav = "냉장고 세탁기 건조기 정수기 TV";
  const filler = Array.from({ length: 30 }, (_, i) => "안내 문구 " + i).join("\n");

  it("LLM 이 읽은 시리즈 이름이 이 혜택 근거 문장 주변에 있으면 그 품목으로 확정한다", () => {
    const p = { title: "스탠드정수기 15% 할인혜택", category: "PROMOTION",
      eligibility: { products: [{ product: "WATER_PURIFIER", note: "스탠드정수기", series: [], models: [] }], conditions: [{ value: "해당제품 구독", quote: "※ 해당제품 구독시", quote_ok: true }] } };
    const page = nav + "\n" + filler + "\n스탠드정수기 15% 할인혜택\n※ 해당제품 구독시";
    const ev = [{ field: "discount_rate_max", value: 15, quote: "스탠드정수기 15% 할인혜택", ok: true }];
    const r = L.confirmTargets(p, [], EV, { pageText: page, evidence: ev });
    expect(r.status).toBe("confirmed");
    expect(r.products).toEqual(["WATER_PURIFIER"]);
  });

  it("품목 단어가 혜택과 멀리 떨어진 메뉴 줄에만 있으면 확정하지 않는다", () => {
    const p = { title: "가습 시즌 이벤트", eligibility: { products: [{ product: "REFRIGERATOR", series: ["냉장고"], models: [] }], conditions: [{ value: "x", quote: "구매 후 응모", quote_ok: true }] } };
    const page = nav + "\n" + filler + "\n구매 후 응모";
    expect(L.confirmTargets(p, [], EV, { pageText: page, evidence: [] }).status).toBe("unconfirmed");
  });

  it("주변에서 확인된 품목만 남긴다 (나머지는 추측이라 버림)", () => {
    const p = { title: "쿠폰팩", eligibility: { products: [
      { product: "TV", series: ["올레드TV"], models: [] }, { product: "PROJECTOR", series: ["시네빔"], models: [] }, { product: "AIR_PURIFIER", series: ["바스에어"], models: [] },
    ], conditions: [{ value: "x", quote: "LG전자 베스트샵에서", quote_ok: true }] } };
    const page = filler + "\nLG전자 베스트샵에서\n대상: 올레드TV, 시네빔";
    const r = L.confirmTargets(p, [], EV, { pageText: page, evidence: [] });
    expect(r.status).toBe("confirmed");
    expect(r.products.sort()).toEqual(["PROJECTOR", "TV"]);
  });

  it("혜택 근거 문장 바로 주변에 '전 제품' 문구가 있으면 전체 대상으로 확정", () => {
    const p = { title: "구독 · 제휴카드", eligibility: { products: [{ product: "ALL", models: [] }], conditions: [{ value: "x", quote: "LG전자 구독요금 자동이체 시 제공", quote_ok: true }] } };
    const page = filler + "\nLG전자 구독요금 자동이체 시 제공\n구독 가능한 전 제품 대상";
    expect(L.confirmTargets(p, [], EV, { pageText: page, evidence: [] }).products).toEqual(["ALL"]);
    // '가전제품' 안의 '전제품' 은 전체 대상 문구가 아니다 (12/02 EV11076007 '가전제품 할인에 특별 사은품까지!' 로 잘못 확정)
    const gajeon = filler + "\nLG전자 구독요금 자동이체 시 제공\n가전제품 할인에 특별 사은품까지!";
    expect(L.confirmTargets(p, [], EV, { pageText: gajeon, evidence: [] }).status).toBe("unconfirmed");
    // 멀리 떨어진 '전 제품' 은 근거가 아니다
    const far = "구독 가능한 전 제품 대상\n" + filler + "\nLG전자 구독요금 자동이체 시 제공";
    expect(L.confirmTargets(p, [], EV, { pageText: far, evidence: [] }).status).toBe("unconfirmed");
  });

  it("금액 근거보다 위쪽(앞 혜택 안내)에서 빌려 온 조건 인용 아래의 '전 모델' 줄로는 확정하지 않는다 (12/03 다품목 캐시백)", () => {
    // 구독혜택 페이지: 멤버십 포인트 안내 끝의 '전 모델 대상' 줄 → LLM 이 그 위 줄을 다품목 캐시백 조건으로 빌려 와 '전 제품' 으로 확정됨
    const RS = "https://www.lge.co.kr/care-solutions/rentalService-benefits";
    const page = [filler,
      "LGE.COM 멤버십 포인트 최대 30만P",
      "2대 이상의 가전 제품을 구매하실 경우에만 다품목 멤버십 포인트 혜택이 적용됩니다.",
      "LGE.COM 구독 건 대상으로만 혜택이 지급됩니다.",
      "행사 채널: LGE.COM ‘가전 구독 계약’ ONLY",
      "행사 모델: LGE.COM에서 구독 가능한 전 모델 대상",
      "혜택 지급일: 배송 완료 후 익월 말 지급",
      "선납 할인 최대 4%",
      "총 구독요금의 일부를 미리 납부 시 적용",
      "다품목 캐시백 최대 500만원",
      "LGE.COM에서 서로 다른 제품군의 대상모델 2개 이상을 구매/구독시 적용",
      filler].join("\n");
    const cond = (q: string) => ({ value: q, quote: q, quote_ok: true });
    const cashback = { title: "다품목 · 다품목 캐시백", eligibility: { products: [{ product: "ALL", models: [] }],
      conditions: [cond("LGE.COM에서 서로 다른 제품군의 대상모델 2개 이상을 구매/구독시 적용"), cond("LGE.COM 구독 건 대상으로만 혜택이 지급됩니다.")] } };
    const cashbackEv = [{ field: "max_benefit_amount", quote: "다품목 캐시백 최대 500만원", ok: true }];
    expect(L.confirmTargets(cashback, [], RS, { pageText: page, evidence: cashbackEv }).status).toBe("unconfirmed");
    // 그 안내의 주인(멤버십 포인트)은 금액 근거 아래의 조건 인용이라 그대로 확정
    const points = { title: "멤버십 · LGE.COM 멤버십 포인트", eligibility: { products: [{ product: "ALL", models: [] }],
      conditions: [cond("LGE.COM 구독 건 대상으로만 혜택이 지급됩니다.")] } };
    const pointsEv = [{ field: "max_benefit_amount", quote: "LGE.COM 멤버십 포인트 최대 30만P", ok: true }];
    expect(L.confirmTargets(points, [], RS, { pageText: page, evidence: pointsEv }).products).toEqual(["ALL"]);
  });

  it("자체검증은 대상을 '전 제품'으로 채우지 않는다 (추측 금지)", () => {
    const p = { title: "베스트샵 · 바스에어 친구 추천 이벤트", eligible_products: ["ALL"],
      verification: { checks: [{ name: "대상 제품", ok: false }, { name: "공식 출처", ok: true }] } };
    const r = L.selfVerify({ payload: p, trust: "OFFICIAL", url: "https://bestshop.lge.co.kr/event/detail/EV11098008", today: "2026-12-02" });
    expect(r.target_products == null || !r.target_products.includes("ALL")).toBe(true);
  });

  it("내보내기: 대상 제품 검사를 통과하지 못한 출처는 대상 비움 + target_unconfirmed", () => {
    const data = { generated_at: "x", health: {}, benefits: [{ program_id: "a", source_url: EV, seen_at: "2026-12-02T00:00:00Z",
      payload: { title: "바스에어 친구 추천", verification: { target_products: ["ALL"], checks: [{ name: "대상 제품", ok: false }] } }, rules: {} }] };
    const s = L.compactExport(data, {}).benefits[0].sources[0];
    expect(s.target_unconfirmed).toBe(true);
    expect(s.products || []).toEqual([]);
  });
});

describe("⑥-2 품목 대신 구매 방식으로 대상을 정한 혜택 — 원문 대상 범위 문구 (12/03 대상 미확정 25건 조사)", () => {
  const RS = "https://www.lge.co.kr/care-solutions/rentalService-benefits";
  const CD = "https://www.lge.co.kr/benefits/card-discount";
  const filler = Array.from({ length: 30 }, (_, i) => "안내 문구 " + i).join("\n");
  const cond = (q: string) => ({ value: q, quote: q, quote_ok: true });
  const subCard = (q: string) => ({ title: "구독 · LG전자 우리카드", category: "SUBSCRIPTION",
    card_offers: [{ issuer: "WOORI", kind: "BILLING_DISCOUNT", channel: "SUBSCRIPTION", flat_amount: 10000, prev_month_spend: 300000, purchase_types: ["SUBSCRIPTION"] }],
    eligibility: { products: [], conditions: [cond(q)] } });
  const run = (p: any, page: string, ev: any[] = [], url = RS) => L.confirmTargets(p, [], url, { pageText: page, evidence: ev });

  it("구독 제휴카드: 'LG전자 구독요금 자동납부/자동이체' 문구면 대상은 구독요금 (원문 표기 4가지)", () => {
    for (const q of ["※ LG전자 구독요금 자동납부 시 제공", "기간 내 LG전자 현대카드로 LG전자 구독료 자동이체 시 전월 이용 금액에 따라",
      "LG전자 구독(렌탈)요금 자동이체 시 제공", "LG전자 구독 자동 납부 금액에 대해 전월 국내외 사용실적 기준으로 청구할인서비스가 제공 됩니다."]) {
      const r = run(subCard(q), filler + "\n" + q);
      expect(r.status, q).toBe("confirmed");
      expect(r.names, q).toEqual(["LG전자 구독요금"]);
      expect(r.products, q).toEqual([]);
    }
  });

  it("카드 혜택이 아니면 구독요금 문구로 대상을 정하지 않는다", () => {
    const p = { title: "구독 · 안내", category: "SUBSCRIPTION", eligibility: { products: [], conditions: [cond("LG전자 구독요금 자동이체 시 제공")] } };
    expect(run(p, filler + "\nLG전자 구독요금 자동이체 시 제공").status).toBe("unconfirmed");
  });

  it("LGE.COM 신한카드 플러스 서비스: 'LGE.COM에서 제품 구매' 문구면 대상은 LGE.COM 구매 제품", () => {
    const p = { title: "LGE.COM · LGE.COM 신한카드", category: "PROMOTION", card_offers: [{ issuer: "SHINHAN", kind: "CASHBACK", rate: 0.1, min_spend: 500000 }],
      eligibility: { products: [{ product: "ALL", models: [] }], conditions: [cond("제품 구매(결제) 금액이 50만원 이상인 경우에 신청")] } };
    const page = [filler, "행사기간: 2026.12.1 ~ 2026.12.31", "조건\t캐시백", "50만원 이상 결제시\t10% (최대 100만원)", "유의사항",
      "LGE.COM 플러스 서비스는 LGE.COM에서 제품 구매(결제) 금액이 50만원 이상인 경우에 신청 가능합니다.", filler].join("\n");
    const ev = [{ field: "valid_from", quote: "행사기간: 2026.12.1 ~", ok: true }, { field: "card_offers[0].rate", quote: "50만원 이상 결제시 10%", ok: true }];
    const r = run(p, page, ev, CD);
    expect(r.status).toBe("confirmed");
    expect(r.names).toEqual(["LGE.COM 구매 제품"]);
    // 종료일 인용('~ 2026.12.31')은 아래 구독카드 구간의 기간 줄에도 닿는다 → 그 아래 '구독요금 자동이체' 를 빌려 오면 안 됨 (12/03 실데이터 오판정)
    const withCards = page + "\n프로모션 기간 : 2026.12.1 ~ 2026.12.31\nLG전자 구독요금 자동이체 시 제공\n" + filler;
    const ev2 = [...ev, { field: "valid_until", quote: "~ 2026.12.31", ok: true }];
    expect(run(p, withCards, ev2, CD).names).toEqual(["LGE.COM 구매 제품"]);
  });

  it("재구독·구독 2품목 이상·구독 계약·케어서비스 문구 (구독 혜택만)", () => {
    const resub = { title: "재구독 · 재구독 할인", category: "SUBSCRIPTION", eligibility: { products: [{ product: "WATER_PURIFIER", note: "기존 정수기 이용 고객은 정수기 외 제품으로 교차 재구독 불가", models: [] }],
      conditions: [cond("기존 구독고객 대상"), cond("계약 만기 124일 전부터 만기 후 1년까지 재구독 할인 대상")] } };
    expect(run(resub, filler + "\n계약 만기 124일 전부터 만기 후 1년까지 재구독 할인 대상").names).toEqual(["재구독(기존 구독 만기 고객)"]);
    // 긴 안내 문장 속 '정수기'와 같은 율(5%)은 품목 줄이 아니다 (12/03 실데이터: 재구독 5% 가 정수기로 확정됨)
    const resubPage = [filler, "LGE.COM에서 1년 내 가전 30만원 이상 구매 고객 대상, 정수기 신규 구독시 적용", "재구독 할인 최대 5%",
      "기존 구독 만기 후 재구독 시 적용", "정수기 제품군 선납 할인 불가", "[숨은 탭: 신규 결합 할인 최대 5% 2개 제품군 이상 동일 장바구니에서 구독시 적용]",
      "계약 만기 124일 전부터 만기 후 1년까지 재구독 할인 대상", filler].join("\n");
    expect(run({ ...resub, discount_rate_max: 5 }, resubPage, [{ field: "discount_rate_max", value: 5, quote: "재구독 할인 최대 5%", ok: true }]).names).toEqual(["재구독(기존 구독 만기 고객)"]);
    const two = { title: "2품목 이상 구독시 최대 12% 할인", category: "BUNDLE", eligibility: { products: [], conditions: [cond("2품목 이상 구독시")] } };
    expect(run(two, filler + "\n2품목 이상 구독시\n최대 12% 할인").names).toEqual(["구독 2품목 이상"]);
    const pts = { title: "이사·웨딩 멤버스 · 다품목 구독 혜택(멤버십 포인트)", category: "SUBSCRIPTION", eligibility: { products: [], conditions: [cond("두 개 이상의 제품군을 구독")] } };
    expect(run(pts, filler + "\n두 개 이상의 제품군을 구독").names).toEqual(["구독 2품목 이상"]);
    // 이미지로만 된 베스트샵 이벤트: 이미지 글 전체가 그 이벤트 안내 → 유의사항의 'LG전자 제품을 구독 계약하고 … 고객 대상'
    const santa = { title: "구독 산타 상담예약 이벤트", category: "PROMOTION", eligibility: { products: [], conditions: [cond("상담 예약 신청")] } };
    const santaPage = ["상담 예약 신청", filler, "[이미지 판독]", "배달의민족", "상품권", "3,000원", filler,
      "LG전자 베스트샵(백화점 포함)에서 LG전자 제품을 구독 계약하고", "2027년 1월 31일까지 설치 완료된 고객 대상 자동 발송 됩니다."].join("\n");
    const SANTA = "https://bestshop.lge.co.kr/event/detail/EV11132002";
    const santaEv = [{ field: "max_benefit_amount", quote: "3,000원", ok: true }, { field: "valid_until", quote: "2026.12.31", ok: true }];
    expect(run(santa, santaPage, santaEv, SANTA).names).toEqual(["LG전자 제품 구독 계약"]);
    // 이벤트 상세가 아닌 페이지(여러 혜택 안내)에서는 이미지 글 전체를 쓰지 않는다
    expect(run(santa, santaPage, santaEv, RS).status).toBe("unconfirmed");
    const care = { title: "구독 · LG전자 멤버십 포인트", category: "USAGE_REWARD", eligibility: { products: [], conditions: [cond("케어 서비스를 60일 내 최소 1회 이상")] } };
    expect(run(care, filler + "\n케어 서비스를 60일 내 최소 1회 이상").names).toEqual(["케어서비스 이용 제품"]);
    // 구독과 상관없는 혜택은 이 문구로 정하지 않는다
    const coupon = { title: "쿠폰 · 웰컴 쿠폰", category: "PROMOTION", eligibility: { products: [], conditions: [cond("2품목 이상 구매시")] } };
    expect(run(coupon, filler + "\n2품목 이상 구매시").status).toBe("unconfirmed");
  });

  it("'대상모델 2개 이상'은 정해진 모델이 따로 있어 '구독 2품목 이상'이 아니고, 옆 탭의 재구독 문구도 빌려 오지 않는다 (다품목 캐시백)", () => {
    const page = [filler,
      "[숨은 탭: 재구독 할인 최대 5% 기존 구독 만기 후 재구독 시 적용 기존 구독고객 대상]",
      "월 요금 5% 할인",
      "구독 기간 만기 기준: 계약 만기 124일 전부터 만기 후 1년까지 재구독 할인 대상",
      "6년 계약에 한해 최대 할인율이 적용되며, 계약 기간에 따라 할인율은 차등 적용되거나 미적용 될 수 있습니다.",
      "단 , 기존 정수기 이용 고객은 정수기 외 제품으로 교차 재구독이 불가하며, 정수기 동일 제품군만 재구독 가능합니다.",
      "정수기 재구독 할인 적용 시 결합 할인과 중복 적용 불가합니다.",
      "[숨은 탭: 다품목 캐시백 최대 500만원 LGE.COM에서 서로 다른 제품군의 대상모델 2개 이상을 구매/구독시 적용]",
      "한 개 이상의 가전 제품을 구매해야만 다품목 캐시백 혜택이 적용됩니다.",
      "구매와 구독하는 가전 수에 따라 되돌려 받는 금액이 올라가요.", filler].join("\n");
    const cashback = { title: "다품목 · 다품목 캐시백", category: "USAGE_REWARD", eligibility: { products: [{ product: "ALL", models: [] }],
      conditions: [cond("서로 다른 제품군의 대상모델 2개 이상을 구매/구독시 적용"), cond("LGE.COM 구독 건 대상으로만 혜택이 지급됩니다.")] } };
    expect(run(cashback, page, [{ field: "max_benefit_amount", quote: "다품목 캐시백 최대 500만원", ok: true }]).status).toBe("unconfirmed");
  });

  it("'대상모델 … 자세한 내용은 다품목 혜택가이드' 면 다품목 혜택관 상품 목록이 대상 (12/03 다품목 캐시백, 가이드 링크 PE00343001 은 종료)", () => {
    // 실제 원문 줄. 링크된 가이드는 종료됐고 LGE.COM 다품목 혜택관 고정 주소(multiple-products)가 지금의 가이드
    //  (같은 제목 '더 담을수록 더 커지는 다품목 혜택', '*다품목할인 대상 제품 한정'). 그 주소의 상품 목록(탭 전체)을 넘겨받는다
    const page = [filler,
      "재구독 할인 최대 5%", "기존 구독 만기 후 재구독 시 적용", "기존 구독고객 대상",
      "다품목 캐시백 최대 500만원", "LGE.COM에서 서로 다른 제품군의 대상모델 2개 이상을 구매/구독시 적용", "더 알아보면 좋은 이야기", filler,
      "[숨은 탭: 재구독 할인 최대 5% 기존 구독 만기 후 재구독 시 적용 기존 구독고객 대상]", "월 요금 5% 할인",
      "구독 기간 만기 기준: 계약 만기 124일 전부터 만기 후 1년까지 재구독 할인 대상",
      "[숨은 탭: 다품목 캐시백 최대 500만원 LGE.COM에서 서로 다른 제품군의 대상모델 2개 이상을 구매/구독시 적용]",
      "한 개 이상의 가전 제품을 구매해야만 다품목 캐시백 혜택이 적용됩니다.",
      "구매와 구독하는 가전 수에 따라 되돌려 받는 금액이 올라가요.", "자세한 내용은 다품목 혜택가이드를", "참고하세요.", filler].join("\n");
    const cashback = { title: "다품목 · 다품목 캐시백", category: "USAGE_REWARD", max_benefit_amount: 5000000, eligibility: { products: [{ product: "ALL", models: [] }],
      conditions: [cond("서로 다른 제품군의 대상모델 2개 이상을 구매/구독시 적용"), cond("한 개 이상의 가전 제품을 구매해야만 다품목 캐시백 혜택이 적용됩니다.")] } };
    const ev = [{ field: "max_benefit_amount", quote: "다품목 캐시백 최대 500만원", ok: true }];
    const guide = [{ model_code: "OLED65C6ENA", product: "TV" }, { model_code: "F904ND79E", product: "REFRIGERATOR" }, { model_code: "AS527WA", product: "VACUUM" }];
    const r = L.confirmTargets(cashback, [], RS, { pageText: page, evidence: ev, guideProducts: guide });
    expect(r.status).toBe("confirmed");
    expect(r.basis).toContain("다품목 혜택가이드");
    expect(r.models).toEqual(["OLED65C6ENA", "F904ND79E", "AS527WA"]);
    expect(r.products).toEqual(["TV", "REFRIGERATOR", "VACUUM"]);
    // 가이드 상품 목록이 없으면(혜택관을 아직 못 읽음) 정하지 않는다
    expect(L.confirmTargets(cashback, [], RS, { pageText: page, evidence: ev, guideProducts: [] }).status).toBe("unconfirmed");
    // 같은 페이지의 다른 혜택(재구독)은 가이드 목록을 쓰지 않는다
    const resub = { title: "재구독 · 재구독 할인", category: "SUBSCRIPTION", eligibility: { products: [], conditions: [cond("계약 만기 124일 전부터 만기 후 1년까지 재구독 할인 대상")] } };
    expect(L.confirmTargets(resub, [], RS, { pageText: page, evidence: [], guideProducts: guide }).names).toEqual(["재구독(기존 구독 만기 고객)"]);
    // 검증 전체(verifyAndSettle)에서도 대상 모델이 붙는다
    const v = L.verifyAndSettle({ payload: cashback, evidence: ev, rules: {}, trust: "OFFICIAL", pageProducts: [], url: RS, now: "2026-12-03T08:00:00Z", seenAt: "2026-12-03T08:00:00Z", pageText: page, guideProducts: guide });
    expect(v.checks.find((c: any) => c.name === "대상 제품").ok).toBe(true);
    expect(cashback).toHaveProperty("verification.target_models", ["OLED65C6ENA", "F904ND79E", "AS527WA"]);
    // 혜택관 상품은 426개(28개 탭) — 검증 기록이 대상 모델을 300개에서 자르면 API·시트에서 126개가 말없이 빠진다
    const big = Array.from({ length: 450 }, (_, i) => ({ model_code: "M" + String(i).padStart(4, "0") + "AB", product: "TV" }));
    const c2 = JSON.parse(JSON.stringify(cashback));
    L.verifyAndSettle({ payload: c2, evidence: ev, rules: {}, trust: "OFFICIAL", pageProducts: [], url: RS, now: "2026-12-03T08:00:00Z", seenAt: "2026-12-03T08:00:00Z", pageText: page, guideProducts: big });
    expect(c2.verification.target_models).toHaveLength(450);
  });

  it("최대 율이 붙은 품목이 주변에 하나뿐이면 그 품목 (12/03 사업자 특별혜택 '구독서비스 최대 15%' = 스탠드정수기 15%)", () => {
    const page = [filler, "구독서비스", "최대 15% 할인", "+", "세금계산서 발행을 통한", "납부세액", "절감효과", "특별 혜택",
      "스탠드정수기", "15% 할인혜택", "※ 해당제품 구독시", "2품목 이상 구독시", "최대 12% 할인", filler].join("\n");
    const p = { title: "LG전자 구독 · 가전 구독 특별혜택", category: "PROMOTION", discount_rate_max: 15, eligibility: { products: [], conditions: [cond("오직 소상공인·사업자 대표님 전용")] } };
    const r = run(p, page, [{ field: "discount_rate_max", value: 15, quote: "최대 15% 할인", ok: true }], "https://bestshop.lge.co.kr/event/detail/EV11076007");
    expect(r.status).toBe("confirmed");
    expect(r.products).toEqual(["WATER_PURIFIER"]);
    // 12% 쪽은 품목 줄이 없어 '구독 2품목 이상'
    const p12 = { title: "2품목 이상 구독시 최대 12% 할인", category: "BUNDLE", discount_rate_max: 12, eligibility: { products: [], conditions: [cond("2품목 이상 구독시")] } };
    expect(run(p12, page, [{ field: "discount_rate_max", value: 12, quote: "최대 12% 할인", ok: true }]).names).toEqual(["구독 2품목 이상"]);
    // 같은 율이 붙은 품목이 둘이면 정하지 않는다
    const two = page.replace("특별 혜택", "TV\n15% 할인");
    expect(run(p, two, [{ field: "discount_rate_max", value: 15, quote: "최대 15% 할인", ok: true }]).status).toBe("unconfirmed");
  });

  it("원문에서 붙어 있는 두 줄만 본다 — 같은 안내가 두 번 나와 중복 줄을 지우면 떨어진 줄이 붙는다 (12/03 이사&웨딩 재구독 5% 가 TV 로 확정)", () => {
    const page = [filler, "혜택 유의사항", "구독 기간이 만기한 고객이", "재구독 시 TV 구독으로 교체 가능)", "혜택 유의사항", "최대 5%", "월 구독료", filler].join("\n");
    const p = { title: "이사·웨딩 멤버스 · 재구독 할인", category: "PROMOTION", discount_rate_max: 5, eligibility: { products: [], conditions: [] } };
    const r = run(p, page, [{ field: "discount_rate_max", value: 5, quote: "최대 5%", ok: true }, { field: "x", quote: "재구독 시 TV 구독으로 교체 가능)", ok: true }]);
    expect(r.products || []).not.toContain("TV");
  });
});

describe("⑦ '[X 유의사항]' 안의 대상 줄은 X 혜택에만 (12/02 첫 구독 '전 모델' 줄이 무이자·재구독 등 30여 건에 붙음)", () => {
  const page = [
    "구독 혜택",
    "LGE.COM 첫 구독 시 최대 10만P 증정",
    "재구독 시 월 구독료 최대 5% 할인",
    "최대 12개월 무이자 할부",
    "혜택 유의사항 확인하기",
    "[첫 구독 최대 10만P 유의사항]",
    "이미 구독을 하고 있더라도 LGE.COM 첫 구독 고객이라면 멤버십 포인트 지급 (1개 제품 구독 시)",
    "행사 모델 : LGE.COM에서 구독 가능한 전 모델 대상",
    "혜택 지급일 : 배송 완료 후 익월 말 지급",
    "[재구독 할인 유의사항]",
    "구독 기간 만기 기준 : 계약 만기 124일 전부터 만기 후 1년까지 재구독 할인 대상",
  ].join("\n");
  const benefits = [
    { program_id: "first", payload: { title: "구독 · LGE.COM 첫 구독 시 최대 10만P 증정" } },
    { program_id: "resub", payload: { title: "구독 · 재구독 시 월 구독료 최대 5% 할인" } },
    { program_id: "card", payload: { title: "무이자 · 최대 12개월 무이자 할부", category: "PAYMENT" } },
  ];

  it("유의사항 머리줄이 가리키는 혜택에만 대상 줄을 붙인다", () => {
    const got = new Map(L.annotateTargets(benefits, page).map((t: { program_id: string }) => [t.program_id, t]));
    expect(got.get("first")?.target_text?.[0]).toContain("전 모델");
    // 다음 '[재구독 할인 유의사항]' 머리줄에서 대상 칸이 끝난다 (뒤 유의사항의 '정수기' 등이 대상으로 섞이지 않게)
    expect(got.get("first")?.target_text?.join("\n")).not.toContain("재구독");
    expect(got.has("resub")).toBe(false);
    expect(got.has("card")).toBe(false);
  });

  it("머리줄로 확인된 칸은 제목 위치를 못 찾아도 그 혜택에 붙인다 (12/02 PE00721001: 제목 'LGE.COM 첫 구독 최대 10만P 멤버십 포인트' 가 원문에 그대로 없음)", () => {
    const bs = [
      { program_id: "first", payload: { title: "구독 · LGE.COM 첫 구독 최대 10만P 멤버십 포인트" } },
      { program_id: "resub", payload: { title: "구독 · 재구독 시 월 구독료 최대 5% 할인(동일/교차 카테고리)" } },
      { program_id: "lotte", payload: { title: "구독 · LG전자 구독엔로카 롯데카드" } },
    ];
    const got = new Map(L.annotateTargets(bs, page).map((t: { program_id: string }) => [t.program_id, t]));
    expect(got.get("first")?.target_text?.[0]).toContain("전 모델");
    expect(got.has("resub")).toBe(false);
    expect(got.has("lotte")).toBe(false);
  });

  it("'[ ]' 머리줄 없이도: '전 모델' 칸은 바로 앞 혜택에만, 다음 혜택 머리줄에서 칸이 끝난다 (12/02 가전 구독 혜택 안내)", () => {
    const page2 = [
      "선납 할인",
      "재구독 할인",
      "LGE.COM 첫 구독 시 최대 10만P",
      "WELCOME 혜택 10만P",
      "예시 1) 7월에 LGE.COM에서 정수기 1품목 첫 구독 후 8월에 세탁기 1 품목을 추가 구독할 경우 10만P가 지급됩니다.",
      "행사 모델: LGE.COM에서 구독 가능한 전 모델 대상",
      "혜택 지급일: 배송 완료 후 익월 말 지급",
      "선납 할인 최대 4%",
      "총 구독요금의 일부를 미리 납부 시 적용",
      "정수기 동일 제품군만 재구독 가능합니다.",
    ].join("\n");
    const bs = [
      { program_id: "first", payload: { title: "구독 · LGE.COM 첫 구독 시 최대 10만P" } },
      { program_id: "prepay", payload: { title: "선납 · 선납 할인" } },
    ];
    const got = new Map(L.annotateTargets(bs, page2).map((t: { program_id: string }) => [t.program_id, t]));
    expect(got.get("first")?.target_text?.join("\n")).not.toMatch(/선납|정수기/);
    expect(got.has("prepay")).toBe(false);
  });

  it("'전 모델' 칸은 바로 위 가까운 혜택에만 — 맨 위 요약에만 나온 혜택·칸 아래 혜택에는 안 붙음", () => {
    const filler = Array.from({ length: 60 }, (_, i) => "구독 서비스 안내 문구 " + i + "번째 줄입니다").join("\n");
    const page3 = [
      "정수기 가전 연계 시",
      filler,
      "첫 구독 시 · 다품목 구독 시 멤버십 포인트 지급",
      "행사 모델: LGE.COM에서 구독 가능한 전 모델 대상",
      "혜택 지급일: 배송 완료 후 익월 말 지급",
      "정수기 가전 연계 할인 최대 3%",
      "다품목 캐시백 최대 500만원",
    ].join("\n");
    const bs = [
      { program_id: "first", payload: { title: "구독 · 첫 구독 시 · 다품목 구독 시 멤버십 포인트 지급" } },
      { program_id: "link", payload: { title: "결합 · 정수기 가전 연계 할인" } },
      { program_id: "cash", payload: { title: "다품목 · 다품목 캐시백" } },
    ];
    const got = new Map(L.annotateTargets(bs, page3).map((t: { program_id: string }) => [t.program_id, t]));
    expect(got.has("link")).toBe(false);
    expect(got.has("cash")).toBe(false);
  });

  it("제목 찾기는 한글이 든 낱말로 — 'LGE.CO' 같은 영문 조각으로 위치를 잡지 않는다", () => {
    const page4 = ["LGE.COM 구독 건 대상으로만 혜택이 지급됩니다.", "행사 모델: LGE.COM에서 구독 가능한 전 모델 대상", "선납 할인 최대 4%"].join("\n");
    const bs = [{ program_id: "pre", payload: { title: "LGE.COM 선납 할인(최대 4%)" } }, { program_id: "x", payload: { title: "다른 혜택" } }];
    expect(L.annotateTargets(bs, page4).some((t: { program_id: string }) => t.program_id === "pre")).toBe(false);
  });

  it("혜택 주변 '전 제품' 문구는 근거 문장 아래쪽만 본다 (바로 위 다른 혜택의 '전 모델' 줄은 아님)", () => {
    const p = { title: "선납 · 선납 할인", eligibility: { products: [{ product: "ALL", models: [] }], conditions: [{ value: "x", quote: "총 구독요금의 일부를 미리 납부 시 적용", quote_ok: true }] } };
    const filler = Array.from({ length: 20 }, (_, i) => "안내 " + i).join("\n");
    const page = filler + "\n행사 모델: LGE.COM에서 구독 가능한 전 모델 대상\n선납 할인 최대 4%\n총 구독요금의 일부를 미리 납부 시 적용\n신규 결합 할인 최대 5%";
    expect(L.confirmTargets(p, [], "https://www.lge.co.kr/care-solutions/rentalService-benefits", { pageText: page, evidence: [] }).status).toBe("unconfirmed");
  });

  it("다시 읽을 때 이번 원문에 대상 칸이 없으면 저장된 옛 대상 칸을 지운다", () => {
    const stored = { title: "재구독", target_text: ["LGE.COM에서 구독 가능한 전 모델 대상"], target_heading: "행사 모델", target_families: [], target_models: [], target_products: [] };
    const f = L.freshTargetFields(stored, null);
    expect(f).toEqual({ target_text: null, target_heading: null, target_families: null, target_models: null, target_products: null });
    // 같으면 바꿀 것 없음
    const same = { target_text: stored.target_text, target_heading: "행사 모델", target_families: [], target_models: [], target_products: [] };
    expect(L.freshTargetFields(stored, same)).toBeNull();
    // 대상 칸이 원래 없던 혜택도 바꿀 것 없음
    expect(L.freshTargetFields({ title: "x" }, null)).toBeNull();
  });
});

describe("⑨ 현황 페이지와 시트가 같은 기준으로 합친다 (12/02 현황 154 / 시트 149)", () => {
  const U = "https://www.lge.co.kr/benefits/exhibitions/detail-PE01015002";
  const item = (title: string) => ({ source_url: U, payload: { title, max_benefit_amount: 50000, valid_until: "2026-12-31" }, rules: {} });
  it("같은 페이지·종류·금액·종료일이면 제목이 달라도 한 묶음, 카드 혜택은 따로", () => {
    const groups = [[item("LGE.COM · 포토리뷰 5만P 증정")], [item("포토리뷰 작성 시 LGE.COM 멤버십 포인트 5만P 증정")], [item("첫 구독 5만P")]];
    const out = L.mergeSameKind(groups);
    expect(out.length).toBe(2);
    expect(out[0].also.length).toBe(1);
    // 묶음 원소를 다른 모양으로 줄 때는 꺼내는 함수로
    const wrapped = groups.map((g) => g.map((x) => ({ src: x })));
    expect(L.mergeSameKind(wrapped, (v: { src: unknown }) => v.src).length).toBe(2);
  });
});

describe("⑧ 분류표에 없는 대상 이름(바스에어·케어 용품/소모품)은 원문 이름 그대로", () => {
  const EV = "https://bestshop.lge.co.kr/event/detail/EV11098008";
  const filler = Array.from({ length: 30 }, (_, i) => "안내 문구 " + i).join("\n");

  it("LLM 이 기타(OTHER)로 읽은 이름이 혜택 주변 원문에 있으면 그 이름으로 확정", () => {
    const p = { title: "베스트샵 · 바스에어 친구 추천 이벤트", eligibility: { products: [{ product: "OTHER", note: "바스에어", series: [], models: [] }],
      conditions: [{ value: "x", quote: "추천 링크로 상담예약 후", quote_ok: true }] } };
    const page = filler + "\nLG전자 베스트샵에서 바스에어를 구매 고객이 친구에게 추천 링크를 공유하고\n추천 링크로 상담예약 후";
    const r = L.confirmTargets(p, [], EV, { pageText: page, evidence: [] });
    expect(r.status).toBe("confirmed");
    expect(r.products).toEqual([]);
    expect(r.names).toEqual(["바스에어"]);
  });

  it("'X 카테고리에 등록된 상품 구매 시에만 적용' 문구는 X 를 대상 이름으로", () => {
    const p = { title: "크리스마스 쿠폰", eligibility: { products: [{ product: "ALL", models: [] }],
      conditions: [{ value: "x", quote: "쿠폰은 케어 용품/소모품 카테고리에 등록된 상품 구매 시에만 적용", quote_ok: true }] } };
    const page = filler + "\n쿠폰은 케어 용품/소모품 카테고리에 등록된 상품 구매 시에만 적용";
    const r = L.confirmTargets(p, [], "https://www.lge.co.kr/benefits/exhibitions/detail-PE01057001", { pageText: page, evidence: [] });
    expect(r.names).toEqual(["케어 용품/소모품"]);
  });

  it("내보내기·시트: 이름은 대상_가전에, 상품명에 그 이름이 있는 모델만 MODEL 행", () => {
    const data = { generated_at: "x", health: {}, benefits: [{ program_id: "b1", source_url: EV, seen_at: "2026-12-02T00:00:00Z",
      payload: { title: "바스에어 친구 추천", verification: { target_products: [], target_names: ["바스에어"], target_models: [], checks: [{ name: "대상 제품", ok: true }] } }, rules: {} }] };
    const snap = L.compactExport(data, {});
    expect(snap.benefits[0].sources[0].products).toEqual(["바스에어"]);
    snap.products = [
      { model_code: "BA100", display_name: "LG 바스에어 욕실 환기", product: "OTHER" },
      { model_code: "RD20", display_name: "LG 트롬 건조기", product: "DRYER" },
    ];
    const t = L.buildNormalizedTables(snap);
    const master = t["혜택_마스터"];
    expect(master[1][master[0].indexOf("대상_가전")]).toBe("바스에어");
    expect(master[1][master[0].indexOf("대상_범위")]).toBe("품목공통");
    const tm = t["혜택_대상모델"];
    const iCode = tm[0].indexOf("모델코드");
    expect(tm.slice(1).map((r: string[]) => [r[tm[0].indexOf("매칭범위")], r[iCode]])).toEqual([["MODEL", "BA100"]]);
  });
});

describe("⑩ 확인 안 된 '전 제품(ALL)'은 내보내거나 보여 주지 않는다 (12/03 대상미확정 22건 원문 점검)", () => {
  // EV11076007 '2품목 이상 구독시 최대 12%': 원문(이미지)에 대상 제품이 없는데 LLM 이 required_products 에 ALL 을 넣어
  //  API 에는 target_unconfirmed 와 ALL 이 함께, 현황 페이지에는 '전 제품' 으로 나갔다
  const EV = "https://bestshop.lge.co.kr/event/detail/EV11076007";
  const row = (verification: any) => ({ program_id: "b", source_url: EV, seen_at: "2026-12-03T00:00:00Z",
    payload: { title: "2품목 이상 구독시 최대 12% 할인", eligible_products: ["ALL"], verification }, rules: { bundle_rules: [{ min_items: 2, discount_rate: 0.12, required_products: ["ALL"] }] } });
  const unconfirmed = { verified: false, target_products: [], checks: [{ name: "대상 제품", ok: false }] };
  const confirmedAll = { verified: true, target_products: ["ALL"], target_basis: "안내 칸 '전 모델' 문구", checks: [{ name: "대상 제품", ok: true }] };

  it("API: 대상이 확인 안 됐으면 bundle_rules 의 ALL 을 뺀다 (다른 값은 그대로)", () => {
    const b = L.compactExport({ generated_at: "x", health: {}, benefits: [row(unconfirmed)] }, {}).benefits[0];
    // 간결형은 빈 칸을 내보내지 않는다 (required_products 칸 자체가 빠짐)
    expect(b.bundle_rules).toEqual([{ min_items: 2, discount_rate: 0.12 }]);
    expect(b.sources[0].target_unconfirmed).toBe(true);
  });
  it("API: 원문으로 '전 제품'이 확인된 혜택은 ALL 그대로", () => {
    const b = L.compactExport({ generated_at: "x", health: {}, benefits: [row(confirmedAll)] }, {}).benefits[0];
    expect(b.bundle_rules[0].required_products).toEqual(["ALL"]);
  });
  it("현황 페이지: 확인 안 된 ALL 은 '전 제품' 으로 보이지 않는다", () => {
    expect(L.benefitView(row(unconfirmed).payload, {}, []).products).toEqual(["미분류"]);
    expect(L.benefitView(row(confirmedAll).payload, {}, []).products).toEqual(["전 제품"]);
  });
  it("현황 페이지: 원문으로 확정된 대상(품목·이름)은 '미분류' 대신 그대로 보인다 (12/03 '2품목 이상 구독' 이 검증됨인데 미분류로 보임)", () => {
    const byName = { verified: true, target_products: [], target_names: ["구독 2품목 이상"], target_basis: "원문 대상 범위 문구", checks: [{ name: "대상 제품", ok: true }] };
    const byProduct = { verified: true, target_products: ["WATER_PURIFIER"], target_basis: "혜택 주변 원문 최대 율 품목 줄", checks: [{ name: "대상 제품", ok: true }] };
    expect(L.benefitView(row(byName).payload, {}, []).products).toEqual(["구독 2품목 이상"]);
    expect(L.benefitView(row(byProduct).payload, {}, []).products).toEqual(["정수기"]);
  });
});
