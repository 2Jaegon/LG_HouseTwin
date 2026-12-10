// 하우니 꾸미기 설계안 (docs/hauni-flow/PLAN.md P0-2·P0-5·2-A·2-B)
// 한 문장 → 서버(service_design)가 만든 주방+거실 2~3안을 카드로: 참고 사진 · 반영한 점 3개 · 넣지 못한 것과 까닭 · 근거 한 줄.
// 미리 보기(저장 안 함) → 이 안 적용(직접 놓은 장을 바꾸게 되면 먼저 묻기) → 장 고쳐 보기 · 되돌리기 한 번.
// '지금 것 고치기'는 바뀌는 것만 목록으로 보여 주고 [이대로 바꾸기] [하나씩 고르기] [취소].
// 판정·순위·가격은 서버 값만 보여 준다. 여기서는 받은 결과를 그리고 고른 것을 보내기만 한다.
// core.js는 문서(DOM)를 바로 만져 node 테스트에서 못 부른다: 같은 이스케이프를 여기 둔다
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const won = (v) => `${Math.round(v).toLocaleString("ko-KR")}원`;
const SPACE_KO = { kitchen: "주방", living: "거실" };
const TAG = { ok: ["들어가요", "ok"], check: ["확인 필요", "check"], blocked: ["못 넣어요", "no"] };
const imgOk = (v) => typeof v === "string" && /^\/?img\/kitchen-references\/[\w-]+\.(png|jpe?g|webp)$/.test(v) ? `/${v.replace(/^\//, "")}` : null;

const partLine = (x) => {
  const [tl, tc] = TAG[x.status] || TAG.check;
  const what = x.space === "kitchen"
    ? (x.status === "blocked" ? "" : `${x.layout_ko}${x.apps?.length ? ` · ${x.apps.map((a) => a.name.replace(/^LG\s*/, "")).join(", ")}` : ""}`)
    : (x.status === "blocked" ? "" : x.label || "");
  return `<li class="dz-part"><b>${SPACE_KO[x.space] || x.space}</b> ${esc(what)} <span class="kit-tag ${tc}">${tl}</span>
    ${x.status === "blocked" && x.reasons?.length ? `<small class="no">${esc(x.reasons[0])}</small>` : ""}</li>`;
};

const priceLine = (pr) => {
  if (!pr) return "";
  const head = `<span>주방 가전 합계</span><b>${won(pr.total_krw || 0)}</b>`;
  const note = pr.budget_krw ? (pr.within_budget ? `예산 ${won(pr.budget_krw)} 안` : `예산 ${won(pr.budget_krw)}을 넘어요`) : "";
  return `<div class="kit-price">${head}</div>${note ? `<p class="kit-note${pr.within_budget === false ? " no" : ""}">${note}</p>` : ""}`;
};

/** 설계안 카드들. design = 서버 /assist 의 design, message = 하우니 말 */
export function designHtml(design, message) {
  const plans = design.plans || [];
  return `${message ? `<p>${esc(message)}</p>` : ""}
    ${design.known?.text ? `<p class="kit-known">${esc(design.known.text)} <button type="button" class="link" data-edit-home>바꾸기</button></p>` : ""}
    ${design.basis?.line && !(message || "").includes(design.basis.line) ? `<p class="kit-note dz-basis">${esc(design.basis.line)}</p>` : ""}
    ${plans.map((p, i) => {
      const img = imgOk(p.reference?.image), ref = p.reference?.title || "";
      const title = !ref ? p.style_label : ref.startsWith(p.style_label) ? ref : `${p.style_label} · ${ref}`; // '화이트 · 화이트 …'가 되지 않게
      return `<section class="kit-case dz-plan" data-plan="${esc(p.plan_id)}">
        <header><span class="kit-rank">${i + 1}</span><b>${esc(title)}</b></header>
        ${img ? `<img class="dz-ref" src="${esc(img)}" alt="참고 사진: ${esc(p.reference.title || p.style_label)}" loading="lazy">` : ""}
        <ul class="kit-why dz-parts">${(p.parts || []).map(partLine).join("")}
          ${p.dining ? `<li class="dz-part"><b>식탁</b> ${p.dining.seats}인 ${p.dining.width_mm} mm</li>` : ""}</ul>
        <p class="kit-note">반영한 점</p>
        <ul class="kit-why">${(p.points || []).map((t) => `<li class="dz-point">${esc(t)}</li>`).join("")}</ul>
        ${p.left_out?.length ? `<details class="kit-more"><summary>넣지 못한 것 ${p.left_out.length}</summary>
          <ul class="kit-why">${p.left_out.map((t) => `<li>${esc(t)}</li>`).join("")}</ul></details>` : ""}
        ${p.notes?.length ? `<p class="kit-note dz-notes">${p.notes.map(esc).join(" · ")}</p>` : ""}
        ${priceLine(p.price)}
        ${p.can_apply ? `<div class="kit-acts"><button type="button" class="primary small" data-pv="${esc(p.plan_id)}">미리 보기</button></div>` : ""}
      </section>`;
    }).join("")}`;
}

