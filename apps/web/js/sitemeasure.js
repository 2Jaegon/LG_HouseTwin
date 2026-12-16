// 가전 자리 실측: 가전 자리(벽감·벽 구간)를 줄자로 잰 폭·높이·깊이를 넣으면 그 자리 벽만 그 크기로 바뀐다.
// 자리는 놓은 가전(plid)으로 고르거나, 가전 없이 벽 재기에서 고른 벽(wall + at)으로 고른다.
// 서버: GET/PUT/DELETE /api/projects/{pid}/placements/{id}/site, /api/projects/{pid}/walls/{id}/site (core/service_sites.py)
const AXES = [["w_mm", "폭"], ["h_mm", "높이"], ["d_mm", "깊이"]];
const n = (v) => (v == null ? "" : Number(v).toLocaleString("ko-KR"));

/** 입력 칸 값 → 보낼 값. 비우면 null, 숫자가 아니면 undefined */
export function readSite(raw) {
  const s = String(raw ?? "").replace(/[,\s]|mm/gi, "");
  if (s === "") return null;
  const v = Number(s);
  return Number.isFinite(v) && v > 0 ? Math.round(v) : undefined;
}

/** 보낼 본문: 벽으로 고른 자리는 어느 쪽이 방인지 정하는 벽 앞 점을 같이 보낸다 */
export function siteBody(on, vals) {
  return on.plid ? { ...vals } : { ...vals, at: on.at };
}

/** 벽 가운데에서 카메라 쪽(방 안)으로 0.3 m 들어온 점 [x, z]. eye: 카메라 [x, z] */
export function wallSpot(w, eye) {
  const mx = (w.start[0] + w.end[0]) / 2, my = (w.start[1] + w.end[1]) / 2;
  const dx = w.end[0] - w.start[0], dy = w.end[1] - w.start[1], L = Math.hypot(dx, dy) || 1;
  let nx = -dy / L, ny = dx / L;
  if ((eye[0] - mx) * nx + (eye[1] - my) * ny < 0) { nx = -nx; ny = -ny; }
  return [mx + nx * 0.3, my + ny * 0.3];
}

export function siteHtml(s) {
  const kind = s.niche ? "벽감" : "벽 구간";
  const cells = AXES.filter(([k]) => s.can[k]).map(([k, ko]) => `<label class="cab-num"><span>${ko} <em>지금 ${n(s.now?.[k] ?? s.before[k])}</em></span>
    <input type="text" inputmode="numeric" autocomplete="off" data-site="${k}" aria-describedby="siteErr" placeholder="${n(s.before[k])}" value="${n(s.measured?.[k])}"><i>mm</i></label>`).join("");
  const done = !!s.measured;
  const title = s.wall_id ? "이 벽 앞 자리 실측" : "자리 실측";
  return `<section class="site-measure" aria-label="${title}">
    <p class="site-head"><b>${title}</b> ${done ? `<span class="muted">${kind}을 잰 값으로 바꿨어요</span>` : ""}</p>
    <form class="site-form" novalidate><div class="cab-grid">${cells}</div>
      <p class="site-err" id="siteErr" role="alert"></p>
      <div class="site-act"><button type="submit" class="small">맞추기</button>${done ? `<button type="button" class="ghost small" data-site-undo>처음 값으로</button>` : ""}</div></form>
  </section>`;
}

/** box 안에 자리 실측 칸을 그린다. on: {api, pid, plid 또는 wall+at, toast, changed(), remember(step), guide(site)} */
export async function mountSiteMeasure(box, on) {
  const q = on.at ? `?x=${on.at[0]}&y=${on.at[1]}` : "";
  const call = (opt) => (on.plid ? on.api(`/api/projects/${on.pid}/placements/${on.plid}/site`, opt)
    : on.api(`/api/projects/${on.pid}/walls/${on.wall}/site${q}`, opt));
  let s;
  try { s = await call(); } catch { box.innerHTML = ""; return; }
  if (!box.isConnected) return;
  on.guide?.(s.available ? s : null); // 실측 대상이면 3D에 잴 곳 글자 (installflow.js)
  if (!s.available) { box.innerHTML = ""; return; } // 뒤에 벽이 없는 자리는 잴 것이 없다
  box.innerHTML = siteHtml(s);
  const err = box.querySelector(".site-err"), go = box.querySelector("button[type=submit]");
  const say = (msg, el) => {
    err.textContent = msg || "";
    box.querySelectorAll("[data-site]").forEach((x) => (x === el ? x.setAttribute("aria-invalid", "true") : x.removeAttribute("aria-invalid")));
    el?.focus();
  };
  const vals = (m) => (m ? Object.fromEntries(AXES.map(([k]) => [k, m[k] ?? null])) : null);
  const save = async (body) => {
    const before = vals(s.measured);
    go.disabled = true; go.textContent = "맞추는 중…";
    try {
      await call(body ? { method: "PUT", body: JSON.stringify(siteBody(on, body)) } : { method: "DELETE" });
    } finally { if (go.isConnected) { go.disabled = false; go.textContent = "맞추기"; } }
    on.remember({ kind: "site", id: on.plid, wall: on.wall, at: on.at, vals: before });
    await on.changed();
  };
  box.querySelector(".site-form").onsubmit = async (e) => {
    e.preventDefault();
    const body = {};
    for (const el of box.querySelectorAll("[data-site]")) {
      const v = readSite(el.value);
      if (v === undefined) { say("잰 값을 mm 숫자로 넣어 주세요 (예: 940)", el); return; }
      if (v !== null) body[el.dataset.site] = v;
    }
    say("");
    try {
      await save(Object.keys(body).length ? body : null);
      on.toast(Object.keys(body).length ? "잰 크기로 이 자리를 바꾸고 다시 판정했어요" : "처음 값으로 돌렸어요");
    } catch (x) { say(x.message); }
  };
  box.querySelector("[data-site-undo]")?.addEventListener("click", async () => {
    try { await save(null); on.toast("처음 값으로 돌렸어요"); } catch (x) { say(x.message); }
  });
}
