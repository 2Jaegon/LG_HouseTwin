// n8n Code 노드 본문 모음. build.mjs 가 "//@@ 이름" 단위로 잘라 benefit-lib.cjs 뒤에 붙인다.
// 각 구간은 n8n Code 노드(Run Once for All Items)의 본문이며, 최상위 return 을 사용한다.
// 이 파일은 직접 import/실행하지 않는다.

//@@ make-render-request
// 입력 item 마다 Browserless 요청 본문을 붙인다. (url 필드 필요, SHOTS·MORE 는 build 가 주입)
return $input.all().map((it) => ({
  json: {
    ...it.json,
    render_request: {
      code: RENDER_CODE,
      context: {
        url: it.json.url,
        shots: Boolean(SHOTS && !/^lge_pdp/.test(it.json.source_id || "")),
        more: MORE,
        isPdp: /^lge_pdp/.test(it.json.source_id || ""),
      },
    },
  },
}));

//@@ extract-links
// [WF-1] 허브 렌더 결과 → 상세 URL 목록. Render 출력과 Due hubs 출력은 순서가 같다.
const hubs = $("Due hubs").all();
const rows = [];
const okSources = [];
const failed = [];
const empty = [];
$input.all().forEach((it, i) => {
  const hub = hubs[i] && hubs[i].json;
  if (!hub) return;
  const r = LGB.unwrapRender(it.json);
  if (r.error || !r.status || r.status >= 400 || !Array.isArray(r.links)) {
    failed.push(hub.id + ": " + (r.error ? JSON.stringify(r.error).slice(0, 120) : "status " + r.status));
    return;
  }
  const urls = LGB.extractLinks(r.links, hub.url, hub.link_pattern);
  // 상세 링크를 하나도 못 뽑은 허브는 구조가 바뀌었거나 추출이 고장 난 것 — 그 허브의 URL 을 '사라짐'으로 표시하지 않는다
  if (!urls.length) { empty.push(hub.id); return; }
  okSources.push(hub.id);
  for (const url of urls) rows.push({ url, source_id: hub.id });
});
return [{ json: { rows_json: JSON.stringify(rows), source_ids_json: JSON.stringify(okSources), found: rows.length, failed, empty_hubs: empty, hubs: hubs.length } }];

//@@ prepare-page
// [WF-2] 렌더 결과 → 변경 감지 / 종료 감지 / LLM 요청 준비.
// route = "llm" 이면 OpenAI 호출, 아니면 result_json 을 바로 DB 에 반영.
const claimed = $("Claim queue").all();
const lookups = $("Lookups").first().json;
const blacklist = lookups.blacklist || [];
const cardProducts = lookups.card_products || [];
// 모델·예산은 워크플로우의 "설정" 노드에서 바꾼다. 워크플로우에는 OpenAI 노드만 있으므로 제공자는 openai 고정.
const provider = "openai";
const cfg = $("설정").first().json;
const model = cfg.llm_model || "";
const visionModel = cfg.llm_vision_model || model;            // 이미지 페이지만 (두 번 읽기 모두)
const reasoning = cfg.llm_reasoning || "";
const budget = Number(cfg.llm_daily_token_budget) || 0;      // 0 이면 제한 없음
const maxChars = Number(cfg.llm_max_input_chars) || 40000;
let spent = Number(lookups.tokens_today) || 0;                // 오늘 이미 쓴 토큰 + 이번 실행에서 보낼 예상치

