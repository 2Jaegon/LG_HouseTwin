// 계정: 로그인 창(고객·설계·기사), 상단 계정 버튼, 내 집·받은 집 목록, 관리자(방문 신청 배정·기사 관리), 리모델링 저장 막대(자동·수동 저장)
import { $app, cleanup, esc, api, post, toast, guard, currentUser, authToken, setAuth, onAuth, CATEGORY, CATEGORY_GROUP, homeThumb } from "./core.js";
import { josa } from "./josa.js";
import { VISIT_STATUS, formatPreferred, formatVisitTime, scopeLabel } from "./visit.js";
import { authHtml, authShell, checkAuth } from "./authview.js";
import { isPro } from "./handover.js";
import { receivedHomes } from "./handoverview.js";
import { needsSurvey, surveyHtml, pickAnswer, paintChips } from "./prefs.js";

// 썸네일이 없는 집 자리 (pages.js와 같은 스캔 아이콘. pages.js가 이 파일을 불러서 거기서 가져오지 않는다)
const ICON_SCAN = `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3"/><path d="M12 7.5 16 9.8v4.4L12 16.5 8 14.2V9.8zM12 12v4.5M8 9.8l4 2.2 4-2.2"/></svg>`;
const ROLE = { customer: "고객", designer: "설계", technician: "기사", admin: "관리자" };
const TECH_STATUS = { pending: "승인 대기", approved: "승인됨", suspended: "이용 중지", rejected: "거절됨" };
const timeKo = (iso) => {
  const d = new Date(iso);
  const today = new Date().toDateString() === d.toDateString();
  return d.toLocaleString("ko-KR", today ? { hour: "numeric", minute: "2-digit" } : { month: "numeric", day: "numeric", hour: "numeric", minute: "2-digit" });
};
// 마지막 저장 시각을 "방금 전 / 3분 전 / 오후 4:10"처럼
const agoKo = (iso) => {
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  return s < 60 ? "방금 전" : s < 3600 ? `${Math.floor(s / 60)}분 전` : timeKo(iso);
};
const isTech = (u) => u && (u.role === "admin" || (u.role === "technician" && u.status === "approved"));

// ---------- 구글 로그인 ----------
// 클라이언트 ID는 서버 .env(GOOGLE_CLIENT_ID)에 있고, 없으면 구글 버튼을 숨긴다.
let gidP, gisP, onGoogle = null;
const googleId = () => (gidP ||= api("/api/auth/google/config").then((c) => c.client_id || null).catch(() => { gidP = null; return null; }));
const loadGis = (cid) => (gisP ||= new Promise((ok, no) => {
  const sc = document.createElement("script");
  sc.src = "https://accounts.google.com/gsi/client";
  sc.async = true;
  sc.onload = () => {
    window.google.accounts.id.initialize({ client_id: cid, callback: (r) => onGoogle?.(r), ux_mode: "popup", auto_select: false });
    ok(window.google);
  };
  sc.onerror = () => { gisP = null; sc.remove(); no(new Error("구글 로그인을 불러오지 못했어요")); };
  document.head.append(sc);
}));
// 구글 ID 토큰 안의 이메일만 꺼내 보여 줄 때 쓴다(확인은 서버가 한다)
const jwtEmail = (cred) => {
  try { return JSON.parse(atob(cred.split(".")[1].replace(/-/g, "+").replace(/_/g, "/"))).email || ""; } catch { return ""; }
};

