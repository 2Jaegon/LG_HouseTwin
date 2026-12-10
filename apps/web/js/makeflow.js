// '3D로 만들기'를 누른 뒤의 흐름: 올리기 → (도면이 있으면) 벽 확인(wallcheck.js) → 영역·설비 찍기(건너뛸 수 있음) → 우리 집 설문.
// 집이 생기면 3D 화면을 이 화면 밑에 먼저 열어 그려 두고, 설문은 위에서 한다. 3D가 다 그려지고 설문이 끝나면 바로 보인다.
// 게이지는 실제 신호만 따라간다: 올리기는 보낸 바이트, 그다음은 서버 단계(/api/progress). 한 단계 안에서는
// 천천히 차오르되 다음 단계 경계를 넘지 않는다. 진행값을 지어내지 않는다.
import { api, apiUrl, authToken, esc } from "./core.js";
import { openHomePanel, openOnboarding } from "./homeinfo.js";
import { COVER, createScene, ISO_CSS, letterCorners, UNFOLD_SEC } from "./makescene.js";
import { foldPage, landingMatrix } from "./letterfold.js";
import { stepGauge } from "./makegauge.js";
import { openWallCheck } from "./wallcheck.js";
import { MADE, waitScene } from "./sceneready.js";

// 단계마다 게이지 구간 [시작, 끝, 차오르는 빠르기(초)]. 끝 값은 그 단계가 실제로 끝나야 넘는다.
const PLAN_SEGS = {
  upload: [0, 0.08], wait: [0.08, 0.12, 2], read: [0.12, 0.62, 14], scene: [0.62, 0.72, 2.5], draw: [0.72, 0.99, 3],
};
const SCAN_SEGS = (extra) => ({
  upload: [0, 0.12], wait: [0.12, 0.2, 1.5], convert: [0.2, 0.56, 3], scene: [0.56, extra ? 0.68 : 0.8, 2.5],
  ...(extra ? { extra: [0.68, 0.8, 8] } : {}), draw: [0.8, 0.99, 3], // 도면을 같이 안 올렸으면 '도면 맞추기' 단계가 없다
});
const LABEL = {
  upload: (scan) => (scan ? "스캔 파일을 올리는 중" : "도면을 올리는 중"),
  wait: () => "받은 파일을 여는 중",
  convert: () => "스캔에서 벽·문·창을 읽는 중",
  read: () => "도면에서 벽·문·창을 읽는 중",
  scene: () => "3D 모형을 짓는 중",
  extra: () => "도면 치수로 길이를 맞추는 중",
  draw: () => "3D 화면을 그리는 중",
  done: (_, asking) => (asking ? "3D가 준비됐어요. 질문을 마치면 바로 열려요" : "완성했어요. 집을 여는 중"),
};

// 서버가 아직 /api/home/template을 모를 때(서버보다 웹이 먼저 배포됐을 때) 쓰는 빈 설문. 서버 표(service_home.py)와 같게 둔다
const WET = ["power", "water", "drain"];
const BLANK_HOME = {
  pending: true, owned: [], pins: [], suggestions: { owned: [], pins: [] },
  profile: { people: "unknown", remodel: "unknown", planned: [], spaces: {
    kitchen: { on: false, sink: "unknown", utility: "unknown" }, living: { on: false, utility: "unknown" },
    veranda: { on: false, utility: "unknown" }, other: { on: false, utility: "unknown" } } },
  utility_needs: { dishwasher: WET, washer: WET, wash_tower: WET, washer_dryer: WET, water_purifier: ["power", "water"] },
  space_cats: { kitchen: ["cooktop", "dishwasher", "freezer", "kimchi_refrigerator", "microwave", "oven", "refrigerator", "water_purifier", "wine_cellar"],
    veranda: ["dryer", "wash_tower", "washer", "washer_dryer"] },
};

