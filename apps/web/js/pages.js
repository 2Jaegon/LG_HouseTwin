// 화면: 내 집 스캔(첫 화면), 방문 스캔 신청, 기사 화면
import { $app, cleanup, esc, mm, api, apiUrl, post, put, toast, guard, localHomes, forgetHome, sampleHome, rememberSample, currentUser, homeThumb, onAuth, lastHome, homeHref } from "./core.js";
import {
  VISIT_SCOPES, VISIT_NOTE_PRESETS, VISIT_STATUS, scopeLabel,
  formatKoPhone, minDateTimeLocal, buildVisitSlots, formatVisitTime,
  checkVisitRequest, toRequestPayload, readLocalVisits, saveLocalVisit,
} from "./visit.js";
import { makeViewer } from "./viewer.js";
import { planView } from "./plan.js";
import { viewTurnDeg } from "./planmath.js";
import { wallNames, wallSpan } from "./wallnames.js";
import { fmtMm, readLength } from "./measure.js";
import { openPlanFit, resultSentence } from "./planfit.js";
import { openLogin } from "./account.js";
import { makeHome } from "./makeflow.js";
import { startPlan } from "./prefs.js";

// 도면 파일: 확장자만 적어 두면 폰(안드로이드 파일 앱·아이폰 사진)이나 확장자가 다른 사진(.jfif, 이름만 있는 사진)이
// 골라지지 않거나 걸러진다. 그래서 그림 전체(image/*)를 받고, 올리기 전에 서버가 받는 확장자로 맞춘다.
export const PLAN_ACCEPT = "image/*,application/pdf,.png,.jpg,.jpeg,.jfif,.webp,.pdf";
const PLAN_EXT = { "image/png": ".png", "image/jpeg": ".jpg", "image/jpg": ".jpg", "image/pjpeg": ".jpg", "image/webp": ".webp", "application/pdf": ".pdf" };
export async function planFile(f) {
  if (!f) return null;
  if (/\.(png|jpe?g|webp|pdf)$/i.test(f.name)) return f;
  const base = f.name.replace(/\.[^.]*$/, "") || "도면";
  if (/\.jfif$/i.test(f.name)) return new File([f], `${base}.jpg`, { type: "image/jpeg" });
  if (PLAN_EXT[f.type]) return new File([f], base + PLAN_EXT[f.type], { type: f.type === "application/pdf" ? f.type : f.type.replace(/jpg|pjpeg/, "jpeg") });
  if (!f.type.startsWith("image/")) return null;
  // HEIC 같은 그림은 브라우저가 열 수 있으면 JPG로 바꿔 올린다
  try {
    const bmp = await createImageBitmap(f);
    const c = document.createElement("canvas");
    c.width = bmp.width; c.height = bmp.height;
    c.getContext("2d").drawImage(bmp, 0, 0);
    const blob = await new Promise((r) => c.toBlob(r, "image/jpeg", 0.92));
    return blob ? new File([blob], `${base}.jpg`, { type: "image/jpeg" }) : null;
  } catch { return null; }
}

// 눌러서 바로 쓰는 샘플 집. 가상 예시는 ‘예시’, 실제 스캔은 ‘실제 스캔’으로 적는다.
const SAMPLE_HOMES = [
  { file: "apt_living_kitchen.usdz", name: "거실과 주방이 이어진 집", tag: "예시" },
  { file: "studio_living.usdz", name: "주방 겸 거실 원룸", tag: "예시" },
  { file: "ugscan_2026-11-18.usdz", name: "아이폰으로 스캔한 강의실", tag: "실제 스캔" },
];
const ICON_SCAN = `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3"/><path d="M12 7.5 16 9.8v4.4L12 16.5 8 14.2V9.8zM12 12v4.5M8 9.8l4 2.2 4-2.2"/></svg>`;
const ICON_PLAN = `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="4" width="16" height="16" rx="1.5"/><path d="M4 11h7V4M11 15v5M15 11h5"/></svg>`;
const ICON_HAUNI = `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 11 12 4l8 7v8a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1z"/><path d="M9 14h.01M15 14h.01M9.5 17.5c1.5 1 3.5 1 5 0"/></svg>`;