// 이미지 페이지는 판독 요청 + 추출 요청 두 개를 내보내므로 항목마다 원래 렌더 항목을 짝(pairedItem)으로 붙인다
const preparePage = (it, i) => {
  const q = claimed[i].json;
  const r = LGB.unwrapRender(it.json);
  const base = { url: q.url };
  if (r.error || !r.status || r.status >= 400) {
    const error = r.error ? (typeof r.error === "string" ? r.error : JSON.stringify(r.error)) : "HTTP " + r.status;
    // 렌더 서비스 장애는 페이지 실패가 아니므로 실패 횟수 없이 30분 뒤 재시도
    return { json: { ...base, route: "db", result_json: JSON.stringify({ action: LGB.isInfraError(error) ? "retry" : "fail", url: q.url, error }) } };
  }
  // 상품 상세(source lge_pdp = 번들 할인 모델 매일, lge_pdp_pay = 나머지 모델 주 1회): 번들 구간과 '구매 혜택 안내'(모델별 결제 혜택)만 규칙으로 읽는다. 혜택 추출·LLM 없음
  if (q.source_id === "lge_pdp" || q.source_id === "lge_pdp_pay") {
    const bundle_pairs = LGB.parseBundleSection(r.text || "", q.url);
    // 구조를 못 읽었으면(null) 보내지 않는다 → 저장된 결제 혜택을 지우지 않음
    const payment_benefits = LGB.parsePurchaseBenefits(r.purchaseBenefits);
    const out = { action: "touch", url: q.url, content_hash: LGB.contentHash(JSON.stringify([bundle_pairs, payment_benefits])), trust: LGB.domainTrust(q.url), skip_reason: "product_page", bundle_pairs };
    if (payment_benefits) out.payment_benefits = payment_benefits;
    return { json: { ...base, route: "db", skip_reason: "product_page", result_json: JSON.stringify(out) } };
  }
  // 잡음 XHR(상단 메뉴·로그인·장바구니 등)은 해시와 Claude 입력에서 모두 뺀다
  // 기획전 상품 목록(모델·가격·혜택가)은 LLM 없이 규칙으로 읽어 어떤 결과든 함께 저장한다
  const modelInfo = LGB.parseModelInfo(r.xhr);
  // 상품 탭마다 따로 불러온 목록(다품목 혜택관 28개 탭, 12/03 — 화면에는 첫 탭만 있어 TV 36개만 저장됐다)
  const listed = modelInfo.concat(LGB.parseTabProducts(r.tabProducts, modelInfo));
  const fromCards = listed.concat(LGB.fillPricesFromText(LGB.parseProductCards(r.productCards, listed), r.text || ""));
  const products = fromCards.concat(LGB.parseModelsFromText(r.text || "", fromCards));
  // 이번 렌더에서 상품 목록이 비어 있으면 DB 에 저장된 최근 상품 목록을 검증 참고용으로만 쓴다 (seen_at 재저장 없음)
  const effectiveProducts = products.length ? products : (Array.isArray(q.stored_products) ? q.stored_products : []);
  // (11/23) 대상 가전을 단어로 추측해 채우던 규칙 추정은 중단. 대상은 검증(안내 칸·상품 목록·원문)으로만 확정한다
  const backfill = [];
  // 페이지의 '대상 제품' 안내 칸 원문·모델 계열을 기존 혜택에 붙인다 (LLM 없음)
  const targets = LGB.annotateTargets(q.existing, r.text || "");
  // 홍보 문구만 있는 기존 혜택의 LG 사이트 안 상세 링크 → 수집 대기열
  const detail_links = LGB.detailLinksFor(q.existing, q.url);
  const text = LGB.normalizeText(r.text || "");
  const nowIso = new Date().toISOString();
  // 카드·간편결제 혜택은 LLM 없이 규칙으로 읽는다 (유의사항 구간까지). 어떤 결과든 DB 가 먼저 저장한다 (012)
  // '혜택 더보기' 의 이벤트 안내 블록(이미지 옆 숨은 글의 제목 + 라벨·값)도 규칙으로 읽는다. 금액이 블록에 적힌 것만 (11/24)
  const eventBlocks = (r.eventBlocks || []).filter((b) => LGB.blockAmountSource(b));
  const rule_items = LGB.ruleCardItems({ text, url: q.url, trust: LGB.domainTrust(q.url), existing: q.existing, blacklist, nowIso, pageProducts: effectiveProducts })
    .concat(LGB.eventBlockItems({ blocks: eventBlocks, text, url: q.url, trust: LGB.domainTrust(q.url), existing: q.existing, blacklist, nowIso, pageProducts: effectiveProducts }));
  const ruleIds = new Set(rule_items.map((x) => x.program_id));
  // 기존 혜택 재검증: 이번 렌더의 안내 칸·상품 목록을 반영해 검증 항목을 다시 계산한다 → 통과하면 노출, 실패하면 내림 (DB apply_verification)
  // 근거 인용이 이번 원문에 그대로 있으면 '원문 확인 시각'(seen_at)을 지금으로 → 상시 혜택 24시간 규칙
  const tByProg = new Map(targets.map((t) => [t.program_id, t]));
  const xhr = LGB.prepareXhr(r.xhr, 120000);
  const xhrText = xhr.forLlm;
  // 근거 인용은 LLM 입력(원문 + XHR JSON)에서 확인됐으므로 다시 볼 때도 둘을 합쳐 본다
  // 이미지 페이지(글에 금액이 거의 없고 큰 본문 이미지가 있음, 11/30): 이미지 해시로 변경을 보고, 저장된 판독문은 이미지가 같을 때만 원문처럼 쓴다
  const images = Array.isArray(r.images) ? r.images : [];
  const imagePage = LGB.needsVision(text) && images.length > 0 && Array.isArray(r.shots) && r.shots.length > 0;
  const imageHash = imagePage ? LGB.imagesHash(images) : null;
  const storedImageText = imagePage && q.image_hash && q.image_hash === imageHash && q.image_text ? "\n[이미지 판독]\n" + q.image_text : "";
  const quoteText = text + (xhrText ? "\n" + xhrText : "") + storedImageText;
  const verify =(q.existing || []).filter((x) => x && x.payload && !ruleIds.has(x.program_id)).map((x) => {
    // 예전에 LLM 이 뽑은 같은 카드 혜택은 규칙 항목(숫자마다 원문 인용·세부 조건 확인)으로 대체 → 내린다
    if (rule_items.length && !LGB.dropRuleCovered([x], rule_items).length) {
      return { program_id: x.program_id, verification: { verified: false, checks: [{ name: "중복", ok: false, detail: "규칙으로 읽은 같은 카드 혜택으로 대체" }] } };
    }
    // 근거 인용이 모두 규칙으로 읽은 이벤트 안내 블록 안에 있으면 같은 혜택 → 규칙 항목으로 대체
    if (!(x.payload && x.payload.parsed_by === "rule") && LGB.coveredByBlocks(x, eventBlocks)) {
      return { program_id: x.program_id, verification: { verified: false, checks: [{ name: "중복", ok: false, detail: "규칙으로 읽은 이벤트 안내로 대체" }] } };
    }
    // 이번 원문의 대상 칸으로 바꾸고, 없어졌으면 옛 대상 칸을 지운다 (바뀐 값은 filled 로 저장, 12/02)
    const tFix = LGB.freshTargetFields(x.payload, tByProg.get(x.program_id) || null);
    const seenAt = LGB.evidenceStillPresent([x], quoteText) ? nowIso : (x.payload.verification && x.payload.verification.seen_at) || null;
    // 지금 규칙으로 규칙 검사부터 다시 (규칙을 바꾸고 배포하면 저장된 혜택에도 다음 수집 때 자동 반영)
    const p = { ...x.payload, ...(tFix || {}) };
    // sourceText: 제목에만 있는 값을 원문으로 확인해 채우고(filled → DB 에 저장, 024) 제목의 카드사·금액 표기가 원문에 있는지 본다
    const v = LGB.verifyAndSettle({ payload: p, evidence: [...(x.evidence || [])], rules: x.rules || {}, trust: LGB.domainTrust(q.url), pageProducts: effectiveProducts, url: q.url, now: nowIso, seenAt, pageText: quoteText, sourceText: quoteText, guideProducts: lookups.guide_products || [] });
    const filled = tFix ? { fields: { ...((v.filled && v.filled.fields) || {}), ...tFix }, evidence: (v.filled && v.filled.evidence) || [] } : v.filled || null;
    return { program_id: x.program_id, lint_warnings: p.lint_warnings, verification: p.verification, filled };
  }).concat(rule_items.map((x) => ({ program_id: x.program_id, verification: x.payload.verification })));
  const hash = LGB.contentHash(LGB.stableTextForHash(text) + "\n" + xhr.forHash + (imageHash ? "\n[img]" + imageHash : ""));
  const trust = LGB.domainTrust(q.url);
  const health = LGB.classifyHealth({ url: q.url, status: r.status, finalUrl: r.finalUrl, text });

  if (health.verdict === "ENDED" || health.verdict === "REDIRECT_HOME") {
    return { json: { ...base, route: "db", result_json: JSON.stringify({ action: "save", url: q.url, content_hash: hash, page_status: "ENDED", trust, items: [] }) } };
  }
  // 같은 내용의 다른 주소 (12/03): 게시 혜택이 있는 대표 주소가 이 렌더와 같은 내용을 이미 읽었으면 LLM·규칙 읽기 없이
  //  이 주소의 혜택은 검증 대기로 둔다 (지우지 않음 — 내용이 달라지면 다시 읽을 때 재검증). 같은 혜택이 시트에 두 줄로 나가던 문제
  //  대표 주소의 혜택 수(n)가 이 주소보다 적으면 내리지 않는다 — 혜택 1건짜리 주소가 9건짜리를 내리던 사고(12/03)
  const twin = (lookups.twins || {})[hash];
  const mine = (q.existing || []).filter((x) => x && x.payload);
  if (twin && twin.url !== q.url && twin.n >= mine.length) {
    const dup = mine.map((x) => ({ program_id: x.program_id,
      verification: { verified: false, checks: [{ name: "다른 주소와 같은 내용", ok: false, detail: twin.url }] } }));
    return { json: { ...base, route: "db", skip_reason: "same_as_other_url", result_json: JSON.stringify({ action: "touch", url: q.url, trust, content_hash: hash,
      skip_reason: "same_as_other_url", products, verify: dup, rule_items: [], page_title: LGB.pageTitleOf(r.title) }) } };
  }
  // 1~3단계: OpenAI 없이 판단 (내용 동일 / 금액·율·날짜·카드사 동일 / 기존 근거 그대로 / 숫자 없는 페이지)
  const need = LGB.decideLlmNeed(q, { hash, text: text + (xhr.forHash ? "\n" + xhr.forHash : "") }, { extractVersion: LGB.EXTRACT_VERSION, images: imageHash });
  const facts_hash = need.facts ? need.facts.hash : null;
  // 페이지 제목(기획전 이름)은 결과와 함께 대기열에 남긴다 (033 with_page_title)
  const page_title = LGB.pageTitleOf(r.title);
  const db = (obj) => ({ json: { ...base, route: "db", skip_reason: obj.skip_reason || null, result_json: JSON.stringify({ trust, content_hash: hash, ...obj, products, backfill, targets, detail_links, verify, rule_items, page_title }) } });
  if (need.skip === "same_content" || need.skip === "same_facts" || need.skip === "evidence_still_present") {
    return db({ action: "touch", url: q.url, content_hash: hash, facts_hash, skip_reason: need.skip });
  }
  // 혜택 글이 아닌 기사·라이브·인사이트, 금액·율이 없는 페이지 → 혜택 없음으로 저장 (14일 뒤 다시 확인). 이 판단이 빠져 기사가 늘 LLM 으로 가던 문제(11/26) 수정
  if (need.skip === "no_benefit_numbers" || need.skip === "not_benefit_article") {
    return db({ action: "save", url: q.url, content_hash: hash, facts_hash, page_status: "ACTIVE", trust, items: [], skip_reason: need.skip });
  }

  // 4단계: 입력 줄이기 (법정 고지·푸터·메뉴 제거, 길이 상한, 이미지는 꼭 필요할 때 1장)
  //  규칙으로 이미 읽은 것(이벤트 안내 블록·규칙 카드 혜택·기획전 상품 목록·상품 정보 XHR)은 LLM 에 보내지 않는다
  const trimmed = LGB.trimForLlm(LGB.stripRuleCovered(text, { blocks: eventBlocks, ruleItems: rule_items }), maxChars);
  const xhrLlm = xhr.kept.filter((x) => !/retrieveMultipleModelInfo/i.test(x.url)).map((x) => x.body).join("\n");
  const xhrPart = xhrLlm ? xhrLlm.slice(0, Math.max(0, Math.floor(maxChars / 4))) : "";
  const pageText = trimmed.text + (xhrPart ? "\n[XHR JSON]\n" + xhrPart : "");
  // 빼고 남은 글에 혜택 숫자(금액·%)가 없으면 LLM 을 부르지 않는다
  if (!imagePage && !LGB.pageFacts(pageText).list.some((f) => f.startsWith("₩") || f.endsWith("%"))) {
    return db({ action: "touch", url: q.url, content_hash: hash, facts_hash, skip_reason: "rule_covered" });
  }
  const useVision = imagePage;
  const shots = useVision ? r.shots.slice(0, 4) : [];

  // 5단계: 하루 예산
  // 이미지 페이지는 판독 요청(이미지만)이 하나 더 나간다
  const est = LGB.estimateTokens(pageText.length, shots.length) + (useVision ? LGB.estimateTokens(0, shots.length) : 0);
  if (budget && spent + est > budget) {
    return db({ action: "defer", url: q.url, skip_reason: "daily_budget", input_chars: pageText.length });
  }
  // 추출 지시가 바뀌어 다시 추출하는 것은 예산 절반까지만 (새 기획전·바뀐 페이지 추출이 먼저). 넘으면 다음 수집 때 다시 본다
  if (need.forced === "prompt_changed" && budget && spent + est > budget / 2) {
    return db({ action: "touch", url: q.url, content_hash: hash, facts_hash, skip_reason: "prompt_changed_wait" });
  }
  spent += est;

  const req = LGB.buildLlmRequest({ url: q.url, text: pageText, existing: q.existing, shots, model: useVision ? visionModel : model, cardProducts, provider, reasoning, maxChars: maxChars + xhrPart.length + 50 });
  const extract = {
    json: {
      ...base, route: "llm", llm_provider: req.provider, content_hash: hash, facts_hash, trust, page_text: pageText,
      truncated: req.truncated || trimmed.truncated, used_vision: useVision, image_hash: imageHash, existing: q.existing, blacklist, llm_body: req.body,
      input_chars: pageText.length, products: effectiveProducts, fresh_products: products, backfill, targets, detail_links, verify, rule_items, page_raw_text: r.text || "", forced: need.forced || null, page_title,
    },
  };
  if (!useVision) return extract;
  // 두 번째 읽기: 이미지 글자를 그대로 옮겨 적은 판독문 (Finalize 가 추출의 이미지 근거를 이것으로 확인)
  return [{ json: { ...base, route: "llm", llm_kind: "ocr", llm_body: LGB.buildOcrRequest({ shots, model: visionModel }) } }, extract];
};
return $input.all().flatMap((it, i) => [].concat(preparePage(it, i)).map((x) => ({ ...x, pairedItem: { item: i } })));