// ---------- 로그인 창 ----------
/** 로그인·회원가입 창을 띄운다. 로그인하면 계정, 닫으면 null */
export function openLogin({ role = "customer", mode = "login", reason = "" } = {}) {
  document.querySelector("dialog.auth")?.remove();
  const dlg = document.createElement("dialog");
  dlg.className = "auth";
  dlg.setAttribute("aria-labelledby", "authH");
  document.body.append(dlg);
  let done;
  const result = new Promise((r) => (done = r));
  const state = { role, mode };
  const finish = (u, fresh = false) => {
    dlg.close();
    toast(u.role === "technician" && u.status === "pending" ? "가입했어요. 관리자 승인 후 기사 기능을 쓸 수 있어요"
      : u.role === "admin" ? "관리자 계정으로 로그인했어요" : `${u.name}님, ${ROLE[u.role]} 계정으로 로그인했어요`);
    done(u);
    if (fresh && needsSurvey(u)) openSurvey();
    // 로그인을 기다리던 화면은 다시 그린다. 설계·기사는 받은 집부터 본다 (보던 집·신청 화면은 그대로)
    if (/^#\/me/.test(location.hash) || $app.querySelector(".gate")) window.dispatchEvent(new HashChangeEvent("hashchange"));
    else if (isPro(u) && !/^#\/(t|s|c|r)(\/|$|\?)/.test(location.hash)) location.hash = "#/me";
  };
  // 칸이 있으면 그 칸 바로 아래에 적고 이어 준다(읽어 주는 도구가 어느 칸인지 안다). 없으면 보내기 단추 위
  const showErr = (msg, input) => {
    const err = dlg.querySelector(".auth-err");
    if (!err) return;
    const unmark = (i) => { i.removeAttribute("aria-invalid"); i.removeAttribute("aria-describedby"); };
    dlg.querySelectorAll("[aria-invalid]").forEach(unmark);
    err.hidden = false;
    err.textContent = msg;
    if (!input) { dlg.querySelector(".auth-go").before(err); return; }
    (input.closest(".pw-row") || input).after(err);
    input.setAttribute("aria-invalid", "true");
    input.setAttribute("aria-describedby", "authErr");
    input.focus();
    input.addEventListener("input", () => { err.hidden = true; unmark(input); }, { once: true });
  };
  // showModal은 첫 단추(×)에 초점을 둔다: 마우스 쓰는 화면에서는 첫 칸으로. 폰은 자판이 구글 단추를 가려 두지 않는다
  const focusFirst = () => {
    const el = dlg.querySelector("form")?.elements;
    (el?.email?.value ? el.password : el?.email)?.focus();
  };
  // 구글에서 돌아오면: 있는 계정이면 바로 로그인, 처음인 기사면 소속 정보를 더 받는다
  const google = async ({ credential }) => {
    try {
      const out = await post("/api/auth/google", { credential, role: state.role });
      setAuth(out.token, out.user);
      finish(out.user, out.created);
    } catch (ex) {
      if (ex.status === 428) { keep(); state.gcred = credential; state.mode = "signup"; render(); return; }
      showErr(ex.message);
    }
  };
  const drawGoogle = async () => {
    const box = dlg.querySelector(".g-btn");
    if (!box) return;
    const cid = await googleId();
    if (!cid || !box.isConnected) return;
    try {
      const g = await loadGis(cid);
      if (!box.isConnected) return;
      onGoogle = google;
      box.closest(".g-wrap").hidden = false;
      g.accounts.id.renderButton(box, { type: "standard", theme: "outline", size: "large", shape: "pill", locale: "ko",
        text: state.mode === "signup" ? "signup_with" : "continue_with", logo_alignment: "center", width: Math.min(400, box.clientWidth || 384) });
    } catch { /* 구글 스크립트가 막히면 이메일 로그인만 보인다 */ }
  };
  const renderGoogleTech = () => {
    dlg.innerHTML = authShell(`
      <h2 id="authH">구글 계정으로 기사 가입</h2>
      <p class="auth-reason">${esc(jwtEmail(state.gcred))} 계정으로 가입해요. 소속만 알려 주세요.</p>
      <div class="auth-2">
        <div><label for="aCenter">서비스센터</label><input id="aCenter" name="center" required maxlength="60" placeholder="예: 강남 서비스센터"></div>
        <div><label for="aNo">사번</label><input id="aNo" name="employee_no" required maxlength="30"></div>
      </div>
      <label for="aPhone">연락처</label><input id="aPhone" name="phone" type="tel" required maxlength="30" autocomplete="tel">
      <p class="auth-note">관리자가 확인하고 승인하면 상담 요청과 스캔 등록을 쓸 수 있어요.</p>
      <p class="auth-err" id="authErr" role="alert" hidden></p>
      <button class="primary auth-go">가입하기</button>
      <p class="auth-switch"><a href="#" data-back>다른 방법으로 가입</a></p>`);
    dlg.querySelector(".auth-x").onclick = () => dlg.close();
    dlg.querySelector("[data-back]").onclick = (e) => { e.preventDefault(); state.gcred = null; render(); };
    const form = dlg.querySelector("form");
    for (const [k, v] of Object.entries(state.values || {})) if (form.elements[k]) form.elements[k].value = v;
    form.onsubmit = async (e) => {
      e.preventDefault();
      const go = dlg.querySelector(".auth-go");
      const bad = checkAuth(Object.fromEntries(new FormData(form)), true);
      if (bad) { showErr(bad.msg, form.elements[bad.field]); return; }
      go.disabled = true;
      try {
        const out = await post("/api/auth/google", { credential: state.gcred, role: "technician", ...Object.fromEntries(new FormData(form)) });
        setAuth(out.token, out.user);
        finish(out.user);
      } catch (ex) {
        // 구글 확인은 1시간짜리라 오래 두면 다시 눌러야 한다
        if (ex.status === 401) { state.gcred = null; render(); showErr("구글 확인 시간이 지났어요. 구글 버튼을 다시 눌러 주세요"); return; }
        showErr(ex.message);
      } finally {
        go.disabled = false;
        if (dlg.open && !dlg.contains(document.activeElement)) go.focus();
      }
    };
    form.elements.center.focus();
  };
  const render = () => {
    if (state.gcred && state.role === "technician") return renderGoogleTech();
    const signup = state.mode === "signup";
    dlg.innerHTML = authHtml({ mode: state.mode, role: state.role, reason }, esc);
    dlg.querySelector(".auth-x").onclick = () => dlg.close();
    dlg.querySelectorAll("[data-go]").forEach((a) => (a.onclick = (e) => {
      e.preventDefault();
      keep();
      [state.mode, state.role] = a.dataset.go.split(":");
      render();
    }));
    const form = dlg.querySelector("form");
    for (const [k, v] of Object.entries(state.values || {})) if (form.elements[k]) form.elements[k].value = v;
    const see = dlg.querySelector(".pw-see");
    see.onclick = () => {
      const pw = form.elements.password, show = pw.type === "password";
      pw.type = show ? "text" : "password";
      see.textContent = show ? "숨기기" : "보기";
    };
    form.onsubmit = async (e) => {
      e.preventDefault();
      const go = dlg.querySelector(".auth-go");
      const f = Object.fromEntries(new FormData(form));
      const bad = checkAuth(f, signup);
      if (bad) { showErr(bad.msg, form.elements[bad.field]); return; }
      go.disabled = true;
      const label = go.textContent;
      go.textContent = "확인 중…";
      try {
        const out = signup ? await post("/api/auth/signup", { ...f, role: state.role }) : await post("/api/auth/login", f);
        setAuth(out.token, out.user);
        finish(out.user, signup);
      } catch (ex) {
        showErr(ex.status === 422 && !signup ? "이메일과 비밀번호를 확인해 주세요" : ex.message);
      } finally {
        go.disabled = false;
        go.textContent = label;
        if (dlg.open && !dlg.contains(document.activeElement)) go.focus(); // 꺼진 단추에서 빠져나간 초점을 되돌린다
      }
    };
    focusFirst();
    drawGoogle();
  };
  const keep = () => { const form = dlg.querySelector("form"); if (form) state.values = Object.fromEntries([...new FormData(form)].filter(([k]) => k !== "password")); };
  dlg.addEventListener("close", () => { onGoogle = null; dlg.remove(); done(null); });
  dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); }); // 바깥 누르면 닫기
  render();
  dlg.showModal();
  if (matchMedia("(pointer: fine)").matches) focusFirst();
  return result;
}