function send(url, fd, onUp) {
  return new Promise((resolve, reject) => {
    const x = new XMLHttpRequest();
    x.open("POST", url);
    const tok = authToken();
    if (tok) x.setRequestHeader("authorization", `Bearer ${tok}`);
    x.upload.onprogress = (e) => e.lengthComputable && onUp(e.loaded / e.total);
    x.upload.onload = () => onUp(1);
    x.onload = () => {
      let d = {};
      try { d = JSON.parse(x.responseText); } catch { /* 본문 없음 */ }
      if (x.status >= 200 && x.status < 300) return resolve(d);
      const err = new Error(typeof d.detail === "string" ? d.detail : d.detail ? JSON.stringify(d.detail) : "3D로 만들지 못했어요");
      err.status = x.status;
      reject(err);
    };
    x.onerror = () => reject(new Error("서버에 연결하지 못했어요. 잠시 뒤 다시 눌러 주세요"));
    x.send(fd);
  });
}

let cssDone = false;
function addCss() {
  if (cssDone) return;
  cssDone = true;
  const s = document.createElement("style");
  s.dataset.anatomy = "";
  s.textContent = ISO_CSS;
  document.head.prepend(s); // make.css가 뒤에서 색을 LG 톤으로 덮는다
}

/** scan(USDZ)·plan(도면) 중 하나 이상으로 집을 만든다. extra(p)는 스캔으로 집을 만든 뒤 도면을 맞추는 일.
 *  open(p)는 3D 화면을 여는 일: 집이 생기면 이 화면 밑에서 먼저 연다.
 *  fold면 지금 화면이 편지처럼 접혀 작업대로 날아간다 (동작 줄이기를 켰으면 접지 않는다).
 *  집(project)을 돌려준다. 실패하면 화면을 닫고 오류를 던진다. */
