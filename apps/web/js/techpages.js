// 기사 화면: #/t 목록(내 일정·새 신청·받은 집·스캔 올리기), #/t/<집> 한 집(집 보기·설치 확인·벽 실측·메모·기준본·도면)
// 지예 12-22: 한 화면에 몰지 말고 기능별로, 보이는 글은 숫자·판정만(설명은 title). ui-rules.md 13장
// 지예 12-22 둘째: 기사도 3D로 보고 판단하고, 요소마다 메모를 남겨 다음 작업 때 본다. 고객이 보내면 코드 없이 기사에게 바로 온다
// 탭은 칸을 모두 그려 두고 고른 칸만 보인다(panetabs). 고른 탭은 주소 ?tab=에 남기되 hashchange 없이(replaceState) 바꿔 3D를 다시 부르지 않는다
import { $app, cleanup, esc, api, apiUrl, toast, guard, currentUser, mm, OBJ, put } from "./core.js";
import { readLength } from "./measure.js";
import { VISIT_STATUS, scopeLabel, formatPreferred, formatVisitTime } from "./visit.js";
import { wirePaneTabs, paneAttr } from "./panetabs.js";
import { makeViewer } from "./viewer.js";
import { handoverPanel } from "./handoverview.js";
import { planView } from "./plan.js";
import { viewTurnDeg } from "./planmath.js";
import { withZoneNames, wallNames, wallLength } from "./wallnames.js";
import { homeMarks, PIN_KIND, PIN_STATUS } from "./homeinfo.js";
import { setCabinetKinds } from "./cabinet3d.js";
import { finishLook } from "./areas.js";
import { objectLooks } from "./furncolors.js";
import { mountDoors } from "./doors.js";
import { installCheck, wallTable, WALL_HEAD, floorplanBox, uploadFloorplan, PLAN_ACCEPT, BY } from "./pages.js";

const OPEN = ["requested", "assigned", "scheduled"], DONE = ["scanned", "designed", "installed"];
const when = (r) => String(r.visit_at || r.preferred_date || r.preferred_at || "");
const INSTALL_STATUS = { requested: { label: "접수", tone: "open" }, assigned: { label: "맡음", tone: "src" },
  scheduled: { label: "방문 예정", tone: "fit" }, installed: { label: "설치 완료", tone: "unknown" } };

/** 신청 목록을 기사 화면 탭별로 나눈다. 방문 스캔과 설치는 한 일정에 함께 (순수 함수, tests/web/techpages.test.mjs) */
export function techLists(reqs, me) {
  const uid = me?.user_id, isAdmin = me?.role === "admin";
  const live = reqs.filter((r) => r.status !== "canceled");
  const mine = live.filter((r) => OPEN.includes(r.status) && uid && r.technician_id === uid).sort((a, b) => when(a).localeCompare(when(b)));
  const done = live.filter((r) => DONE.includes(r.status) && r.project_id && (isAdmin || r.technician_id === uid)).sort((a, b) => when(b).localeCompare(when(a)));
  const free = live.filter((r) => OPEN.includes(r.status) && !r.technician_id).reverse();
  const visits = live.filter((r) => r.kind !== "install" && OPEN.includes(r.status));
  const pickable = isAdmin ? visits : [...mine, ...free].filter((r) => r.kind !== "install");
  return { mine, done, free, pickable };
}

export const HOME_TABS = ["visits", "new", "sent", "scan"];
/** 처음 열 탭: 주소의 tab, 신청 번호(rid)가 있으면 스캔, 아니면 할 일이 있는 첫 탭. sent: 받은 집 수 */
export function homeTab(lists, wanted, rid, sent = 0) {
  if (HOME_TABS.includes(wanted)) return wanted;
  if (rid) return "scan";
  if (lists.mine.length || lists.done.length) return "visits";
  if (lists.free.length) return "new";
  if (sent) return "sent";
  return "visits";
}

/** 일정 묶음 이름. today: "YYYY-MM-DD" (기사 PC 날짜) */
export function dayGroup(r, today) {
  const d = (r.visit_at || r.preferred_date || r.preferred_at || "").slice(0, 10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(d)) return "날짜 미정";
  if (d < today) return "지난 날";
  if (d === today) return "오늘";
  const t = new Date(`${today}T00:00:00`);
  t.setDate(t.getDate() + 1);
  const tomorrow = `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`;
  return d === tomorrow ? "내일" : "이후";
}
const DAY_ORDER = ["지난 날", "오늘", "내일", "이후", "날짜 미정"];

/** 메모를 요소마다 묶는다. 안 끝낸 메모가 있는 요소 먼저, 묶음 안에서는 안 끝낸 것 먼저·새것 먼저 */
export function groupNotes(notes) {
  const by = new Map();
  for (const n of notes) {
    const key = `${n.kind}:${n.id}`;
    if (!by.has(key)) by.set(key, { key, kind: n.kind, id: n.id, label: n.label, gone: n.gone, xz: n.xz, notes: [] });
    by.get(key).notes.push(n);
  }
  const out = [...by.values()];
  for (const g of out) {
    g.notes.sort((a, b) => (!!a.done_at - !!b.done_at) || String(b.at).localeCompare(String(a.at)));
    g.open = g.notes.filter((n) => !n.done_at).length;
  }
  return out.sort((a, b) => (!!b.open - !!a.open) || String(b.notes[0].at).localeCompare(String(a.notes[0].at)));
}

/** "12월 24일 (목) 오전 10:30" → ["12월 24일 (목)", "오전 10:30"] */
export function splitWhen(r) {
  const s = r.visit_at ? formatVisitTime(r.visit_at) : formatPreferred(r);
  const m = String(s || "").match(/^(\d+월 \d+일 \(.\)) (.+)$/);
  if (!m) return [s || "날짜 미정", ""];
  return [m[1], r.visit_at ? m[2] : `${m[2]} 희망`];
}