//@@ finalize-extraction
// [WF-2] LLM 응답(OpenAI/Claude) → 근거 검증 → 버전 반영 결정 → DB 저장용 JSON.
const nowIso = new Date().toISOString();
// all: 신뢰도와 관계없이 전부 자동 등록(완전 자동화, 신뢰도는 저장되고 추천은 low 를 참고로만) / on: 엄격 기준만 자동 / off: 전부 검토
// verified(기본): 엄격 검증을 모두 통과한 혜택만 자동 게시, 나머지는 검증 대기(렌더마다 자동 재검증)
// all: 전부 자동 등록(신뢰도만 표시) · on: 예전 엄격 기준 · off: 전부 사람 검토
const autoMode = String($("설정").first().json.auto_approve || "verified");
const autoApprove = autoMode === "all" ? "all" : autoMode === "on";
// 이미지 페이지: 같은 페이지의 판독 응답(llm_kind=ocr)을 먼저 모은다. 판독 항목은 저장하지 않고, 추출 항목의 확인·사용량에 합친다
const inputs = $input.all();
const preps = inputs.map((_, i) => $("Prepare page").itemMatching(i).json);
const ocrByUrl = new Map();
inputs.forEach((it, i) => { if (preps[i].llm_kind === "ocr") ocrByUrl.set(preps[i].url, LGB.parseOcrResponse(it.json)); });
const addUsage = (a, b) => {
  if (!b) return a || null;
  if (!a) return b;
  const out = { ...a };
  for (const k of ["input_tokens", "output_tokens", "total_tokens"]) out[k] = (Number(a[k]) || 0) + (Number(b[k]) || 0);
  return out;
};
return inputs.flatMap((it, i) => {
  const prep = preps[i];
  if (prep.llm_kind === "ocr") return [];
  const ocr = prep.used_vision ? ocrByUrl.get(prep.url) : null;
  const imageText = ocr && ocr.ok ? ocr.text : "";
  // 근거 확인용 글: 전체 원문 + LLM 입력 + 판독문(두 번째 읽기). 이미지에서 읽은 값은 판독문에 같은 인용이 있어야 통과
  const checkText = (prep.page_raw_text ? prep.page_raw_text + "\n" : "") + (prep.page_text || "") + (imageText ? "\n[이미지 판독]\n" + imageText : "");
  const parsed = LGB.parseLlmResponse(it.json);
  if (!parsed.ok) {
    // 크레딧 소진 등 결제 문제 → 미룸(실패로 세지 않음), 일시 장애 → 30분 뒤, 그 밖 → 실패
    const act = LGB.llmFailureAction(parsed.error);
    return { json: { url: prep.url, result_json: JSON.stringify({ action: act, skip_reason: act === "defer" ? "llm_billing" : null, url: prep.url, error: "LLM: " + parsed.error, products: prep.products, backfill: prep.backfill, verify: prep.verify, rule_items: prep.rule_items, trust: prep.trust, content_hash: prep.content_hash }) } };
  }
  const data = parsed.data;
  // 페이지 종료는 코드가 판정한다(Prepare page 의 종료 문구·홈 리다이렉트). 여기까지 온 페이지는 코드가 종료를 찾지 못한 것이므로
  // LLM 의 ENDED 만으로는 만료시키지 않는다 (11/25 진행 중인 기획전 8곳 오판). 혜택마다 종료일·원문 검증은 그대로 거친다.
  const benefits = data.page_status === "NOT_A_BENEFIT_PAGE" ? [] : data.benefits || [];
  // 규칙으로 읽은 카드 혜택과 같은 것을 LLM 이 또 뽑았으면 뺀다 (규칙 쪽은 숫자마다 원문 인용이 있다)
  const items = LGB.dropSameBenefit(LGB.dropRuleCovered(LGB.keepRuleIds(benefits.map((benefit, idx) => {
    const item = LGB.buildItem({ benefit, idx, url: prep.url, pageText: checkText, trust: prep.trust,
      existing: prep.existing, blacklist: prep.blacklist, nowIso, autoApprove, pageProducts: prep.products });
    if (prep.truncated && item.decision === "AUTO") { item.decision = "REVIEW"; item.reason = "페이지가 길어 일부만 분석됨"; }
    return item;
  }), prep.rule_items, prep.existing), prep.rule_items));
  // 같은 program_id 가 한 페이지에서 두 번 나오면 뒤의 것에 접미사
  const seen = new Set();
  for (const item of items) {
    let id = item.program_id, n = 2;
    while (seen.has(id)) id = item.program_id + "_" + n++;
    item.program_id = id; item.payload.id = id; seen.add(id);
  }
  // 새로 뽑은 혜택에도 페이지의 '대상 제품' 안내 칸 원문·모델 계열을 붙인다
  const tg = LGB.annotateTargets(items.map((x) => ({ program_id: x.program_id, payload: x.payload })), prep.page_raw_text || prep.page_text);
  for (const t of tg) {
    const it = items.find((x) => x.program_id === t.program_id);
    if (it) Object.assign(it.payload, { target_text: t.target_text, target_heading: t.target_heading, target_families: t.target_families, target_models: t.target_models, target_products: t.target_products });
  }
  // 엄격 검증 (안내 칸·상품 목록까지 붙인 뒤)
  for (const it of items) {
    // 방금 원문에서 뽑아 근거를 확인했으므로 원문 확인 시각 = 지금. 검증 통과면 대상 가전 = 확정 대상, 그 뒤 규칙 검사를 한 번 더
    const v = LGB.verifyAndSettle({ payload: it.payload, evidence: it.evidence, rules: it.rules, trust: prep.trust, pageProducts: prep.products, url: prep.url, now: nowIso, seenAt: nowIso, sourceText: checkText,
      guideProducts: ($("Lookups").first().json || {}).guide_products || [] });
    if (!it.payload.eligible_products) delete it.payload.eligible_products;
    if (autoMode === "verified" && (it.decision === "AUTO" || it.decision === "REVIEW")) {
      it.decision = v.verified ? "AUTO" : "REVIEW";
      it.reason = v.verified ? "검증 통과: 자동 게시" : "검증 대기: " + v.checks.filter((c) => !c.ok).map((c) => c.name + (c.detail ? "(" + c.detail + ")" : "")).join(" · ");
    }
  }
  const numFields = items.length * 2;
  const nulls = items.reduce((s, x) => s + (x.payload.max_benefit_amount == null ? 1 : 0) + (x.payload.valid_until == null ? 1 : 0), 0);
  return {
    json: {
      url: prep.url,
      result_json: JSON.stringify({
        action: "save", url: prep.url, content_hash: prep.content_hash, facts_hash: prep.facts_hash, trust: prep.trust, input_chars: prep.input_chars, products: prep.fresh_products !== undefined ? prep.fresh_products : prep.products, backfill: prep.backfill, targets: prep.targets,
        verify: prep.verify, rule_items: prep.rule_items,
        detail_links: [...new Set([...(prep.detail_links || []), ...LGB.detailLinksFor(items.map((x) => ({ program_id: x.program_id, payload: x.payload })), prep.url)])],
        page_status: "ACTIVE", llm_page_status: data.page_status || null,
        null_ratio: numFields ? +(nulls / numFields).toFixed(2) : null,
        usage: addUsage(parsed.usage || null, ocr && ocr.usage), items, extract_version: LGB.EXTRACT_VERSION, page_title: prep.page_title || null,
        ...(prep.used_vision ? { image_text: imageText || null, image_hash: prep.image_hash || null } : {}),
      }),
    },
  };
});

