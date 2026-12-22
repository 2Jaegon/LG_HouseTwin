// 고치기 칸마다 처음 값 보여 주기 (지예 12-22: 모든 수정하기에 고치기 전 수치를 같이).
// 판을 그리는 쪽은 감싸는 요소에 data-orig="범위"(장·벽·창 id 등)만 단다. 그 안의 숫자 칸을 처음 본 값으로 기억해 두고
// 칸 밑에 "원래 600"을, 바뀌면 "원래 600 → 650"을 쓴다. 기억은 집마다 이 브라우저에 남는다 (새로 고쳐도 그대로).
const SKEY = "lgb-orig-v1", MAX = 3000;
let mem = null;

const pid = () => (globalThis.location?.hash?.match(/^#\/c\/([^/?]+)/) || [])[1] || "-";
const load = () => {
  if (mem) return mem;
  try { mem = new Map(Object.entries(JSON.parse(globalThis.localStorage?.getItem(SKEY) || "{}"))); } catch { mem = new Map(); }
  return mem;
};
const save = () => {
  const m = load();
  while (m.size > MAX) m.delete(m.keys().next().value); // 오래된 것부터 버린다
  try { globalThis.localStorage?.setItem(SKEY, JSON.stringify(Object.fromEntries(m))); } catch { /* 저장소가 꽉 찼거나 막힘: 이번 화면에서만 기억 */ }
};
const keyOf = (scope, field) => `${pid()}|${scope}|${field}`;

/** 테스트용: 기억을 비운다 */
export function resetOrig() { mem = new Map(); save(); }

/** 숫자 칸의 이름: 첫 data-* 속성 (data-orig 빼고), 없으면 #id, @aria-label. attrs = [[이름, 값], ...] */
export function fieldOf(attrs) {
  const a = attrs.find(([k]) => k.startsWith("data-") && k !== "data-orig");
  if (a) return a[1] ? `${a[0].slice(5)}=${a[1]}` : a[0].slice(5);
  const id = attrs.find(([k]) => k === "id")?.[1];
  if (id) return `#${id}`;
  const al = attrs.find(([k]) => k === "aria-label")?.[1];
  return al ? `@${al}` : null;
}

/** 처음 본 값을 기억하고 그 값을 돌려준다. 빈 값은 처음 값으로 치지 않는다 */
export function remember(scope, field, v) {
  const k = keyOf(scope, field), m = load();
  if (m.has(k)) return m.get(k);
  if (v === "" || v == null || !Number.isFinite(Number(v))) return null;
  m.set(k, Number(v));
  save();
  return Number(v);
}

/** 기억해 둔 처음 값 (없으면 null) */
export const origOf = (scope, field) => load().get(keyOf(scope, field)) ?? null;

const n0 = (v) => (Math.round(v * 10) / 10).toLocaleString("ko-KR");
/** 칸 밑에 쓸 글. 처음 값을 모르면 null */
export function wasLabel(orig, now) {
  if (orig == null) return null;
  const empty = now === "" || now == null, same = !empty && Math.abs(Number(now) - orig) < 0.05;
  return { text: same ? `원래 ${n0(orig)}` : `원래 ${n0(orig)} → ${empty ? "비움" : n0(Number(now))}`, changed: !same };
}

// ---- 화면 잇기 ----
const attrsOf = (el) => [...el.attributes].map((a) => [a.name, a.value]);
const SEL = 'input[type="number"]';

/** 숫자 칸 하나: 처음 값을 기억하고 밑에 글을 단다 */
function markOne(inp) {
  const box = inp.closest("[data-orig]"), field = box && fieldOf(attrsOf(inp));
  if (!field) return;
  const orig = remember(box.dataset.orig, field, inp.value), lab = wasLabel(orig, inp.value);
  const label = inp.closest("label"), host = label || inp.parentElement;
  let tag = host.querySelector(":scope > .orig-was");
  if (!lab) { tag?.remove(); return; }
  if (!tag) {
    tag = document.createElement("small");
    tag.className = "orig-was";
    if (label) label.append(tag); else inp.after(tag);
  }
  if (tag.textContent !== lab.text) tag.textContent = lab.text;
  tag.classList.toggle("changed", lab.changed);
  tag.title = lab.changed ? `처음 값 ${n0(orig)} → 지금 ${inp.value === "" ? "비움" : n0(Number(inp.value))}` : "처음 고치기 전 값";
}

/** root 안(과 root를 감싼) data-orig 범위의 숫자 칸을 모두 */
export function markOrig(root) {
  if (!root?.querySelectorAll) return;
  const list = root.closest?.("[data-orig]") ? [...(root.matches?.(SEL) ? [root] : []), ...root.querySelectorAll(SEL)] : [...root.querySelectorAll(`[data-orig] ${SEL}`)];
  list.forEach(markOne);
}

/** 문서 전체를 지켜본다: 판이 새로 그려지거나 값을 치면 글을 다시 단다. 한 번만 부른다 (app.js) */
export function watchOrig(doc = document) {
  let queued = new Set(), timer = 0;
  const flush = () => { timer = 0; const q = queued; queued = new Set(); q.forEach((n) => n.isConnected && markOrig(n)); };
  new MutationObserver((recs) => {
    for (const r of recs) {
      if (r.type === "attributes") { queued.add(r.target); continue; } // 값이 바뀐 칸, 범위가 바뀐 판
      for (const n of r.addedNodes) if (n.nodeType === 1 && !n.classList.contains("orig-was")) queued.add(n);
    }
    if (queued.size && !timer) timer = setTimeout(flush, 0); // 값을 채우는 코드(wireEnds 등)가 끝난 뒤에
  }).observe(doc.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["value", "data-orig"] });
  // 칸에 들어가는 순간 처음 값을 잡는다 (판이 값을 늦게 채운 경우). 치는 동안은 글만 바꾼다
  doc.addEventListener("focusin", (e) => { if (e.target.matches?.(SEL)) markOne(e.target); }, true);
  for (const t of ["input", "change"]) doc.addEventListener(t, (e) => { if (e.target.matches?.(SEL)) markOne(e.target); }, true);
  markOrig(doc.body);
}