export async function selfScan() {
  $app.innerHTML = `
    <section class="hero" aria-labelledby="heroH">
      <picture class="hero-bg">
        <source media="(max-width: 760px)" srcset="img/hero-kitchen-m.webp">
        <img src="img/hero-kitchen.webp" alt="창으로 햇빛이 드는 주방에 LG 디오스 오브제컬렉션 냉장고·김치냉장고·식기세척기가 빌트인으로 들어간 3D 렌더" fetchpriority="high">
      </picture>
      <div class="hero-inner">
        <div class="hero-copy">
          <h1 id="heroH">우리 집에 LG 빌트인을<br>먼저 놓아 보세요</h1>
          <p class="lede">
            <span>아이폰으로 찍은 집이 그대로 3D가 됩니다.</span>
            <span>냉장고와 식기세척기를 놓으면 들어가는지, 문이 열리는지 알려 드려요.</span>
            <span>볕과 와이파이, 다니는 길까지 살기 전에 확인하세요.</span>
          </p>
        </div>
        <div class="start">
          <section class="start-box" aria-labelledby="upH">
            <h2 id="upH">내 집 올리기</h2>
            <div class="slots">
              ${slotHtml("plan", ICON_PLAN, "도면", "구조 · 치수", "이미지나 PDF · 치수가 적힌 평면도", PLAN_ACCEPT)}
              ${slotHtml("scan", ICON_SCAN, "스캔 파일", "가구 · 디테일", "USDZ · RoomPlan 방 구조 내보내기", ".usdz,.usd,.usda,.usdc")}
            </div>
            <p class="slots-note" id="slotsNote">${SLOT_NOTE.none}</p>
            <div class="start-foot"><a class="quiet" href="#/r">스캔이 어렵다면 기사 방문 신청</a>
              <button class="primary" id="go" disabled>3D로 만들기</button></div>
          </section>
          <section class="start-box" aria-labelledby="smH">
            <h2 id="smH">샘플 집으로 시작하기</h2>
            <div class="samples">${SAMPLE_HOMES.map((h, i) => `
              <button class="sample" data-sample="${i}"><span class="sample-img"><img src="img/samples/${esc(h.file.replace(/\.usdz$/, ""))}.webp" alt="" loading="lazy" decoding="async" draggable="false"><em>${esc(h.tag)}</em></span>
                <b>${esc(h.name)}</b></button>`).join("")}</div>
          </section>
        </div>
      </div>
    </section>
    <section class="recent" aria-labelledby="recentH">
      <div class="recent-head">
        <h2 id="recentH">최근에 만든 집</h2>
        <button class="hauni-start" id="hauniStart" type="button" hidden title="직접 놓지 않고 하우니와 가전·빌트인 주방을 골라요">${ICON_HAUNI}하우니로 시작</button>
      </div>
      <p class="pick-note" id="pickNote" hidden>하우니와 꾸밀 집을 골라 주세요 <button type="button" class="link" id="pickCancel">취소</button></p>
      <ul class="list" id="projects"><li class="muted">불러오는 중…</li></ul>
    </section>`;

  // 가입 설문 답에 맞춘다: 둘러보기면 샘플 집을 앞에, 이사·입주면 도면만으로 된다고 알려 준다
  const plan = startPlan(currentUser()?.prefs);
  const startEl = document.querySelector(".start");
  if (plan.sampleFirst) { startEl.prepend(startEl.lastElementChild); startEl.classList.add("sample-first"); } // 그림 셋이 넓은 칸에
  const noteNone = plan.note || SLOT_NOTE.none;
  document.getElementById("slotsNote").textContent = noteNone;

  // ---- 올리기: 스캔 파일(필수)과 도면(선택)을 칸을 나눠 받는다 ----
  const picked = { scan: null, plan: null };
  const go = document.getElementById("go");
  const OK = { scan: /\.(usdz|usd|usda|usdc)$/i, plan: /\.(png|jpe?g|webp|pdf)$/i };
  const setSlot = async (kind, f) => {
    if (f && kind === "plan") f = (await planFile(f)) || f;
    if (f && !OK[kind].test(f.name)) { toast(kind === "scan" ? "USDZ 파일을 올려 주세요" : "도면은 이미지나 PDF로 올려 주세요", true); return; }
    picked[kind] = f || null;
    const el = document.querySelector(`[data-slot="${kind}"]`);
    el.classList.toggle("has", !!f);
    el.querySelector(".slot-name").textContent = f ? f.name : "";
    el.querySelector(".slot-file").hidden = !f;
    if (!f) el.querySelector("input").value = "";
    go.disabled = !picked.scan && !picked.plan;
    const mode = picked.scan ? (picked.plan ? "both" : "scan") : picked.plan ? "plan" : "none";
    const noteEl = document.getElementById("slotsNote");
    noteEl.dataset.mode = mode;
    noteEl.textContent = mode === "none" ? noteNone : (SLOT_NOTE[mode] || "");
  };
  document.querySelectorAll("[data-slot]").forEach((el) => {
    const kind = el.dataset.slot, input = el.querySelector("input");
    el.onclick = (e) => { if (!e.target.closest(".slot-x")) input.click(); };
    el.onkeydown = (e) => { if ((e.key === "Enter" || e.key === " ") && e.target === el) { e.preventDefault(); input.click(); } };
    input.onclick = (e) => e.stopPropagation();
    input.onchange = () => input.files[0] && setSlot(kind, input.files[0]);
    el.querySelector(".slot-x").onclick = () => setSlot(kind, null);
    el.ondragover = (e) => { e.preventDefault(); el.classList.add("over"); };
    el.ondragleave = () => el.classList.remove("over");
    el.ondrop = (e) => { e.preventDefault(); el.classList.remove("over"); const f = e.dataTransfer.files[0]; if (f) setSlot(kind, f); };
  });
  const create = async (blob, filename, name) => {
    const fd = new FormData();
    fd.append("file", blob, filename);
    fd.append("scanned_by", "customer");
    if (name) fd.append("name", name);
    return api("/api/projects", { method: "POST", body: fd });
  };
  // 로그인하지 않으면 집 조회에 링크 토큰이 오지 않는다(링크 잠금). 그때는 이 기기에 적어 둔 토큰을 쓰고, 없으면 t를 붙이지 않는다
  const openHome = (p, token = p.share_token) => { location.hash = `#/c/${p.project_id}${token ? `?t=${encodeURIComponent(token)}` : ""}`; };
  go.onclick = guard(async () => {
    if (!picked.scan && !picked.plan) return;
    go.disabled = true;
    go.classList.add("busy");
    let fp = null;
    try {
      // 벽 확인(도면)·설문을 하는 동안 3D 화면을 밑에서 먼저 그려 둔다 (makeflow.js)
      let p, fallbackPlanOnly = false;
      try {
        p = await makeHome({
          scan: picked.scan, plan: picked.scan ? null : picked.plan, open: openHome,
          // 스캔과 도면을 같이 올리면 스캔으로 집을 만든 뒤 도면 치수로 맞춘다. 도면에서 탈이 나도 집은 그대로 연다
          extra: picked.scan && picked.plan ? async (made) => {
            fp = (await uploadFloorplan(made.project_id, picked.plan, made.share_token).catch((e) => ({ floorplan: { note: e.message } }))).floorplan;
          } : null,
        });
      } catch (err) {
        if (picked.scan && picked.plan && err?.status === 422 && String(err.message || "").includes("벽")) {
          fallbackPlanOnly = true;
          p = await makeHome({ scan: null, plan: picked.plan, open: openHome });
        } else throw err;
      }
      if (fallbackPlanOnly) toast("스캔 파일에 벽 구조가 없어 도면 기준으로 집을 만들었어요");
      else if ((!picked.scan || fallbackPlanOnly) && p.scan?.scale_from === "door_width") toast(ROUGH_SCALE);
      if (fp) toast(planResult(fp), !fp.applied);
    } catch (e) { go.disabled = false; go.classList.remove("busy"); throw e; }
  });

  // ---- 샘플 집: 처음 누르면 만들고, 다음부터는 같은 집을 연다 ----
  document.querySelectorAll("[data-sample]").forEach((b) => (b.onclick = guard(async () => {
    const h = SAMPLE_HOMES[+b.dataset.sample], had = sampleHome(h.file);
    b.disabled = true; b.classList.add("busy");
    try {
      if (had) {
        const p = await api(`/api/projects/${had.pid}`).catch(() => null);
        if (p) { openHome(p, p.share_token || had.token); return; }
      }
      const blob = await (await fetch(apiUrl(`/api/samples/${h.file}`), { cache: "no-cache" })).blob(); // 샘플을 고친 뒤에 예전 파일이 뜨지 않게
      const p = await create(blob, h.file, h.name);
      rememberSample(h.file, { pid: p.project_id, token: p.share_token });
      openHome(p);
    } finally { b.disabled = false; b.classList.remove("busy"); }
  })));

  // ---- 최근에 만든 집: 로그인한 사람의 집만 (고객마다 따로인 목록이라 로그아웃하면 보이지 않는다) ----
  const box = document.getElementById("projects");
  const tokens = Object.fromEntries(localHomes().map((h) => [h.pid, h.token]));
  const offAuth = onAuth(() => { if (box.isConnected) selfScan(); else offAuth(); }); // 로그인·로그아웃하면 목록을 다시 그린다
  if (!currentUser()) {
    document.getElementById("hauniStart").hidden = true;
    box.innerHTML = `<li class="muted">로그인하면 내가 만든 집이 여기에 보여요. <button type="button" class="link" id="recentLogin">로그인</button></li>`;
    document.getElementById("recentLogin").onclick = () => openLogin({ reason: "로그인하면 내가 만든 집을 다시 열 수 있어요." });
    return;
  }
  const mine = await api("/api/me/projects").catch(() => []);
  const homes = mine.slice().reverse().slice(0, 8);
  // 하우니로 시작: 카드마다 붙이지 않고 버튼 하나. 집이 하나면 바로 열고, 여럿이면 고르게 한다
  const sec = box.closest(".recent"), hb = document.getElementById("hauniStart"), note = document.getElementById("pickNote");
  const homeUrl = (p, hauni) => `#/c/${p.project_id}?t=${encodeURIComponent(p.share_token)}${hauni ? "&start=hauni" : ""}`;
  const picking = (on) => { sec?.classList.toggle("picking", on); if (note) note.hidden = !on; if (hb) hb.setAttribute("aria-pressed", on); };
  if (hb) hb.onclick = () => {
    if (homes.length === 1) { location.hash = homeUrl(homes[0], true); return; }
    picking(!sec.classList.contains("picking"));
  };
  document.getElementById("pickCancel")?.addEventListener("click", () => picking(false));
  document.addEventListener("keydown", function esc(e) {
    if (!box.isConnected) { document.removeEventListener("keydown", esc); return; }
    if (e.key === "Escape" && sec?.classList.contains("picking")) picking(false);
  });
  box.addEventListener("click", (e) => {
    const a = e.target.closest(".proj > a");
    if (!a || !sec?.classList.contains("picking")) return;
    e.preventDefault();
    const p = homes.find((h) => h.project_id === a.dataset.pid);
    if (p) location.hash = homeUrl(p, true);
  });
  const render = () => {
    if (hb) hb.hidden = !homes.length;
    if (!homes.length) picking(false);
    box.innerHTML = homes.length ? homes.map((p) => `
      <li class="proj"><a href="#/c/${esc(p.project_id)}?t=${esc(p.share_token)}" data-pid="${esc(p.project_id)}">
          <span class="sample-img">${homeThumb(p.project_id) ? `<img src="${homeThumb(p.project_id)}" alt="" draggable="false">` : ICON_SCAN}</span>
          <b>${esc(p.name || "우리 집")}</b></a>
        <button class="proj-del" data-del="${esc(p.project_id)}" aria-label="${esc(p.name || "우리 집")} 지우기" title="지우기"><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg></button></li>`).join("")
      : `<li class="muted">아직 없어요. 스캔 파일을 올리거나 샘플 집을 눌러 보세요.</li>`;
    box.querySelectorAll("[data-del]").forEach((b) => (b.onclick = guard(async () => {
      if (!b.classList.contains("ask")) { // 한 번 더 눌러야 지운다
        b.classList.add("ask"); b.textContent = "지울까요?";
        setTimeout(() => { if (b.isConnected) render(); }, 4000);
        return;
      }
      const pid = b.dataset.del, t = tokens[pid] || homes.find((p) => p.project_id === pid)?.share_token || "";
      await api(`/api/projects/${pid}?t=${encodeURIComponent(t)}`, { method: "DELETE" });
      forgetHome(pid);
      homes.splice(homes.findIndex((p) => p.project_id === pid), 1);
      render();
      toast("집을 지웠어요");
    })));
  };
  render();
}