//@@ classify-health
// [WF-4] 링크 생존 검사 결과 분류
const targets = $("Health targets").all();
const rows = $input.all().map((it, i) => {
  const r = LGB.unwrapRender(it.json);
  const url = targets[i].json.url;
  return LGB.classifyHealth({ url, status: r.status, finalUrl: r.finalUrl, text: r.text || "", error: r.error });
});
return [{ json: { rows_json: JSON.stringify(rows), bad: rows.filter((r) => r.verdict !== "OK").length } }];

//@@ health-message
const rows = $input.all().map((x) => x.json).filter((r) => r && r.url);
if (!rows.length) return [];
const lines = rows.map((r) => "• [" + r.verdict + "] " + r.url + " (비노출 처리 " + r.affected + "건)");
return [{ json: { text: ":warning: LG 혜택 링크 이상 " + rows.length + "건\n" + lines.join("\n") } }];

//@@ health-alert-message
// [WF-2] 수집 상태가 바뀌었을 때(lgb.health_alert 가 행을 돌려줄 때만) Slack 메시지 1건
const r = ($input.all()[0] || {}).json;
if (!r || !r.alert_status) return [];
const h = r.health || {};
const link = String($("설정").first().json.review_base_url || "").replace(/\/$/, "") + "/webhook/lgb-review-list";
if (r.alert_status === "ok") {
  return [{ json: { text: ":white_check_mark: LGB 수집 정상으로 돌아옴 (24시간 실패 " + h.errors_24h + "/" + h.runs_24h + ")\n<" + link + "|현황 페이지 (n8n PC에서만 열림)>" } }];
}
const discover = { no_links: "신규 혜택 페이지 발견 0건 (허브에서 상세 링크를 못 뽑음)", hub_failed: "일부 허브 발견 실패", stale: "신규 혜택 페이지 발견이 30시간 넘게 안 돎" }[h.discover_problem];
const head = (r.prev_status === "warn" ? ":warning: LGB 수집 확인 필요 (6시간 넘게 계속)" : ":warning: LGB 수집 확인 필요") +
  (h.llm_billing ? " — OpenAI 크레딧 소진: platform.openai.com 결제(Billing)에서 충전해야 새 혜택 추출이 다시 돼요" : "") +
  (discover ? " — " + discover : "");