/** 지금 것 고치기: 바뀌는 것 목록 + 세 버튼. pick이면 하나씩 고르는 체크 칸 */
export function editHtml(edit, pick = false) {
  const rows = (edit.changes || []).map((c, i) => `<li>${pick ? `<label><input type="checkbox" data-op="${i}" checked> ${esc(c.label)}</label>` : esc(c.label)}</li>`).join("");
  return `<p>${esc(edit.message || "")}</p>
    ${edit.changes?.length ? `<ul class="kit-why dz-changes">${rows}</ul>` : ""}
    ${edit.note ? `<p class="kit-note">${esc(edit.note)}</p>` : ""}
    ${edit.changes?.length ? `<div class="kit-acts"><button type="button" class="primary small" data-edit-go>${pick ? "고른 것만 바꾸기" : "이대로 바꾸기"}</button>
      ${pick ? "" : `<button type="button" class="ghost small" data-edit-pick>하나씩 고르기</button>`}
      <button type="button" class="ghost small" data-edit-no>취소</button></div>` : ""}`;
}

/**
 * ctx: { pid, api(path, opt), say(cls, html), toast(msg, bad), preview(scene_state), restore(), applied(resp),
 *        openRun(start), closeBot(), openBot(), bar, remember(step), undo(), editHome(), confirm(msg) → Promise<bool> }
 */
