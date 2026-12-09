// 배치 불가·조건부 제품의 대안 추천 화면 조각 (docs/specs/fit-rules.md '대안 추천').
// 판정·차이·이유 문장은 서버(recommender/alternatives.py)가 계산한 값을 그대로 보여 주기만 한다.
import { esc, shownVerdict } from "./core.js";

// 화면에 보이는 판정 기준 (옆 여유 모름 같은 가벼운 사유만 있으면 적합으로 보인다)
export function wantsAlternatives(placement) {
  const v = shownVerdict(placement?.verdict, placement?.reasons);
  return v === "no_fit" || v === "conditional";
}

export function altButtonHtml(placement) {
  if (!wantsAlternatives(placement)) return "";
  const word = shownVerdict(placement.verdict, placement.reasons) === "no_fit" ? "이 자리에 들어가는 제품 보기" : "더 여유 있는 제품 보기";
  return `<div class="alt-box" id="altBox"><button class="btn small alt-open" id="altOpen">${word}</button></div>`;
}

const AXES = [["w_mm", "폭", "작음", "큼"], ["h_mm", "높이", "낮음", "높음"], ["d_mm", "깊이", "얕음", "깊음"]];

export function diffText(diff) {
  if (!diff) return "";
  const out = [];
  for (const [k, word, less, more] of AXES) {
    const v = diff[k];
    if (typeof v === "number" && v !== 0) out.push(`${word} ${Math.abs(v)}mm ${v < 0 ? less : more}`);
  }
  const cap = diff.capacity_l;
  if (typeof cap === "number") out.push(cap === 0 ? "용량 같음" : `용량 ${Math.abs(cap)}L ${cap < 0 ? "작음" : "큼"}`);
  const pct = diff.price_pct;
  if (typeof pct === "number") out.push(pct === 0 ? "가격 같음" : `가격 ${Math.abs(pct)}% ${pct < 0 ? "낮음" : "높음"}`);
  return out.join(" · ");
}

const won = (n) => `${n.toLocaleString("ko-KR")}원`;

function cardHtml(it) {
  const d = it.dims_mm || {};
  const facts = [typeof it.price_krw === "number" ? won(it.price_krw) : "", typeof it.capacity_l === "number" ? `${it.capacity_l}L` : "",
    d.w && d.h && d.d ? `${d.w} × ${d.h} × ${d.d} mm` : ""].filter(Boolean);
  const list = (xs, cls) => (xs?.length ? `<ul class="${cls}">${xs.map((s) => `<li>${esc(s)}</li>`).join("")}</ul>` : "");
  return `<li class="alt-card v-${esc(it.verdict)}">
    <div class="alt-top">${it.thumb ? `<img src="${esc(it.thumb)}" alt="" loading="lazy">` : `<span class="alt-noimg" aria-hidden="true"></span>`}
      <div class="alt-name"><b>${esc(it.name)}</b><small>${esc(it.sku)}${it.demo_only ? ` <span class="badge demo">가상</span>` : ""}</small>
        <span class="badge ${esc(it.verdict)}">이 자리 ${esc(it.label)}</span></div></div>
    <p class="alt-facts">${esc(facts.join(" · "))}</p>
    ${diffText(it.diff) ? `<p class="alt-diff muted">선택한 제품 대비 ${esc(diffText(it.diff))}</p>` : ""}
    ${list(it.reasons, "alt-why")}
    ${it.remaining?.length ? `<p class="alt-left-h">남은 설치 전 확인</p>${list(it.remaining, "alt-left")}` : ""}
    <button class="btn small alt-apply" data-alt-apply="${esc(it.sku)}">이 위치에 배치하기</button></li>`;
}

export function altPanelHtml(data) {
  const msg = `<p class="alt-msg">${esc(data?.message || "")}</p>`;
  if (data?.status === "need_info") {
    const miss = data.missing?.length ? `<ul class="alt-left">${data.missing.map((s) => `<li>${esc(s)}</li>`).join("")}</ul>` : "";
    return `<section class="alt-panel" aria-label="대안 제품">${msg}${miss}</section>`;
  }
  const checks = data?.base_checks?.length
    ? `<p class="alt-left-h">${data.base_verdict === "no_fit" ? "지금 자리에 놓을 수 없는 까닭" : "지금 제품을 두려면 확인할 것"}</p><ul class="alt-left">${data.base_checks.map((s) => `<li>${esc(s)}</li>`).join("")}</ul>` : "";
  const items = data?.items || [];
  return `<section class="alt-panel" aria-label="대안 제품">${msg}${checks}
    ${items.length ? `<ol class="alt-list">${items.map(cardHtml).join("")}</ol>` : ""}</section>`;
}