const query = () => new URLSearchParams(location.hash.split("?")[1] || "");
/** 고른 탭을 주소에 남긴다. 해시를 바꾸면 화면을 다시 그리니 history로만 */
function keepTab(k) {
  const [path] = location.hash.split("?"), q = query();
  q.set("tab", k);
  history.replaceState(history.state, "", `${location.pathname}${location.search}${path}?${q}`);
}
const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
const shortDate = (iso) => { const m = String(iso || "").match(/^\d{4}-(\d{2})-(\d{2})T(\d{2}):(\d{2})/); return m ? `${+m[1]}/${+m[2]} ${m[3]}:${m[4]}` : ""; };

/** 밑줄 탭 줄. tabs: [key, 이름, 숫자?, 설명(title)?, 숫자 색?] */
const tabBar = (label, tabs, cur) => `<div class="tech-tabs" role="tablist" aria-label="${esc(label)}">${tabs.map(([k, t, n, tip, tone]) =>
  `<button type="button" role="tab" data-pane-tab="${k}" class="${k === cur ? "on" : ""}" aria-selected="${k === cur}"${tip ? ` title="${esc(tip)}"` : ""}>${t}<span class="tab-n${tone ? ` ${tone}` : ""}" data-n="${k}">${n ?? ""}</span></button>`).join("")}</div>`;
const pickTab = (k) => document.querySelector(`[data-pane-tab="${k}"]`)?.click();
const telLink = (t) => `<a href="tel:${esc(String(t).replace(/[^\d+]/g, ""))}">${esc(t)}</a>`;
const mapLink = (addr) => (addr ? ` <a href="https://map.naver.com/p/search/${encodeURIComponent(addr)}" target="_blank" rel="noopener">지도</a>` : "");