export function designFlow(ctx) {
  let pv = null; // 지금 미리 보는 설계안 {plan_id}
  const call = (path, method = "GET", body) => ctx.api(`/api/projects/${ctx.pid}${path}`,
    method === "GET" ? {} : { method, body: JSON.stringify(body ?? {}) });
  const bar = ctx.bar;
  const endPreview = () => { pv = null; bar.hidden = true; bar.innerHTML = ""; ctx.restore(); };

  const afterApply = (resp, msg) => {
    const runs = resp.scene_state?.cab_runs || [];
    const run = runs.find((r) => r.room !== "living" && r.by_hauni) || runs.find((r) => r.by_hauni) || runs[0];
    const m = ctx.say("hb", `<p>${esc(msg)} 마음에 안 들면 되돌리기 한 번으로 모두 적용 전으로 돌아가요.</p>
      <div class="chips">${run ? `<button type="button" class="chip" data-edit>장 고쳐 보기</button>` : ""}<button type="button" class="chip" data-undo>되돌리기</button></div>`);
    m.querySelector("[data-edit]")?.addEventListener("click", () => { ctx.closeBot(); ctx.openRun({ run }); });
    // 되돌리기는 맨 마지막 변경에만 한 번: 예전 말풍선의 버튼은 끈다 (누르면 그 뒤 변경까지 되돌아가게 되므로)
    m.parentElement?.querySelectorAll("[data-undo]").forEach((b) => { if (!m.contains(b)) b.disabled = true; });
    const undo = m.querySelector("[data-undo]");
    undo.addEventListener("click", () => { undo.disabled = true; undo.textContent = "되돌렸어요"; ctx.undo?.(); });
  };

  const apply = async (btn) => {
    btn.disabled = true; btn.textContent = "적용하는 중…";
    const planId = pv.plan_id; // 묻는 사이 미리 보기가 닫혀도 고른 안 그대로
    const go = (confirm) => call(`/design/plans/${planId}/apply`, "POST", { confirm });
    try {
      let resp;
      try { resp = await go(false); } catch (e) {
        if (e.status !== 409) throw e;
        if (!(await ctx.confirm(e.message))) { btn.disabled = false; btn.textContent = "이 안 적용"; return; }  // 직접 놓은 장이 바뀌면 먼저 묻는다
        resp = await go(true);
      }
      pv = null; bar.hidden = true; bar.innerHTML = "";
      await ctx.applied(resp);
      ctx.remember?.({ kind: "asmUndo" }); // 장·가전·철거·벽지·바닥을 한 번에 되돌린다
      afterApply(resp, `${resp.design?.plan?.style_label || ""} 안을 적용했어요. 이제 장과 가전을 하나씩 고칠 수 있어요.`);
    } catch (e) { btn.disabled = false; btn.textContent = "이 안 적용"; ctx.toast(e.message || "적용하지 못했어요", true); }
  };

  const preview = async (planId) => {
    const r = await call(`/design/plans/${planId}/preview`, "POST");
    pv = { plan_id: r.plan.plan_id };
    ctx.preview(r.scene_state);
    ctx.closeBot();
    bar.hidden = false;
    const warn = r.direct_cabinets ? `직접 놓은 장 ${r.direct_cabinets}개가 바뀌어요` : "";
    bar.innerHTML = `<div class="kit-bar-t"><b>미리 보는 중 · ${esc(r.plan.style_label)}</b>
        ${(r.notes || []).map((t) => `<small>${esc(t)}</small>`).join("")}${warn ? `<small class="no">${esc(warn)}</small>` : ""}</div>
      <div class="kit-bar-a"><button class="primary small" data-apply>이 안 적용</button><button class="ghost small" data-back>그만 보기</button></div>`;
    bar.querySelector("[data-back]").onclick = () => { endPreview(); ctx.openBot(); };
    bar.querySelector("[data-apply]").onclick = (e) => apply(e.currentTarget);
  };

  const busy = async (btn, f) => {
    btn.disabled = true;
    try { await f(); } catch (e) { ctx.toast(e.message || "잠시 뒤 다시 눌러 주세요", true); } finally { btn.disabled = false; }
  };

  // ---- 지금 것 고치기 (P0-5): 바뀌는 것 목록 + 3D 미리 보기, 한 번에 되돌리기 ----
  const showEdit = (box, d) => {
    const edit = d.edit;
    let pick = false;
    const render = () => {
      box.innerHTML = editHtml(edit, pick);
      box.querySelector("[data-edit-pick]")?.addEventListener("click", () => { pick = true; render(); });
      box.querySelector("[data-edit-no]")?.addEventListener("click", () => { ctx.restore(); box.insertAdjacentHTML("beforeend", `<p class="kit-note">바꾸지 않았어요.</p>`); box.querySelector(".kit-acts")?.remove(); });
      box.querySelector("[data-edit-go]")?.addEventListener("click", (e) => busy(e.currentTarget, async () => {
        const ops = pick ? [...box.querySelectorAll("[data-op]")].filter((x) => x.checked).map((x) => +x.dataset.op) : null;
        const resp = await call("/design/edit/apply", "POST", { edit_id: edit.edit_id, ops });
        await ctx.applied(resp);
        ctx.remember?.({ kind: "asmUndo" });
        box.querySelector(".kit-acts")?.remove();
        afterApply(resp, resp.edit?.message || "바꿨어요.");
      }));
    };
    render();
    if (edit.scene_state) ctx.preview(edit.scene_state);
  };

  return {
    /** /assist 의 design 응답을 말풍선 box에 그린다 */
    show(box, d) {
      box.classList.add("kit");
      box.innerHTML = designHtml(d.design, d.message);
      box.querySelector("[data-edit-home]")?.addEventListener("click", () => ctx.editHome?.());
      box.querySelectorAll("[data-pv]").forEach((b) => (b.onclick = () => busy(b, () => preview(b.dataset.pv))));
    },
    edit(box, d) { box.classList.add("kit"); showEdit(box, d); },
    previewing: () => !!pv,
    cancel: () => { if (pv) endPreview(); },
  };
}
