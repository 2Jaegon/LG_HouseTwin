// 함께 보는 기준본 화면 넷 (설계: docs/superpowers/specs/2026-12-19-handover-design.md)
// - rolePage(token): 업체가 여는 #/s/<token>. 로그인 없이 자기 몫만 보고 확인을 남긴다. 휴대폰 먼저
// - openHandover(pid): 고객 '함께 보기' 창. 기사에게 바로·설계는 코드·링크로 보내기·끊기, 확인 현황, 집 정보
// - receivedHomes(el): 설계·기사 계정의 받은 집 목록과 내 코드
// - handoverPanel(el, pid): 기사 화면에서 읽기만
import { $app, LABEL, api, cleanup, currentUser, esc, guard, mm, post, put, toast } from "./core.js";
import { placedSvg, planView } from "./plan.js";
import { withZoneNames } from "./wallnames.js";
import { ELEVATOR, JOURNEY, STATE, codeText, drafts, follow, groupItems, inboxHtml, remaining, roleTabs, typingIn, verDate } from "./handover.js";

const st = (s) => `<span class="ho-st s-${STATE[s]?.[0] ?? "unk"}">${esc(STATE[s]?.[1] ?? s)}</span>`;
const AX = [["w_mm", "폭"], ["h_mm", "높이"], ["d_mm", "깊이"]];
const valuesText = (v) => (v ? AX.filter(([k]) => v[k] != null).map(([k, t]) => `${t} ${mm(v[k])}`).join(", ") + " mm" : "");
const linkUrl = (hash) => `${location.origin}${location.pathname}${hash}`;

// ---------- 업체 화면 ----------
const FAIL = { 410: "고객이 이 링크를 끊었어요. 새 링크를 고객에게 받아 주세요.", 404: "없는 링크예요. 받은 주소를 다시 확인해 주세요." };