// ---------- #/t 목록 ----------
export async function technicianHome() {
  const [reqs, sentBox, counts] = await Promise.all([api("/api/requests"), api("/api/me/handovers").catch(() => ({ items: [] })), api("/api/notes/counts").catch(() => ({}))]);
  const me = currentUser(), q = query();
  const ridParam = q.get("rid") || "";
  const L = techLists(reqs, me);
  const sent = sentBox.items || [];
  const isAdmin = me?.role === "admin";
  const cur = homeTab(L, q.get("tab"), ridParam, sent.length);
  const minDt = `${today()}T00:00`;

  const whenCol = (r) => { const [d, t] = splitWhen(r); return `<div class="job-when"><b>${esc(d)}</b>${t ? `<span${r.visit_at ? "" : ' class="wish"'}>${esc(t)}</span>` : ""}<small class="muted">${esc(r.request_id)}</small></div>`; };
  const isInstall = (r) => r.kind === "install";
  const tags = (r) => {
    const st = (isInstall(r) ? INSTALL_STATUS : VISIT_STATUS)[r.status], scope = scopeLabel(r.scope), s = r.summary || {}, n = counts[r.project_id];
    const bits = [`<span class="badge kind${isInstall(r) ? " inst" : ""}">${isInstall(r) ? "설치" : "스캔 방문"}</span>`,
      st && !DONE.includes(r.status) ? `<span class="badge ${st.tone}">${st.label}</span>` : "",
      scope ? `<span class="badge src">${esc(scope)}</span>` : "",
      isInstall(r) ? `<span class="badge src">제품 ${s.products ?? 0}</span>` : "",
      s.blocked ? `<span class="badge no_fit" title="고객이 놓은 자리에 안 들어가는 제품">안 들어감 ${s.blocked}</span>` : "",
      s.check ? `<span class="badge conditional" title="현장에서 확인할 것이 남은 제품">확인 필요 ${s.check}</span>` : "",
      n ? `<span class="badge note" title="이 집에 남긴 기사 메모 (안 끝낸 것)">메모 ${n}</span>` : ""];
    return `<p class="job-tags">${bits.join("")}</p>`;
  };
  const who = (r) => `<div class="job-who">
      <p class="job-name"><b>${esc(r.customer.name)}</b>${telLink(r.customer.contact)}</p>
      <p class="muted">${esc(r.address || "")}${mapLink(r.address)}</p>
      ${tags(r)}
      ${r.note ? `<p class="job-note">${esc(r.note)}</p>` : ""}
      ${r.report ? `<p class="job-note" title="설치 완료 보고">${esc(r.report.text || "보고 글 없음")} <small class="muted">${esc(r.report.by)} ${esc(shortDate(r.report.at))}</small></p>` : ""}</div>`;
  const timeCtl = (r) => `<label class="sr-only" for="at-${esc(r.request_id)}">방문 시간</label>
        <input type="datetime-local" id="at-${esc(r.request_id)}" min="${minDt}" value="${esc(r.visit_at || "")}">
        <button type="button" class="small${r.visit_at ? "" : " primary"}" data-at="${esc(r.request_id)}">${r.visit_at ? "시간 바꾸기" : "시간 확정"}</button>`;
  const house = (r, primary) => (r.project_id ? `<a class="btn small${primary ? " primary" : " ghost"}" href="#/t/${esc(r.project_id)}">집 보기</a>` : "");
  const mineAct = (r) => isInstall(r)
    ? `${timeCtl(r)}${house(r, !!r.visit_at)}
       <details class="job-finish"><summary class="btn small ghost">설치 완료</summary>
         <form data-finish="${esc(r.request_id)}"><label class="sr-only" for="rep-${esc(r.request_id)}">설치 보고</label>
           <textarea id="rep-${esc(r.request_id)}" name="report" rows="3" maxlength="1000" placeholder="한 일·남은 일"></textarea>
           <button class="small primary">완료 보고</button></form></details>`
    : `${timeCtl(r)}<button type="button" class="small${r.visit_at ? " primary" : " ghost"}" data-pick-rid="${esc(r.request_id)}" title="다녀와서 찍은 스캔을 이 신청으로 올려요">스캔 올리기</button>`;
  const row = (r, act, cls = "") => `<li class="job${cls}" data-rid="${esc(r.request_id)}">${whenCol(r)}${who(r)}<div class="job-act">${act}</div></li>`;
  const day = today();
  const groups = DAY_ORDER.map((g) => [g, L.mine.filter((r) => dayGroup(r, day) === g)]).filter(([, rs]) => rs.length);
  const mineHtml = groups.map(([g, rs]) => `<h2 class="job-group">${g} <span class="tab-n">${rs.length}</span></h2><ul class="jobs">${rs.map((r) => row(r, mineAct(r))).join("")}</ul>`).join("");
  const doneHtml = L.done.map((r) => row(r, house(r, false), " done")).join("");
  const freeHtml = L.free.map((r) => row(r, `${house(r, false)}${isAdmin ? "" : `<button type="button" class="small primary" data-take="${esc(r.request_id)}">내가 맡기</button>`}`)).join("");
  const sentRow = (x) => `<li class="job" data-token="${esc(x.token)}">
      <div class="job-when"><b>v${x.n}</b><span>${esc(shortDate(x.at))}</span><small class="muted">기준본</small></div>
      <div class="job-who"><p class="job-name"><b>${esc(x.project_name)}</b></p>
        <p class="job-tags">${x.open ? `<span class="badge open" title="기사 모두에게 왔어요. 먼저 맡은 기사가 받아요">기사 모두</span>` : `<span class="badge fit">내 집</span>`}
          <span class="badge src" title="확인할 것">남음 ${x.counts.open + x.counts.recheck}</span>${x.counts.issue ? `<span class="badge no_fit">문제 ${x.counts.issue}</span>` : ""}
          ${counts[x.project_id] ? `<span class="badge note">메모 ${counts[x.project_id]}</span>` : ""}</p></div>
      <div class="job-act">${x.open ? `<button type="button" class="small primary" data-take-ho="${esc(x.token)}">내가 맡기</button>`
        : `<a class="btn small primary" href="#/t/${esc(x.project_id)}">집 보기</a><a class="btn small ghost" href="${esc(x.url_hash)}" title="고객이 보낸 확인 목록에 답해요">확인 보내기</a>`}</div></li>`;
  const empty = (t, go) => `<p class="job-empty muted">${t}${go ? ` <button type="button" class="link" data-go="${go[0]}">${go[1]}</button>` : ""}</p>`;

  $app.innerHTML = `
    <div class="page-head tech-head"><div><h1>기사 화면</h1><p class="sub">${esc([me?.center, me?.name].filter(Boolean).join(" "))}</p></div></div>
    ${tabBar("기사 화면", [
      ["visits", "내 일정", L.mine.length, "맡은 방문 스캔과 설치. 시간을 정하고, 다녀와서 스캔을 올리거나 설치 완료를 보고해요"],
      ["new", "새 신청", L.free.length, "아직 맡은 기사가 없는 방문 스캔·설치 신청", L.free.length ? "open" : ""],
      ["sent", "받은 집", sent.length, "고객이 고정해 보낸 집. 기사 모두에게 온 집은 먼저 맡은 기사가 받아요", sent.some((x) => x.open) ? "open" : ""],
      ["scan", "스캔 올리기", null, "UGScan RoomPlan 모드로 내보낸 USDZ를 올리면 3D와 벽 치수가 만들어져요"],
    ], cur)}
    <section class="tech-pane" role="tabpanel" ${paneAttr("visits", cur)}>
      ${L.mine.length ? mineHtml : empty("맡은 일정 0건.", L.free.length ? ["new", `새 신청 ${L.free.length}건 보기`] : null)}
      ${L.done.length ? `<h2 class="job-group" title="스캔을 올렸거나 설치를 마친 일. 눌러서 그 집을 봐요">끝남 <span class="tab-n">${L.done.length}</span></h2><ul class="jobs">${doneHtml}</ul>` : ""}
    </section>
    <section class="tech-pane" role="tabpanel" ${paneAttr("new", cur)}>
      ${L.free.length ? `<ul class="jobs">${freeHtml}</ul>` : empty("새 신청 0건.")}
    </section>
    <section class="tech-pane" role="tabpanel" ${paneAttr("sent", cur)}>
      ${sent.length ? `<ul class="jobs">${sent.map(sentRow).join("")}</ul>` : empty("받은 집 0건.")}
    </section>
    <section class="tech-pane scan-pane" role="tabpanel" id="scanBox" ${paneAttr("scan", cur)}>
      <div class="scan-grid">
        <div><label for="rid">방문 신청</label>
          <select id="rid"><option value="">신청 없이</option>${L.pickable.map((r) => `<option value="${esc(r.request_id)}"${r.request_id === ridParam ? " selected" : ""}>${esc(r.request_id)} · ${esc(r.customer.name)} · ${esc(r.address || "")}</option>`).join("")}</select></div>
        <div><label for="by">스캔한 사람</label>
          <select id="by"><option value="technician">서비스센터 기사</option><option value="customer">고객 셀프 스캔 (L1)</option></select></div>
      </div>
      <label for="file">USDZ</label>
      <div class="drop" id="drop" role="button" tabindex="0" title="UGScan RoomPlan 모드로 내보낸 USDZ 파일">파일을 끌어다 놓거나 <u>선택</u><input type="file" id="file" accept=".usdz,.usd,.usda,.usdc,.zip" hidden></div>
      <p class="scan-label" title="같이 올리면 스캔한 벽 길이를 도면 치수로 맞춰요">도면 <span class="muted">(선택)</span></p>
      <label class="drop drop-sm" id="fpDrop"><span id="fpName">도면 이미지·PDF 고르기</span><input type="file" id="fp" accept="${PLAN_ACCEPT}" hidden></label>
      <div class="row scan-sample">
        <a class="muted" href="${apiUrl("/api/samples/synthetic_room.usdz")}">합성 샘플 USDZ 받기</a>
        <span class="spacer"></span>
        <button type="button" class="ghost small" id="useSample">합성 샘플로 올리기</button>
      </div>
    </section>`;
  wirePaneTabs($app, keepTab);
  $app.querySelectorAll("[data-go]").forEach((b) => (b.onclick = () => pickTab(b.dataset.go)));
  const ridEl = document.getElementById("rid");
  if (ridParam && [...ridEl.options].some((o) => o.value === ridParam)) ridEl.value = ridParam;
  const patch = (rid, body) => api(`/api/requests/${encodeURIComponent(rid)}`, { method: "PATCH", body: JSON.stringify(body) });
  document.querySelectorAll("[data-take]").forEach((b) => (b.onclick = guard(async () => {
    b.disabled = true;
    try { await patch(b.dataset.take, { technician_id: me.user_id }); toast(`${b.dataset.take} 신청을 맡았어요. 고객에게 전화해 시간을 정해 주세요`); keepTab("visits"); }
    finally { technicianHome(); }
  })));
  document.querySelectorAll("[data-take-ho]").forEach((b) => (b.onclick = guard(async () => {
    b.disabled = true;
    try { const x = await api(`/api/me/handovers/${encodeURIComponent(b.dataset.takeHo)}/take`, { method: "POST" }); toast(`${x.project_name}을 맡았어요`); }
    finally { technicianHome(); }
  })));
  document.querySelectorAll("[data-at]").forEach((b) => (b.onclick = guard(async () => {
    const v = document.getElementById(`at-${b.dataset.at}`).value;
    if (!v) { toast("방문 시간을 먼저 골라 주세요", true); return; }
    const r = await patch(b.dataset.at, { visit_at: v });
    toast(`방문 시간을 정했어요: ${formatVisitTime(r.visit_at)}`);
    technicianHome();
  })));
  document.querySelectorAll("[data-finish]").forEach((f) => (f.onsubmit = guard(async (e) => {
    e.preventDefault();
    await patch(f.dataset.finish, { status: "installed", report: f.elements.report.value });
    toast("설치 완료로 보고했어요");
    technicianHome();
  })));
  document.querySelectorAll("[data-pick-rid]").forEach((btn) => (btn.onclick = () => {
    ridEl.value = btn.dataset.pickRid;
    pickTab("scan");
    ridEl.focus();
  }));
  const drop = document.getElementById("drop"), file = document.getElementById("file");
  const send = guard(async (blob, name) => {
    drop.textContent = "변환 중… (USDZ → room.json → 3D)";
    const fd = new FormData();
    fd.append("file", blob, name);
    fd.append("request_id", ridEl.value);
    fd.append("scanned_by", document.getElementById("by").value);
    try {
      const p = await api("/api/projects", { method: "POST", body: fd });
      const fp = document.getElementById("fp").files[0];
      if (fp) await uploadFloorplan(p.project_id, fp, p.share_token);
      toast(`${p.project_id} 생성 완료`);
      location.hash = `#/t/${p.project_id}`;
    } catch (e) { drop.textContent = "다시 시도하세요"; throw e; }
  });
  const fpIn = document.getElementById("fp");
  fpIn.onchange = () => { document.getElementById("fpName").textContent = fpIn.files[0]?.name || "도면 이미지·PDF 고르기"; };
  drop.onclick = () => file.click();
  drop.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); file.click(); } };
  file.onchange = () => file.files[0] && send(file.files[0], file.files[0].name);
  drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove("over"); const f = e.dataTransfer.files[0]; if (f) send(f, f.name); };
  document.getElementById("useSample").onclick = guard(async () => {
    const b = await (await fetch(apiUrl("/api/samples/synthetic_room.usdz"))).blob();
    send(b, "synthetic_room.usdz");
  });
}

