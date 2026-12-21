// 기사 화면: #/t 목록(내 방문·새 신청·설치 신청·스캔 올리기), #/t/<집> 한 집(집 보기·설치 확인·벽 실측·기준본·도면)
// 지예 12-22: 한 화면에 몰지 말고 기능별로 나누고, 보이는 글은 숫자·판정만(설명은 title). ui-rules.md 13장
// 탭은 칸을 모두 그려 두고 고른 칸만 보인다(panetabs). 고른 탭은 주소 ?tab=에 남기되 hashchange 없이(replaceState) 바꿔 3D를 다시 부르지 않는다
import { $app, cleanup, esc, api, apiUrl, toast, guard, currentUser } from "./core.js";
import { VISIT_STATUS, scopeLabel, formatPreferred, formatVisitTime } from "./visit.js";
import { wirePaneTabs, paneAttr } from "./panetabs.js";
import { makeViewer } from "./viewer.js";
import { handoverPanel } from "./handoverview.js";
import { planView } from "./plan.js";
import { viewTurnDeg } from "./planmath.js";
import { withZoneNames } from "./wallnames.js";
import { installCheck, wallTable, WALL_HEAD, floorplanBox, uploadFloorplan, PLAN_ACCEPT } from "./pages.js";

const OPEN = ["requested", "assigned", "scheduled"], DONE = ["scanned", "designed"];
const when = (r) => String(r.visit_at || r.preferred_date || r.preferred_at || "");

/** 신청 목록을 기사 화면 탭별로 나눈다 (순수 함수, tests/web/techpages.test.mjs) */
export function techLists(reqs, me) {
  const uid = me?.user_id, isAdmin = me?.role === "admin";
  const visits = reqs.filter((r) => r.kind !== "install");
  const mine = visits.filter((r) => OPEN.includes(r.status) && uid && r.technician_id === uid).sort((a, b) => when(a).localeCompare(when(b)));
  const done = visits.filter((r) => DONE.includes(r.status) && r.project_id && (isAdmin || r.technician_id === uid)).sort((a, b) => when(b).localeCompare(when(a)));
  const free = visits.filter((r) => OPEN.includes(r.status) && !r.technician_id).reverse();
  const installs = reqs.filter((r) => r.kind === "install").reverse();
  const pickable = isAdmin ? visits.filter((r) => OPEN.includes(r.status)) : [...mine, ...free];
  return { mine, done, free, installs, pickable };
}