export async function rolePage(token) {
  document.body.dataset.route = "s";
  // 이 안에만 그린다: 늦게 온 답이, 떠난 뒤 열린 다른 화면을 덮지 않는다
  const page = document.createElement("section");
  page.className = "ho-page";
  page.innerHTML = `<p class="muted">불러오는 중…</p>`;
  $app.replaceChildren(page);
  const t = encodeURIComponent(token), load = () => api(`/api/handover/${t}`);
  let v, seq = 0, closed = false, stop = () => {}; // seq: 화면을 바꿀 때마다 하나씩. 그 전에 물어 둔 답은 버린다
  const close = (why) => { seq += 1; closed = true; stop(); page.innerHTML = `<p class="ho-empty">${esc(why)}</p>`; };
  try { v = await load(); }
  catch (e) { close(FAIL[e.status] || e.message); return; }
  if (!page.isConnected) return;
  let tab = "todo";
  const openIssues = new Set(), redraw = drafts(), typing = typingIn(page);
  // 쓰기 시작할 때 보던 sig. 쓰는 사이 화면이 새 기준본으로 바뀌어도, 예전 자리에서 잰 값이 새 자리 값으로 들어가지 않는다
  const began = new Map(), sigOf = (id) => v.items.find((x) => x.id === id)?.sig;
  page.addEventListener("input", (e) => { const id = e.target.form?.dataset.id; if (id && !began.has(id)) began.set(id, sigOf(id)); });

  const head = () => `
    <header class="ho-title" aria-label="기준본">
      <div><span>집</span><b>${esc(v.project_name)}</b></div>
      <div><span>역할</span><b>${esc(v.role_name)}</b></div>
      <div><span>기준본</span><b class="ho-ver">v${v.version.n}</b></div>
      <div><span>고정한 날</span><b>${esc(verDate(v.version.at))}</b></div>
    </header>
    ${v.changes.length ? `<section class="ho-changes" aria-label="바뀐 것"><h2>v${v.version.n - 1}에서 바뀐 것</h2>
      <ul>${v.changes.map((c) => `<li>${esc(c.label)}</li>`).join("")}</ul></section>` : ""}`;

  const row = (x) => {
    const a = x.answer, measure = x.kind === "measure";
    const now = measure ? v.products.find((p) => p.placement_id === x.placement_id) : null;
    return `<li class="ho-row" data-id="${esc(x.id)}">
      <div class="ho-line"><span class="ho-label">${esc(x.label)}</span>${st(x.state)}</div>
      ${measure && now?.wall_len_cm ? `<p class="ho-sub">붙은 벽 ${mm(now.wall_len_cm * 10)} mm${now.site ? `, 지금 잰 값 ${esc(valuesText(now.site))}` : ""}</p>` : ""}
      ${a?.note || a?.values ? `<p class="ho-sub">보낸 것: ${esc([valuesText(a.values), a.note].filter(Boolean).join(", "))}</p>` : ""}
      ${began.has(x.id) && began.get(x.id) !== x.sig ? `<p class="ho-sub ho-moved">쓰는 사이 이 항목의 숫자가 바뀌었어요. 다시 보고 보내 주세요.</p>` : ""}
      <form class="ho-act" data-id="${esc(x.id)}" data-draft="${esc(x.id)}">
        ${measure ? `<div class="ho-mm">${AX.filter(([k]) => (x.axes || AX.map(([a]) => a)).includes(k)).map(([k, t]) => `<label>${t}<input name="${k}" inputmode="numeric" pattern="[0-9]*" maxlength="5" value="${a?.values?.[k] ?? ""}"></label>`).join("")}<span>mm</span></div>` : ""}
        <div class="ho-btns"><button class="primary" name="go" value="ok">${measure ? "잰 값 보내기" : "확인했어요"}</button>
          <button type="button" class="ghost" data-issue>문제 있어요</button></div>
        <div class="ho-issue"${openIssues.has(x.id) ? "" : " hidden"}><label>무엇이 문제인가요<textarea name="note" maxlength="300" rows="3">${esc(a?.note ?? "")}</textarea></label>
          <button class="primary" name="go" value="issue">문제 보내기</button></div>
      </form></li>`;
  };

  const todo = () => {
    const left = remaining(v.items);
    if (!v.items.length) return `<p class="ho-empty">이 기준본에서 ${esc(v.role_name)}이 확인할 것은 없어요.</p>`;
    return (left ? "" : `<p class="ho-count" aria-live="polite">모두 봤어요</p>`) +
      groupItems(v.items, v.products).map((g) => `<section class="ho-group"><h3>${esc(g.title)}</h3><ul>${g.items.map(row).join("")}</ul></section>`).join("");
  };

  const plan = () => `<svg class="plan ho-plan" id="hoPlan" aria-label="기준본 평면도"></svg>
    ${v.pins?.length ? `<ul class="ho-legend"><li><i class="k-power"></i>콘센트</li><li><i class="k-water"></i>급수</li><li><i class="k-drain"></i>배수</li></ul>` : ""}`;

  const productsTab = () => `<ul class="ho-list">${v.products.map((p) => `<li><b>${esc(p.name)}</b>
    <span>${esc(p.sku)}</span><span>자리 판정 ${esc(LABEL[p.verdict] || "판정 불가")}</span>
    ${p.wall_len_cm ? `<span>붙은 벽 ${mm(p.wall_len_cm * 10)} mm</span>` : ""}${p.in_cab ? "<span>장 안</span>" : ""}
    ${p.site ? `<span>잰 값 ${esc(valuesText(p.site))}</span>` : ""}</li>`).join("")}</ul>`;

  const homeTab = () => homeFacts(v.profile, v.contact);

  const draw = () => {
    const tabs = roleTabs(v);
    if (!tabs.some(([k]) => k === tab)) tab = "todo";
    page.innerHTML = `${head()}
      <div class="ho-tabs" role="tablist">${tabs.map(([k, t]) => `<button type="button" role="tab" data-tab="${k}" aria-selected="${k === tab}">${t}${k === "todo" && remaining(v.items) ? ` <small>${remaining(v.items)}</small>` : ""}</button>`).join("")}</div>
      <div class="ho-panel" role="tabpanel">${{ todo, plan, products: productsTab, home: homeTab }[tab]()}</div>`;
    page.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => { tab = b.dataset.tab; render(); }));
    if (tab === "plan") drawPlan(page.querySelector("#hoPlan"), v);
    page.querySelectorAll("[data-issue]").forEach((b) => (b.onclick = () => {
      const f = b.closest("form"); openIssues.add(f.dataset.id);
      const box = f.querySelector(".ho-issue"); box.hidden = false; box.querySelector("textarea").focus();
    }));
    page.querySelectorAll("form.ho-act").forEach((f) => (f.onsubmit = guard(async (e) => {
      e.preventDefault();
      const status = e.submitter?.value === "issue" ? "issue" : "ok", fd = new FormData(f);
      const values = {};
      for (const [k] of AX) { const n = String(fd.get(k) ?? "").replace(/[^\d]/g, ""); if (n) values[k] = Number(n); }
      const note = String(fd.get("note") ?? "").trim();
      if (status === "issue" && !note) { toast("무엇이 문제인지 적어 주세요", true); return; }
      const body = { item_id: f.dataset.id, status, values: Object.keys(values).length ? values : null, note: note || null, sig: began.get(f.dataset.id) ?? sigOf(f.dataset.id) };
      let r;
      try { r = await post(`/api/handover/${t}/answers`, body); }
      catch (ex) {
        if (FAIL[ex.status]) { close(FAIL[ex.status]); return; }
        if (ex.status === 409) { began.delete(f.dataset.id); show(await load()); } // 보던 숫자가 바뀌었다: 새 기준본을 보여 주고 다시 묻는다
        throw ex;
      }
      openIssues.delete(r.id); began.delete(r.id);
      toast(status === "ok" ? "보냈어요" : "문제를 보냈어요");
      show({ ...v, items: v.items.map((x) => (x.id === r.id ? { ...x, state: r.state, answer: r.answer } : x)) }, `${r.id}/`);
      page.querySelector(`.ho-row[data-id="${CSS.escape(r.id)}"]`)?.scrollIntoView({ block: "nearest" });
    })));
  };
  const render = (sent) => redraw(page, draw, sent);
  const show = (next, sent) => { if (closed) return; seq += 1; v = next; render(sent); };
  render();
  // 고객이 새 기준본을 보내면 새로고침 없이 바뀐다
  stop = follow({ ask: async () => (await api(`/api/handover/${t}/rev`)).rev, rev: () => v.rev, busy: typing,
    onNew: async () => {
      const k = seq, n = v.version.n, next = await load();
      if (k !== seq || typing() || !page.isConnected) return;
      show(next);
      if (v.version.n !== n) toast(`고객이 새 기준본 v${v.version.n}을 보냈어요`);
    },
    // 웹이 서버보다 먼저 배포되면 rev 주소만 없을 수 있다: 링크가 정말 닫혔는지 본 주소로 한 번 더 본다
    onFail: async (e) => { if (FAIL[e.status]) await load().catch((x) => { if (FAIL[x.status]) close(FAIL[x.status]); }); } });
  cleanup.push(stop);
}