// ---------- #/t/<집> 한 집 ----------
export const HOUSE_TABS = ["view", "check", "walls", "notes", "handover", "plan"];
const KIND_KO = { wall: "벽", opening: "문·창", object: "가구", placement: "제품" };
const OPENING_KO = { door: "문", window: "창", opening: "트인 곳" };
const VERDICT_TONE = { "부적격": "no_fit", "사전 적격": "fit" };

export async function technician(pid) {
  const wanted = query().get("tab");
  const cur = HOUSE_TABS.includes(wanted) ? wanted : "view";
  $app.innerHTML = `
    <a class="back-link" href="#/t">‹ 기사 화면</a>
    <div class="page-head tech-head"><div><h1 id="hName">집</h1><p class="sub" id="sub">불러오는 중…</p><p class="tech-cust" id="cust" hidden></p></div>
      <div class="row tech-head-act"><button class="ghost small" id="copy" title="고객이 이 집을 여는 링크">고객 링크 복사</button><a class="btn ghost small" id="open">고객 화면 열기</a></div></div>
    ${tabBar("집", [
      ["view", "집 보기", null, "3D와 평면도. 벽·문·창·가구·제품을 누르면 판정과 메모가 옆에 나와요"],
      ["check", "설치 확인", null, "놓은 제품마다 설치 전에 볼 것. ‘현장 확인’은 스캔으로 알 수 없어 방문 때 보는 항목이에요"],
      ["walls", "벽 실측", null, "스캔값만으로도 판정해요(스캔 오차 여유 30 mm). 줄자로 잰 값을 넣으면 여유 5 mm로 더 촘촘하게 판정하고, 원래 스캔값은 남아요"],
      ["notes", "메모", null, "요소마다 남긴 기사 메모. 고객에게는 안 보여요"],
      ["handover", "기준본", null, "고객이 고정해 보낸 집 판본과 업체 확인"],
      ["plan", "도면", null, "도면 이미지·PDF (선택)"],
    ], cur)}
    <section class="tech-pane" role="tabpanel" ${paneAttr("view", cur)}>
      <div class="tech-work">
        <div class="panel tech-stage">
          <div class="tech-seg" role="group" aria-label="보기"><button type="button" data-stage="3d" aria-pressed="true">3D</button><button type="button" data-stage="plan" aria-pressed="false">평면도</button></div>
          <button type="button" class="tech-util" id="utilOnly" aria-pressed="false" title="가구·가전을 잠깐 숨기고 콘센트·급수·배수 표시만 봐요">설비만 보기</button>
          <div class="viewer" id="viewer"><span class="hud" id="hud"></span></div>
          <div class="tech-planbox" id="planBox" hidden><svg class="plan" id="plan" aria-label="평면도"></svg></div>
        </div>
        <aside class="panel tech-side" id="side" aria-label="고른 것"><p class="muted">불러오는 중…</p></aside>
      </div>
    </section>
    <section class="tech-pane panel" role="tabpanel" ${paneAttr("check", cur)}><div id="icBox"></div></section>
    <section class="tech-pane panel" role="tabpanel" ${paneAttr("walls", cur)}>
      <p class="tech-legend muted" title="스캔값만으로도 판정해요. 줄자로 잰 값을 넣으면 더 촘촘하게 판정하고, 원래 스캔값은 남아요">단위 mm · 스캔 여유 30 · 실측 여유 5</p>
      <table class="wall-table">${WALL_HEAD}<tbody id="walls"></tbody></table>
    </section>
    <section class="tech-pane panel" role="tabpanel" ${paneAttr("notes", cur)}><div id="noteBox"></div></section>
    <section class="tech-pane panel" role="tabpanel" ${paneAttr("handover", cur)}><div id="hoBox"></div></section>
    <section class="tech-pane panel" role="tabpanel" ${paneAttr("plan", cur)}><div id="fpBox"></div></section>`;
  wirePaneTabs($app, keepTab);
  const viewer = makeViewer(document.getElementById("viewer"), {
    onClick: ({ hit }) => select(hit && KIND_KO[hit.type] ? { kind: hit.type, id: hit.id, xz: hit.xz } : null),
  });
  viewer.setAimWalls?.(true); // 벽도 눌러 고른다 (앞에 물건이 있으면 그 물건)
  cleanup.push(() => viewer.dispose());
  // 고객이 고른 꾸밈(맞춤장 마감·벽지·바닥·조명·커튼·문 디자인)을 고객 편집기와 같은 자료로 그린다. 마감표를 안 받으면 맞춤장이 기본색으로 나왔다 (지예 12-22)
  const looks = Promise.all([api("/api/cabinet/kinds"), api("/api/finishes"), api("/api/ceiling-lights/models"), api("/api/curtains/models")].map((q) => q.catch(() => null)));
  let FIN = [], lightModels = [], curtainModels = [], cabLabel = {}, rooms = { rooms: [], sides: {} }, zoneList = [];
  const doors = mountDoors({ pid, viewer, project: () => p, room: () => room, refresh: () => load(), draw: () => { if (p && room) drawScene(); },
    renderInspector: () => {}, labelOf: (x) => x.placement_id ? x.name || x.sku : OBJ[x.category] || x.category || x.object_id, closed: () => {} });
  const setN = (k, n, tone = "") => { const s = document.querySelector(`[data-n="${k}"]`); if (s) { s.textContent = n ?? ""; s.className = `tab-n${tone ? ` ${tone}` : ""}`; } };
  const side = document.getElementById("side");
  let p = null, room = null, deg = 0, names = {}, ic = null, notes = [], sel = null, stage = "3d", focusWall = false, home = null, utilOnly = false;
  const placements = () => p?.scene_state.placements || [];
  const icItem = (id) => ic?.items?.find((x) => x.placement_id === id);
  const plName = (x) => icItem(x?.placement_id)?.name || x?.name || cabLabel[x?.cab?.kind] || x?.sku; // 맞춤장은 decor:cab_… 대신 '하부장'처럼
  /** 요소 이름 (메모에 같이 남긴다: 벽을 고쳐 id가 바뀌어도 어디였는지 알게) */
  const labelOf = ({ kind, id }) => {
    if (kind === "wall") return names[id]?.name || "벽";
    if (kind === "placement") { const x = placements().find((q) => q.placement_id === id); return plName(x) || "제품"; }
    if (kind === "object") { const o = room.objects.find((q) => q.object_id === id); return OBJ[o?.category] || o?.category || "가구"; }
    const o = room.openings.find((q) => q.opening_id === id);
    return `${OPENING_KO[o?.type] || "문·창"}${o?.wall_id && names[o.wall_id] ? ` (${names[o.wall_id].name})` : ""}`;
  };
  const notesOf = (t) => notes.filter((n) => n.kind === t.kind && n.id === t.id);

  /** 3D·평면도에 고른 것 표시 (고른 제품은 3D에서 테두리) */
  const pins = () => homeMarks(home).pins;
  /** 3D·평면도에 고른 것 표시. 설비만 보기면 가구·가전·맞춤장을 잠깐 숨기고 콘센트·급수·배수 핀만 (지예 12-22). 집 데이터는 안 바꾼다 */
  const drawScene = () => {
    const ss = p.scene_state, pl = sel?.kind === "placement" ? sel.id : null, shown = utilOnly ? [] : placements();
    viewer.setSceneVisibility?.(utilOnly ? { ...ss, hidden_objects: room.objects.map((o) => o.object_id) } : ss);
    viewer.setPlacements(shown, pl);
    document.getElementById("viewer").dataset.placed = String(shown.length); // e2e: 3D에 넘긴 제품 수
    viewer.setAssembly?.(utilOnly ? null : ss.kitchen_assembly || null, shown);
    viewer.setHomeMarks?.(utilOnly ? { pins: pins() } : {});
    viewer.setCeilingLights?.(utilOnly ? [] : ss.ceiling_lights || [], lightModels);
    viewer.setCurtains?.(utilOnly ? [] : ss.curtains || [], curtainModels);
    doors.sync();
    planView(document.getElementById("plan"), utilOnly ? { ...room, objects: [] } : room, { viewDeg: deg, placements: shown, hidden: ss.hidden_objects, hiddenOpenings: ss.hidden_openings,
      pins: utilOnly ? pins() : undefined, selectedWall: sel?.kind === "wall" ? sel.id : undefined, selectedPl: pl, selectedObj: sel?.kind === "object" ? sel.id : null });
    wallTable(document.getElementById("walls"), pid, room, { by: "technician", sel: sel?.kind === "wall" ? sel.id : null, onChange: load, deg });
    setN("walls", `${room.walls.filter((w) => w.measured && w.measured.by !== "reference").length}/${room.walls.length}`);
  };

  // ---- 옆 칸: 고른 것이 없으면 제품 목록, 있으면 그 요소의 판정·치수·메모 ----
  const noteList = (list) => list.length ? `<ul class="notes">${list.map((n) => `<li class="note${n.done_at ? " done" : ""}" data-nid="${esc(n.nid)}">
      <p>${esc(n.text)}</p><div class="note-meta"><small class="muted">${esc(n.by.name)} ${esc(shortDate(n.at))}${n.done_at ? " · 끝냄" : ""}</small>
        <button type="button" class="link" data-note-done="${n.done_at ? "0" : "1"}">${n.done_at ? "다시 열기" : "끝냄"}</button>
        ${n.by.user_id === currentUser()?.user_id || currentUser()?.role === "admin" ? `<button type="button" class="link" data-note-del>지우기</button>` : ""}</div></li>`).join("")}</ul>` : "";
  const noteForm = () => `<form class="note-add" id="noteAdd"><label class="sr-only" for="noteText">메모</label>
      <textarea id="noteText" name="text" rows="2" maxlength="500" placeholder="다음 작업 때 볼 것"></textarea><button class="small primary">메모 남기기</button></form>`;
  const productRow = (x) => {
    const it = icItem(x.placement_id), v = it?.feasibility?.verdict, n = notesOf({ kind: "placement", id: x.placement_id }).filter((q) => !q.done_at).length;
    return `<li><button type="button" class="side-row" data-pick="placement:${esc(x.placement_id)}"><span>${esc(plName(x))}</span>
      ${n ? `<span class="badge note">메모 ${n}</span>` : ""}${v ? `<span class="badge ${VERDICT_TONE[v] || "conditional"}">${esc(v)}</span>` : ""}</button></li>`;
  };
  const pinRows = () => {
    const list = pins();
    if (!list.length) return `<p class="muted" title="고객이나 설계가 영역·설비 창에서 콘센트·급수·배수 자리를 표시하면 여기에 나와요">표시한 설비 0개</p>`;
    return Object.entries(PIN_KIND).map(([k, name]) => {
      const of = list.filter((q) => q.kind === k);
      return of.length ? `<h3 class="side-h sm">${name} <span class="tab-n">${of.length}</span></h3><ul class="side-list">${of.map((q, i) => `<li><button type="button" class="side-row" data-pin-at="${q.xz[0]},${q.xz[1]}"><span>${name} ${i + 1}</span><span class="badge ${q.status === "existing" ? "fit" : q.status === "candidate" ? "src" : "conditional"}">${esc(PIN_STATUS[q.status] || q.status)}</span></button></li>`).join("")}</ul>` : "";
    }).join("");
  };
  const renderSide = () => {
    if (!sel && utilOnly) {
      side.innerHTML = `<h2 class="side-h">설비 <span class="tab-n">${pins().length}</span></h2>${pinRows()}`;
      side.querySelectorAll("[data-pin-at]").forEach((b) => (b.onclick = () => { if (stage === "3d") viewer.lookAt?.(b.dataset.pinAt.split(",").map(Number), 5); }));
      return;
    }
    if (!sel) {
      const list = placements();
      const elsewhere = groupNotes(notes).filter((g) => g.kind !== "placement" && g.open);
      side.innerHTML = `<h2 class="side-h">제품 <span class="tab-n">${list.length}</span></h2>
        ${list.length ? `<ul class="side-list">${list.map(productRow).join("")}</ul>` : `<p class="muted">놓은 제품 0개</p>`}
        ${elsewhere.length ? `<h2 class="side-h">메모 남긴 곳 <span class="tab-n">${elsewhere.length}</span></h2><ul class="side-list">${elsewhere.map((g) => `<li><button type="button" class="side-row" data-pick="${esc(g.key)}"><span>${esc(g.label || KIND_KO[g.kind])}</span><span class="badge note">메모 ${g.open}</span></button></li>`).join("")}</ul>` : ""}
        <p class="tech-legend muted" title="3D나 평면도에서 벽·문·창·가구·제품을 누르면 판정과 메모가 여기에 나와요">누르면 고르기</p>`;
    } else {
      const t = sel, label = labelOf(t);
      let body = "";
      if (t.kind === "placement") {
        const it = icItem(t.id), f = it?.feasibility;
        body = f ? `<p class="side-verdict"><span class="badge ${VERDICT_TONE[f.verdict] || "conditional"}">${esc(f.verdict)}</span> ${esc(f.reason)}</p>
          <p class="muted mono">${esc(it.sku)} · ${mm(it.dims_mm.w)} × ${mm(it.dims_mm.h)} × ${mm(it.dims_mm.d)}${it.wall_id && names[it.wall_id] ? ` · ${esc(names[it.wall_id].name)}` : ""}</p>
          <ul class="ic-checks">${it.checks.filter((c) => c.status !== "ok").map((c) => `<li><span class="badge ${c.status === "blocked" ? "no_fit" : c.status === "check" ? "conditional" : "src"}">${c.status === "blocked" ? "안 들어감" : c.status === "check" ? "확인 필요" : "현장 확인"}</span><span>${esc(c.label)}${c.detail ? ` <em class="muted">${esc(c.detail)}</em>` : ""}</span></li>`).join("")}</ul>
          <button type="button" class="small" data-go-check="${esc(t.id)}">설치 확인에서 답하기</button>` : `<p class="muted">판정 없음</p>`;
      } else if (t.kind === "wall") {
        const w = room.walls.find((x) => x.wall_id === t.id);
        // 벽을 누르면 바로 줄자로 잰 값을 넣는다 (지예 12-22). 저장 규칙은 벽 실측 탭(wallTable)과 같다
        const own = w?.measured && w.measured.by !== "reference" ? w.measured : null;
        const cell = (name, label, scanM) => `<label class="wm-cell"><span>${label}</span><input class="mono" name="${name}" inputmode="numeric" autocomplete="off" value="${own?.[name] ? Math.round(own[name] * 1000) : ""}"
            placeholder="${scanM ? Math.round((w.measured?.by === "reference" && name === "length_m" ? w.measured.length_m : scanM) * 1000) : ""}" aria-label="${label} 실측 (mm)"></label>`;
        body = w ? `<p class="mono">스캔 ${mm(w.scanned.length_m * 1000)} × ${mm(w.scanned.height_m * 1000)} mm${own ? ` <span class="badge src">${esc(BY[own.by] || own.by)} 실측</span>` : ""}</p>
          <form class="wall-measure" id="wallMeasure" title="mm로 넣어요. 줄자 눈금대로 cm·m로 넣어도 스캔 길이에 맞춰 읽어요. 실측 여유 5 mm로 다시 판정해요">
            <div class="wm-row">${cell("length_m", "길이", w.scanned.length_m)}${cell("height_m", "높이", w.scanned.height_m)}${cell("depth_m", "앞 깊이", 0)}</div>
            <div class="row wm-act"><button class="small primary">실측 저장</button>${own ? `<button type="button" class="small ghost" data-clear-wall>지우기</button>` : ""}</div></form>` : `<p class="muted">없어진 벽</p>`;
      } else if (t.kind === "object") {
        const o = room.objects.find((x) => x.object_id === t.id);
        body = o ? `<p class="mono">${mm(o.bbox_m.w * 1000)} × ${mm(o.bbox_m.h * 1000)} × ${mm(o.bbox_m.d * 1000)} mm</p>` : `<p class="muted">없어진 가구</p>`;
      } else {
        const o = room.openings.find((x) => x.opening_id === t.id);
        body = o ? `<p class="mono">폭 ${mm((o.width_m ?? 0) * 1000)}${o.height_m ? ` · 높이 ${mm(o.height_m * 1000)}` : ""} mm</p>` : `<p class="muted">없어진 문·창</p>`;
      }
      const mine = notesOf(t);
      side.innerHTML = `<button type="button" class="link side-back" id="sideBack">‹ 목록</button>
        <h2 class="side-h"><span class="side-kind">${KIND_KO[t.kind]}</span>${esc(label)}</h2>${body}
        <h3 class="side-h sm">메모 <span class="tab-n">${mine.filter((n) => !n.done_at).length || ""}</span></h3>${noteList(mine)}${noteForm()}`;
      side.querySelector("#sideBack").onclick = () => select(null);
      side.querySelector("#noteAdd").onsubmit = guard(async (e) => {
        e.preventDefault();
        const text = e.target.elements.text.value.trim();
        if (!text) { toast("메모를 써 주세요", true); return; }
        await api(`/api/projects/${pid}/notes`, { method: "POST", body: JSON.stringify({ kind: t.kind, id: t.id, label, xz: t.xz || undefined, text }) });
        toast("메모를 남겼어요");
        await loadNotes();
      });
      side.querySelector("[data-go-check]")?.addEventListener("click", () => { pickTab("check"); document.querySelector(`#icBox [data-pl="${t.id}"]`)?.closest(".ic-item")?.scrollIntoView({ block: "start" }); });
      const wf = side.querySelector("#wallMeasure");
      if (wf) {
        const w = room.walls.find((x) => x.wall_id === t.id);
        wf.onsubmit = guard(async (e) => {
          e.preventDefault();
          const body = { by: "technician" };
          for (const i of wf.querySelectorAll("input")) {
            if (i.value.trim() === "") continue;
            const m = readLength(i.value, i.name === "length_m" ? w.scanned.length_m : i.name === "height_m" ? w.scanned.height_m : 0);
            if (m == null) { toast("mm 숫자로 넣어 주세요 (예: 2946)", true); i.focus(); return; }
            body[i.name] = m;
          }
          if (Object.keys(body).length === 1) { toast("값을 하나 이상 넣어 주세요", true); wf.elements.length_m.focus(); return; }
          await put(`/api/projects/${pid}/walls/${t.id}/measured`, body);
          toast(`${label} 실측값 저장`);
          await load();
        });
        side.querySelector("[data-clear-wall]")?.addEventListener("click", guard(async () => {
          await api(`/api/projects/${pid}/walls/${t.id}/measured`, { method: "DELETE" });
          toast(`${label} 실측값을 지웠어요`);
          await load();
        }));
        if (focusWall) { focusWall = false; if (!matchMedia("(pointer: coarse)").matches) wf.elements.length_m.focus({ preventScroll: true }); }
      }
    }
    wireNotes(side);
    side.querySelectorAll("[data-pick]").forEach((b) => (b.onclick = () => { const [kind, ...rest] = b.dataset.pick.split(":"); select({ kind, id: rest.join(":") }); }));
  };
  const wireNotes = (el) => {
    el.querySelectorAll("[data-note-done]").forEach((b) => (b.onclick = guard(async () => {
      await api(`/api/projects/${pid}/notes/${b.closest("[data-nid]").dataset.nid}`, { method: "PATCH", body: JSON.stringify({ done: b.dataset.noteDone === "1" }) });
      await loadNotes();
    })));
    el.querySelectorAll("[data-note-del]").forEach((b) => (b.onclick = guard(async () => {
      await api(`/api/projects/${pid}/notes/${b.closest("[data-nid]").dataset.nid}`, { method: "DELETE" });
      toast("메모를 지웠어요");
      await loadNotes();
    })));
  };
  // ---- 메모 탭: 집 전체 메모를 요소마다 ----
  const renderNoteTab = () => {
    const box = document.getElementById("noteBox"), g = groupNotes(notes);
    box.innerHTML = g.length ? `<ul class="note-groups">${g.map((x) => `<li class="note-group${x.gone ? " gone" : ""}">
        <div class="note-head"><span class="side-kind">${KIND_KO[x.kind]}</span><b>${esc(x.label || x.id)}</b>${x.gone ? `<span class="badge unknown" title="벽을 고치거나 제품을 빼서 지금 집에는 없어요">없어진 요소</span>` : `<button type="button" class="small ghost" data-pick="${esc(x.key)}">3D에서 보기</button>`}</div>
        ${noteList(x.notes)}</li>`).join("")}</ul>` : `<p class="job-empty muted" title="집 보기에서 벽·문·창·가구·제품을 누르고 메모를 남겨요">메모 0건.</p>`;
    wireNotes(box);
    box.querySelectorAll("[data-pick]").forEach((b) => (b.onclick = () => { const [kind, ...rest] = b.dataset.pick.split(":"); pickTab("view"); select({ kind, id: rest.join(":") }); }));
    const open = notes.filter((n) => !n.done_at).length;
    setN("notes", open || "", open ? "warn" : "");
  };
  const loadNotes = async () => {
    notes = (await api(`/api/projects/${pid}/notes`).catch(() => ({ notes: [] }))).notes;
    renderNoteTab();
    renderSide();
  };
  function select(t) {
    sel = t;
    focusWall = t?.kind === "wall"; // 벽을 누르면 길이 칸에 바로 커서
    if (t && !t.xz) { // 목록에서 고르면 3D가 그쪽을 본다
      const x = t.kind === "placement" ? placements().find((q) => q.placement_id === t.id)?.center_xz
        : t.kind === "object" ? (([a, , b]) => [a, b])(room.objects.find((q) => q.object_id === t.id)?.position || [])
        : t.kind === "wall" ? (([w]) => w && [(w.start[0] + w.end[0]) / 2, (w.start[1] + w.end[1]) / 2])([room.walls.find((q) => q.wall_id === t.id)])
        : null;
      if (x && x[0] != null && stage === "3d") viewer.lookAt?.(x, 5);
    }
    drawScene();
    renderSide();
    if (t && matchMedia("(max-width: 720px)").matches) side.scrollIntoView({ block: "start", behavior: "smooth" }); // 휴대폰은 옆 칸이 3D 아래
  }
  // 3D·평면도 바꾸기 (둘 다 그려 두고 하나만 보인다)
  const utilBtn = document.getElementById("utilOnly");
  utilBtn.onclick = () => {
    utilOnly = !utilOnly;
    utilBtn.setAttribute("aria-pressed", String(utilOnly));
    if (utilOnly && sel && sel.kind !== "wall" && sel.kind !== "opening") sel = null; // 숨긴 가구·제품을 고른 채로 두지 않는다
    drawScene();
    renderSide();
  };
  $app.querySelectorAll("[data-stage]").forEach((b) => (b.onclick = () => {
    stage = b.dataset.stage;
    $app.querySelectorAll("[data-stage]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    document.getElementById("viewer").hidden = stage !== "3d";
    document.getElementById("planBox").hidden = stage !== "plan";
  }));
  document.getElementById("plan").onclick = (e) => {
    const d = e.target.closest("[data-wall],[data-pl],[data-obj],[data-op]")?.dataset;
    if (!d) return;
    select(d.wall ? { kind: "wall", id: d.wall } : d.pl ? { kind: "placement", id: d.pl } : d.obj ? { kind: "object", id: d.obj } : { kind: "opening", id: d.op });
  };

  /** 이 집에 걸린 신청(방문 스캔·설치)에서 고객 이름·연락처·주소·방문 시각 */
  const showCustomer = (reqs) => {
    const r = reqs.filter((x) => x.project_id === pid && x.status !== "canceled").sort((a, b) => (a.kind === "install") - (b.kind === "install")).pop();
    const el = document.getElementById("cust");
    if (!r) return;
    el.hidden = false;
    const t = r.visit_at ? formatVisitTime(r.visit_at) : formatPreferred(r);
    el.innerHTML = `<b>${esc(r.customer.name)}</b>${telLink(r.customer.contact)}<span>${esc(r.address || "")}${mapLink(r.address)}</span>${t ? `<span>${r.kind === "install" ? "설치" : "방문"} ${esc(t)}${r.visit_at ? "" : " 희망"}</span>` : ""}`;
  };

  let first = true;
  const load = async () => {
    const [proj, raw, zones, h, rs, [kinds, fin, lm, cm]] = await Promise.all([api(`/api/projects/${pid}`), api(`/api/projects/${pid}/room`), api(`/api/projects/${pid}/zones`).catch(() => []), api(`/api/projects/${pid}/home`).catch(() => null),
      api(`/api/projects/${pid}/rooms`).catch(() => null), looks]);
    p = proj; home = h; room = withZoneNames(raw, zones); deg = viewTurnDeg(p, room); // 고객 화면 영역 창과 같은 방 번호
    rooms = rs || rooms; zoneList = zones || [];
    if (first) { setCabinetKinds(kinds); FIN = fin?.finishes || []; lightModels = lm?.models || []; curtainModels = cm?.models || []; cabLabel = Object.fromEntries((kinds?.kinds || []).map((k) => [k.kind, k.label])); } // 장을 그리기 전에 마감표부터
    names = wallNames(room, deg);
    document.getElementById("hName").textContent = p.name && p.name !== "room" ? p.name : "고객 집";
    const sub = document.getElementById("sub");
    sub.textContent = `${p.scan.scanned_by === "customer" ? "고객 셀프 스캔" : "기사 스캔"} · 벽 ${room.walls.length} · 문·창 ${room.openings.length} · 가구 ${room.objects.length} · 제품 ${placements().length}`;
    sub.title = `${pid} · 3D ${p.scene.engine === "blender" ? "Blender" : "치수 박스 미리보기"}`;
    document.getElementById("open").href = `#/c/${pid}?t=${p.share_token}`;
    document.getElementById("copy").onclick = () => navigator.clipboard.writeText(p.customer_url).then(() => toast("고객 링크를 복사했습니다"));
    drawScene();
    floorplanBox(document.getElementById("fpBox"), pid, p, load);
    setN("plan", p.floorplan ? "1" : "");
    if (first) {
      first = false;
      api("/api/requests").then(showCustomer).catch(() => {});
      handoverPanel(document.getElementById("hoBox"), pid);
      viewer.setObjects?.(room.objects, p.scene_state.object_colors, p.scene_state.object_part_colors, objectLooks(room.objects, rooms.bath_sinks));
      viewer.setFinishes?.(finishLook(p.scene_state, FIN, rooms, zoneList));
      viewer.setClosets((await api(`/api/projects/${pid}/closets`).catch(() => null))?.closets); // 고객이 고른 붙박이장 디자인대로
      viewer.load(apiUrl(`/api/projects/${pid}/files/scene.glb`));
      document.getElementById("hud").textContent = "드래그 회전 · 휠 확대 · 누르면 고르기";
    }
    ic = await installCheck(document.getElementById("icBox"), pid);
    const s = ic?.summary;
    if (s?.products) setN("check", s.blocked + s.check || "✓", s.blocked ? "bad" : s.check ? "warn" : "ok");
    await loadNotes();
  };
  await guard(load)();
}
