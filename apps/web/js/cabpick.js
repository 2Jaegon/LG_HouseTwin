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

// 사진은 LG 제품 목록 카드와 같은 칸: 사진이 있으면 사진, 없으면 제품 색 칸에 종류 이름 (지예 12-17: 사이드바에서 사진과 함께 고르기)
const photo = (r) => `<i class="cp-ph"${r.thumb ? "" : ` style="background:${esc(r.hex || "#f4f2ee")}"`}>${r.thumb
  ? `<img src="${esc(r.thumb)}" alt="" loading="lazy" decoding="async" draggable="false">` : `<span>${esc(r.cat || "")}</span>`}</i>`;

// pick: 고르면 넘길 값(기본 모델명), group: 묶음 제목(기본은 공식 기준 있음·없음), note: 크기 대신 한 줄
const rowHtml = (r, cur) => { const v = r.pick ?? r.sku, on = v === cur;
  return `<li data-q="${esc(flat(r.name) + flat(r.sku))}"><button type="button" class="cp-row" data-pick="${esc(v)}"${on ? ` disabled aria-current="true"` : ""}>
    ${photo(r)}<span class="cp-nm"><b>${esc(r.name)}</b><small>${esc(r.sku)}</small>
    <small class="cp-sz">${r.note ? esc(r.note) : `${mm(r.dims?.w)} × ${mm(r.dims?.h)} × ${mm(r.dims?.d)} mm`}${on ? " · 지금 넣은 제품" : ""}</small></span></button></li>`; };

const RULE = "LG 공식 설치 기준으로 맞춤", LOOK = "외형만 비교 (몸체 + 설치 여유)";
/** 후보 목록. 따로 묶음을 준 줄을 먼저, 그다음 공식 설치 기준이 있는 제품, 없는 제품은 '외형만 비교'로 나눠 둔다. cur = 지금 고른 값 */
export function pickListHtml(rows, query, cur = null) {
  if (!rows.length) return `<p class="cp-empty">${query ? "찾는 제품이 없어요. 다른 이름이나 모델명으로 찾아 보세요" : "이 장에 넣을 수 있는 제품이 아직 없어요"}</p>`;
  const of = (r) => r.group || (r.rule ? RULE : LOOK);
  const titles = [...new Set([...rows.filter((r) => r.group).map(of), RULE, LOOK])];
  const group = (title) => { const list = rows.filter((r) => of(r) === title);
    return list.length ? `<li class="cp-grp" role="presentation">${esc(title)}</li>${list.map((r) => rowHtml(r, cur)).join("")}` : ""; };
  return `<ul class="cp-list" aria-label="넣을 제품">${titles.map(group).join("")}</ul>
    <p class="cp-empty cp-none" hidden>찾는 제품이 없어요. 다른 이름이나 모델명으로 찾아 보세요</p>`;
}

const findHtml = (query = "") => `<label class="cp-find"><span class="sr">제품 찾기</span><input type="search" class="cp-findbox" placeholder="이름이나 모델명" value="${esc(query)}" autocomplete="off"></label>`;

/** 맞춤장 판 제품 탭에 들어가는 사진 목록 (찾기 칸 + 목록) */
export const appListHtml = (rows, cur, attrs = "") => `<div class="cab-apps"${attrs ? " " + attrs : ""}>${rows.length > 6 ? findHtml() : ""}<div class="cp-body">${pickListHtml(rows, "", cur)}</div></div>`;

/** 찾기 칸은 다시 그리지 않고 줄만 숨긴다(치던 글·스크롤 유지). 누른 제품은 onPick(sku) */
export function wirePickList(root, onPick) {
  if (typeof root?.querySelector !== "function") return;
  root.querySelector(".cp-findbox")?.addEventListener("input", (e) => {
    const q = flat(e.target.value), items = [...root.querySelectorAll("li[data-q]")];
    for (const li of items) li.hidden = !!q && !li.dataset.q.includes(q);
    const none = root.querySelector(".cp-none");
    if (none) none.hidden = !items.length || items.some((li) => !li.hidden);
  });
  root.querySelector(".cp-body")?.addEventListener("click", (e) => {
    const b = e.target.closest("[data-pick]");
    if (b && !b.disabled) onPick(b.dataset.pick);
  });
}

/** 새 장을 놓기 전 사이드바 판. label = 장 이름, rows = 후보 */
export function cabPickHtml({ label, rows, query }) {
  return `<div class="cab-panel cp-side" role="region" aria-labelledby="cpTitle">
    <div class="cab-head"><div><span class="cab-kicker">맞춤장</span><h2 class="insp-name" id="cpTitle">${esc(label)}에 넣을 제품</h2></div>
      <button class="ghost small insp-close" data-pick-cancel aria-label="고르기 그만두기">닫기</button></div>
    <p class="cp-lead">고른 제품 크기에 맞춰 장을 만들어 같이 놓아요</p>
    <button type="button" class="ghost cp-skip" data-pick-skip>건너뛰기 · 장만 놓기</button>
    ${findHtml(query)}
    <div class="cp-body">${pickListHtml(rows, query)}</div></div>`;
}