/** 설계·기사 계정의 '받은 집'. 고객이 보내면 바로 뜬다 */
export function receivedHomes(el) {
  let box = null, next;
  const tech = currentUser()?.role === "technician"; // 기사는 고객이 코드 없이 바로 보낸다. 맡기·보기는 기사 화면 받은 집 탭에서
  const draw = () => {
    if (tech) {
      el.innerHTML = `<p class="ho-code"><span>받은 집 ${box.items.length}</span><a class="btn small primary" href="#/t?tab=sent">기사 화면에서 보기</a></p>`;
      return;
    }
    el.innerHTML = `<div class="ho-code"><span>내 코드</span><b>${esc(codeText(box.code))}</b><button type="button" class="ghost small">복사</button></div>${inboxHtml(box.items, esc)}`;
    el.querySelector("button").onclick = () => navigator.clipboard.writeText(box.code).then(() => toast("코드를 복사했어요"), () => toast(box.code));
  };
  cleanup.push(follow({ now: true, ask: async () => JSON.stringify(next = await api("/api/me/handovers")), rev: () => JSON.stringify(box),
    onNew: () => { if (next.items.length > box?.items.length) toast("새 집을 받았어요"); box = next; draw(); },
    onFail: (e) => { if (!box) el.innerHTML = `<p class="muted">${esc(e.message)}</p>`; } }));
}

