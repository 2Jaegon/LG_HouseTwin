// 맞춤장 고르기 다음 단계: 넣을 제품 고르기 (지예 12-17). 고르면 그 제품 크기 + 설치 여유에 맞춘 장과 제품을 같이 놓고,
// 건너뛰면 장만 놓는다. 후보는 kitchen.js cabinetCandidates 그대로 (그 장에 넣을 수 있는 제품군만).
import { esc } from "./core.js";

const flat = (t) => String(t || "").toLowerCase().replace(/\s+/g, "");
const mm = (v) => (v == null ? "?" : Math.round(v).toLocaleString("ko-KR"));

/** 이름·모델명에서 띄어쓰기 없이 찾는다 */
export function filterPick(rows, query) {
  const q = flat(query);
  return q ? rows.filter((r) => flat(r.name).includes(q) || flat(r.sku).includes(q)) : rows;
}

const rowHtml = (r) => `<li><button type="button" class="cp-row" data-pick="${esc(r.sku)}">
    <span class="cp-nm"><b>${esc(r.name)}</b><small>${esc(r.sku)}</small></span>
    <span class="cp-sz">${mm(r.dims?.w)} × ${mm(r.dims?.h)} × ${mm(r.dims?.d)} mm<small>${r.rule ? "LG 공식 설치 기준으로 맞춤" : "몸체 + 설치 여유로 맞춤"}</small></span></button></li>`;

/** 후보 목록만 (찾기 칸에 글을 칠 때마다 이것만 바꾼다) */
export const pickListHtml = (rows, query) => (rows.length ? `<ul class="cp-list" aria-label="넣을 제품">${rows.map(rowHtml).join("")}</ul>`
  : `<p class="cp-empty">${query ? "찾는 제품이 없어요. 다른 이름이나 모델명으로 찾아 보세요" : "이 장에 넣을 수 있는 제품이 아직 없어요"}</p>`);

/** 고르는 창 안쪽. label = 장 이름, rows = 이미 찾기로 거른 후보 */
export function cabPickHtml({ label, rows, query }) {
  const list = pickListHtml(rows, query);
  return `<header class="cp-head"><h2 id="cpTitle">${esc(label)}에 넣을 제품</h2>
      <p>고른 제품 크기에 맞춰 장을 만들어 같이 놓아요</p></header>
    <label class="cp-find"><span class="sr">제품 찾기</span><input type="search" id="cpFind" placeholder="이름이나 모델명" value="${esc(query)}" autocomplete="off"></label>
    <div class="cp-body">${list}</div>
    <footer class="cp-foot"><button type="button" class="ghost" data-pick-cancel>취소</button><button type="button" class="ghost" data-pick-skip>건너뛰기 · 장만 놓기</button></footer>`;
}