const facts = ["6시간 넘게 밀림 " + h.overdue_pages, "멈춤·포기 " + h.stuck_pages, "24시간 실패 " + h.errors_24h + "/" + h.runs_24h,
  "예산으로 미룸 " + h.deferred_pages, "아직 안 읽은 페이지 " + h.never_fetched_pages, "마지막 성공 " + (h.last_success_at || "없음")];
return [{ json: { text: head + "\n" + facts.join(" · ") + "\n렌더 서비스가 멈췄으면 `docker restart lgb-browserless`\n<" + link + "|현황 페이지 (n8n PC에서만 열림)>" } }];

//@@ error-message
const e = $input.first().json || {};
const wf = (e.workflow && e.workflow.name) || "?";
const node = (e.execution && e.execution.lastNodeExecuted) || "?";
const msg = (e.execution && e.execution.error && e.execution.error.message) || "unknown";
const url = (e.execution && e.execution.url) || "";
return [{ json: { text: ":rotating_light: n8n 실패 — " + wf + " / " + node + "\n" + msg + "\n" + url } }];

//@@ review-list
// [API] GET /webhook/lgb-review-list : 현황 페이지. 데이터는 LGB.benefitView 로 정리해서 페이지(STATUS_PAGE, n8n/pages/status.html)에 넣는다.
// 읽기 전용. 같은 혜택(제목 핵심·금액·기간·카드 조건 동일)은 한 행으로 합친다.
const rows = $input.all().map((x) => x.json);
const stats = (rows.find((r) => r.kind === "stats") || {}).data || {};
const rawOf = new Map(); // 화면 행 → 원본(payload·rules). 시트와 같은 2단계 합침에 쓴다 (화면 데이터에는 넣지 않음)
const view = (r) => {
  const v = LGB.benefitView(r.payload, r.rules, r.evidence);
  v.key = r.kind + "-" + r.id;
  v.id = r.id;
  v.reason = r.reason || "";
  v.updated_at = r.updated_at;
  v.trust = (r.data && r.data.trust) || null;
  v.dedupe_key = LGB.benefitKey(r.payload, r.rules);
  rawOf.set(v, { payload: r.payload, rules: r.rules, source_url: v.source_url });
  // 대상 모델: 페이지 '대상 제품' 칸의 모델 계열·모델코드 → 그 페이지 상품 목록에서 찾기. 없으면 추출된 대상 모델코드로 찾기
  const pageModels = (r.data && r.data.models) || [];
  const eligCodes = ((r.payload && r.payload.eligibility && r.payload.eligibility.products) || []).flatMap((x) => x.models || []);
  const tgt = { families: v.target_families, models: [...v.target_model_codes, ...eligCodes], products: v.target_text.length ? v.target_product_codes : [] };
  // 검증에서 확정된 대상 모델을 먼저 쓴다 (추측 금지: 확정 근거가 없으면 모델을 붙이지 않음)
  const ver = (r.payload && r.payload.verification) || null;
  const confirmedCodes = new Set(((ver && ver.verified && ver.target_models) || []).map((c) => String(c).toUpperCase()));
  const linked = confirmedCodes.size ? pageModels.filter((m) => confirmedCodes.has(String(m.model_code).toUpperCase())) : (v.target_text.length || eligCodes.length ? LGB.matchTargetModels(tgt, pageModels) : []);
  v.linked_scope = linked.length ? (ver && ver.verified ? "confirmed" : "target") : null;
  v.linked_models = linked
    .map((m) => ({ code: m.model_code, name: m.display_name, product: LGB.LABELS.product[m.product] || m.product, price: m.selling_price, best: m.last_benefit_price }));
  v.page_model_count = pageModels.length;
  v.search = [v.title, v.summary, v.conditions, v.products_note, ...v.method, ...v.products, ...v.channels, ...v.target_products.flatMap((t) => t.series.concat(t.models)), ...v.requirements.map((c) => c.value), ...v.excluded, ...v.target_text, ...v.target_families].join(" ").toLowerCase();
  v.search += " " + v.linked_models.map((m) => m.name + " " + m.code).join(" ").toLowerCase();
  return v;
};
// 같은 혜택 합치기: 대표 1건 + 나머지 버전의 출처
const merge = (list) => {
  const groups = new Map();
  for (const v of list) {
    if (!groups.has(v.dedupe_key)) groups.set(v.dedupe_key, []);
    groups.get(v.dedupe_key).push(v);
  }
  // 시트·API 와 같은 기준: 같은 페이지·종류·금액·종료일이면 제목이 달라도 한 건 (12/02 현황 154 / 시트 149)
  return LGB.mergeSameKind([...groups.values()], (v) => rawOf.get(v)).map(({ g: first, also }) => {
    const g = first.concat(also);
    // 대표는 대상이 확정된 출처 먼저 (12/03 허브 페이지 출처가 대표가 되어 확정된 카드 혜택이 '미분류' 로 보임)
    const targetOk = (v) => ((v.verification && v.verification.checks) || []).some((c) => c.name === "대상 제품" && c.ok) ? 1 : 0;
    g.sort((a, b) => targetOk(b) - targetOk(a) || b.evidence_ok - a.evidence_ok || b.id - a.id);
    const keep = { ...g[0] };
    if (g.length > 1) {
      keep.duplicates = g.length - 1;
      keep.also_at = [...new Set(g.slice(1).map((x) => x.source_url).filter((u) => u && u !== keep.source_url))];
    }
    return keep;
  });
};
const byTitle = (a, b) => a.title.localeCompare(b.title, "ko");
const data = {
  stats,
  pending: merge(rows.filter((r) => r.kind === "pending").map(view)).sort(byTitle),
  published: merge(rows.filter((r) => r.kind === "published").map(view)).sort(byTitle),
};
const json = JSON.stringify(data).replace(/</g, "\\u003c"); // 데이터 안의 script 닫는 태그가 페이지를 깨지 않게
// 바꿀 값은 함수로 넘긴다: 문자열로 넘기면 데이터 안의 $& · $' 가 치환 기호로 해석돼 페이지가 망가진다 (12/03)
return [{ json: { html: STATUS_PAGE.replace("/*__DATA__*/null", () => json) } }];

