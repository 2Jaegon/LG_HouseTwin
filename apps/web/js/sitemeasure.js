// 가전 자리 실측: 놓은 가전 자리(벽감·벽 구간)를 줄자로 잰 폭·높이·깊이를 넣으면 그 자리 벽만 그 크기로 바뀐다.
// 서버: GET/PUT/DELETE /api/projects/{pid}/placements/{id}/site (core/service_sites.py)
const AXES = [["w_mm", "폭"], ["h_mm", "높이"], ["d_mm", "깊이"]];
const n = (v) => (v == null ? "" : Number(v).toLocaleString("ko-KR"));

/** 입력 칸 값 → 보낼 값. 비우면 null, 숫자가 아니면 undefined */
export function readSite(raw) {
  const s = String(raw ?? "").replace(/[,\s]|mm/gi, "");
  if (s === "") return null;
  const v = Number(s);
  return Number.isFinite(v) && v > 0 ? Math.round(v) : undefined;
}

export function siteHtml(s) {
  const kind = s.niche ? "벽감" : "벽 구간";
  const cells = AXES.filter(([k]) => s.can[k]).map(([k, ko]) => `<label class="cab-num"><span>${ko}</span>
    <input type="text" inputmode="numeric" autocomplete="off" data-site="${k}" placeholder="${n(s.before[k])}" value="${n(s.measured?.[k])}"><i>mm</i></label>`).join("");
  const done = !!s.measured;
  return `<section class="site-measure" aria-label="이 자리 실측">
    <p class="site-head"><b>자리 실측</b> <span class="muted">${kind}${done ? " · 잰 값으로 바꿨어요" : ""}</span></p>
    <form class="site-form"><div class="cab-grid">${cells}</div>
      <div class="site-act"><button type="submit" class="small">맞추기</button>${done ? `<button type="button" class="ghost small" data-site-undo>처음 값으로</button>` : ""}</div></form>
  </section>`;
}

/** box 안에 자리 실측 칸을 그린다. on: {api, pid, plid, toast, changed(), remember(step)} */
export async function mountSiteMeasure(box, on) {
  const call = (opt) => on.api(`/api/projects/${on.pid}/placements/${on.plid}/site`, opt);
  let s;
  try { s = await call(); } catch { box.innerHTML = ""; return; }
  if (!box.isConnected) return;
  if (!s.available) { box.innerHTML = ""; return; } // 뒤에 벽이 없는 자리는 잴 것이 없다
  box.innerHTML = siteHtml(s);
  const vals = (m) => (m ? Object.fromEntries(AXES.map(([k]) => [k, m[k] ?? null])) : null);
  const save = async (body) => {
    const before = vals(s.measured);
    await call(body ? { method: "PUT", body: JSON.stringify(body) } : { method: "DELETE" });
    on.remember({ kind: "site", id: on.plid, vals: before });
    await on.changed();
  };
  box.querySelector(".site-form").onsubmit = async (e) => {
    e.preventDefault();
    const body = {};
    for (const el of box.querySelectorAll("[data-site]")) {
      const v = readSite(el.value);
      if (v === undefined) { on.toast("잰 값을 mm 숫자로 넣어 주세요", true); el.focus(); return; }
      if (v !== null) body[el.dataset.site] = v;
    }
    try {
      await save(Object.keys(body).length ? body : null);
      on.toast(Object.keys(body).length ? "잰 크기로 이 자리를 바꾸고 다시 판정했어요" : "처음 값으로 돌렸어요");
    } catch (err) { on.toast(err.message, true); }
  };
  box.querySelector("[data-site-undo]")?.addEventListener("click", async () => {
    try { await save(null); on.toast("처음 값으로 돌렸어요"); } catch (err) { on.toast(err.message, true); }
  });
}