// 무엇을 올렸는지에 따라 무슨 일이 일어나는지 한 줄로
const SLOT_NOTE = {
  none: "둘 중 하나만 올려도 시작할 수 있어요. 함께 올리면 벽 구조·치수는 도면으로, 가구와 디테일은 스캔본으로 정밀 보정해 합쳐요.",
  scan: "스캔본으로 가구와 방을 만들어요. 도면을 함께 올리면 집 전체 구조와 치수를 도면 기준으로 잡아 줘요.",
  plan: "도면에서 벽·문·창·욕실 설비를 읽어 집 전체 구조를 정확하게 만들어요.",
  both: "하이브리드 정밀 보정 · 벽 구조와 사이즈는 도면 기준으로, 가구·창턱·트인 통로는 스캔본으로 채워요.",
};

const ROUGH_SCALE = "도면에 치수가 없어서 방문 폭을 90cm로 보고 크기를 어림했어요";

// 도면을 올린 뒤 무슨 일이 있었는지 한 문장 (스캔한 집은 도면 위 자리를 찾아 맞춘 결과)
export function planResult(fp) {
  if (!fp) return "도면을 첨부했어요";
  if (fp.applied?.by) return resultSentence(fp);
  if (fp.applied) return fp.applied.walls.length ? `벽 ${fp.applied.walls.length}곳을 도면 치수로 맞췄어요` : "도면과 스캔한 벽 길이가 이미 같아요";
  return fp.note ? `도면은 붙여 뒀어요. ${fp.note}` : "도면을 첨부했어요";
}

function slotHtml(kind, icon, title, need, hint, accept) {
  return `<div class="slot" data-slot="${kind}" role="button" tabindex="0" aria-label="${title} 올리기">
    ${icon}<span class="slot-t"><b>${title}</b>${need ? `<em>${need}</em>` : ""}</span>
    <span class="slot-hint">${hint}</span>
    <span class="slot-file" hidden><span class="slot-name"></span><button class="slot-x" type="button" aria-label="${title} 빼기" title="빼기">×</button></span>
    <input type="file" id="${kind === "scan" ? "file" : "fp"}" accept="${accept}" hidden></div>`;
}

const isApprovedTech = (u) => !!u && (u.role === "admin" || (u.role === "technician" && u.status === "approved"));

