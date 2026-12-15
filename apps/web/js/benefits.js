// LG_benefits(n8n) 최대 할인 혜택 요약 렌더링 (순수 모듈: Node 테스트와 브라우저 모두에서 동작)

export const BENEFIT_ISSUERS = [
  "전체",
  "없음",
  "신한",
  "삼성",
  "현대",
  "KB국민",
  "롯데",
  "하나",
  "우리",
  "NH농협",
  "BC",
  "카카오페이",
  "네이버페이",
  "토스페이",
];
export const BENEFIT_ISSUER_OPTIONS = BENEFIT_ISSUERS.map((name) => ({
  value: name === "전체" ? "" : (name === "없음" ? "NONE" : name),
  label: name === "전체"
    ? "전체 (최대 할인 카드 자동)"
    : (name === "없음" ? "카드 할인 미적용" : name),
}));
export const DEFAULT_BENEFIT_NOTICE = "결제 시점의 LGE.COM·카드사 안내가 우선합니다.";

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const won = (v) => (Number.isFinite(v) ? `${Math.round(v).toLocaleString("ko-KR")}원` : "–");

export function safeHref(url) {
  if (typeof url !== "string") return "";
  const s = url.trim();
  if (!/^https?:\/\//i.test(s)) return "";
  try {
    const u = new URL(s);
    return u.protocol === "http:" || u.protocol === "https:" ? u.href : "";
  } catch {
    return "";
  }
}

export async function fetchProjectBenefits(post, pid, body = {}) {
  return post(`/api/projects/${encodeURIComponent(pid)}/benefits/estimate`, body);
}

export function benefitsBarHtml(data) {
  if (!data || !data.available) return "";
  if (data.health_status === "warn") {
    return `${esc(data.health_notice || "혜택 정보 확인 중")}`;
  }
  if (!Number.isFinite(data.max_discount_amount) || data.max_discount_amount <= 0) return "";
  if (Number.isFinite(data.catalog_total_price) && data.catalog_total_price > 0
      && Number.isFinite(data.estimated_min_price) && data.estimated_min_price >= data.catalog_total_price) {
    return `LGE.COM 혜택가 확인 필요 <b>${esc(won(data.estimated_min_price))}</b> <small>(카탈로그가 ${esc(won(data.catalog_total_price))})</small>`;
  }
  return `최대 혜택 예상가 <b>${esc(won(data.estimated_min_price))}</b> <small>(-${esc(won(data.max_discount_amount))})</small>`;
}

function _badgeForCheck(reason = "", item = null) {
  const badges = [];
  if (item?.is_affiliate_card || reason.includes("제휴카드")) badges.push(`<span class="benefit-badge aff">제휴카드</span>`);
  if (reason.includes("구독")) badges.push(`<span class="benefit-badge sub">구독</span>`);
  else if (reason.includes("다품목")) badges.push(`<span class="benefit-badge cond">다품목</span>`);
  else if (reason.includes("조건부")) badges.push(`<span class="benefit-badge cond">조건부</span>`);
  else if (reason.includes("무이자")) badges.push(`<span class="benefit-badge info">안내</span>`);
  else if (reason.includes("공통 혜택")) badges.push(`<span class="benefit-badge info">공통</span>`);
  return badges.join("");
}

function _cardStatusLine(data) {
  const s = data?.selected_card_summary;
  if (!s) return "";
  if (s.mode === "none") {
    return `<p class="benefit-card-status" aria-live="polite">카드 할인 미적용 (상품 쿠폰·번들 기준)</p>`;
  }
  const iss = Array.isArray(s.applied_issuers) && s.applied_issuers.length ? ` · ${s.applied_issuers.join("·")}` : "";
  if (s.applied_card_title && Number.isFinite(s.discount_amount) && s.discount_amount > 0) {
    const prefix = s.is_affiliate_card
      ? `<span class="benefit-badge aff">제휴카드</span> `
      : (s.mode === "auto" ? "자동 선택: " : "선택 카드: ");
    return `<p class="benefit-card-status" aria-live="polite">${prefix}<b>${esc(s.applied_card_title)}</b>${esc(iss)} <span class="bcs-amt">(-${esc(won(s.discount_amount))})</span></p>`;
  }
  if (data?.bundle_applied) {
    return `<p class="benefit-card-status" aria-live="polite">단짝 번들가 우선 적용${s.requested_issuer ? ` (${esc(s.requested_issuer)} 중복 여부는 확인 필요 참고)` : ""}</p>`;
  }
  if (s.requested_issuer) {
    return `<p class="benefit-card-status is-empty" aria-live="polite">${esc(s.requested_issuer)} 결제 시 추가 카드 할인이 확인되지 않았어요.</p>`;
  }
  return `<p class="benefit-card-status is-empty" aria-live="polite">적용 가능한 일반 카드 할인이 없어요.</p>`;
}

function _multiItemSectionHtml(data) {
  const modelCount = (data?.per_model || []).length;
  const ms = data?.multi_item_summary;
  const alt = data?.bundle_alternative;
  const avail = Array.isArray(ms?.available_multi_benefits) ? ms.available_multi_benefits : [];
  if (modelCount < 2 || (!ms && !alt)) return { html: "", shownIds: new Set() };
  if (!avail.length && !alt && !ms?.note) return { html: "", shownIds: new Set() };

  const groups = Array.isArray(ms?.distinct_product_groups) ? ms.distinct_product_groups : [];
  const comboModels = Array.isArray(ms?.combo_eligible_models) ? ms.combo_eligible_models : [];
  const chips = [
    groups.length >= 2
      ? `<span class="benefit-chip">${groups.length}개 제품군 (${esc(groups.slice(0, 3).join("·"))}${groups.length > 3 ? ` 외 ${groups.length - 3}` : ""})</span>`
      : `<span class="benefit-badge cond">동일 제품군</span>`,
    comboModels.length ? `<span class="benefit-badge info">다품목할인 대상 ${comboModels.length}개</span>` : "",
  ].filter(Boolean).join("");

  const altHref = safeHref(alt?.url);
  const altHtml = alt ? `
    <div class="benefit-multi-alt">
      <div class="bma-top">
        <span class="benefit-badge cond">비교 옵션</span>
        <b>단짝 번들가 · ${esc(alt.main_name || alt.main_model)} + ${esc(alt.partner_name || alt.partner_model)}</b>
        <span class="bc-amt">-${esc(won(alt.bundle_discount))}</span>
      </div>
      <div class="bc-meta">
        <span>번들 합계 ${esc(won(alt.bundle_total_price))}</span>
        <span>개별 쿠폰+카드 조합이 ${esc(won(alt.diff_vs_best))} 더 유리해 현재 미적용</span>
        ${altHref ? `<a href="${esc(altHref)}" target="_blank" rel="noopener noreferrer">확인 ↗</a>` : ""}
      </div>
    </div>` : "";

  const shownIds = new Set();
  if (alt) shownIds.add("bundle_alternative_pair");
  const listHtml = avail.length ? `<ul>${avail.map((m) => {
    if (m.id) shownIds.add(m.id);
    const href = safeHref(m.source_url);
    const amtLabel = Number.isFinite(m.discount_amount) && m.discount_amount > 0
      ? `${m.is_max_cap ? "최대 " : "예상 "}${won(m.discount_amount)}`
      : (Number.isFinite(m.rate_pct) && m.rate_pct > 0 ? `최대 ${m.rate_pct}%` : "");
    const targetText = _formatTargets(m);
    const period = _formatPeriod(m.period);
    const meta = [
      targetText ? `<span>${esc(targetText)}</span>` : "",
      `<span>기간 ${esc(period)}</span>`,
      m.reason ? `<span>${esc(m.reason)}</span>` : "",
      href ? `<a href="${esc(href)}" target="_blank" rel="noopener noreferrer">출처 ↗</a>` : "",
    ].filter(Boolean).join("");
    return `<li>
      <div class="bc-top">
        <span class="benefit-badge cond">다품목</span>
        <b>${esc(m.title)}</b>
        ${amtLabel ? `<span class="bc-amt">${esc(amtLabel)}</span>` : ""}
      </div>
      <div class="bc-meta">${meta}</div>
    </li>`;
  }).join("")}</ul>` : "";

  const html = `
    <div class="benefit-multi">
      <div class="benefit-multi-head">
        <b>다품목 추가 혜택 안내</b>
        <div class="bm-chips">${chips}</div>
      </div>
      ${ms?.note ? `<p class="bm-note">${esc(ms.note)}</p>` : ""}
      ${altHtml}
      ${listHtml}
    </div>`;
  return { html, shownIds };
}

function _formatPeriod(period) {
  if (period && (period.from || period.until)) {
    return `${period.from || ""} ~ ${period.until || "상시"}`.trim();
  }
  return "상시";
}

function _formatTargets(item) {
  const models = Array.isArray(item?.matched_models) ? item.matched_models.filter(Boolean) : [];
  if (models.length) {
    const head = models.slice(0, 3).join(", ");
    return `적용 ${models.length > 3 ? `${head} 외 ${models.length - 3}개` : head}`;
  }
  const prods = Array.isArray(item?.target_products) ? item.target_products.filter(Boolean) : [];
  if (prods.length) {
    const head = prods.slice(0, 3).join(", ");
    return `대상 ${prods.length > 3 ? `${head} 외 ${prods.length - 3}개` : head}`;
  }
  return "";
}

function _formatCardMeta(cardDetail, issuers) {
  const parts = [];
  const iss = Array.isArray(issuers) ? issuers.filter(Boolean) : [];
  if (iss.length) parts.push(iss.length > 3 ? `${iss.slice(0, 3).join("·")} 외 ${iss.length - 3}` : iss.join("·"));
  if (cardDetail && typeof cardDetail === "object") {
    if (typeof cardDetail.min_spend === "number" && cardDetail.min_spend > 0) parts.push(`${won(cardDetail.min_spend)} 이상`);
    if (typeof cardDetail.cap === "number" && cardDetail.cap > 0) parts.push(`한도 ${won(cardDetail.cap)}`);
    if (typeof cardDetail.prev_month_spend === "number" && cardDetail.prev_month_spend > 0) parts.push(`전월 ${won(cardDetail.prev_month_spend)}`);
  }
  return parts.join(" · ");
}

function _suggestionHtml(suggestions = [], compact = false) {
  if (!suggestions.length) return "";
  if (compact) {
    const s = suggestions[0];
    return `<div class="benefit-suggest-inline">
      <span>단짝 번들: <b>${esc(s.partner_name || s.partner_model)}</b> 함께 구매 시 <b>-${esc(won(s.bundle_discount))}</b></span>
      ${s.in_catalog ? `<button type="button" class="linklike" data-benefit-sku="${esc(s.partner_model)}">제품 보기</button>` : ""}
    </div>`;
  }
  return `<div class="benefit-suggest">
    <b>함께 놓으면 번들 할인</b>
    <ul>${suggestions.map((s) => `<li>
      <div class="bs-info">
        <span>${esc(s.partner_name || s.partner_model)} <small>(${esc(s.partner_model)})</small></span>
        <small>번들 합계 ${esc(won(s.bundle_total_price))} · <b>-${esc(won(s.bundle_discount))}</b></small>
      </div>
      ${s.in_catalog ? `<button type="button" class="ghost small" data-benefit-sku="${esc(s.partner_model)}">제품 보기</button>`
        : (safeHref(s.url) ? `<a class="ghost small btn" href="${esc(safeHref(s.url))}" target="_blank" rel="noopener noreferrer">확인 ↗</a>` : "")}
    </li>`).join("")}</ul>
  </div>`;
}

function _priceMismatchNote(data) {
  const mismatched = (data.per_model || []).filter((m) => m && m.price_mismatch);
  const hasCatalogTotal = Number.isFinite(data.catalog_total_price) && data.catalog_total_price > 0;
  if (!mismatched.length && (!hasCatalogTotal || data.catalog_total_price === data.base_total_price)) return "";
  const catTotal = hasCatalogTotal ? won(data.catalog_total_price) : "";
  if (hasCatalogTotal && Number.isFinite(data.estimated_min_price) && data.estimated_min_price >= data.catalog_total_price) {
    return `<p class="benefit-mismatch">카탈로그 확인가(${esc(catTotal)})와 LGE.COM 기획전 기준가(${esc(won(data.base_total_price))})가 달라 LGE.COM 최신가 확인이 필요합니다.</p>`;
  }
  return `<p class="benefit-mismatch">LGE.COM 기획전 기준가 ${esc(won(data.base_total_price))}${catTotal ? ` · 카탈로그 확인가 ${esc(catTotal)}` : ""}</p>`;
}

export function compactBenefitHtml(data) {
  if (!data || !data.available) return "";
  const isWarn = data.health_status === "warn";
  const hasDiscount = Number.isFinite(data.max_discount_amount) && data.max_discount_amount > 0;
  const suggestions = data.bundle_suggestions || [];
  if (isWarn) {
    return `<div class="compact-benefit">
      <div class="cb-row"><span class="benefit-badge cond">${esc(data.health_notice || "혜택 정보 확인 중")}</span></div>
      <p class="hint-sm">최신 혜택 확인 중이라 할인 금액을 강조하지 않아요${data.base_total_price ? ` (기준가 ${esc(won(data.base_total_price))})` : ""}.</p>
      <p class="benefit-notice">${esc(data.notice || DEFAULT_BENEFIT_NOTICE)}</p>
    </div>`;
  }
  if (!hasDiscount && !suggestions.length) {
    const checks = data.needs_check_benefits || [];
    if (!checks.length) return "";
    return `<div class="compact-benefit">
      <p class="hint-sm">즉시 반영 할인 없음 · 조건부/구독 혜택 ${checks.length}건</p>
      <p class="benefit-notice">${esc(data.notice || DEFAULT_BENEFIT_NOTICE)}</p>
    </div>`;
  }
  const applied = data.applied_benefits || [];
  const tags = applied.map((b) => `<span class="benefit-chip">${esc(b.category || "혜택")}${Number.isFinite(b.discount_amount) && b.discount_amount > 0 ? ` -${esc(won(b.discount_amount))}` : ""}</span>${b.is_affiliate_card ? `<span class="benefit-badge aff">제휴카드</span>` : ""}${b.image_read ? `<span class="benefit-badge img">이미지 판독</span>` : ""}`).join(" ");
  const hasLgbBase = data.per_model?.some((m) => m.price_source === "lgb_products");
  const baseTag = hasLgbBase && data.base_total_price
    ? `<small class="muted">LGE.COM 기준가 ${esc(won(data.base_total_price))} 기준</small>` : "";
  const mismatchHtml = _priceMismatchNote(data);
  const priceHigherThanCatalog = Number.isFinite(data.catalog_total_price)
    && data.catalog_total_price > 0
    && Number.isFinite(data.estimated_min_price)
    && data.estimated_min_price >= data.catalog_total_price;
  return `<div class="compact-benefit">
    ${hasDiscount ? `<div class="cb-row">
      ${priceHigherThanCatalog
        ? `<span>LGE.COM 혜택 적용가 ${esc(won(data.estimated_min_price))} <small>(카탈로그가 ${esc(won(data.catalog_total_price))})</small></span>`
        : `<span>최대 혜택 예상가 <b>${esc(won(data.estimated_min_price))}</b> <small>(-${esc(won(data.max_discount_amount))})</small></span>`}
    </div>${baseTag}` : ""}
    ${mismatchHtml}
    ${tags ? `<div class="cb-tags">${tags}</div>` : ""}
    ${_suggestionHtml(suggestions, true)}
    <p class="benefit-notice">${esc(data.notice || DEFAULT_BENEFIT_NOTICE)}</p>
  </div>`;
}

export function orderBenefitsHtml(data, selectedIssuer = "", includeAffiliate = false) {
  const notice = esc(data?.notice || DEFAULT_BENEFIT_NOTICE);
  const noCard = selectedIssuer === "NONE";
  const controlsHtml = `<div class="benefit-controls">
    <label class="benefit-filter"><span>카드·결제</span><select id="benefitIssuer" aria-label="카드사 선택">${
      BENEFIT_ISSUER_OPTIONS.map((opt) =>
        `<option value="${esc(opt.value)}"${opt.value === (selectedIssuer || "") ? " selected" : ""}>${esc(opt.label)}</option>`
      ).join("")
    }</select></label>
    <label class="benefit-aff-toggle"><input type="checkbox" id="benefitAffiliate"${includeAffiliate && !noCard ? " checked" : ""}${noCard ? ' disabled title="카드를 선택하면 활성화됩니다"' : ""}><span>제휴카드 특가 포함</span></label>
  </div>`;

  if (!data) {
    return `
      <div class="benefit-head"><h3>예상 할인 혜택</h3>${controlsHtml}</div>
      <p class="hint-sm">할인 혜택 정보를 불러오지 못했어요.</p>
      <p><button type="button" class="ghost small" id="benefitRetry">다시 불러오기</button></p>
      <p class="benefit-notice">${notice}</p>`;
  }

  // 서버 error_note는 설정·키 이름이 든 운영용 문구라 고객 화면에는 쓰지 않는다
  if (!data.available) {
    return `
      <div class="benefit-head"><h3>예상 할인 혜택</h3>${controlsHtml}</div>
      <p class="hint-sm">할인 정보를 불러오지 못했어요. 잠시 뒤 다시 불러와 주세요.</p>
      ${data.base_total_price ? `<p class="benefit-prices"><span>기본가 합계</span><b>${esc(won(data.base_total_price))}</b></p>` : ""}
      <p><button type="button" class="ghost small" id="benefitRetry">다시 불러오기</button></p>
      <p class="benefit-notice">${notice}</p>`;
  }

  const isWarn = data.health_status === "warn";
  const cardStatusHtml = isWarn ? "" : _cardStatusLine(data);
  const warnHtml = isWarn
    ? `<p class="benefit-warn" role="status">${esc(data.health_notice || "혜택 정보 확인 중")} · 최신 확인이 지연되어 할인 금액을 확정 표시하지 않습니다.</p>`
    : "";
  const staleHtml = data.fallback_used
    ? `<p class="benefit-stale" role="status">최근에 확인한 할인 정보예요${data.checked_at ? ` · 기준 ${esc(data.checked_at)}` : ""}</p>`
    : "";
  const mismatchHtml = _priceMismatchNote(data);

  const priceHtml = isWarn
    ? `<div class="benefit-prices is-warn">
        <div class="bp-row"><span>기본가 합계</span><span>${esc(won(data.base_total_price))}</span></div>
        <div class="bp-row"><span>확인 중인 혜택</span><span>${data.max_discount_amount > 0 ? `약 -${esc(won(data.max_discount_amount))} (미확정)` : "0원"}</span></div>
        <div class="bp-row bp-total"><span>참고 예상가</span><span>${esc(won(data.estimated_min_price))}</span></div>
      </div>`
    : `<div class="benefit-prices">
        <div class="bp-row"><span>기본가 합계</span><span>${esc(won(data.base_total_price))}</span></div>
        <div class="bp-row"><span>예상 최대 할인</span><span class="bp-disc">${data.max_discount_amount > 0 ? `-${esc(won(data.max_discount_amount))}` : "0원"}</span></div>
        <div class="bp-row bp-total"><span>최대 혜택 예상가</span><strong>${esc(won(data.estimated_min_price))}</strong></div>
      </div>`;

  const bundle = data.bundle_applied;
  const bundleHref = safeHref(bundle?.url);
  const bundleHtml = bundle ? `
    <div class="benefit-bundle">
      <b>단짝 번들가 적용: ${esc(bundle.main_name || bundle.main_model)} + ${esc(bundle.partner_name || bundle.partner_model)}</b>
      <span>번들 합계 ${esc(won(bundle.bundle_total_price))} (기본가 대비 -${esc(won(bundle.bundle_discount))})</span>
      ${bundleHref ? `<a href="${esc(bundleHref)}" target="_blank" rel="noopener noreferrer">상세 페이지 확인 ↗</a>` : ""}
    </div>` : "";

  const applied = data.applied_benefits || [];
  const appliedHtml = applied.length
    ? `<ul class="benefit-list">${applied.map((b) => {
        const period = _formatPeriod(b.period);
        const targetText = _formatTargets(b);
        const cardMeta = _formatCardMeta(b.card_detail, b.issuers);
        const conds = Array.isArray(b.conditions) ? b.conditions.filter(Boolean).slice(0, 2) : [];
        const srcHref = safeHref(b.source_url);
        const metaItems = [
          targetText ? `<span>${esc(targetText)}</span>` : "",
          `<span>기간 ${esc(period)}</span>`,
          cardMeta ? `<span>${esc(cardMeta)}</span>` : "",
          srcHref ? `<a href="${esc(srcHref)}" target="_blank" rel="noopener noreferrer">출처 ↗</a>` : "",
        ].filter(Boolean).join("");
        return `<li>
          <div class="b-top">
            ${b.category ? `<span class="benefit-chip">${esc(b.category)}</span>` : ""}
            ${b.is_affiliate_card ? `<span class="benefit-badge aff">제휴카드</span>` : ""}
            <b>${esc(b.title)}</b>
            ${b.image_read ? `<span class="benefit-badge img">이미지 판독</span>` : ""}
            ${Number.isFinite(b.discount_amount) && b.discount_amount > 0 ? `<span class="b-amt">-${esc(won(b.discount_amount))}</span>` : ""}
          </div>
          ${metaItems ? `<div class="b-meta">${metaItems}</div>` : ""}
          ${conds.length ? `<p class="b-conds">${esc(conds.join(" · "))}</p>` : ""}
          ${b.stacking ? `<p class="b-stack">${esc(b.stacking)}</p>` : ""}
        </li>`;
      }).join("")}</ul>`
    : (!bundle ? `<p class="hint-sm">확인된 즉시 할인 혜택이 없어요.</p>` : "");

  const perModel = data.per_model || [];
  const perModelHtml = perModel.length >= 2 ? `
    <details class="benefit-per-model">
      <summary>제품별 예상가 내역 (${perModel.length}개)</summary>
      <ul>${perModel.map((m) => `<li>
        <span>${esc(m.display_name || m.sku)} <small>(${esc(m.normalized_sku)})${m.in_bundle ? " · 번들" : ""}${m.is_multi_item_eligible ? " · 다품목대상" : ""}</small></span>
        <span>${m.discount_amount > 0 ? `<del>${esc(won(m.base_price))}</del> ` : ""}<b>${esc(won(m.estimated_price))}</b></span>
      </li>`).join("")}</ul>
    </details>` : "";

  const { html: multiHtml, shownIds: multiShownIds } = _multiItemSectionHtml(data);
  const suggestHtml = _suggestionHtml(data.bundle_suggestions || [], false);

  const checks = (data.needs_check_benefits || []).filter((c) => !c?.id || !multiShownIds.has(c.id));
  const checkHtml = checks.length ? `
    <details class="benefit-check">
      <summary>조건부 · 확인 필요 혜택 ${checks.length}건 <small>(예상가 미반영)</small></summary>
      <ul>${checks.map((c) => {
        const checkHref = safeHref(c.source_url);
        const amtLabel = Number.isFinite(c.discount_amount) && c.discount_amount > 0
          ? `${c.is_max_cap ? "최대 " : "예상 "}${won(c.discount_amount)}`
          : (Number.isFinite(c.rate_pct) && c.rate_pct > 0 ? `최대 ${c.rate_pct}%` : "");
        const targetText = _formatTargets(c);
        const period = _formatPeriod(c.period);
        const cardMeta = _formatCardMeta(null, c.issuers);
        const metaParts = [
          targetText ? `<span>${esc(targetText)}</span>` : "",
          `<span>기간 ${esc(period)}</span>`,
          cardMeta ? `<span>카드 ${esc(cardMeta)}</span>` : "",
          `<span>${esc(c.reason || "확인 필요")}</span>`,
          checkHref ? `<a href="${esc(checkHref)}" target="_blank" rel="noopener noreferrer">출처 ↗</a>` : "",
        ].filter(Boolean).join("");
        return `<li>
        <div class="bc-top">
          ${c.category ? `<span class="benefit-chip">${esc(c.category)}</span>` : ""}
          ${_badgeForCheck(c.reason || "", c)}
          <b>${esc(c.title)}</b>
          ${c.image_read ? `<span class="benefit-badge img">이미지 판독</span>` : ""}
          ${amtLabel ? `<span class="bc-amt">${esc(amtLabel)}</span>` : ""}
        </div>
        <div class="bc-meta">${metaParts}</div>
      </li>`;
      }).join("")}</ul>
    </details>` : "";

  return `
    <div class="benefit-head"><h3>예상 할인 혜택</h3>${controlsHtml}</div>
    ${cardStatusHtml}
    ${warnHtml}
    ${staleHtml}
    ${mismatchHtml}
    ${priceHtml}
    ${bundleHtml}
    ${appliedHtml}
    ${perModelHtml}
    ${multiHtml}
    ${suggestHtml}
    ${checkHtml}
    <p class="benefit-notice">${notice}</p>`;
}