/** 가입 설문(목적·관심 가전). 건너뛰어도 계정에 적어 다시 묻지 않는다. 계정 메뉴에서 다시 열 수 있다 */
export function openSurvey() {
  const u = currentUser();
  if (!u) return;
  document.querySelector("dialog.survey")?.remove();
  const dlg = document.createElement("dialog");
  dlg.className = "auth survey";
  dlg.setAttribute("aria-labelledby", "surveyH");
  document.body.append(dlg);
  let state = { purpose: u.prefs?.purpose || null, interests: [...(u.prefs?.interests || [])] };
  const save = async (answers) => {
    try {
      const user = await api("/api/me/prefs", { method: "PUT", body: JSON.stringify(answers) });
      setAuth(authToken(), user); // 첫 화면 등이 바로 맞춰진다
      dlg.close();
    } catch (ex) {
      const err = dlg.querySelector(".auth-err");
      err.hidden = false;
      err.textContent = ex.message;
    }
  };
  dlg.innerHTML = surveyHtml(state, CATEGORY_GROUP, (c) => CATEGORY[c] || c);
  const chips = dlg.querySelectorAll(".onb-chip");
  chips.forEach((b) => (b.onclick = () => { state = pickAnswer(state, b.dataset); paintChips(chips, state); }));
  dlg.querySelector("[data-save]").onclick = () => save(state);
  // '나중에': 처음 묻는 것이면 건너뛴 것을 적고, 다시 연 것이면 그대로 닫는다
  dlg.querySelector("[data-skip]").onclick = () => (u.prefs ? dlg.close() : save({ purpose: null, interests: [] }));
  dlg.addEventListener("close", () => dlg.remove());
  dlg.showModal();
}

export async function logout() {
  try { await api("/api/auth/logout", { method: "POST" }); } catch { /* 이미 만료돼도 괜찮다 */ }
  setAuth(null);
  toast("로그아웃했어요");
}

