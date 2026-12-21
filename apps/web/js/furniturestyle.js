// 하우니 가구 제안 카드 (서버 core/service_furniture_style.py).
// 카드를 누르면 지금 집 3D에 미리 보이고(저장 안 함), 취소하면 원래 장면으로, '이 안 적용'만 저장한다.
// 적용은 서버가 최신 장면으로 다시 확인한 뒤 한 번에 저장하고, 되돌리기 한 번(asmUndo)으로 돌아간다.
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const OP_KEYS = ["op", "object_id", "placement_id", "sku", "model", "center_xz", "yaw_rad", "expect"];
const PLAIN = "그대로 둬요";

// 서버에 다시 보내는 것은 바꿀 대상과 자리뿐. 크기·판정은 서버가 후보 표에서 다시 정한다 (줄이거나 바꿔 보낼 수 없다)
export const furnitureBody = (d, proposal) => ({
  zone_id: d.zone_id,
  ops: proposal.ops.map((o) => Object.fromEntries(OP_KEYS.filter((k) => o[k] !== undefined && o[k] !== null).map((k) => [k, o[k]]))),
});

// 같은 이름·까닭(주방 장 넷)은 한 줄로 세어 적는다
const keptList = (kept) => {
  const rows = new Map();
  for (const k of kept) { const key = `${k.label}\n${k.reason}`; rows.set(key, { ...k, n: (rows.get(key)?.n || 0) + 1 }); }
  return `<ul class="fs-kept">${[...rows.values()].map((k) => `<li><b>${esc(k.label)}${k.n > 1 ? ` ${k.n}개` : ""}</b> · ${esc(k.reason)}</li>`).join("")}</ul>`;
};

export function furnitureCardsHtml(d) {
  const unknowns = d.type === "design_text" && d.unknowns?.length
    ? `<p class="bot-sub">확인 필요</p><ul class="fs-kept">${d.unknowns.map(line => `<li>${esc(line)}</li>`).join("")}</ul>` : "";
  const message = esc(d.message);
  const head = `<p>${d.type === "design_text" ? message.replace(/\n/g, "<br>") : message}</p>${unknowns}`;
  if (d.status === "needs_scope")
    return head + `<div class="chips">${(d.choices || []).map((c, i) => `<button type="button" class="chip" data-fs-say="${i}">${esc(c.label)}</button>`).join("")}</div>`;
  const kept = d.kept || [];
  const keptAll = kept.length ? `<p class="bot-sub">그대로 둔 가구</p>${keptList(kept)}` : "";
  if (d.status !== "ready" || !d.proposals?.length) return head + keptAll;
  const shared = new Set(kept.map((k) => k.id));
  const cards = d.proposals.map((p, n) => {
    const adds = new Map();
    for (const op of p.ops || []) {
      if (op.op !== "add" && op.op !== "light") continue;
      const key = op.sku || op.model || op.label;
      adds.set(key, { ...op, quantity: (adds.get(key)?.quantity || 0) + 1 });
    }
    const own = (p.kept || []).filter((k) => k.reason !== PLAIN && !shared.has(k.id)); // 이 안에서만 둔 까닭
    return `<li class="combo fs-card" data-fs-card="${n}">
      <header><b>${n + 1}. ${esc(p.title)}</b></header>
      ${adds.size ? `<ul class="fs-thumbs">${[...adds.values()].map((o) => `<li>${o.thumb ? `<img src="${esc(o.thumb)}" alt="" loading="lazy">` : ""}<small>${esc(o.label)}${o.quantity > 1 ? ` · ${o.quantity}개` : ""}</small></li>`).join("")}</ul>` : ""}
      <p class="why">${esc(p.summary)}</p>
      ${own.length ? keptList(own) : ""}
      ${p.left_out?.length ? `<p class="hint-sm">${esc(p.left_out.join(" · "))}</p>` : ""}
      <footer><button type="button" class="primary small" data-fs-preview="${n}">3D로 미리 보기</button></footer>
    </li>`;
  }).join("");
  return `${head}<ol class="combo-list fs-list">${cards}</ol>${keptAll}
    <div class="chips" data-fs-actions hidden><button type="button" class="primary small" data-fs-apply>이 안 적용</button><button type="button" class="ghost small" data-fs-cancel>미리 보기 취소</button></div>
    <p class="hint-sm" data-fs-status aria-live="polite"></p>`;
}