function drawPlan(svg, v) {
  const room = withZoneNames(v.room, v.zones);
  const box = svg.getBoundingClientRect();
  const pv = planView(svg, room, { zones: v.zones, size: box.width && box.height ? [box.width, box.height] : undefined });
  const prods = v.products.map((p) => placedSvg({ placement_id: p.placement_id, sku: p.sku, verdict: p.verdict, size_m: p.size_m || [0.6, 0.8, 0.6],
    center_xz: p.center_cm.map((c) => c / 100), yaw_rad: (p.yaw_deg * Math.PI) / 180 }, pv.sw)).join("");
  const pins = (v.pins || []).filter((q) => q.at_cm).map((q) => `<circle class="ho-pin k-${esc(q.kind)}" cx="${q.at_cm[0] / 100}" cy="${q.at_cm[1] / 100}" r="${pv.sw(6)}" style="stroke-width:${pv.sw(1.5)}px"/>`).join("");
  pv.layer.insertAdjacentHTML("beforeend", prods + pins);
}

function homeFacts(profile = {}, contact = null) {
  const rows = [];
  if (profile.journey) rows.push(["여정", JOURNEY[profile.journey]]);
  if (profile.move_date) rows.push(["이사일", profile.move_date]);
  if (profile.work_from || profile.work_to) rows.push(["공사 기간", `${profile.work_from || "?"} ~ ${profile.work_to || "?"}`]);
  const a = profile.access;
  if (a?.elevator) rows.push(["반입", ELEVATOR[a.elevator]]);
  if (a?.door_mm) rows.push(["현관 문 폭", `${mm(a.door_mm)} mm`]);
  if (a?.note) rows.push(["반입 메모", a.note]);
  const c = profile.cabinet;
  if (c?.base_w_mm) rows.push(["하부장 폭", `${mm(c.base_w_mm)} mm`]);
  if (c?.plinth_h_mm) rows.push(["걸레받이 높이", `${mm(c.plinth_h_mm)} mm`]);
  if (c?.plinth_material) rows.push(["걸레받이 재질", c.plinth_material]);
  if (c?.top_material) rows.push(["상판 재질", c.top_material]);
  if (c?.gas_oven != null) rows.push(["빌트인 가스오븐", c.gas_oven ? "있음" : "없음"]);
  if (profile.drain_h_mm != null) rows.push(["세탁실 배수구 높이", `${mm(profile.drain_h_mm)} mm`]);
  if (contact?.name) rows.push(["고객", contact.name]);
  if (contact?.phone) rows.push(["전화", contact.phone]);
  if (contact?.address) rows.push(["주소", contact.address]);
  if (!rows.length) return `<p class="ho-empty">고객이 아직 집 정보를 넣지 않았어요.</p>`;
  return `<dl class="ho-facts">${rows.map(([k, x]) => `<dt>${esc(k)}</dt><dd>${esc(x)}</dd>`).join("")}</dl>`;
}

// ---------- 고객 '함께 보기' 창 ----------
const ORDER = { issue: 0, recheck: 1, ok: 2, gone: 3 };