// ---------- 화면: 방문 스캔 신청 (#/r) ----------
export async function home() {
  const user = currentUser();
  const tech = isApprovedTech(user);
  const localVisits = readLocalVisits();
  const latest = localVisits[0] || null;
  const last = lastHome();
  const slots = buildVisitSlots();
  const minDt = minDateTimeLocal();

  const defName = latest?.customer?.name || latest?.name || user?.name || "";
  const defContact = latest?.customer?.contact || latest?.contact || user?.phone || "";
  const defAddress = latest?.address || "";
  const defScope = "kitchen";

  $app.innerHTML = `
    <div class="visit-page">
      <div class="visit-head">
        <div class="visit-crumbs">
          <a class="visit-back" href="#/new">← 첫 화면으로</a>
          ${last ? `<a class="visit-back alt" href="${esc(homeHref(last))}">꾸미던 집으로 돌아가기</a>` : ""}
        </div>
        <h1>기사 방문 스캔 신청</h1>
        <p class="sub">아이폰 LiDAR 장비가 없어도 서비스센터 전문 기사가 방문해 정밀 스캔·실측하고, 같은 3D 리모델링 링크를 보내 드려요.</p>
      </div>

      <div class="visit-grid">
        <form class="panel visit-form" id="req" novalidate>
          <div class="visit-form-head">
            <h2>방문 정보 입력</h2>
            <span class="badge src">약 20~30분 · 시연용 접수</span>
          </div>

          <div class="visit-row2">
            <div class="visit-field">
              <label for="vName">이름 <em>필수</em></label>
              <input id="vName" name="name" required maxlength="50" autocomplete="name" placeholder="예: 홍길동" value="${esc(defName)}">
              <p class="visit-err" id="err-name" hidden></p>
            </div>
            <div class="visit-field">
              <label for="vContact">연락처 <em>필수</em></label>
              <input id="vContact" name="contact" type="tel" inputmode="tel" required maxlength="50" autocomplete="tel" placeholder="010-1234-5678" value="${esc(defContact)}">
              <p class="visit-err" id="err-contact" hidden></p>
            </div>
          </div>

          <div class="visit-field">
            <label for="vAddress">방문 주소 <em>필수</em></label>
            <input id="vAddress" name="address" required maxlength="200" autocomplete="street-address" placeholder="예: 서울시 강남구 테헤란로 123, 101동 1201호" value="${esc(defAddress)}">
            <p class="visit-err" id="err-address" hidden></p>
          </div>

          <div class="visit-field">
            <label>어디를 스캔할까요?</label>
            <div class="visit-chips" id="vScopes" role="radiogroup" aria-label="스캔 범위">
              ${VISIT_SCOPES.map((s) => `
                <label class="visit-chip${s.id === defScope ? " on" : ""}">
                  <input type="radio" name="scope" value="${esc(s.id)}"${s.id === defScope ? " checked" : ""}>
                  <b>${esc(s.label)}</b>
                  <small>${esc(s.desc)}</small>
                </label>`).join("")}
            </div>
          </div>

          <div class="visit-field">
            <label for="vWhen">희망 방문 일시 <span class="muted">(선택)</span></label>
            <div class="visit-chips compact" id="vSlots" role="radiogroup" aria-label="빠른 희망 일시">
              ${slots.map((s, idx) => `
                <label class="visit-chip sm${idx === 0 ? " on" : ""}">
                  <input type="radio" name="slot_pick" value="${esc(s.value)}"${idx === 0 ? " checked" : ""}>
                  <span>${esc(s.label)}</span>
                </label>`).join("")}
            </div>
            <div class="visit-dt-wrap">
              <input id="vWhen" name="preferred_at" type="datetime-local" min="${esc(minDt)}">
              <span class="visit-dt-preview" id="vWhenText">시간을 고르지 않으면 해피콜에서 편한 시간으로 맞춰 드려요.</span>
            </div>
            <p class="visit-err" id="err-preferred_at" hidden></p>
          </div>

          <div class="visit-field">
            <label for="vNote">기사님께 전할 메모 <span class="muted">(선택)</span></label>
            <textarea id="vNote" name="note" rows="2" maxlength="500" placeholder="공동현관 출입 방법, 도면 보유 여부, 바꾸고 싶은 가전을 적어 주세요"></textarea>
            <div class="visit-note-tags" id="vNoteTags">
              ${VISIT_NOTE_PRESETS.map((t) => `<span class="visit-tag" role="button" tabindex="0" data-tag="${esc(t)}">+ ${esc(t)}</span>`).join("")}
            </div>
          </div>

          <p class="visit-err form" id="reqErr" role="alert" hidden></p>
          <div class="visit-submit-row">
            <button type="submit" class="primary lg" id="reqGo">방문 스캔 신청하기</button>
          </div>
          <div class="visit-done" id="reqDone" role="status" hidden></div>
        </form>

        <aside class="visit-side">
          <section class="panel visit-guide">
            <h2>방문 스캔 진행 안내</h2>
            <ol class="visit-steps">
              <li><b>일정 조율</b><span>남겨 주신 연락처로 방문 가능한 시간과 출입 안내를 확인해요.</span></li>
              <li><b>방문 LiDAR 스캔 · 실측</b><span>아이폰 Pro LiDAR 스캔과 빌트인 가전 자리 줄자 실측을 진행해요 (약 20~30분).</span></li>
              <li><b>3D 링크 전달 · 가전 배치</b><span>스캔이 끝나면 3D 집 링크를 보내 드려요. 냉장고·식기세척기 크기와 문 열림을 바로 확인해 보세요.</span></li>
            </ol>
            <div class="visit-tip">
              <b>도면 이미지·PDF가 있으신가요?</b>
              <p>방문 신청 전이라도 첫 화면에서 도면을 올리면 지금 바로 우리 집 구조로 가전 배치를 먼저 볼 수 있어요.</p>
              <a class="btn ghost small" href="#/new">도면으로 먼저 시작하기</a>
            </div>
          </section>

          <section class="panel visit-status" id="reqStatusBox">
            <div class="visit-status-head">
              <h2>${tech ? "방문 대기 · 최근 프로젝트" : "내 방문 신청 현황"}</h2>
              ${!user ? `<a class="quiet" href="#" id="vLoginLink">로그인하고 이어보기</a>` : ""}
            </div>
            <div id="reqList"><p class="muted">불러오는 중…</p></div>
          </section>
        </aside>
      </div>
    </div>`;

  const form = document.getElementById("req");
  const contactEl = document.getElementById("vContact");
  const whenEl = document.getElementById("vWhen");
  const whenText = document.getElementById("vWhenText");
  const noteEl = document.getElementById("vNote");
  const doneEl = document.getElementById("reqDone");
  const errBanner = document.getElementById("reqErr");
  const submitBtn = document.getElementById("reqGo");

  const clearErrors = () => {
    errBanner.hidden = true;
    errBanner.textContent = "";
    form.querySelectorAll("[aria-invalid]").forEach((el) => {
      el.removeAttribute("aria-invalid");
      el.removeAttribute("aria-describedby");
    });
    form.querySelectorAll(".visit-err[id^='err-']").forEach((p) => { p.hidden = true; p.textContent = ""; });
  };
  const showFieldError = (field, msg) => {
    const inp = form.elements[field];
    const errEl = document.getElementById(`err-${field}`);
    if (errEl) { errEl.textContent = msg; errEl.hidden = false; }
    if (inp) {
      inp.setAttribute("aria-invalid", "true");
      if (errEl) inp.setAttribute("aria-describedby", errEl.id);
      inp.focus();
    } else {
      errBanner.textContent = msg;
      errBanner.hidden = false;
    }
  };
  form.querySelectorAll("input, textarea").forEach((el) => {
    el.addEventListener("input", () => {
      if (el.getAttribute("aria-invalid") === "true") clearErrors();
    });
  });

  contactEl.addEventListener("input", () => {
    const formatted = formatKoPhone(contactEl.value);
    if (formatted !== contactEl.value) contactEl.value = formatted;
  });

  const syncChipGroup = (container, inputName) => {
    container?.addEventListener("change", () => {
      container.querySelectorAll(".visit-chip").forEach((lbl) => {
        const inp = lbl.querySelector(`input[name="${inputName}"]`);
        lbl.classList.toggle("on", !!inp?.checked);
      });
    });
  };
  syncChipGroup(document.getElementById("vScopes"), "scope");

  const updateWhenPreview = (val) => {
    const nice = formatVisitTime(val);
    whenText.textContent = nice ? `선택한 희망 일시: ${nice}` : "시간을 고르지 않으면 해피콜에서 편한 시간으로 맞춰 드려요.";
    document.querySelectorAll('#vSlots input[name="slot_pick"]').forEach((r) => {
      const match = r.value === val;
      r.checked = match;
      r.closest(".visit-chip")?.classList.toggle("on", match);
    });
  };
  document.getElementById("vSlots")?.addEventListener("change", (e) => {
    const val = e.target?.value ?? "";
    whenEl.value = val;
    updateWhenPreview(val);
    clearErrors();
  });
  whenEl.addEventListener("input", () => updateWhenPreview(whenEl.value));

  const addTag = (txt) => {
    const cur = noteEl.value.trim();
    if (cur.includes(txt)) return;
    noteEl.value = cur ? `${cur}, ${txt}` : txt;
    noteEl.focus();
  };
  document.querySelectorAll("#vNoteTags [data-tag]").forEach((tag) => {
    tag.onclick = () => addTag(tag.dataset.tag);
    tag.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); addTag(tag.dataset.tag); } };
  });

  document.getElementById("vLoginLink")?.addEventListener("click", (e) => {
    e.preventDefault();
    openLogin({ reason: "로그인하면 내 방문 스캔 진행 상태와 3D 결과를 이어서 볼 수 있어요." })
      .then((u) => { if (u) home(); });
  });

  const renderStatus = async () => {
    const box = document.getElementById("reqList");
    if (!box) return;
    if (tech) {
      try {
        const [reqs, ps] = await Promise.all([api("/api/requests"), api("/api/projects")]);
        const pending = reqs.filter((r) => r.kind !== "install" && r.status === "requested").reverse().slice(0, 5);
        const pHtml = ps.length ? ps.slice().reverse().slice(0, 6).map((p) => `
          <li class="visit-item">
            <div class="visit-item-top"><b>${esc(p.name || p.project_id)}</b><span class="badge src">${esc(p.project_id)}</span></div>
            <p class="muted">${esc(p.scan?.scanned_by === "customer" ? "고객 스캔" : "기사 스캔")} · ${esc(p.style?.prompt || "스타일 미정")}</p>
            <div class="row"><a class="btn ghost small" href="#/t/${esc(p.project_id)}">기사 화면</a><a class="btn small" href="#/c/${esc(p.project_id)}?t=${esc(p.share_token)}">고객 결과</a></div>
          </li>`).join("") : `<li class="muted">등록된 프로젝트가 아직 없어요.</li>`;
        const qHtml = pending.length ? pending.map((r) => `
          <li class="visit-item">
            <div class="visit-item-top"><b>${esc(r.customer.name)}</b><span class="badge conditional">대기 · ${esc(r.request_id)}</span></div>
            <p class="muted">${esc(r.address)}${r.preferred_at ? ` · ${esc(formatVisitTime(r.preferred_at) || r.preferred_at)}` : ""}</p>
            <div class="row"><a class="btn primary small" href="#/t?rid=${esc(r.request_id)}">스캔 등록하기</a></div>
          </li>`).join("") : "";
        box.innerHTML = `<ul class="visit-status-list">${qHtml}${pHtml}</ul>`;
      } catch (e) {
        box.innerHTML = `<p class="muted">목록을 불러오지 못했어요: ${esc(e.message)}</p>`;
      }
      return;
    }

    let items = readLocalVisits();
    if (user) {
      try {
        const mine = await api("/api/me/requests");
        const seen = new Set(mine.map((x) => x.request_id));
        items = [...mine.slice().reverse(), ...items.filter((x) => !seen.has(x.request_id))];
      } catch { /* 로컬 내역으로 이어 간다 */ }
    }
    const visits = items.filter((r) => r.kind !== "install");
    if (!visits.length) {
      box.innerHTML = `<p class="muted">${user ? "아직 신청한 방문 스캔이 없어요. 왼쪽에서 신청해 보세요." : "아직 이 기기에서 신청한 내역이 없어요. 방문 스캔을 신청하면 여기에서 접수 번호를 바로 확인할 수 있어요."}</p>`;
      return;
    }
    box.innerHTML = `<ul class="visit-status-list">${visits.slice(0, 5).map((r) => {
      const st = VISIT_STATUS[r.status] || VISIT_STATUS.requested;
      const when = r.preferred_at ? formatVisitTime(r.preferred_at) : "";
      const scp = scopeLabel(r.scope);
      return `<li class="visit-item">
        <div class="visit-item-top"><b>${esc(r.request_id)} · ${esc(r.customer?.name || r.name || "")}</b><span class="badge ${st.tone}">${st.label}</span></div>
        <p class="muted">${esc(r.address || "")}${when ? ` · ${esc(when)}` : ""}${scp ? ` · ${esc(scp)}` : ""}</p>
        ${r.note ? `<p class="visit-item-note">${esc(r.note)}</p>` : ""}
        ${r.status === "scanned" && r.project_id ? `<div class="row"><a class="btn primary small" href="#/c/${esc(r.project_id)}${r.share_token ? `?t=${encodeURIComponent(r.share_token)}` : ""}">3D 우리 집 열기</a></div>` : ""}
      </li>`;
    }).join("")}</ul>`;
  };

  form.onsubmit = async (e) => {
    e.preventDefault();
    clearErrors();
    const raw = Object.fromEntries(new FormData(form));
    const bad = checkVisitRequest(raw);
    if (bad) { showFieldError(bad.field, bad.msg); return; }

    submitBtn.disabled = true;
    submitBtn.classList.add("busy");
    submitBtn.innerHTML = `<i class="spin" aria-hidden="true"></i>접수 중…`;
    try {
      const payload = toRequestPayload(raw);
      const r = await post("/api/requests", payload);
      saveLocalVisit(r);
      const when = r.preferred_at ? formatVisitTime(r.preferred_at) : "해피콜에서 일정 조율";
      const scp = scopeLabel(r.scope);
      doneEl.hidden = false;
      doneEl.innerHTML = `
        <div class="visit-done-top"><span class="badge fit">접수 완료</span><b>요청 번호 ${esc(r.request_id)}</b></div>
        <p>방문 스캔 신청이 접수됐어요. ${esc(r.customer?.contact || payload.contact)}로 확인 연락을 드리고, 스캔이 끝나면 3D 집 링크를 보내 드려요.</p>
        <ul class="visit-done-meta">
          <li><span>주소</span><b>${esc(r.address)}</b></li>
          <li><span>희망 일시</span><b>${esc(when)}</b></li>
          ${scp ? `<li><span>스캔 범위</span><b>${esc(scp)}</b></li>` : ""}
        </ul>
        <div class="row" style="margin-top:12px">
          <a class="btn primary small" href="#/new">도면 먼저 올려보기</a>
          <a class="btn ghost small" href="#" id="reqAgain">다른 집 추가 신청</a>
          ${tech ? `<a class="btn ghost small" href="#/t?rid=${esc(r.request_id)}">기사 화면에서 스캔 등록 →</a>` : ""}
        </div>`;
      doneEl.querySelector("#reqAgain")?.addEventListener("click", (ev) => {
        ev.preventDefault();
        doneEl.hidden = true;
        noteEl.value = "";
        form.elements.address.focus();
      });
      toast(`방문 스캔이 접수됐어요 (${r.request_id})`);
      await renderStatus();
    } catch (err) {
      errBanner.textContent = err.message || "신청을 보내지 못했어요. 잠시 뒤 다시 시도해 주세요";
      errBanner.hidden = false;
    } finally {
      submitBtn.disabled = false;
      submitBtn.classList.remove("busy");
      submitBtn.textContent = "방문 스캔 신청하기";
    }
  };

  renderStatus();
}

