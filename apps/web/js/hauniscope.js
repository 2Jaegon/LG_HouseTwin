// 하우니 범위 밖 질문 안내 카드 (지예 12-22). 범위 밖인지는 서버가 본다(core/hauni_scope.py, POST /api/hauni/scope).
// 여기서는 짧은 카드와 '이렇게 물어보세요' 칩만 그린다.
import { esc } from "./core.js";

/** /api/hauni/scope · /assist · ai-style 답이 범위 밖 안내인가 */
export function isOutOfScope(d) {
  return !!d && (d.type === "out_of_scope" || d.status === "out_of_scope");
}

/** 칩은 data-scope-say에 다시 보낼 말을 담는다 (remodel.js가 누르면 그 말로 묻는다) */
export function scopeCardHtml(d) {
  const tips = Array.isArray(d?.suggestions) ? d.suggestions.filter((s) => typeof s === "string" && s).slice(0, 3) : [];
  return `<div class="scope-card" role="note"><b class="scope-title">답할 수 없는 질문이에요</b>
    <p>${esc(d?.message || "하우니는 집 설계·인테리어·가전 배치만 도와드려요.")}</p>
    ${tips.length ? `<small class="muted">이렇게 물어보세요</small><div class="chips">${tips.map((s) =>
      `<button type="button" class="chip" data-scope-say="${esc(s)}">${esc(s)}</button>`).join("")}</div>` : ""}</div>`;
}