//@@ self-verify-pending
// [WF-2] 검증 대기(NEEDS_REVIEW) 항목을 자체 2차 검증(LGB.selfVerify)으로 자동 승인/만료/제외 판정한다.
const items = $input.all();
const decisions = [];
let approved = 0, rejected = 0, expired = 0, kept = 0;
for (const it of items) {
  const r = it.json || {};
  const res = LGB.selfVerify({
    payload: r.payload, rules: r.rules, evidence: r.evidence, trust: r.trust,
    url: r.url, pageProducts: r.page_products || [], lastFetchedAt: r.last_fetched_at, createdAt: r.created_at,
  });
  if (res.action === "APPROVE") approved++;
  else if (res.action === "REJECT") rejected++;
  else if (res.action === "EXPIRE") expired++;
  else { kept++; continue; }
  decisions.push({ version_id: r.version_id, program_id: r.program_id, ...res });
}
return [{ json: { rows_json: JSON.stringify(decisions), total: items.length, approved, rejected, expired, kept } }];

//@@ shape-export
// [API] GET /webhook/lgb-benefits 응답 모양. 기본은 AI 가 읽기 좋은 간결형(schema_version 2, LGB.compactExport),
// ?format=full 이면 예전 전체 형태(schema_version 1), ?include=models 면 출처마다 대상 모델 코드 목록까지 (11/30)
const query = $("Benefits export").first().json.query || {};
const r = $input.first().json || {};
if (r.error || !r.data) return [{ json: { status: 500, body: { error: "수집 DB 조회 실패" } } }];
const include = String(query.include || "").split(",").map((s) => s.trim());
const body = query.format === "full" ? r.data : LGB.compactExport(r.data, { includeModels: include.includes("models") });
return [{ json: { body } }];