// ---------- 공용: 설치 전 확인 목록 ----------
const IC_STATUS = { ok: ["fit", "확인됨"], check: ["conditional", "확인 필요"], blocked: ["no_fit", "안 들어감"], site: ["src", "현장 확인"] };
export async function installCheck(el, pid) {
  let d;
  try { d = await api(`/api/projects/${pid}/install-check`); }
  catch (e) { el.innerHTML = `<p class="muted">목록을 못 불러왔어요: ${esc(e.message)}</p>`; return null; }
  const s = d.summary;
  if (!s.products) { el.innerHTML = `<p class="muted ic-empty">아직 놓은 제품이 없어요. 제품을 놓으면 설치 전에 볼 것을 여기에 정리해 드려요.</p>`; return d; }
  const sum = [`제품 ${s.products}개`, s.blocked ? `안 들어감 ${s.blocked}` : "", s.check ? `확인 필요 ${s.check}` : "", !s.blocked && !s.check ? "모두 들어가요" : "",
    s.walls_to_measure.length ? `줄자로 잴 벽 ${s.walls_to_measure.join(", ")}` : ""].filter(Boolean).join(" · ");
  el.innerHTML = `<p class="ic-sum">${esc(sum)}</p><ul class="ic-list">${d.items.map((it) => `
    <li class="ic-item"><div class="ic-head"><b>${esc(it.name)}</b><span class="badge ${IC_STATUS[it.status][0]}">${it.status === "ok" ? "들어가요" : IC_STATUS[it.status][1]}</span></div>
      <p class="muted ic-dims">${esc(it.sku)} · ${mm(it.dims_mm.w)} × ${mm(it.dims_mm.h)} × ${mm(it.dims_mm.d)} mm${it.wall_id ? ` · 벽 ${esc(it.wall_id)}` : ""}</p>
      <ul class="ic-checks">${it.checks.map((c) => `<li><span class="badge ${IC_STATUS[c.status][0]}">${IC_STATUS[c.status][1]}</span><span>${esc(c.label)}${c.detail ? ` <em class="muted">${esc(c.detail)}</em>` : ""}</span></li>`).join("")}</ul>
      ${it.source_url ? `<a class="src-link" href="${esc(it.source_url)}" target="_blank" rel="noopener">LGE.COM에서 가격 보고 구매하기 ↗</a>` : ""}</li>`).join("")}</ul>
    <p class="hint-sm">‘현장 확인’은 스캔으로 알 수 없어서 방문했을 때 보는 항목이에요.</p>`;
  return d;
}