export async function makeHome({ scan, plan, extra = null, open, fold = false }) {
  addCss();
  const folding = fold && !matchMedia("(prefers-reduced-motion: reduce)").matches;
  const sources = folding ? [...document.querySelectorAll("header.top, #app")] : [];
  const drawing = !!(plan || extra); // 도면이 있으면 설문 전에 벽부터 확인한다
  const segs = scan ? SCAN_SEGS(!!extra) : PLAN_SEGS;
  const job = `mk_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 10)}`;
  const el = document.createElement("section");
  el.className = "mk iso";
  el.dataset.theme = "light";
  el.setAttribute("role", "dialog");
  el.setAttribute("aria-modal", "true");
  el.setAttribute("aria-label", "우리 집을 3D로 만드는 중");
  const steps = scan ? ["올리기", "벽·문 읽기", "3D 짓기", ...(extra ? ["도면 맞추기"] : []), "완성"] : ["올리기", "도면 읽기", "3D 짓기", "완성"];
  el.innerHTML = `<div class="mk-card">
      <h2 class="mk-title">우리 집을 3D로 만드는 중</h2>
      <div class="mk-stage" id="mkStage"></div>
      <div class="mk-gauge" role="progressbar" aria-labelledby="mkStep" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0">
        <div class="mk-gauge-top"><span id="mkStep">${esc(LABEL.upload(scan))}</span><b id="mkPct">0%</b></div>
        <div class="mk-bar"><i id="mkFill"></i></div>
        <ol class="mk-steps">${steps.map((t) => `<li>${t}</li>`).join("")}</ol>
      </div>
    </div>`;
  if (folding) el.classList.add("mk-await"); // 편지가 날아오기 직전까지 카드는 숨겨 둔다
  document.body.append(el);
  const under = [...document.querySelectorAll("header.top, #app")]; // 밑에 가려진 화면은 Tab·누르기가 닿지 않게
  const cover = (on) => under.forEach((x) => (x.inert = on));
  cover(true);
  const $ = (id) => document.getElementById(id);
  const scene = createScene($("mkStage"), { letter: folding });
  // 접는 동안에도 올리기와 게이지는 이미 돈다. 편지가 내려앉으면(실패해도) 작업대 그림을 이어 간다
  const letter = folding ? foldPage({
    sources, cover: COVER,
    reveal: () => el.classList.remove("mk-await"),
    target: (W, H) => landingMatrix({ W, H, stage: $("mkStage").querySelector("svg").getBoundingClientRect(), corners: letterCorners() }),
  }) : null;
  letter?.done.catch(() => {}).finally(() => { el.classList.remove("mk-await"); scene.land(); });
  const gauge = el.querySelector(".mk-gauge");
  const stepsEl = [...el.querySelectorAll(".mk-steps li")];

  // 게이지는 올리기부터 바로 돈다. 실제 진행(target)을 넘지 않고, 3D를 다 그렸다는 신호가 와야 100 %가 된다.
  let stage = "upload", since = performance.now(), upFrac = 0, shown = 0, drawn = false, failed = null, raf = 0;
  const go = (s) => { if (s !== stage && segs[s]) { stage = s; since = performance.now(); } };
  const target = (now) => {
    if (drawn) return 1;
    const [lo, hi, tau] = segs[stage];
    if (stage === "upload") return lo + (hi - lo) * upFrac;
    return lo + (hi - lo) * 0.92 * (1 - Math.exp(-(now - since) / 1000 / tau));
  };
  const SEG_ORDER = Object.keys(segs);
  const stageAt = (v) => SEG_ORDER.reduce((cur, k) => (v >= segs[k][0] ? k : cur), SEG_ORDER[0]); // 게이지가 지금 있는 단계
  const order = scan ? ["upload", "convert", "scene", ...(extra ? ["extra"] : []), "done"] : ["upload", "read", "scene", "done"];
  let last = performance.now();
  // 게이지는 그린 횟수가 아니라 실제로 흐른 시간만큼 간다. 화면이 느리게 그려져도 같은 시간에 끝난다
  const tick = (now) => {
    const dt = (now - last) / 1000;
    last = Math.max(last, now);
    shown = stepGauge(shown, target(now), dt, drawn ? 0.6 : undefined); // 3D를 다 그렸으면 기다리게 하지 않는다
    const pct = Math.floor(shown * 100);
    scene.set(shown);
    $("mkFill").style.transform = `scaleX(${shown.toFixed(4)})`;
    $("mkPct").textContent = `${pct}%`;
    gauge.setAttribute("aria-valuenow", String(pct));
    const s = shown >= 1 ? "done" : stageAt(shown);
    const label = LABEL[s](scan, el.classList.contains("mk-asking"));
    if ($("mkStep").textContent !== label) $("mkStep").textContent = label;
    const si = Math.max(0, order.indexOf(s === "wait" ? order[1] : s === "draw" ? "scene" : s));
    stepsEl.forEach((li, i) => { li.classList.toggle("on", i < si || (s === "done" && i === si)); li.classList.toggle("now", i === si && s !== "done"); });
  };
  const frame = (now) => { tick(now); raf = requestAnimationFrame(frame); };
  raf = requestAnimationFrame(frame);
  // 탭이 뒤에 있으면 브라우저가 화면 그리기(requestAnimationFrame)를 멈춘다. 그때도 게이지가 가서 집이 열리게 타이머로도 민다
  const beat = setInterval(() => tick(performance.now()), 250);
  const close = () => { letter?.cancel(); cancelAnimationFrame(raf); clearInterval(beat); scene.destroy(); el.remove(); cover(false); };

  // ---- 설문: 답은 들고 있다가 집이 생기면 넣는다. 도면이 있으면 벽 확인 뒤에 띄운다 ----
  let answers = null;
  const form = Promise.all([api("/api/home/template").catch(() => BLANK_HOME), api("/api/catalog")]);
  form.catch(() => {}); // 못 받으면 ask()가 건너뛴다
  const ask = () => new Promise((resolve) => {
    form.then(([home, catalog]) => {
      if (failed || !el.isConnected) return resolve();
      el.classList.add("mk-asking");
      openOnboarding({
        home, catalog,
        save: async (a) => { answers = a; },
        later: async () => { answers = "later"; },
        onDone: () => resolve(),
      });
    }).catch(() => resolve()); // 설문을 못 띄워도 집은 만든다 (본 화면에서 다시 묻는다)
  }).then(() => el.classList.remove("mk-asking"));
  let survey = null; // 설문은 영역·설비 찍기 다음에

  // ---- 올리기와 서버 단계 따라가기 ----
  const fd = new FormData();
  fd.append("file", scan || plan, (scan || plan).name);
  fd.append("job", job);
  if (scan) fd.append("scanned_by", "customer");
  let poll = 0;
  const watch = () => {
    poll = setInterval(async () => {
      const r = await api(`/api/progress/${job}`).catch(() => null);
      if (r?.stage && r.stage !== "done" && r.stage !== "error") go(r.stage);
    }, 450);
  };
  let p;
  try {
    p = await send(scan ? apiUrl("/api/projects") : apiUrl("/api/projects/from-plan"), fd, (f) => {
      upFrac = Math.max(upFrac, f);
      if (f >= 1 && stage === "upload") { go("wait"); if (!poll) watch(); }
    });
    clearInterval(poll);
    if (extra) { go("extra"); await extra(p); }
  } catch (e) {
    clearInterval(poll);
    failed = e;
    document.querySelector(".onb")?.remove();
    close();
    throw e;
  }
  const pid = p.project_id;
  // 벽 확인·영역 찍기 창이 편지를 가리지 않게: 편지가 내려앉아 펼쳐지고 스캐너가 출발하는 데까지는 보여 준다
  if (letter) await letter.done.catch(() => {}).then(() => new Promise((r) => setTimeout(r, UNFOLD_SEC * 1000 + 900)));
  if (drawing && (await openWallCheck({ pid, token: p.share_token })) === "left") { close(); return p; }
  // 벽 확인 다음: 영역(주방·거실…)과 콘센트·급수·배수를 한 화면에서 찍는다. 모르면 건너뛴다 (편집기에서 다시 열 수 있다)
  const room = await api(`/api/projects/${pid}/room`).catch(() => null);
  if (room?.walls?.length) await openHomePanel({ pid, room, placements: [], first: true, token: p.share_token }).done;

  // ---- 3D 화면을 밑에 먼저 열어 받고 그려 둔다. 설문은 그 위에서 ----
  go("draw");
  shown = Math.max(shown, segs.draw[0]); // 읽기·짓기는 실제로 끝났다 (벽 확인을 하는 동안 게이지가 뒤처져 있다)
  waitScene(pid).then(() => (drawn = true));
  // 뒤로 가기 등으로 이 집을 떠나면 덮은 화면도 같이 치운다
  let leave;
  const left = new Promise((r) => (leave = () => { if (!location.hash.startsWith(`#/c/${pid}`)) r("left"); }));
  window.addEventListener("hashchange", leave);
  open(p);
  survey ??= ask();
  const full = new Promise((r) => { const see = () => (shown >= 1 || !el.isConnected ? r() : setTimeout(see, 80)); see(); }); // 게이지가 다 찰 때까지
  const saved = survey.then(async () => { // 화면을 넘기는 것은 저장을 기다리지 않는다
    try {
      // 막 만든 집이라 이 브라우저가 아직 링크를 기억하지 못할 수 있다. 집 링크 토큰을 직접 붙여 보낸다
      const headers = { "x-share-token": p.share_token };
      if (answers === "later") await api(`/api/projects/${pid}/home/skip`, { method: "POST", body: "{}", headers });
      else if (answers) await api(`/api/projects/${pid}/home/profile`, { method: "PUT", body: JSON.stringify(answers), headers });
    } catch { /* 답을 못 넣어도 집은 연다. 본 화면에서 다시 묻는다 */ }
  });
  const how = await Promise.race([Promise.all([survey, full]), left]);
  window.removeEventListener("hashchange", leave);
  if (how === "left") {
    document.querySelector(".onb")?.remove();
    close();
    return p;
  }
  scene.finish();
  el.classList.add("mk-finish");
  await new Promise((r) => setTimeout(r, 250));
  close();
  saved.then(() => document.dispatchEvent(new Event(MADE))); // 답이 들어간 뒤에 알려야 본 화면이 설문을 또 묻지 않는다
  return p;
}
