// LG_benefits(n8n) 최대 할인 혜택 요약 렌더링 (순수 모듈: Node 테스트와 브라우저 모두에서 동작)

export const BENEFIT_ISSUERS = ["전체", "신한", "삼성", "현대", "KB국민", "롯데", "하나", "우리", "NH농협", "네이버페이"];
export const DEFAULT_BENEFIT_NOTICE = "결제 시점의 LGE.COM·카드사 안내가 우선합니다.";

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const won = (v) => (typeof v === "number" ? `${Math.round(v).toLocaleString("ko-KR")}원` : "–");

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
  return post(`/api/projects/${pid}/benefits/estimate`, body);
}

export function benefitsBarHtml(data) {
  if (!data || !data.available || !data.max_discount_amount || data.max_discount_amount <= 0) return "";
  if (data.health_status === "warn") {
    return `${esc(data.health_notice || "혜택 정보 확인 중")}`;
  }
  return `최대 혜택 예상가 <b>${esc(won(data.estimated_min_price))}</b> <small>(-${esc(won(data.max_discount_amount))})</small>`;
}

function _badgeForCheck(reason = "") {
  if (reason.includes("구독")) return `<span class="benefit-badge sub">구독</span>`;
  if (reason.includes("조건부")) return `<span class="benefit-badge cond">조건부</span>`;
  if (reason.includes("무이자")) return `<span class="benefit-badge info">안내</span>`;
  return "";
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
        : (safeHref(s.url) ? `<a class="ghost small btn" href="${esc(safeHref(s.url))}" target="_blank" rel="noopener">확인 ↗</a>` : "")}
    </li>`).join("")}</ul>
  </div>`;
}

function _priceMismatchNote(data) {
  const mismatched = (data.per_model || []).filter((m) => m && m.price_mismatch);
  const hasCatalogTotal = typeof data.catalog_total_price === "number" && data.catalog_total_price > 0;
  if (!mismatched.length && (!hasCatalogTotal || data.catalog_total_price === data.base_total_price)) return "";
  const catTotal = hasCatalogTotal ? won(data.catalog_total_price) : "";
  if (hasCatalogTotal && typeof data.estimated_min_price === "number" && data.estimated_min_price >= data.catalog_total_price) {
    return `<p class="benefit-mismatch">카탈로그 확인가(${esc(catTotal)})와 LGE.COM 기획전 기준가(${esc(won(data.base_total_price))})가 달라 LGE.COM 최신가 확인이 필요합니다.</p>`;
  }
  return `<p class="benefit-mismatch">LGE.COM 기획전 기준가 ${esc(won(data.base_total_price))}${catTotal ? ` · 카탈로그 확인가 ${esc(catTotal)}` : ""}</p>`;
}