// 놓아 본 제품 그대로 방문 설치 상담 신청 (고객 화면 "놓은 제품" 탭)
export function installRequestBox(el, pid, project, onDone) {
  if (project.install_request_id) {
    el.innerHTML = `<p class="ok-line">방문 설치 상담 요청을 HouseTwin에 남겼어요. 요청 번호 <b>${esc(project.install_request_id)}</b></p>
      <p class="hint-sm">아직 LG전자 상담 접수와 연결되지 않아서 자동으로 전달되지는 않아요. HouseTwin 기사 화면에서만 볼 수 있으니, 실제 상담은 위 '설치 전 확인 목록'을 복사해 LG전자 고객센터에 알려 주세요.</p>`;
    return;
  }
  el.innerHTML = `<button class="primary" id="irOpen">방문 설치 상담 요청 남기기</button>
    <form id="irForm" hidden>
      <label>이름</label><input name="name" required maxlength="50" autocomplete="name">
      <label>연락처</label><input name="contact" required maxlength="50" inputmode="tel" autocomplete="tel">
      <label>주소</label><input name="address" required maxlength="200" autocomplete="street-address">
      <label>희망 방문 일시 <span class="muted">(선택)</span></label><input name="preferred_at" type="datetime-local">
      <p class="hint-sm">놓은 제품과 설치 전 확인 목록이 HouseTwin 기사 화면에 남아요. LG전자 상담 접수로 자동 전달되지는 않아요.</p>
      <div class="row" style="margin-top:10px"><button class="primary">요청 남기기</button><button type="button" class="ghost" id="irCancel">닫기</button></div>
    </form>`;
  const form = el.querySelector("#irForm"), open = el.querySelector("#irOpen");
  const show = (on) => { form.hidden = !on; open.hidden = on; if (on) form.querySelector("input").focus(); };
  open.onclick = () => show(true);
  el.querySelector("#irCancel").onclick = () => show(false);
  form.onsubmit = guard(async (e) => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(form));
    if (f.preferred_at) f.preferred_at += ":00+09:00"; else delete f.preferred_at;
    const r = await post(`/api/projects/${pid}/install-request`, f);
    toast(`요청을 남겼어요 (${r.request_id})`);
    form.hidden = true;
    onDone();
  });
}

// ---------- 공용: 벽 실측 표 · 도면 ----------
export const BY = { technician: "기사", customer: "고객", floorplan: "도면" };

/** 기사 화면 벽 표: 벽 이름(어디부터 어디까지)과 mm. 칸에 넣은 mm는 m로 바꿔 보낸다 (줄자 눈금대로 cm·m로 넣어도 읽는다).
 *  deg = 평면도를 돌려 그린 각도: 이름의 방향 말(위·왼쪽…)이 평면도와 같게 */