export const HOME_TABS = ["visits", "new", "installs", "scan"];
/** 처음 열 탭: 주소의 tab, 신청 번호(rid)가 있으면 스캔, 아니면 할 일이 있는 첫 탭 */
export function homeTab(lists, wanted, rid) {
  if (HOME_TABS.includes(wanted)) return wanted;
  if (rid) return "scan";
  if (lists.mine.length || lists.done.length) return "visits";
  if (lists.free.length) return "new";
  if (lists.installs.length) return "installs";
  return "visits";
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

/** 밑줄 탭 줄. tabs: [key, 이름, 숫자?, 설명(title)?, 숫자 색?] */
const tabBar = (label, tabs, cur) => `<div class="tech-tabs" role="tablist" aria-label="${esc(label)}">${tabs.map(([k, t, n, tip, tone]) =>
  `<button type="button" role="tab" data-pane-tab="${k}" class="${k === cur ? "on" : ""}" aria-selected="${k === cur}"${tip ? ` title="${esc(tip)}"` : ""}>${t}<span class="tab-n${tone ? ` ${tone}` : ""}" data-n="${k}">${n ?? ""}</span></button>`).join("")}</div>`;
const pickTab = (k) => document.querySelector(`[data-pane-tab="${k}"]`)?.click();

// ---------- #/t 목록 ----------
export async function technicianHome() {
  const reqs = await api("/api/requests");
  const me = currentUser(), q = query();
  const ridParam = q.get("rid") || "";
  const L = techLists(reqs, me);
  const isAdmin = me?.role === "admin";
  const cur = homeTab(L, q.get("tab"), ridParam);
  const now = new Date();
  const minDt = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}T00:00`;

  const whenCol = (r, n) => { const [d, t] = splitWhen(r); return `<div class="job-when"><b>${esc(d)}</b>${t ? `<span${r.visit_at ? "" : ' class="wish"'}>${esc(t)}</span>` : ""}<small class="muted">${esc(n ?? r.request_id)}</small></div>`; };
  // 상태(끝난 방문·설치 신청은 묶음 이름이 상태라 뺀다)와 범위
  const tags = (r) => {
    const st = r.kind !== "install" && !DONE.includes(r.status) && VISIT_STATUS[r.status], scope = scopeLabel(r.scope);
    return st || scope ? `<p class="job-tags">${st ? `<span class="badge ${st.tone}">${st.label}</span>` : ""}${scope ? `<span class="badge src">${esc(scope)}</span>` : ""}</p>` : "";
  };
  const who = (r) => `<div class="job-who">
      <p class="job-name"><b>${esc(r.customer.name)}</b><a href="tel:${esc(r.customer.contact)}">${esc(r.customer.contact)}</a></p>
      <p class="muted">${esc(r.address || "")}${r.address ? ` <a href="https://map.naver.com/p/search/${encodeURIComponent(r.address)}" target="_blank" rel="noopener">지도</a>` : ""}</p>
      ${tags(r)}
      ${r.note ? `<p class="job-note">${esc(r.note)}</p>` : ""}</div>`;
  const mineHtml = L.mine.map((r) => `
    <li class="job" data-rid="${esc(r.request_id)}">${whenCol(r)}${who(r)}
      <div class="job-act">
        <label class="sr-only" for="at-${esc(r.request_id)}">방문 시간</label>
        <input type="datetime-local" id="at-${esc(r.request_id)}" min="${minDt}" value="${esc(r.visit_at || "")}">
        <button type="button" class="small${r.visit_at ? "" : " primary"}" data-at="${esc(r.request_id)}">${r.visit_at ? "시간 바꾸기" : "시간 확정"}</button>
        <button type="button" class="small${r.visit_at ? " primary" : " ghost"}" data-pick-rid="${esc(r.request_id)}" title="다녀와서 찍은 스캔을 이 신청으로 올려요">스캔 올리기</button>
      </div></li>`).join("");
  const doneHtml = L.done.map((r) => `
    <li class="job done">${whenCol(r)}${who(r)}
      <div class="job-act"><a class="btn small ghost" href="#/t/${esc(r.project_id)}">집 보기</a></div></li>`).join("");
  const freeHtml = L.free.map((r) => `
    <li class="job">${whenCol(r)}${who(r)}
      <div class="job-act">${isAdmin ? "" : `<button type="button" class="small primary" data-take="${esc(r.request_id)}">내가 맡기</button>`}</div></li>`).join("");
  const instHtml = L.installs.map((r) => {
    const s = r.summary || {};
    return `<li class="job">${whenCol({ ...r, visit_at: r.preferred_at ? r.preferred_at.slice(0, 16) : null })}${who(r)}
      <div class="job-act">
        <p class="job-tags"><span class="badge src">제품 ${s.products ?? 0}</span>${s.blocked ? `<span class="badge no_fit">안 들어감 ${s.blocked}</span>` : ""}${s.check ? `<span class="badge conditional">확인 필요 ${s.check}</span>` : ""}</p>
        <a class="btn small ghost" href="#/t/${esc(r.project_id)}?tab=check">설치 확인</a></div></li>`;
  }).join("");
  const empty = (t, go) => `<p class="job-empty muted">${t}${go ? ` <button type="button" class="link" data-go="${go[0]}">${go[1]}</button>` : ""}</p>`;

  $app.innerHTML = `
    <div class="page-head tech-head"><div><h1>기사 화면</h1><p class="sub">${esc([me?.center, me?.name].filter(Boolean).join(" "))}</p></div></div>
    ${tabBar("기사 화면", [
      ["visits", "내 방문", L.mine.length, "맡은 방문. 시간을 정하고, 다녀와서 스캔을 올려요"],
      ["new", "새 신청", L.free.length, "아직 맡은 기사가 없는 방문 신청", L.free.length ? "open" : ""],
      ["installs", "설치 신청", L.installs.length, "고객이 놓아 본 제품 그대로 남긴 방문 설치 신청"],
      ["scan", "스캔 올리기", null, "UGScan RoomPlan 모드로 내보낸 USDZ를 올리면 3D와 벽 치수가 만들어져요"],
    ], cur)}
    <section class="tech-pane" role="tabpanel" ${paneAttr("visits", cur)}>
      ${L.mine.length ? `<ul class="jobs">${mineHtml}</ul>` : empty("맡은 방문 0건.", L.free.length ? ["new", `새 신청 ${L.free.length}건 보기`] : null)}
      ${L.done.length ? `<h2 class="job-group" title="스캔을 올린 방문. 눌러서 그 집을 봐요">스캔 끝남 <span class="tab-n">${L.done.length}</span></h2><ul class="jobs">${doneHtml}</ul>` : ""}
    </section>
    <section class="tech-pane" role="tabpanel" ${paneAttr("new", cur)}>
      ${L.free.length ? `<ul class="jobs">${freeHtml}</ul>` : empty("새 신청 0건.")}
    </section>
    <section class="tech-pane" role="tabpanel" ${paneAttr("installs", cur)}>
      ${L.installs.length ? `<ul class="jobs">${instHtml}</ul>` : empty("설치 신청 0건.")}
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
  document.querySelectorAll("[data-at]").forEach((b) => (b.onclick = guard(async () => {
    const v = document.getElementById(`at-${b.dataset.at}`).value;
    if (!v) { toast("방문 시간을 먼저 골라 주세요", true); return; }
    const r = await patch(b.dataset.at, { visit_at: v });
    toast(`방문 시간을 정했어요: ${formatVisitTime(r.visit_at)}`);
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
export const HOUSE_TABS = ["view", "check", "walls", "handover", "plan"];

export async function technician(pid) {
  const wanted = query().get("tab");
  const cur = HOUSE_TABS.includes(wanted) ? wanted : "view";
  $app.innerHTML = `
    <a class="back-link" href="#/t">‹ 기사 화면</a>
    <div class="page-head tech-head"><div><h1 id="hName">집</h1><p class="sub" id="sub"></p></div>
      <div class="row tech-head-act"><button class="ghost small" id="copy" title="고객이 이 집을 여는 링크">고객 링크 복사</button><a class="btn ghost small" id="open">고객 화면 열기</a></div></div>
    ${tabBar("집", [
      ["view", "집 보기", null, "평면도와 3D"],
      ["check", "설치 확인", null, "놓은 제품마다 설치 전에 볼 것. ‘현장 확인’은 스캔으로 알 수 없어 방문 때 보는 항목이에요"],
      ["walls", "벽 실측", null, "스캔값만으로도 판정해요(스캔 오차 여유 30 mm). 줄자로 잰 값을 넣으면 여유 5 mm로 더 촘촘하게 판정하고, 원래 스캔값은 남아요"],
      ["handover", "기준본", null, "고객이 고정해 보낸 집 판본과 업체 확인"],
      ["plan", "도면", null, "도면 이미지·PDF (선택)"],
    ], cur)}
    <section class="tech-pane" role="tabpanel" ${paneAttr("view", cur)}>
      <div class="grid2 tech-view">
        <div class="panel"><svg class="plan" id="plan" aria-label="평면도"></svg>
          <p class="tech-legend muted" title="벽을 누르면 벽 실측 탭에서 그 벽을 고쳐요">초록 벽 = 실측함</p></div>
        <div class="panel"><div class="viewer" id="viewer"><span class="hud" id="hud"></span></div></div>
      </div>
    </section>
    <section class="tech-pane panel" role="tabpanel" ${paneAttr("check", cur)}><div id="icBox"></div></section>
    <section class="tech-pane panel" role="tabpanel" ${paneAttr("walls", cur)}>
      <p class="tech-legend muted" title="스캔값만으로도 판정해요. 줄자로 잰 값을 넣으면 더 촘촘하게 판정하고, 원래 스캔값은 남아요">단위 mm · 스캔 여유 30 · 실측 여유 5</p>
      <table class="wall-table">${WALL_HEAD}<tbody id="walls"></tbody></table>
    </section>
    <section class="tech-pane panel" role="tabpanel" ${paneAttr("handover", cur)}><div id="hoBox"></div></section>
    <section class="tech-pane panel" role="tabpanel" ${paneAttr("plan", cur)}><div id="fpBox"></div></section>`;
  wirePaneTabs($app, keepTab);
  const viewer = makeViewer(document.getElementById("viewer"));
  cleanup.push(() => viewer.dispose());
  const setN = (k, n, tone = "") => { const s = document.querySelector(`[data-n="${k}"]`); if (s) { s.textContent = n ?? ""; s.className = `tab-n${tone ? ` ${tone}` : ""}`; } };
  let sel = null, p = null, room = null, deg = 0;
  /** 평면도와 벽 표만 다시 그린다 (벽을 고르기만 했을 때 3D는 그대로) */
  const draw = () => {
    const svg = document.getElementById("plan");
    planView(svg, room, { selectedWall: sel, viewDeg: deg });
    svg.onclick = (e) => {
      const w = e.target.dataset?.wall;
      if (!w) return;
      sel = w; draw(); pickTab("walls");
      document.querySelector(`[data-row="${w}"] input`)?.focus();
    };
    wallTable(document.getElementById("walls"), pid, room, { by: "technician", sel, onChange: load, deg });
    setN("walls", `${room.walls.filter((w) => w.measured && w.measured.by !== "reference").length}/${room.walls.length}`);
  };
  const load = async () => {
    const [proj, raw, zones] = await Promise.all([api(`/api/projects/${pid}`), api(`/api/projects/${pid}/room`), api(`/api/projects/${pid}/zones`).catch(() => [])]);
    p = proj; room = withZoneNames(raw, zones); deg = viewTurnDeg(p, room); // 고객 화면 영역 창과 같은 방 번호
    document.getElementById("hName").textContent = p.name || "고객 집";
    const sub = document.getElementById("sub");
    sub.textContent = `${p.scan.scanned_by === "customer" ? "고객 셀프 스캔" : "기사 스캔"} · 벽 ${room.walls.length} · 문·창 ${room.openings.length} · 가구 ${room.objects.length}`;
    sub.title = `${pid} · 3D ${p.scene.engine === "blender" ? "Blender" : "치수 박스 미리보기"}`;
    document.getElementById("open").href = `#/c/${pid}?t=${p.share_token}`;
    document.getElementById("copy").onclick = () => navigator.clipboard.writeText(p.customer_url).then(() => toast("고객 링크를 복사했습니다"));
    draw();
    floorplanBox(document.getElementById("fpBox"), pid, p, load);
    setN("plan", p.floorplan ? "1" : "");
    installCheck(document.getElementById("icBox"), pid).then((d) => {
      const s = d?.summary;
      if (s?.products) setN("check", s.blocked + s.check || "✓", s.blocked ? "bad" : s.check ? "warn" : "ok");
    });
    handoverPanel(document.getElementById("hoBox"), pid);
    viewer.setClosets((await api(`/api/projects/${pid}/closets`).catch(() => null))?.closets); // 고객이 고른 붙박이장 디자인대로
    viewer.load(apiUrl(`/api/projects/${pid}/files/scene.glb`));
    document.getElementById("hud").textContent = "드래그 회전 · 휠 확대";
  };
  await guard(load)();
}