export async function openHandover(pid, onChange = () => {}) {
  if (document.querySelector(".mv.ho")) return;
  let v = await api(`/api/projects/${pid}/handover`), tab = "send";
  const root = document.createElement("div");
  root.className = "mv ho";
  root.setAttribute("role", "dialog");
  root.setAttribute("aria-modal", "true");
  root.setAttribute("aria-label", "함께 보기");
  document.body.appendChild(root);
  const close = () => { stop(); root.remove(); document.removeEventListener("keydown", onKey); };
  const onKey = (e) => { if (e.key === "Escape") close(); };
  document.addEventListener("keydown", onKey);
  const redraw = drafts(), typing = typingIn(root), load = () => api(`/api/projects/${pid}/handover`);
  let seq = 0; // 화면을 바꿀 때마다 하나씩. 그 전에 물어 둔 답은 버린다 (끊은 링크가 되살아나 보이지 않게)
  const show = (next, sent) => { seq += 1; v = next; redraw(root, draw, sent); };
  const reload = async (sent) => show(await load(), sent);
  // 업체가 답을 보내면 새로고침 없이 보인다
  const stop = follow({ ask: async () => (await api(`/api/projects/${pid}/handover/rev`)).rev, rev: () => v.rev, busy: typing,
    onNew: async () => {
      const k = seq, next = await load();
      if (k !== seq || typing()) return;
      const y = root.querySelector(".ho-body").scrollTop;
      show(next);
      root.querySelector(".ho-body").scrollTop = y;
    } });
  cleanup.push(stop);

  const verLine = () => {
    if (!v.version) return `<p class="ho-ver-line">아직 보낸 기준본이 없어요. 보내면 지금 집이 v1이 돼요.</p>`;
    return `<div class="ho-ver-line"><span>보낸 기준본 <b>v${v.version.n}</b> (${esc(verDate(v.version.at))})</span>
      ${v.drift.length ? `<details><summary>그 뒤 바뀐 것 ${v.drift.length}개</summary><ul>${v.drift.map((c) => `<li>${esc(c.label)}</li>`).join("")}</ul></details>
        <button type="button" class="primary small" id="hoFreeze">새 기준본 보내기</button>` : `<span class="muted">그 뒤 바뀐 것 없음</span>`}</div>`;
  };

  const roleRow = (r) => {
    const c = r.counts, total = c.open + c.ok + c.issue + c.recheck;
    const tally = r.link ? [`확인 ${c.ok}/${total}`, c.issue ? `문제 ${c.issue}` : "", c.recheck ? `다시 확인 ${c.recheck}` : ""].filter(Boolean).join(", ") : "";
    // 기사는 코드 없이 바로 (이 집 기사, 없으면 기사 모두가 보고 먼저 맡은 기사). 설계는 받는 사람 코드로 (지예 12-22)
    const byCode = r.role === "installer" ? `<div class="ho-btns"><button type="button" class="primary small" data-direct="${r.role}">기사에게 보내기</button></div>` : `<form class="ho-btns" data-send="${r.role}"><input name="code" aria-label="${esc(r.name)} 받는 사람 코드" placeholder="받는 사람 코드" maxlength="10" autocomplete="off" autocapitalize="characters" spellcheck="false"><button class="primary small">보내기</button></form>`;
    return `<li class="ho-role" data-role="${r.role}" data-draft="${r.role}"><div class="ho-line"><b>${esc(r.name)}</b>${r.link?.to ? `<span>${esc(r.link.to)}님</span>` : ""}${tally ? `<span class="ho-tally">${esc(tally)}</span>` : ""}</div>
      ${r.link?.to ? "" : byCode}
      ${r.link ? `<div class="ho-btns"><button type="button" class="ghost small" data-copy="${esc(r.link.url_hash)}">링크 복사</button>
          <button type="button" class="ghost small" data-cut="${esc(r.link.lid)}">끊기</button>
          <span class="muted">${r.link.with_contact ? "연락처 보임" : "연락처 숨김"}</span></div>`
        : `<div class="ho-btns"><button type="button" class="ghost small" data-make="${r.role}">링크 만들기</button>
          <label class="ho-check"><input type="checkbox" name="contact" data-contact="${r.role}"${r.role === "installer" ? " checked" : ""}>연락처 보여 주기</label></div>`}</li>`;
  };

  const send = () => `<div class="ho-seg" role="group" aria-label="이 집에서 하는 일">${Object.entries(JOURNEY).map(([k, t]) => `<button type="button" data-journey="${k}" aria-pressed="${v.journey === k}">${t}</button>`).join("")}</div>
      <ul class="ho-roles">${v.roles.map(roleRow).join("")}</ul>`;

  const status = () => {
    const got = v.items.flatMap((i) => i.answers.map((a) => ({ i, a }))).sort((x, y) => (ORDER[x.a.state] ?? 9) - (ORDER[y.a.state] ?? 9));
    if (!got.length) return `<p class="ho-empty">아직 받은 확인이 없어요. 받은 사람이 확인하면 여기 모여요.</p>`;
    const name = Object.fromEntries((v.products || []).map((p) => [p.placement_id, p.name]));
    return `<ul class="ho-list">${got.map(({ i, a }) => `<li class="ho-got"><div class="ho-line"><b>${esc(name[i.placement_id] ? `${name[i.placement_id]} ${i.label}` : i.label)}</b>${st(a.state)}</div>
      <p class="ho-sub">${esc(a.role_name)}, v${a.n}${a.revoked ? ", 끊은 링크" : ""}</p>
      ${a.values ? `<p class="ho-sub">잰 값 ${esc(valuesText(a.values))}</p>` : ""}${a.note ? `<p class="ho-sub">${esc(a.note)}</p>` : ""}
      ${a.values && !a.applied_at && a.state !== "gone" ? `<button type="button" class="primary small" data-apply="${esc(a.aid)}">이 값으로 맞추기</button>` : a.applied_at ? `<p class="ho-sub">집에 넣었어요</p>` : ""}</li>`).join("")}</ul>`;
  };

  const info = () => {
    const p = v.profile || {}, a = p.access || {}, c = p.cabinet || {}, k = p.contact || {}, j = p.journey;
    const val = (x) => (x == null ? "" : esc(x));
    const num = (n, label, x) => `<label>${label}<input name="${n}" inputmode="numeric" pattern="[0-9]*" maxlength="5" value="${val(x)}"></label>`;
    const date = (n, label) => `<label>${label}<input type="date" name="${n}" value="${val(p[n])}"></label>`;
    return `<form class="ho-form" id="hoInfo" data-draft="info">
      <fieldset><legend>일정</legend>${j !== "remodel" ? date("move_date", "이사일") : ""}${j && j !== "remodel" ? "" : date("work_from", "공사 시작일") + date("work_to", "공사 끝나는 날")}</fieldset>
      <fieldset><legend>반입 경로</legend><label>올리는 방법<select name="elevator"><option value="">모름</option>${Object.entries(ELEVATOR).map(([x, t]) => `<option value="${x}"${a.elevator === x ? " selected" : ""}>${t}</option>`).join("")}</select></label>
        ${num("door_mm", "현관 문 폭 (mm)", a.door_mm)}<label>메모<input name="access_note" maxlength="200" value="${val(a.note)}"></label></fieldset>
      <fieldset><legend>기존 장</legend>${num("base_w_mm", "하부장 폭 (mm)", c.base_w_mm)}${num("plinth_h_mm", "걸레받이 높이 (mm)", c.plinth_h_mm)}
        <label>걸레받이 재질<input name="plinth_material" maxlength="40" value="${val(c.plinth_material)}"></label>
        <label>상판 재질<input name="top_material" maxlength="40" value="${val(c.top_material)}"></label>
        <label>빌트인 가스오븐<select name="gas_oven"><option value="">모름</option><option value="1"${c.gas_oven === true ? " selected" : ""}>있음</option><option value="0"${c.gas_oven === false ? " selected" : ""}>없음</option></select></label></fieldset>
      <fieldset><legend>설비</legend>${num("drain_h_mm", "세탁실 배수구 높이 (mm)", p.drain_h_mm)}</fieldset>
      <fieldset><legend>연락처</legend><label>이름<input name="name" maxlength="50" autocomplete="name" value="${val(k.name)}"></label>
        <label>전화<input name="phone" maxlength="50" inputmode="tel" autocomplete="tel" value="${val(k.phone)}"></label>
        <label>주소<input name="address" maxlength="200" autocomplete="street-address" value="${val(k.address)}"></label></fieldset>
      <button class="primary">집 정보 저장</button></form>`;
  };

  const draw = () => {
    const tabs = [["send", "보낼 사람"], ["status", "확인 현황"], ["info", "집 정보"]];
    const issues = v.items.filter((i) => i.answers.some((a) => a.state === "issue")).length;
    root.innerHTML = `<header class="mv-head"><b>함께 보기</b>
        <div class="mv-tabs" role="tablist">${tabs.map(([k, t]) => `<button type="button" role="tab" data-tab="${k}" aria-selected="${k === tab}">${t}${k === "status" && issues ? ` <small class="ho-dot">${issues}</small>` : ""}</button>`).join("")}</div>
        <button type="button" class="ghost small" id="hoClose">닫기</button></header>
      <div class="ho-body"><div class="ho-wrap">${verLine()}<div role="tabpanel">${{ send, status, info }[tab]()}</div></div></div>`;
    root.querySelector("#hoClose").onclick = close;
    root.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = guard(async () => { tab = b.dataset.tab; await reload(); }))); // 업체가 그사이 보낸 확인도 보이게
    const freeze = root.querySelector("#hoFreeze");
    if (freeze) freeze.onclick = guard(async () => { const r = await post(`/api/projects/${pid}/handover/versions`, {}); toast(`기준본 v${r.n}을 보냈어요`); await reload(); });
    root.querySelectorAll("[data-journey]").forEach((b) => (b.onclick = guard(async () => {
      show(await put(`/api/projects/${pid}/handover/profile`, { ...v.profile, journey: v.journey === b.dataset.journey ? null : b.dataset.journey }));
    })));
    root.querySelectorAll("[data-make]").forEach((b) => (b.onclick = guard(async () => {
      const role = b.dataset.make, wc = root.querySelector(`[data-contact="${role}"]`)?.checked;
      const lk = await post(`/api/projects/${pid}/handover/links`, { role, with_contact: !!wc });
      await navigator.clipboard?.writeText(linkUrl(lk.url_hash)).catch(() => {});
      toast("링크를 만들고 복사했어요");
      await reload();
    })));
    root.querySelectorAll("[data-send]").forEach((f) => (f.onsubmit = guard(async (e) => {
      e.preventDefault();
      const role = f.dataset.send, code = f.elements.code.value.trim();
      if (!code) { toast("받는 사람 코드를 넣어 주세요", true); return; }
      const lk = await post(`/api/projects/${pid}/handover/links`, { role, code, with_contact: !!root.querySelector(`[data-contact="${role}"]`)?.checked });
      toast(`${lk.to}님에게 보냈어요`);
      await reload(`${role}/code`);
    })));
    root.querySelectorAll("[data-direct]").forEach((b) => (b.onclick = guard(async () => {
      const role = b.dataset.direct;
      const lk = await post(`/api/projects/${pid}/handover/links`, { role, direct: true, with_contact: !!root.querySelector(`[data-contact="${role}"]`)?.checked });
      toast(lk.to === "기사" ? "기사에게 보냈어요. 먼저 맡은 기사가 받아요" : `${lk.to}님에게 보냈어요`);
      await reload(`${role}/code`);
    })));
    root.querySelectorAll("[data-copy]").forEach((b) => (b.onclick = () =>
      navigator.clipboard.writeText(linkUrl(b.dataset.copy)).then(() => toast("링크를 복사했어요"), () => toast(linkUrl(b.dataset.copy)))));
    root.querySelectorAll("[data-cut]").forEach((b) => (b.onclick = guard(async () => { await api(`/api/projects/${pid}/handover/links/${b.dataset.cut}`, { method: "DELETE" }); toast("링크를 끊었어요"); await reload(); })));
    root.querySelectorAll("[data-apply]").forEach((b) => (b.onclick = guard(async () => {
      await post(`/api/projects/${pid}/handover/answers/${b.dataset.apply}/apply`, {}); toast("잰 값으로 집을 맞췄어요"); onChange(); await reload();
    })));
    const form = root.querySelector("#hoInfo");
    if (form) form.onsubmit = guard(async (e) => {
      e.preventDefault();
      const f = Object.fromEntries(new FormData(form)), n = (x) => (x === "" || x == null ? null : Number(String(x).replace(/[^\d]/g, "")));
      const s = (x) => (x ? String(x).trim() || null : null);
      const day = (k) => (k in f ? s(f[k]) : v.profile[k] ?? null); // 여정 때문에 숨긴 날짜 칸은 예전 값을 둔다
      const some = (o) => (Object.values(o).some((x) => x != null) ? o : null); // 빈 묶음은 보내지 않아야 업체 화면에 빈 '집 정보' 탭이 안 생긴다
      const body = { journey: v.journey, move_date: day("move_date"), work_from: day("work_from"), work_to: day("work_to"),
        access: some({ elevator: s(f.elevator), door_mm: n(f.door_mm), note: s(f.access_note) }),
        cabinet: some({ base_w_mm: n(f.base_w_mm), plinth_h_mm: n(f.plinth_h_mm), plinth_material: s(f.plinth_material), top_material: s(f.top_material),
          gas_oven: f.gas_oven === "" ? null : f.gas_oven === "1" }),
        drain_h_mm: n(f.drain_h_mm), contact: some({ name: s(f.name), phone: s(f.phone), address: s(f.address) }) };
      show(await put(`/api/projects/${pid}/handover/profile`, body), "info/"); toast("집 정보를 저장했어요");
    });
  };
  draw();
}