// 미리 보기·취소·적용 차례 (DOM 없이 시험한다).
// deps: post(url, body), pid, show(scene_state) → 보였으면 true, restore(), applied(응답), current() → 같은 영역·같은 설계 창이면 true
export function furnitureFlow(d, deps) {
  let shown = null, busy = false, done = false;
  const drop = () => { if (shown !== null) { shown = null; deps.restore(); } };
  const text = d.type === "design_text";
  const request = (action, n) => deps.post(`/api/projects/${deps.pid}/design/${text ? "text" : "furniture"}/${action}`,
    text ? { token: d.proposals[n].token } : furnitureBody(d, d.proposals[n]));
  const unavailable = () => busy || deps.available?.() === false;
  return {
    get shown() { return shown; },
    get done() { return done; },
    get busy() { return busy; },
    async preview(n) {
      if (unavailable() || done) return { ok: false, why: "busy" };
      if (!deps.current()) { drop(); return { ok: false, why: "stale" }; }
      busy = true;
      try {
        const r = await request("preview", n);
        if (!deps.current() || !deps.show(r.scene_state)) { drop(); return { ok: false, why: "stale" }; }
        shown = n;
        return { ok: true };
      } catch (error) {
        drop();
        return { ok: false, why: "failed", error };
      } finally { busy = false; }
    },
    cancel() {
      if (unavailable() || shown === null) return false;
      drop();
      deps.cancelled?.();
      return true;
    },
    async apply() {
      if (unavailable() || done || shown === null) return { ok: false, why: shown === null ? "none" : "busy" };
      if (!deps.current()) { drop(); return { ok: false, why: "stale" }; }
      busy = true;
      try {
        const r = await request("apply", shown);
        shown = null; done = true;
        deps.applied(r);
        return { ok: true };
      } catch (error) {
        drop(); // 저장되지 않았다: 미리 보기를 걷고 원래 장면으로
        return { ok: false, why: "failed", error };
      } finally { busy = false; }
    },
  };
}

const failText = (r, what) =>
  r.why === "stale" ? "설계 영역이나 창이 바뀌었어요. 지금 영역에서 다시 요청해 주세요."
    : r.error?.status === 409 ? `그 사이 장면이 바뀌어 ${what} 못 했어요. 다시 요청해 주세요. (${r.error.message})`
      : `${what} 못 했어요. ${r.error?.message || ""}`.trim();

// box 안 카드에 차례를 묶는다. say(문장)는 범위를 고르는 칩(needs_scope)에서 다시 묻는다.
export function bindFurnitureCards(box, d, deps) {
  box.querySelectorAll("[data-fs-say]").forEach((b) => (b.onclick = () => deps.say?.(d.choices[+b.dataset.fsSay].say)));
  if (d.status !== "ready") return null;
  const flow = furnitureFlow(d, deps);
  const actions = box.querySelector("[data-fs-actions]"), status = box.querySelector("[data-fs-status]");
  const note = (t) => { if (status) status.textContent = t; };
  const mark = () => {
    box.querySelectorAll("[data-fs-card]").forEach((c) => c.classList.toggle("on", +c.dataset.fsCard === flow.shown));
    if (actions) actions.hidden = flow.shown === null;
    if (flow.done) box.querySelectorAll("[data-fs-preview],[data-fs-apply],[data-fs-cancel]").forEach((b) => (b.disabled = true));
  };
  box.querySelectorAll("[data-fs-preview]").forEach((b) => (b.onclick = async () => {
    if (deps.available?.() === false) return;
    note("3D에 불러오는 중…");
    const r = await flow.preview(+b.dataset.fsPreview);
    if (r.why !== "busy") note(r.ok ? "미리 보기예요. 아직 저장하지 않았어요." : failText(r, "미리 보기를"));
    mark();
  }));
  const apply = box.querySelector("[data-fs-apply]"), cancel = box.querySelector("[data-fs-cancel]");
  if (apply) apply.onclick = async () => {
    if (deps.available?.() === false) return;
    note("적용하는 중…");
    const r = await flow.apply();
    if (r.why !== "busy") note(r.ok ? (d.type === "design_text" ? "적용했어요. 되돌리기 한 번이면 이전 설계로 돌아가요." : "적용했어요. 되돌리기 한 번에 이전 가구로 돌아가요.") : failText(r, "적용하지"));
    mark();
  };
  if (cancel) cancel.onclick = () => { if (flow.cancel()) note(d.type === "design_text" ? "미리 보기를 취소했어요." : "미리 보기를 취소했어요. 원래 가구로 돌렸어요."); mark(); };
  return flow;
}