export function compactBenefitHtml(data) {
  if (!data || !data.available) return "";
  const isWarn = data.health_status === "warn";
  const hasDiscount = data.max_discount_amount > 0;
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
  const tags = applied.map((b) => `<span class="benefit-chip">${esc(b.category || "혜택")} -${esc(won(b.discount_amount))}</span>${b.image_read ? `<span class="benefit-badge img">이미지 판독</span>` : ""}`).join(" ");
  const hasLgbBase = data.per_model?.some((m) => m.price_source === "lgb_products");
  const baseTag = hasLgbBase && data.base_total_price
    ? `<small class="muted">LGE.COM 기준가 ${esc(won(data.base_total_price))} 기준</small>` : "";
  const mismatchHtml = _priceMismatchNote(data);
  const priceHigherThanCatalog = typeof data.catalog_total_price === "number"
    && data.catalog_total_price > 0
    && typeof data.estimated_min_price === "number"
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

export function orderBenefitsHtml(data, selectedIssuer = "") {
  if (!data) return `<p class="hint-sm">할인 혜택 정보를 불러오지 못했어요.</p>`;
  const notice = esc(data.notice || DEFAULT_BENEFIT_NOTICE);
  const issuerSelect = `<label class="benefit-filter"><span>카드·결제</span><select id="benefitIssuer" aria-label="카드사 선택">${
    BENEFIT_ISSUERS.map((name) => {
      const val = name === "전체" ? "" : name;
      return `<option value="${esc(val)}"${val === (selectedIssuer || "") ? " selected" : ""}>${esc(name)}</option>`;
    }).join("")
  }</select></label>`;

  if (!data.available) {
    return `
      <div class="benefit-head"><h3>예상 할인 혜택</h3>${issuerSelect}</div>
      <p class="hint-sm">${esc(data.error_note || "할인 혜택 정보를 일시적으로 불러올 수 없습니다.")}</p>
      ${data.base_total_price ? `<p class="benefit-prices"><span>기본가 합계</span><b>${esc(won(data.base_total_price))}</b></p>` : ""}
      <p class="benefit-notice">${notice}</p>`;
  }

  const isWarn = data.health_status === "warn";
  const warnHtml = isWarn
    ? `<p class="benefit-warn" role="status">${esc(data.health_notice || "혜택 정보 확인 중")} · 최신 확인이 지연되어 할인 금액을 확정 표시하지 않습니다.</p>`
    : "";
  const staleHtml = data.fallback_used
    ? `<p class="benefit-stale" role="status">${esc(data.error_note || "이전 조회 캐시 사용 중")}${data.checked_at ? ` · 기준 ${esc(data.checked_at)}` : ""}</p>`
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
      ${bundleHref ? `<a href="${esc(bundleHref)}" target="_blank" rel="noopener">상세 페이지 확인 ↗</a>` : ""}
    </div>` : "";

  const applied = data.applied_benefits || [];
  const appliedHtml = applied.length
    ? `<ul class="benefit-list">${applied.map((b) => {
        const period = b.period?.from || b.period?.until ? `${b.period?.from || ""} ~ ${b.period?.until || "상시"}` : "";
        const srcHref = safeHref(b.source_url);
        return `<li>
          <div class="b-top">
            ${b.category ? `<span class="benefit-chip">${esc(b.category)}</span>` : ""}
            <b>${esc(b.title)}</b>
            ${b.image_read ? `<span class="benefit-badge img">이미지 판독</span>` : ""}
            ${typeof b.discount_amount === "number" ? `<span class="b-amt">-${esc(won(b.discount_amount))}</span>` : ""}
          </div>
          <div class="b-meta">
            ${period ? `<span>${esc(period)}</span>` : ""}
            ${srcHref ? `<a href="${esc(srcHref)}" target="_blank" rel="noopener">출처 ↗</a>` : ""}
          </div>
          ${b.stacking ? `<p class="b-stack">${esc(b.stacking)}</p>` : ""}
        </li>`;
      }).join("")}</ul>`
    : (!bundle ? `<p class="hint-sm">확인된 즉시 할인 혜택이 없어요.</p>` : "");

  const perModel = data.per_model || [];
  const perModelHtml = perModel.length >= 2 ? `
    <details class="benefit-per-model">
      <summary>제품별 예상가 내역 (${perModel.length}개)</summary>
      <ul>${perModel.map((m) => `<li>
        <span>${esc(m.display_name || m.sku)} <small>(${esc(m.normalized_sku)})${m.in_bundle ? " · 번들" : ""}</small></span>
        <span>${m.discount_amount > 0 ? `<del>${esc(won(m.base_price))}</del> ` : ""}<b>${esc(won(m.estimated_price))}</b></span>
      </li>`).join("")}</ul>
    </details>` : "";

  const suggestHtml = _suggestionHtml(data.bundle_suggestions || [], false);

  const checks = data.needs_check_benefits || [];
  const checkHtml = checks.length ? `
    <details class="benefit-check">
      <summary>조건부 · 확인 필요 혜택 ${checks.length}건 <small>(예상가 미반영)</small></summary>
      <ul>${checks.map((c) => {
        const checkHref = safeHref(c.source_url);
        return `<li>
        ${_badgeForCheck(c.reason || "")}
        <b>${esc(c.title)}</b>${c.image_read ? ` <span class="benefit-badge img">이미지 판독</span>` : ""}
        <span>${esc(c.reason || "확인 필요")}${typeof c.discount_amount === "number" ? ` (${esc(won(c.discount_amount))})` : ""}</span>
        ${checkHref ? ` <a href="${esc(checkHref)}" target="_blank" rel="noopener">출처 ↗</a>` : ""}
      </li>`;
      }).join("")}</ul>
    </details>` : "";

  return `
    <div class="benefit-head"><h3>예상 할인 혜택</h3>${issuerSelect}</div>
    ${warnHtml}
    ${staleHtml}
    ${mismatchHtml}
    ${priceHtml}
    ${bundleHtml}
    ${appliedHtml}
    ${perModelHtml}
    ${suggestHtml}
    ${checkHtml}
    <p class="benefit-notice">${notice}</p>`;
}