// ---------- 기사 화면: 읽기만 ----------
export async function handoverPanel(el, pid) {
  let v;
  try { v = await api(`/api/projects/${pid}/handover`); }
  catch { el.innerHTML = `<p class="muted">함께 보는 기준본을 못 불러왔어요.</p>`; return; }
  if (!v.version) { el.innerHTML = `<p class="muted">고객이 아직 기준본을 보내지 않았어요.</p>`; return; }
  const linked = v.roles.filter((r) => r.link);
  const issues = v.items.flatMap((i) => i.answers.filter((a) => a.state === "issue").map((a) => ({ i, a })));
  el.innerHTML = `<p class="ho-ver-line">기준본 <b>v${v.version.n}</b> (${esc(verDate(v.version.at))})${v.drift.length ? `, 그 뒤 바뀐 것 ${v.drift.length}개` : ""}</p>
    ${linked.length ? `<ul class="ho-list">${linked.map((r) => { const c = r.counts; return `<li><b>${esc(r.name)}</b><span>확인 ${c.ok}/${c.open + c.ok + c.issue + c.recheck}</span>${c.issue ? `<span>문제 ${c.issue}</span>` : ""}${c.recheck ? `<span>다시 확인 ${c.recheck}</span>` : ""}</li>`; }).join("")}</ul>` : ""}
    ${issues.length ? `<h3>문제 있어요</h3><ul class="ho-list">${issues.map(({ i, a }) => `<li>${st("issue")}<b>${esc(i.label)}</b><span>${esc(a.role_name)}</span>${a.note ? `<span>${esc(a.note)}</span>` : ""}</li>`).join("")}</ul>` : ""}`;
}