export function wallTable(tbody, pid, room, { by, sel, onChange, deg = 0 }) {
  const names = wallNames(room, deg), mmOf = (m) => (m == null ? "" : Math.round(m * 1000));
  const field = (name, m, extra = "") => `<td><input class="mono" name="${name}" inputmode="numeric" autocomplete="off" size="7" ${extra || `value="${mmOf(m)}"`}></td>`;
  tbody.innerHTML = room.walls.map((w) => { const n = names[w.wall_id];
    return `
    <tr data-row="${w.wall_id}" ${sel === w.wall_id ? 'style="background:var(--lg-soft)"' : ""}>
      <td><b>${esc(n?.name ?? w.wall_id)}</b> <span class="muted mono">${esc(w.wall_id)}</span>${w.measured?.by ? ` <span class="badge src">${w.measured.by === "floorplan" ? "도면 치수" : w.measured.by === "reference" ? "잰 벽 기준" : `${BY[w.measured.by] || esc(w.measured.by)} 실측`}</span>` : ""}
        ${n ? `<br><small class="muted">${esc(wallSpan(n))}</small>` : ""}</td>
      <td class="mono">${fmtMm(w.scanned.length_m)}</td><td class="mono">${fmtMm(w.scanned.height_m)}</td>
      ${field("length_m", w.measured?.length_m, w.measured?.by === "reference" ? `placeholder="${mmOf(w.measured.length_m)}"` : "")}
      ${field("height_m", w.measured?.height_m)}
      ${field("depth_m", w.measured?.depth_m)}
      <td class="row"><button class="small" data-save="${w.wall_id}">저장</button>${w.measured && w.measured.by !== "reference" ? `<button class="small ghost" data-clear="${w.wall_id}">초기화</button>` : ""}</td></tr>`; }).join("");
  const near = (w, name) => (name === "length_m" ? w.scanned.length_m : name === "height_m" ? w.scanned.height_m : 0);
  tbody.querySelectorAll("[data-save]").forEach((b) => (b.onclick = guard(async () => {
    const w = room.walls.find((x) => x.wall_id === b.dataset.save), body = { by };
    for (const i of b.closest("tr").querySelectorAll("input")) {
      if (i.value.trim() === "") continue;
      const m = readLength(i.value, near(w, i.name));
      if (m == null) { toast("mm 숫자로 넣어 주세요 (예: 2946)", true); i.focus(); return; }
      body[i.name] = m;
    }
    if (Object.keys(body).length === 1) { toast("값을 하나 이상 넣어 주세요", true); return; }
    await put(`/api/projects/${pid}/walls/${b.dataset.save}/measured`, body);
    toast(`${names[w.wall_id]?.name ?? w.wall_id} 실측값 저장`);
    onChange();
  })));
  tbody.querySelectorAll("[data-clear]").forEach((b) => (b.onclick = guard(async () => {
    await api(`/api/projects/${pid}/walls/${b.dataset.clear}/measured`, { method: "DELETE" });
    onChange();
  })));
}

export const WALL_HEAD = `<thead><tr><th>벽</th><th>스캔 길이 (mm)</th><th>스캔 높이 (mm)</th><th>실측 길이 (mm)</th><th>실측 높이 (mm)</th><th>벽 앞 깊이 (mm)</th><th></th></tr></thead>`;

/** token: 방금 만든 집처럼 아직 주소에 링크가 없을 때 그 집 링크 토큰 (집을 바꾸는 요청은 링크를 가진 사람만) */
export async function uploadFloorplan(pid, f, token) {
  f = (await planFile(f)) || f;
  const send = () => {
    const fd = new FormData();
    fd.append("file", f, f.name);
    return api(`/api/projects/${pid}/floorplan`, { method: "POST", body: fd, headers: token ? { "x-share-token": token } : {} });
  };
  try {
    return await send();
  } catch (e) {
    if (!e?.status || e.status >= 500) {
      await new Promise((r) => setTimeout(r, 900));
      return send();
    }
    throw e;
  }
}

// 도면을 읽는 동안 화면이 새로 그려져도(자동 저장 등) 도는 원이 사라지지 않게 읽는 중인 집을 기억한다
const readingPlan = new Set();
const READING_HTML = `<div class="drop busy" role="status"><i class="spin" aria-hidden="true"></i>도면을 읽는 중</div>`;

export function floorplanBox(el, pid, project, onChange) {
  if (readingPlan.has(pid)) { el.innerHTML = READING_HTML; return; }
  const fp = project.floorplan;
  const url = apiUrl(`/api/projects/${pid}/files/floorplan?v=${encodeURIComponent(fp?.uploaded_at || "")}`);
  el.innerHTML = fp ? `
      <div class="row"><b>${esc(fp.name)}</b><span class="spacer"></span>
        <a class="btn ghost small" href="${url}" target="_blank" rel="noopener">크게 보기</a><button class="small ghost" id="fpDel">삭제</button></div>
      ${project.scan?.source === "floorplan_image" ? `<p class="hint-sm">이 도면을 읽어서 만든 집이에요.${project.scan.scale_from === "door_width" ? ` ${ROUGH_SCALE}.` : ""}</p>` : fp.applied || fp.note ? `<p class="hint-sm">${esc(planResult(fp))}</p>` : ""}
      ${fp.place ? `<div class="fp-fit"><button class="small${fp.place.found ? " ghost" : " primary"}" id="fpFit">도면에 맞추기</button><span class="hint-sm">스캔한 곳이 도면 어디인지 겹쳐 봐요</span></div>` : ""}
      ${fp.content_type.startsWith("image/") ? `<img class="floorplan" src="${url}" alt="도면">` : `<p class="muted">PDF 도면이 첨부되어 있습니다.</p>`}`
    : `<label class="drop" style="display:block;cursor:pointer">도면 이미지·PDF 올리기<input type="file" id="fpFile" accept="${PLAN_ACCEPT}" hidden></label>`;
  const input = el.querySelector("#fpFile");
  if (input) input.onchange = guard(async () => { if (input.files[0]) {
    readingPlan.add(pid);
    el.innerHTML = READING_HTML;
    const done = await uploadFloorplan(pid, input.files[0]).finally(() => readingPlan.delete(pid)).catch((e) => { onChange(); throw e; });
    toast(planResult(done.floorplan), !!done.floorplan?.note); onChange();
  } });
  const fit = el.querySelector("#fpFit");
  if (fit) fit.onclick = guard(() => openPlanFit(pid, () => onChange()));
  const del = el.querySelector("#fpDel");
  if (del) del.onclick = guard(async () => { await api(`/api/projects/${pid}/floorplan`, { method: "DELETE" }); onChange(); });
}