//@@ prepare-sheets-sync
// [WF-4] Google Sheets 자동 동기화 페이로드 생성 + 변경 감지 해시 비교 (해시 동일 시 전송 생략)
const cfg = $("설정").first().json || {};
const r = $input.first().json || {};
if (r.error || !r.data) {
  return [{ json: { should_send: false, skip_reason: "no_data", hash: "", row_counts: {}, row_counts_json: "{}", payload_json: "" } }];
}
const compact = LGB.compactExport(r.data, { includeModels: true });
const tables = LGB.buildNormalizedTables(compact);
const hash = LGB.sheetsContentHash(tables);
const row_counts = Object.fromEntries(LGB.SHEET_ORDER.map((k) => [k, Math.max(0, (tables[k] || []).length - 1)]));
const row_counts_json = JSON.stringify(row_counts);
const webhookUrl = String(cfg.sheets_webhook_url || "").trim();
const force = String(cfg.force || "") === "1";

let should_send = true;
let skip_reason = "";
if (!webhookUrl) {
  should_send = false;
  skip_reason = "no_webhook";
} else if (!force && r.last_hash && r.last_hash === hash) {
  should_send = false;
  skip_reason = "unchanged";
}

const payload_json = should_send
  ? JSON.stringify({
      token: String(cfg.sheets_webhook_token || ""),
      hash,
      generated_at: compact.generated_at || r.data.generated_at || new Date().toISOString(),
      sheet_order: LGB.SHEET_ORDER,
      sheets: LGB.sheetSafeTables(tables),
    })
  : "";

