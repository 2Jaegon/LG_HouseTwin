// 함께 보는 기준본 화면 도우미 (DOM 없음, node 테스트: tests/web/handover.test.mjs)
// 상태 → [색 이름, 글자]. 색만으로 가르지 않고 글자도 늘 같이 쓴다. 다시 확인은 판정 색(현장 점검도 초록)과 섞이지 않게 레드
export const STATE = {
  open: ["unk", "남음"], ok: ["fit", "확인함"], issue: ["nofit", "문제 있어요"], recheck: ["re", "다시 확인"], gone: ["unk", "빠진 항목"],
};

/** 항목을 제품별로 묶는다 (처음 나온 차례). 제품 아닌 집 항목은 맨 뒤 '집' 묶음 */
export function groupItems(items, products = []) {
  const names = Object.fromEntries(products.map((p) => [p.placement_id, p.name]));
  const groups = new Map();
  for (const x of items) {
    const key = x.placement_id || "house";
    if (!groups.has(key)) groups.set(key, { key, title: key === "house" ? "집" : names[key] || "빠진 제품", items: [] });
    groups.get(key).items.push(x);
  }
  const out = [...groups.values()];
  return [...out.filter((g) => g.key !== "house"), ...out.filter((g) => g.key === "house")];
}

/** 아직 안 본 것과 다시 확인할 것 */
export const remaining = (items) => items.filter((x) => x.state === "open" || x.state === "recheck").length;

export function counts(items) {
  const c = { open: 0, ok: 0, issue: 0, recheck: 0 };
  for (const x of items) if (x.state in c) c[x.state] += 1;
  return c;
}

/** 역할 화면 탭: 확인할 것·평면도는 늘, 제품은 놓은 제품이 있을 때만, 집 정보는 보여 줄 칸이 있을 때만 */
export function roleTabs(view) {
  const tabs = [["todo", "확인할 것"], ["plan", "평면도"]];
  if (view.products?.length) tabs.push(["products", "제품"]);
  const keys = Object.entries(view.profile || {}).filter(([k, x]) => k !== "journey" && x != null);
  if (keys.length || view.contact) tabs.push(["home", "집 정보"]);
  return tabs;
}

/** 설치 전 확인 줄 옆에 붙는 글 */
export function confirmLine(h) {
  if (h.state === "recheck") return `${h.role_name} 다시 확인 (v${h.n}에서 확인)`;
  return `${h.role_name} ${STATE[h.state]?.[1] ?? h.state} v${h.n}`;
}

export const verDate = (iso) => { const d = new Date(iso); return `${d.getMonth() + 1}월 ${d.getDate()}일`; };

export const JOURNEY = { remodel: "리모델링", move_new: "신축 입주", move_existing: "기존 집 이사" };
export const ELEVATOR = { passenger: "승객용 승강기", freight: "화물용 승강기", ladder: "사다리차", stairs: "계단" };

/** 고객이 보낸 집을 받는 계정 (서버 service_handover.ACCOUNT와 같다) */
export const isPro = (u) => u?.role === "designer" || u?.role === "technician";

export const codeText = (code) => `${code.slice(0, 3)} ${code.slice(3)}`;

/** 받은 집 목록. 여는 주소는 역할 링크 그대로 */
export function inboxHtml(items, esc) {
  if (!items.length) return `<p class="ho-empty">아직 받은 집이 없어요. 고객에게 내 코드를 알려 주세요.</p>`;
  return `<ul class="ho-inbox">${items.map((x) => {
    const left = x.counts.open + x.counts.recheck;
    return `<li><a href="${esc(x.url_hash)}"><b>${esc(x.project_name)}</b><span>${esc(x.role_name)}, v${x.n}, ${esc(verDate(x.at))}</span>
      <span class="ho-left${left ? " on" : ""}">${left ? `남은 확인 ${left}${x.counts.recheck ? ` (다시 확인 ${x.counts.recheck})` : ""}` : "모두 봤어요"}</span></a></li>`;
  }).join("")}</ul>`;
}

/**
 * 열어 둔 화면을 서버와 맞춘다: ask()가 준 값이 rev()와 다르면 onNew(). 글자를 치는 중(busy)이면 그리기만 미루고 묻기는 계속한다
 * (끊긴 링크는 쓰던 중이어도 닫혀야 한다). now면 바로 한 번 묻는다. 돌려주는 함수를 부르면 멈춘다.
 */
export function follow({ ask, rev, onNew, busy = () => false, onFail = () => {}, hidden = () => document.hidden, every = 3000, now = false }) {
  let on = true, timer;
  const tick = async () => {
    if (!hidden()) {
      try {
        const r = await ask();
        if (on && r !== rev() && !busy()) await onNew();
      } catch (e) { if (on) await onFail(e); }
    }
    if (on) timer = setTimeout(tick, every);
  };
  timer = setTimeout(tick, now ? 0 : every);
  return () => { on = false; clearTimeout(timer); };
}

// ---------- 쓰던 값 지키기 ----------
const FIELDS = "input, textarea, select";
const fieldKey = (x) => `${x.closest("[data-draft]")?.dataset.draft ?? ""}/${x.name}`;
/** 고쳐 놓고 아직 안 보낸 칸인지 */
export const edited = (x) => (x.type === "checkbox" ? x.checked !== x.defaultChecked
  : x.tagName === "SELECT" ? x.value !== ([...x.options].find((o) => o.defaultSelected) ?? x.options[0])?.value : x.value !== x.defaultValue);

/**
 * 화면을 통째로 다시 그려도 쓰던 값과 커서가 남게 한다. 칸은 [data-draft] 묶음 이름과 name으로 알아본다.
 * redraw(el, draw, sent): sent로 시작하는 칸("묶음/" 또는 "묶음/name")은 방금 보낸 것이라 되돌리지 않는다.
 */
export function drafts() {
  const kept = new Map();
  return (el, draw, sent = null) => {
    const at = document.activeElement, focus = el.contains(at) && at.matches(FIELDS) ? { key: fieldKey(at), from: at.selectionStart, to: at.selectionEnd } : null;
    const gone = (k) => sent && k.startsWith(sent);
    [...kept.keys()].filter(gone).forEach((k) => kept.delete(k)); // 보내는 사이 다른 탭으로 가서 화면에 없는 칸도
    for (const x of el.querySelectorAll(FIELDS)) {
      const k = fieldKey(x);
      if (edited(x) && !gone(k)) kept.set(k, x.type === "checkbox" ? x.checked : x.value); else kept.delete(k);
    }
    draw();
    for (const x of el.querySelectorAll(FIELDS)) {
      const k = fieldKey(x);
      if (kept.has(k)) x[x.type === "checkbox" ? "checked" : "value"] = kept.get(k);
      if (focus?.key !== k) continue;
      x.focus({ preventScroll: true });
      if (focus.from != null) x.setSelectionRange(focus.from, focus.to);
    }
  };
}
/**
 * 지금 다시 그리면 안 되는 때인가: 방금 글자를 쳤거나, 한글을 조합하는 중이거나, 날짜·목록을 고르는 중.
 * 한글 조합은 다음 글자를 칠 때까지 열려 있고 날짜 칸은 커서가 남아 있을 수 있어, 10초만 기다리고 그린다.
 */
export function typingIn(el) {
  let until = 0;
  const hold = (ms) => { until = Date.now() + ms; };
  el.addEventListener("input", (e) => hold(e.isComposing ? 10000 : 2000));
  for (const ev of ["focusin", "keydown"]) el.addEventListener(ev, (e) => { if (e.target.matches("select, input[type=date]")) hold(10000); });
  return () => Date.now() < until;
}