// ---------- 상단 계정 버튼 ----------
export function mountAccount(el) {
  const draw = (u) => {
    el.classList.toggle("on", !!u); // 기준본 화면에서는 로그인한 사람에게만 보인다 (style.css)
    if (!u) {
      el.innerHTML = `<button class="acct-btn" id="acctLogin">로그인</button>`;
      el.querySelector("#acctLogin").onclick = () => openLogin();
      return;
    }
    el.innerHTML = `
      <button class="acct-btn on" id="acctBtn" aria-haspopup="menu" aria-expanded="false">
        <span class="acct-ava" aria-hidden="true">${esc(u.name.slice(0, 1))}</span><span class="acct-name">${esc(u.name)}</span>
        <span class="acct-role ${u.role}">${ROLE[u.role]}${u.role === "technician" && u.status !== "approved" ? ` · ${TECH_STATUS[u.status]}` : ""}</span></button>
      <div class="acct-menu" role="menu" hidden>
        <p class="acct-mail">${esc(u.email)}</p>
        <a role="menuitem" href="#/me">${isPro(u) ? "받은 집" : u.role === "customer" ? "내 집" : "내가 맡은 집"}</a>
        ${isTech(u) ? `<a role="menuitem" href="#/t">기사 화면</a>` : ""}
        ${u.role === "admin" ? `<a role="menuitem" href="#/admin">관리자 화면</a>` : ""}
        ${u.role === "customer" ? `<button role="menuitem" class="acct-prefs">내 관심 설정</button>` : ""}
        <button role="menuitem" class="acct-out">로그아웃</button>
      </div>`;
    const btn = el.querySelector("#acctBtn"), menu = el.querySelector(".acct-menu");
    const show = (on) => { menu.hidden = !on; btn.setAttribute("aria-expanded", String(on)); };
    btn.onclick = (e) => { e.stopPropagation(); show(menu.hidden); };
    menu.onclick = (e) => { if (e.target.closest("a,button")) show(false); };
    const prefsBtn = el.querySelector(".acct-prefs");
    if (prefsBtn) prefsBtn.onclick = openSurvey;
    el.querySelector(".acct-out").onclick = () => logout().then(() => { if (/^#\/(me|admin|t)/.test(location.hash)) location.hash = "#/"; });
  };
  document.addEventListener("click", () => { const m = el.querySelector(".acct-menu"); if (m && !m.hidden) { m.hidden = true; el.querySelector("#acctBtn")?.setAttribute("aria-expanded", "false"); } });
  draw(currentUser());
  onAuth(draw);
  // 저장해 둔 로그인이 아직 살아 있는지(정지·승인 상태 바뀜) 서버에 한 번 묻는다
  if (currentUser()) api("/api/auth/me").then((u) => { if (JSON.stringify(u) !== JSON.stringify(currentUser())) setAuth(authToken(), u); }).catch(() => {});
}

// ---------- 화면: 내 집 ----------
export async function myHomes() {
  const u = currentUser();
  if (!u) return needLogin("내 집", "로그인하면 꾸미던 집을 어느 기기에서든 이어서 볼 수 있어요.");
  const pro = isPro(u), designer = u.role === "designer";
  $app.innerHTML = `
    <div class="page-head"><div><h1>${pro ? "받은 집" : u.role === "customer" ? "내 집" : "내가 맡은 집"}</h1>
      <p class="sub">${esc(u.name)} · ${esc(u.email)} · ${ROLE[u.role]} 계정${u.role === "technician" ? ` (${TECH_STATUS[u.status]})` : ""}</p></div>
      ${designer ? "" : `<a class="btn ghost" href="#/new">새 집 스캔 올리기</a>`}</div>
    ${u.role === "technician" && u.status === "pending" ? `<div class="notice">관리자가 기사 계정을 확인하고 있어요. 승인되면 상담 요청 목록과 스캔 등록을 쓸 수 있어요.</div>` : ""}
    ${pro ? `<section class="ho-received" id="received"><p class="muted">불러오는 중…</p></section>` : ""}
    ${designer ? "" : `${pro ? "<h2>내가 맡은 집</h2>" : ""}<ul class="homes" id="homes"><li class="muted">불러오는 중…</li></ul>`}`;
  cleanup.push(onAuth((x) => { if (!x) window.dispatchEvent(new HashChangeEvent("hashchange")); })); // 로그인이 만료되면 멈춘 목록 대신 로그인 안내
  if (pro) receivedHomes(document.getElementById("received"));
  if (designer) return;
  const box = document.getElementById("homes");
  let ps;
  try { ps = await api("/api/me/projects"); } catch (e) { box.innerHTML = `<li class="muted">${esc(e.message)}</li>`; return; }
  // 이름은 사람이 붙인 이름 (내부 번호는 보이지 않는다), 그림은 첫 화면 '최근에 만든 집'과 같은 썸네일
  box.innerHTML = ps.length ? ps.slice().reverse().map((p) => `
    <li><a href="#/c/${esc(p.project_id)}?t=${esc(p.share_token)}">
      <span class="sample-img">${homeThumb(p.project_id) ? `<img src="${homeThumb(p.project_id)}" alt="" draggable="false">` : ICON_SCAN}</span>
      <b>${esc(p.name || "우리 집")}</b>
      <span>${p.scan.source === "floorplan_image" ? "도면으로 만든 집" : p.scan.scanned_by === "customer" ? "셀프 스캔" : "기사 방문 스캔"}, 제품 ${p.scene_state.placements.length}개${p.updated_at ? `, ${timeKo(p.updated_at)} 수정` : ""}</span>
      ${p.saves?.length ? `<span class="home-saves">저장본 ${p.saves.slice(0, 3).map((s) => `<em>${esc(s.label)}</em>`).join(" ")}${p.saves.length > 3 ? ` 외 ${p.saves.length - 3}개` : ""}</span>` : ""}
      <span class="go">이어서 꾸미기</span></a></li>`).join("")
    : `<li class="empty">아직 저장한 집이 없어요. 스캔을 올리거나, 꾸미던 집 화면에서 저장을 누르면 여기에 모여요.</li>`;
}

function needLogin(title, why, role = "customer") {
  $app.innerHTML = `<div class="panel gate"><h1>${esc(title)}</h1><p class="sub">${esc(why)}</p>
    <div class="row"><button class="primary" id="gLogin">로그인</button><button class="ghost" id="gSign">${role === "technician" ? "기사 회원가입" : "회원가입"}</button></div></div>`;
  document.getElementById("gLogin").onclick = () => openLogin({ role });
  document.getElementById("gSign").onclick = () => openLogin({ role, mode: "signup" });
}

/** 기사 화면 문지기: 승인된 기사·관리자만 통과 */
export function techGate(render) {
  const u = currentUser();
  if (isTech(u)) return render();
  if (u?.role === "technician") {
    $app.innerHTML = `<div class="panel gate"><h1>승인을 기다리고 있어요</h1>
      <p class="sub">${esc(u.center || "")} ${esc(u.name)} 기사님, 가입 신청이 접수됐어요. 관리자가 사번과 소속을 확인하고 승인하면 이 화면을 쓸 수 있어요.</p>
      <div class="row"><button class="ghost" id="gRe">승인됐는지 다시 확인</button></div></div>`;
    document.getElementById("gRe").onclick = guard(async () => {
      const me = await api("/api/auth/me");
      setAuth(authToken(), me);
      if (isTech(me)) render(); else toast(`아직 ${TECH_STATUS[me.status]} 상태예요`);
    });
    return;
  }
  return needLogin("기사 화면", u ? `${ROLE[u.role]} 계정으로는 기사 화면을 쓸 수 없어요. 기사 계정으로 로그인해 주세요.` : "상담 요청과 방문 스캔 등록은 승인된 기사 계정으로 로그인해야 볼 수 있어요.", "technician");
}

// ---------- 화면: 관리자 (#/admin 방문 신청, #/admin/techs 기사 관리) ----------
export async function adminPage(tab = "visits") {
  const u = currentUser();
  if (u?.role !== "admin") return needLogin("관리자", "관리자 계정으로 로그인해 주세요.");
  $app.innerHTML = `
    <div class="page-head"><div><h1>관리자</h1></div></div>
    <nav class="admin-tabs" aria-label="관리 화면">
      <a href="#/admin" class="${tab === "techs" ? "" : "on"}"${tab === "techs" ? "" : ' aria-current="page"'}>방문 신청</a>
      <a href="#/admin/techs" class="${tab === "techs" ? "on" : ""}"${tab === "techs" ? ' aria-current="page"' : ""}>기사 관리</a>
    </nav>
    <div id="adminBody"></div>`;
  return tab === "techs" ? adminTechs(document.getElementById("adminBody")) : adminVisits(document.getElementById("adminBody"));
}

// 방문 신청: 상태별로 걸러 보고, 카드마다 기사 배정·방문 시간·취소
const VISIT_TABS = { requested: ["미배정", ["requested"]], active: ["진행 중", ["assigned", "scheduled"]],
  done: ["완료", ["scanned", "designed"]], canceled: ["취소", ["canceled"]] };
async function adminVisits(el) {
  el.innerHTML = `
    <p class="sub">고객이 신청한 방문 스캔에 기사를 정하고 방문 시간을 확정해요. 기사가 직접 맡거나 시간을 정해도 여기 바로 보여요.</p>
    <div class="seg" role="tablist" id="vf">${Object.entries(VISIT_TABS).map(([k, [label]]) =>
      `<button role="tab" data-f="${k}">${label} <span class="count" data-n="${k}">0</span></button>`).join("")}</div>
    <ul class="admin-visits" id="vl"></ul>`;
  let [list, techs] = await Promise.all([api("/api/requests"), api("/api/admin/technicians")]);
  list = list.filter((r) => r.kind !== "install").reverse();
  techs = techs.filter((t) => t.status === "approved");
  let filter = list.some((r) => r.status === "requested") ? "requested" : "active";
  const now = new Date();
  const minDt = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}T00:00`;
  const card = (r) => {
    const st = VISIT_STATUS[r.status] || VISIT_STATUS.requested, live = VISIT_TABS.requested[1].includes(r.status) || VISIT_TABS.active[1].includes(r.status);
    const id = esc(r.request_id);
    return `<li class="panel admin-visit" data-rid="${id}">
      <div class="admin-visit-top"><span class="badge ${st.tone}">${st.label}</span><b>${id}</b><span class="muted">${timeKo(r.created_at)} 신청</span></div>
      <div class="admin-visit-body">
        <div>
          <p><b>${esc(r.customer.name)}</b> · <a href="tel:${esc(r.customer.contact)}">${esc(r.customer.contact)}</a></p>
          <p class="muted">${esc(r.address)}</p>
          <p>희망 ${esc(formatPreferred(r) || "없음")}${r.scope ? ` · ${esc(scopeLabel(r.scope))}` : ""}</p>
          ${r.note ? `<p class="tech-req-note">${esc(r.note)}</p>` : ""}
        </div>
        ${live ? `<div class="admin-visit-form">
          <label for="t-${id}">담당 기사</label>
          <select id="t-${id}"><option value="">정하지 않음</option>${techs.map((t) => `<option value="${esc(t.user_id)}"${t.user_id === r.technician_id ? " selected" : ""}>${esc(t.name)} · ${esc(t.center || "")}</option>`).join("")}</select>
          <label for="v-${id}">방문 시간 <span class="muted">(선택)</span></label>
          <input type="datetime-local" id="v-${id}" min="${minDt}" value="${esc(r.visit_at || "")}">
          <div class="row"><button type="button" class="primary small" data-save="${id}">저장</button><span class="spacer"></span><button type="button" class="ghost small" data-cancel="${id}">신청 취소</button></div>
        </div>` : `<div class="admin-visit-form"><p class="muted">${r.technician ? `${esc(r.technician.name)} 기사` : "배정 없음"}${r.visit_at ? ` · ${esc(formatVisitTime(r.visit_at))}` : ""}${r.status === "canceled" ? ` · ${r.canceled_by === "admin" ? "관리자가" : "고객이"} 취소` : ""}</p>
          ${r.project_id ? `<a class="btn ghost small" href="#/t/${esc(r.project_id)}">스캔한 집 보기</a>` : ""}</div>`}
      </div></li>`;
  };
  const draw = () => {
    el.querySelectorAll("#vf [data-f]").forEach((b) => { b.classList.toggle("on", b.dataset.f === filter); b.setAttribute("aria-selected", b.dataset.f === filter); });
    for (const [k, [, sts]] of Object.entries(VISIT_TABS)) el.querySelector(`[data-n="${k}"]`).textContent = list.filter((r) => sts.includes(r.status)).length;
    const rows = list.filter((r) => VISIT_TABS[filter][1].includes(r.status));
    el.querySelector("#vl").innerHTML = rows.length ? rows.map(card).join("") : `<li class="muted admin-empty">${VISIT_TABS[filter][0]} 신청이 없어요.</li>`;
    const swap = (r) => { list = list.map((x) => (x.request_id === r.request_id ? r : x)); draw(); };
    const patch = (rid, body) => api(`/api/requests/${encodeURIComponent(rid)}`, { method: "PATCH", body: JSON.stringify(body) });
    el.querySelectorAll("[data-save]").forEach((b) => (b.onclick = guard(async () => {
      const rid = b.dataset.save;
      const r = await patch(rid, { technician_id: el.querySelector(`#t-${CSS.escape(rid)}`).value || null,
        visit_at: el.querySelector(`#v-${CSS.escape(rid)}`).value || null });
      toast(`${rid}: ${VISIT_STATUS[r.status].label}${r.technician ? ` · ${r.technician.name} 기사` : ""}${r.visit_at ? ` · ${formatVisitTime(r.visit_at)}` : ""}`);
      swap(r);
    })));
    el.querySelectorAll("[data-cancel]").forEach((b) => (b.onclick = guard(async () => {
      const r = await patch(b.dataset.cancel, { status: "canceled" });
      toast(`${r.request_id} 신청을 취소했어요`);
      swap(r);
    })));
  };
  el.querySelectorAll("#vf [data-f]").forEach((b) => (b.onclick = () => { filter = b.dataset.f; draw(); }));
  draw();
}