return [{ json: { should_send, skip_reason, hash, row_counts, row_counts_json, payload_json } }];

//@@ parse-sheets-response
// [WF-4] Apps Script 웹 앱 응답 검증 및 sheets_sync_runs 기록용 행 포맷 (토큰 노출 금지)
const prep = $("Prepare sheets sync").first().json || {};
const resp = $input.first().json || {};
const token = String(($("설정").first().json || {}).sheets_webhook_token || "");
const cleanErr = (msg) => {
  let s = String(msg || "").replace(/\s+/g, " ").trim();
  if (token) s = s.split(token).join("***");
  return s.slice(0, 300);
};

let parsed = null;
if (resp && typeof resp === "object" && "ok" in resp) {
  parsed = resp;
} else if (resp && typeof resp.data === "string") {
  try { parsed = JSON.parse(resp.data); } catch { /* HTML 등 비JSON 응답 */ }
} else if (resp && typeof resp.body === "string") {
  try { parsed = JSON.parse(resp.body); } catch { /* HTML 등 비JSON 응답 */ }
}

const ok = !!(parsed && parsed.ok === true);
let error = "";
if (!ok) {
  if (parsed && parsed.error) error = cleanErr(parsed.error);
  else if (resp && resp.error) error = cleanErr(typeof resp.error === "string" ? resp.error : resp.error.message || JSON.stringify(resp.error));
  else if (typeof resp.data === "string" && resp.data.trim()) error = cleanErr(resp.data);
  else if (typeof resp.body === "string" && resp.body.trim()) error = cleanErr(resp.body);
  else error = cleanErr("Apps Script 응답 확인 실패: " + JSON.stringify(resp).slice(0, 200));
}

return [{
  json: {
    hash: prep.hash || "",
    ok,
    skipped: false,
    row_counts_json: prep.row_counts_json || "{}",
    error,
  },
}];