// ---------- 화면: 기사 ----------
export async function technicianHome() {
  const reqs = await api("/api/requests");
  const ridParam = new URLSearchParams(location.hash.split("?")[1] || "").get("rid") || "";
  const visitPending = reqs.filter((r) => r.kind !== "install" && r.status === "requested").reverse();
  const installs = reqs.filter((r) => r.kind === "install").reverse();
  const reqStatusKo = (s) => ({ requested: "접수 대기", scanned: "스캔 완료" }[s] || s);

  $app.innerHTML = `
    <h1>기사 화면 · 스캔 등록</h1>
    <p class="sub">UGScan RoomPlan 모드로 내보낸 USDZ 파일을 올리면 3D 공간과 벽 치수가 만들어집니다.</p>
    <div class="panel" style="max-width:640px">
      <label for="rid">방문 스캔 요청</label>
      <select id="rid"><option value="">(요청 없이 등록)</option>${reqs.filter((r) => r.kind !== "install").slice().reverse().map((r) => `<option value="${esc(r.request_id)}"${r.request_id === ridParam ? " selected" : ""}>${esc(r.request_id)} · ${esc(r.customer.name)} · ${esc(r.address || "")} (${esc(reqStatusKo(r.status))})</option>`).join("")}</select>
      <label for="by">스캔 주체</label>
      <select id="by"><option value="technician">서비스센터 기사</option><option value="customer">고객 셀프 스캔 (L1)</option></select>
      <label>USDZ 파일</label>
      <div class="drop" id="drop">파일을 끌어다 놓거나 <u>선택</u>하세요<input type="file" id="file" accept=".usdz,.usd,.usda,.usdc" hidden></div>
      <label for="fp">도면 (선택) — 같이 올리면 스캔한 벽 길이를 도면 치수로 맞춥니다</label>
      <input type="file" id="fp" accept="${PLAN_ACCEPT}">
      <div class="row" style="margin-top:12px">
        <a class="muted" href="${apiUrl("/api/samples/synthetic_room.usdz")}">합성 샘플 USDZ 받기</a>
        <span class="spacer"></span>
        <button class="ghost" id="useSample">합성 샘플로 등록</button>
      </div>
    </div>`;
  const ridEl = document.getElementById("rid");
  if (ridParam && [...ridEl.options].some((o) => o.value === ridParam)) ridEl.value = ridParam;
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
  drop.onclick = () => file.click();
  document.getElementById("pick")?.addEventListener("click", () => file.click());
  file.onchange = () => file.files[0] && send(file.files[0], file.files[0].name);
  drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove("over"); const f = e.dataTransfer.files[0]; if (f) send(f, f.name); };
  document.getElementById("useSample").onclick = guard(async () => {
    const b = await (await fetch(apiUrl("/api/samples/synthetic_room.usdz"))).blob();
    send(b, "synthetic_room.usdz");
  });
  if (visitPending.length) {
    $app.insertAdjacentHTML("beforeend", `
      <div class="panel" style="max-width:640px;margin-top:16px">
        <h2>방문 스캔 대기 요청 <span class="badge conditional">${visitPending.length}건</span></h2>
        <ul class="tech-reqs">${visitPending.map((r) => `
          <li class="tech-req">
            <div class="tech-req-top">
              <b>${esc(r.request_id)} · ${esc(r.customer.name)}</b>
              ${r.scope ? `<span class="badge src">${esc(scopeLabel(r.scope))}</span>` : ""}
              ${r.preferred_at ? `<span class="muted">${esc(formatVisitTime(r.preferred_at) || r.preferred_at)}</span>` : ""}
            </div>
            <p class="muted">${esc(r.address)} · <a href="tel:${esc(r.customer.contact)}">${esc(r.customer.contact)}</a></p>
            ${r.note ? `<p class="tech-req-note">${esc(r.note)}</p>` : ""}
            <div class="row"><button type="button" class="small" data-pick-rid="${esc(r.request_id)}">이 요청 선택해 스캔 등록</button></div>
          </li>`).join("")}</ul>
      </div>`);
    document.querySelectorAll("[data-pick-rid]").forEach((btn) => (btn.onclick = () => {
      ridEl.value = btn.dataset.pickRid;
      drop.scrollIntoView({ behavior: "smooth", block: "center" });
      toast(`${btn.dataset.pickRid} 요청을 골랐어요. USDZ 파일을 올려 주세요`);
    }));
  }
  // 고객이 놓아 본 제품으로 넣은 방문 설치 신청: 눌러서 그 집의 설치 전 확인으로 간다
  if (installs.length) $app.insertAdjacentHTML("beforeend", `
    <div class="panel" style="max-width:640px;margin-top:16px"><h2>방문 설치 신청</h2>
      <ul class="list">${installs.map((r) => `<li><a class="proj" href="#/t/${esc(r.project_id)}"><b>${esc(r.request_id)} · ${esc(r.customer.name)}</b>
        <span class="muted">제품 ${r.summary.products}개${r.summary.blocked ? ` · 안 들어감 ${r.summary.blocked}` : ""}${r.summary.check ? ` · 확인 필요 ${r.summary.check}` : ""}${r.preferred_at ? ` · 희망 ${esc(r.preferred_at.slice(0, 16).replace("T", " "))}` : ""}</span></a></li>`).join("")}</ul></div>`);
}

export async function technician(pid) {
  $app.innerHTML = `
    <div class="row"><div><h1>기사 화면 · ${esc(pid)}</h1><p class="sub" id="sub"></p></div><span class="spacer"></span>
      <button class="ghost" id="copy">고객 링크 복사</button><a class="btn" id="open">고객 화면 열기</a></div>
    <div class="grid2">
      <div class="panel"><h2>평면도</h2><svg class="plan" id="plan"></svg>
        <p class="muted" style="font-size:12px;margin:6px 0 0">초록 벽 = 실측 입력됨. 벽을 누르면 아래 표에서 선택됩니다.</p></div>
      <div class="panel"><h2>3D</h2><div class="viewer" id="viewer"><span class="hud" id="hud"></span></div></div>
    </div>
    <div class="panel" style="margin-top:16px"><h2>설치 전 확인</h2><div id="icBox"></div></div>
    <div class="panel" style="margin-top:16px">
      <h2>벽 치수 · 실측 보정 <span class="badge src">선택</span></h2>
      <div class="notice">스캔값만으로도 판정합니다 (스캔 오차 여유 30 mm). 줄자로 잰 값이 있으면 넣어 주세요. 여유 5 mm로 더 촘촘하게 판정하고, 원래 스캔값은 보존됩니다.</div>
      <table>${WALL_HEAD}<tbody id="walls"></tbody></table>
    </div>
    <div class="panel" style="margin-top:16px"><h2>도면 <span class="badge src">선택</span></h2><div id="fpBox"></div></div>`;
  const viewer = makeViewer(document.getElementById("viewer"));
  cleanup.push(() => viewer.dispose());
  let sel = null;
  const load = async () => {
    const [p, room] = await Promise.all([api(`/api/projects/${pid}`), api(`/api/projects/${pid}/room`)]);
    document.getElementById("sub").textContent = `${p.scan.scanned_by === "customer" ? "고객 셀프 스캔" : "기사 스캔"} · 벽 ${room.walls.length} · 문·창 ${room.openings.length} · 가구 ${room.objects.length} · 3D ${p.scene.engine === "blender" ? "Blender" : "치수 박스 미리보기"}`;
    document.getElementById("open").href = `#/c/${pid}?t=${p.share_token}`;
    document.getElementById("copy").onclick = () => navigator.clipboard.writeText(p.customer_url).then(() => toast("고객 링크를 복사했습니다"));
    const svg = document.getElementById("plan");
    const deg = viewTurnDeg(p, room);
    planView(svg, room, { selectedWall: sel, viewDeg: deg });
    svg.onclick = (e) => { const w = e.target.dataset?.wall; if (w) { sel = w; load(); document.querySelector(`[data-row="${w}"] input`)?.focus(); } };
    wallTable(document.getElementById("walls"), pid, room, { by: "technician", sel, onChange: load, deg });
    floorplanBox(document.getElementById("fpBox"), pid, p, load);
    installCheck(document.getElementById("icBox"), pid);
    viewer.load(apiUrl(`/api/projects/${pid}/files/scene.glb`));
    document.getElementById("hud").textContent = "드래그 회전 · 휠 확대";
  };
  await guard(load)();
}