async function adminTechs(el) {
  el.innerHTML = `
    <p class="sub">기사 회원가입 신청을 확인하고 승인하거나, 그만둔 기사의 이용을 멈춰요.</p>
    <div class="seg" role="tablist" id="tf">
      ${Object.entries(TECH_STATUS).map(([k, v]) => `<button data-f="${k}">${v} <span class="count" data-n="${k}">0</span></button>`).join("")}</div>
    <div class="panel" style="margin-top:14px"><div class="table-scroll"><table class="techs">
      <thead><tr><th>이름</th><th>서비스센터</th><th>사번</th><th>연락처</th><th>이메일</th><th>가입</th><th></th></tr></thead>
      <tbody id="tb"></tbody></table></div></div>`;
  let filter = "pending", list = [];
  const ACT = { pending: [["approved", "승인", "primary"], ["rejected", "거절", "danger"]],
    approved: [["suspended", "이용 중지", "danger"]], suspended: [["approved", "다시 승인", ""]], rejected: [["approved", "승인", ""]] };
  const draw = () => {
    document.querySelectorAll("#tf [data-f]").forEach((b) => b.classList.toggle("on", b.dataset.f === filter));
    for (const k of Object.keys(TECH_STATUS)) document.querySelector(`[data-n="${k}"]`).textContent = list.filter((t) => t.status === k).length;
    const rows = list.filter((t) => t.status === filter);
    document.getElementById("tb").innerHTML = rows.length ? rows.map((t) => `<tr>
      <td><b>${esc(t.name)}</b></td><td>${esc(t.center)}</td><td>${esc(t.employee_no)}</td><td>${esc(t.phone)}</td><td>${esc(t.email)}</td>
      <td class="muted">${timeKo(t.created_at)}</td>
      <td class="row">${ACT[t.status].map(([s, label, cls]) => `<button class="small ${cls || "ghost"}" data-id="${esc(t.user_id)}" data-s="${s}">${label}</button>`).join("")}</td></tr>`).join("")
      : `<tr><td colspan="7" class="muted">${TECH_STATUS[filter]} 기사가 없어요.</td></tr>`;
    document.querySelectorAll("#tb [data-s]").forEach((b) => (b.onclick = guard(async () => {
      const t = await api(`/api/admin/technicians/${encodeURIComponent(b.dataset.id)}`, { method: "PATCH", body: JSON.stringify({ status: b.dataset.s }) });
      list = list.map((x) => (x.user_id === t.user_id ? t : x));
      toast(`${t.name} 기사: ${TECH_STATUS[t.status]}`);
      draw();
    })));
  };
  document.querySelectorAll("#tf [data-f]").forEach((b) => (b.onclick = () => { filter = b.dataset.f; draw(); }));
  list = await api("/api/admin/technicians");
  if (!list.some((t) => t.status === "pending") && list.length) filter = "approved";
  draw();
}

// ---------- 리모델링 화면: 저장 · 불러오기 ----------
const AUTO_EVERY_MS = 10000;
const UNDO_MS = 5000; // 지운 저장본을 되돌릴 수 있는 시간
/**
 * 로그인했으면 꾸민 상태를 서버 저장본으로 남긴다.
 * - 자동 저장: 10초마다 바뀐 게 있으면 자동 저장 한 칸을 덮어쓴다 (창을 닫거나 다른 화면으로 갈 때도)
 * - 저장: 저장 버튼이나 Ctrl+S(맥은 ⌘S). 지금 열어 둔 저장본에 덮어쓴다. 열어 둔 게 없으면 새로 하나 만든다
 * - 다른 이름으로 저장: 이름을 받아 새 저장본을 만들고, 이후 저장은 그 저장본에 덮어쓴다 (Ctrl+Shift+S)
 * 지금 열어 둔 저장본은 집마다 이 브라우저에 기억한다. 기억이 없으면 가장 최근 저장본을 연 것으로 본다
 * el에는 저장 상태 한 줄만 그린다. 버튼은 화면 머리에 있고, 돌려주는 save()·open()을 부른다.
 * 로그인을 안 했으면 아무것도 그리지 않고, 저장·불러오기를 누를 때 로그인을 안내한다.
 */
export function mountSaveBar(el, pid, shareToken) {
  let can = false, lastAuto = null, busy = false, lastAt = null, why = "", failed = false, dirty = false;
  let changes = 0; // 화면에서 바꾼 횟수. 저장하는 동안 또 바꿨으면 저장이 끝나도 '저장 안 된 변경'으로 남긴다
  let shown = "";
  let opened = null; // 지금 열어 둔 저장본 {save_id, label}. 저장을 누르면 여기에 덮어쓴다
  // 같은 PC를 여럿이 쓰니 사람마다 따로 기억한다
  const openKey = () => `lgb.openSave.${pid}.${currentUser()?.user_id || ""}`;
  let saving = false; // 저장을 길게 누르거나 두 번 눌러도 한 번만
  const setOpened = (sv) => {
    opened = sv ? { save_id: sv.save_id, label: sv.label } : null;
    try { opened ? localStorage.setItem(openKey(), JSON.stringify(opened)) : localStorage.removeItem(openKey()); } catch { /* 기억 못 해도 이번 창에선 된다 */ }
    draw();
  };
  const paint = (html) => { if (html !== shown) { shown = html; el.innerHTML = html; } };
  const draw = () => {
    if (!currentUser()) return paint("");
    if (!can) return paint(`<span class="save-state off" title="${esc(why)}"><i></i>${esc(why || "확인 중…")}</span>`);
    const [kind, text] = busy ? ["busy", "저장 중…"] : failed ? ["fail", "저장 실패 · 다시 시도할게요"] : dirty ? ["dirty", "저장 안 된 변경 있음"]
      : lastAt ? ["ok", `저장됨 · ${agoKo(lastAt)}`] : ["ok", "자동으로 저장돼요"];
    const name = opened ? `<b class="save-name" title="저장을 누르면 이 저장본에 덮어써요">${esc(opened.label)}</b>` : "";
    paint(`<span class="save-state live ${kind}"><i></i>${name}${text}</span>`);
  };
  const version = async () => (await api(`/api/projects/${pid}/version`)).version;
  // 로그인하면: 주인 없는 집이면 내 계정으로 가져오고, 저장할 수 있는지 확인
  const setup = async () => {
    if (!el.isConnected) return dispose();
    can = false; why = ""; lastAuto = null; draw();
    const u = currentUser();
    if (!u) return;
    try {
      if (u.role === "customer") await post(`/api/projects/${pid}/claim`, { share_token: shareToken() });
      const saves = await api(`/api/projects/${pid}/saves`);
      const auto = saves.find((s) => s.kind === "auto" && s.by === u.user_id);
      if (auto) { lastAuto = auto.project_version; lastAt = auto.saved_at; }
      const manuals = saves.filter((s) => s.kind === "manual"); // 최근 것이 앞
      let mem = null;
      try { mem = JSON.parse(localStorage.getItem(openKey()) || "null"); } catch { /* 기억이 없으면 열린 저장본도 없다 */ }
      // 내가 열었던 저장본만 이어서 연다. 기억이 없으면 남이 만든 저장본에 덮어쓰지 않게 새로 저장한다
      opened = manuals.find((s) => s.save_id === mem?.save_id) || null;
      if (opened) opened = { save_id: opened.save_id, label: opened.label };
      can = true;
    } catch (e) {
      why = e.status === 403 ? (u.role === "customer" ? "다른 계정의 집이라 보기만 돼요" : "맡은 집이 아니라 보기만 돼요") : "저장 상태를 못 읽었어요";
    }
    draw();
    if (can) autoSave();
  };
  const autoSave = async (keepalive = false) => {
    if (!el.isConnected && !keepalive) return dispose();
    // 관리자는 남의 집을 살펴볼 뿐이라 자동 저장하지 않는다 (수동 저장은 된다)
    if (!can || busy || !currentUser() || currentUser().role === "admin") return;
    if (keepalive && !dirty) return;
    try {
      if (!keepalive) {
        const v = await version();
        if (v === lastAuto) { dirty = false; draw(); return; }
      }
      busy = !keepalive; draw();
      const seen = changes;
      const s = await api(`/api/projects/${pid}/saves`, { method: "POST", body: JSON.stringify({ kind: "auto" }), keepalive });
      lastAuto = s.project_version; lastAt = s.saved_at; failed = false; dirty = changes !== seen;
    } catch { failed = true; /* 다음 차례에 다시 */ }
    finally { busy = false; draw(); }
  };
  // 로그인 직후엔 이 집을 내 계정으로 가져오는 확인이 아직 도는 중일 수 있다: 끝날 때까지 기다렸다가 본다
  let setupRun = null;
  const ready = async () => {
    if (!currentUser()) { openLogin({ reason: "저장하려면 로그인해 주세요." }); return false; }
    if (!can && setupRun) await setupRun.catch(() => {});
    if (!can) { toast(why || "이 집은 저장할 수 없어요", true); return false; }
    return true;
  };
  // saveId가 있으면 그 저장본에 덮어쓰고, 없으면 새로 만든다. 만든·덮어쓴 저장본이 '열어 둔 저장본'이 된다
  // 저장본에는 지금 상태가 그대로 들어가니, 저장하는 동안 더 바꾸지 않았으면 '저장 안 된 변경'을 지운다
  const write = async (body) => {
    busy = true; draw();
    let s;
    try {
      const seen = changes;
      s = await post(`/api/projects/${pid}/saves`, { kind: "manual", ...body });
      lastAt = s.saved_at; failed = false; dirty = changes !== seen;
      setOpened(s);
    } finally { busy = false; draw(); }
    await autoSave(); // 자동 저장 칸도 맞춰 둔다 (busy인 채로 부르면 그냥 돌아와서, 다음 자동 저장까지 표시가 남았다)
    return s;
  };
  const save = guard(async () => {
    if (saving || !(await ready())) return;
    saving = true;
    try {
      let s;
      try { s = await write(opened ? { save_id: opened.save_id } : {}); }
      catch (e) {
        if (e.status !== 404) throw e;
        s = await write({}); // 열어 둔 저장본을 다른 곳에서 지웠으면 새로 만든다
      }
      toast(`‘${s.label}’에 저장했어요`);
    } finally { saving = false; }
  });
  const saveAs = async () => {
    if (!(await ready())) return;
    document.querySelector("dialog.saves")?.remove();
    const dlg = document.createElement("dialog");
    dlg.className = "saves save-as";
    dlg.setAttribute("aria-labelledby", "saH");
    dlg.innerHTML = `<form class="saves-in" id="saForm">
      <button type="button" class="auth-x" aria-label="닫기">×</button>
      <h2 id="saH">다른 이름으로 저장</h2>
      <p class="sub">지금 꾸민 집을 새 저장본으로 남겨요.${opened ? ` ‘${esc(opened.label)}’${josa(opened.label, "은")} 그대로 있어요.` : ""}</p>
      <div class="row"><input name="label" maxlength="60" required placeholder="예: 화이트 주방 2안" aria-label="저장본 이름" autocomplete="off"><button class="primary">저장</button></div>
    </form>`;
    document.body.append(dlg);
    const close = () => dlg.close();
    dlg.querySelector(".auth-x").onclick = close;
    dlg.addEventListener("close", () => dlg.remove());
    dlg.addEventListener("click", (e) => { if (e.target === dlg) close(); });
    const input = dlg.querySelector("input");
    dlg.querySelector("#saForm").onsubmit = guard(async (e) => {
      e.preventDefault();
      const label = input.value.trim();
      if (!label) { input.focus(); return; }
      dlg.querySelector("button.primary").disabled = true;
      try {
        const s = await write({ label });
        toast(`‘${s.label}’${josa(s.label, "으로")} 새로 저장했어요`);
        close();
      } finally { if (dlg.isConnected) dlg.querySelector("button.primary").disabled = false; }
    });
    dlg.showModal();
    input.focus();
  };
  const history = () => {
    if (!currentUser()) { openLogin({ reason: "불러오려면 로그인해 주세요." }); return; }
    document.querySelector("dialog.saves")?.remove();
    const dlg = document.createElement("dialog");
    dlg.className = "saves";
    dlg.setAttribute("aria-labelledby", "svH");
    dlg.innerHTML = `<div class="saves-in">
      <button type="button" class="auth-x" aria-label="닫기">×</button>
      <h2 id="svH">불러오기</h2>
      <p class="sub">저장해 둔 집을 골라 불러와요. 지금 상태는 자동 저장에 먼저 남겨 둬요.</p>
      <ul class="saves-list" id="svUl"><li class="muted">불러오는 중…</li></ul></div>`;
    document.body.append(dlg);
    dlg.querySelector(".auth-x").onclick = () => dlg.close();
    dlg.addEventListener("close", () => { [...pending.keys()].forEach((sid) => drop(sid)); dlg.remove(); }); // 창을 닫으면 되돌리기 기다리던 것도 지운다
    dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });
    const pending = new Map(); // 지우기를 눌렀지만 아직 되돌릴 수 있는 저장본 sid → 타이머
    const drop = guard(async (sid) => {
      clearTimeout(pending.get(sid)); pending.delete(sid);
      await api(`/api/projects/${pid}/saves/${encodeURIComponent(sid)}`, { method: "DELETE", keepalive: true });
      if (sid === opened?.save_id) setOpened(null); // 다음 저장은 새 저장본으로
      if (dlg.open) load();
    });
    const load = guard(async () => {
      const list = await api(`/api/projects/${pid}/saves`);
      const undoRow = (s) => `<span>‘${esc(s.label)}’${josa(s.label, "을")} 지웠어요</span><span class="spacer"></span><button class="small ghost" data-undo="${esc(s.save_id)}">되돌리기</button>`;
      dlg.querySelector("#svUl").innerHTML = list.length ? list.map((s) => pending.has(s.save_id)
        ? `<li class="undo">${undoRow(s)}</li>`
        : `
        <li${s.save_id === opened?.save_id ? ' class="on"' : ""}><div><span><b>${esc(s.label)}</b>${s.kind === "auto" ? ` <span class="badge src">10초마다</span>` : ""}${s.save_id === opened?.save_id ? ` <span class="badge open">지금 열린 집</span>` : ""}</span>
          <span class="muted">${timeKo(s.saved_at)} · ${esc(s.by_name)} · 제품 ${s.placements}개${s.zones ? ` · 꾸밀 공간 ${s.zones}곳` : ""}</span></div>
          <span class="spacer"></span>
          <button class="small ghost" data-restore="${esc(s.save_id)}">불러오기</button>
          ${s.kind === "manual" ? `<button class="small danger" data-del="${esc(s.save_id)}" aria-label="${esc(s.label)} 지우기">지우기</button>` : ""}</li>`).join("")
        : `<li class="muted">아직 저장본이 없어요. 저장을 누르면 여기에 생겨요.</li>`;
      dlg.querySelectorAll("[data-restore]").forEach((b) => (b.onclick = guard(async () => {
        b.disabled = true;
        const auto = list.find((x) => x.kind === "auto");
        if (b.dataset.restore !== auto?.save_id) await autoSave(); // 되돌리기 전 상태를 자동 저장에 남김
        await post(`/api/projects/${pid}/saves/${encodeURIComponent(b.dataset.restore)}/restore`, {});
        lastAuto = null;
        const picked = list.find((x) => x.save_id === b.dataset.restore);
        setOpened(picked?.kind === "manual" ? picked : null); // 불러온 저장본이 이제 '저장'으로 덮어쓸 곳. 자동 저장본을 불러왔으면 다음 저장은 새로
        toast(`‘${picked?.label || "저장본"}’${josa(picked?.label || "저장본", "을")} 불러왔어요`);
        dlg.close();
        autoSave();
      })));
      // 지우기: 확인 창 없이 바로 줄을 지우고, 몇 초 동안 그 자리에서 되돌릴 수 있게 한다. 그 뒤에 서버에서 지운다
      dlg.querySelectorAll("[data-del]").forEach((b) => (b.onclick = () => {
        const sid = b.dataset.del, li = b.closest("li");
        pending.set(sid, setTimeout(() => drop(sid), UNDO_MS));
        li.className = "undo";
        li.innerHTML = undoRow(list.find((x) => x.save_id === sid) || { save_id: sid, label: "저장본" });
        bindUndo(li);
      }));
      const bindUndo = (root) => root.querySelectorAll("[data-undo]").forEach((b) => (b.onclick = () => {
        clearTimeout(pending.get(b.dataset.undo)); pending.delete(b.dataset.undo); load();
      }));
      bindUndo(dlg);
    });
    dlg.showModal();
    load();
  };
  const onKey = (e) => {
    // 한글 입력 중엔 e.key가 'ㄴ'으로 오므로 자판 자리(e.code)로 본다
    if (!(e.ctrlKey || e.metaKey) || e.altKey || (e.code !== "KeyS" && e.key.toLowerCase() !== "s")) return;
    e.preventDefault();
    // 저장·불러오기 창이 떠 있으면 무시: 지우기를 기다리는 저장본에 덮어쓰거나 쓰던 이름을 날리지 않게
    if (document.querySelector("dialog.saves[open]")) return;
    e.shiftKey ? saveAs() : save();
  };
  const onHide = () => { if (document.visibilityState === "hidden") autoSave(true); };
  const onChange = () => { changes++; if (can && !busy) { dirty = true; draw(); } }; // 화면에서 무언가 바꾸면 다음 자동 저장 전까지 '저장 안 된 변경'
  document.addEventListener("keydown", onKey);
  document.addEventListener("visibilitychange", onHide);
  document.addEventListener("lgb:changed", onChange);
  const timer = setInterval(() => autoSave(), AUTO_EVERY_MS);
  const off = onAuth(() => { setupRun = setup(); });
  let gone = false;
  // 다른 화면으로 가면 타이머·키·로그인 감시를 모두 끊는다. 떠나기 직전 상태는 한 번 자동 저장
  function dispose() {
    if (gone) return;
    gone = true;
    clearInterval(timer); off(); document.removeEventListener("keydown", onKey); document.removeEventListener("lgb:changed", onChange); document.removeEventListener("visibilitychange", onHide);
  }
  cleanup.push(() => { autoSave(true); dispose(); });
  setupRun = setup();
  return { save, saveAs, open: history };
}
