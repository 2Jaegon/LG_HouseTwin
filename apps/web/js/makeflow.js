// '3D로 만들기'를 누른 뒤의 흐름: 올리기를 바로 시작하고, 기다리는 동안 우리 집 설문을 먼저 묻고,
// 설문을 마치면 작업대 그림(makescene.js)과 게이지로 남은 과정을 보여 준 뒤 집을 연다.
// 게이지는 실제 신호만 따라간다: 올리기는 보낸 바이트, 그다음은 서버 단계(/api/progress). 한 단계 안에서는
// 천천히 차오르되 다음 단계 경계를 넘지 않는다. 진행값을 지어내지 않는다.
import { api, apiUrl, authToken, esc } from "./core.js";
import { openOnboarding } from "./homeinfo.js";
import { createScene, ISO_CSS } from "./makescene.js";

// 단계마다 게이지 구간 [시작, 끝, 차오르는 빠르기(초)]. 끝 값은 그 단계가 실제로 끝나야 넘는다.
const PLAN_SEGS = {
  upload: [0, 0.08], wait: [0.08, 0.12, 2], read: [0.12, 0.72, 14], scene: [0.72, 0.94, 2.5], save: [0.94, 0.99, 1],
};
const SCAN_SEGS = (extra) => ({
  upload: [0, 0.12], wait: [0.12, 0.2, 1.5], convert: [0.2, 0.56, 3], scene: [0.56, extra ? 0.74 : 0.94, 2.5],
  extra: [0.74, 0.94, 8], save: [0.94, 0.99, 1],
});
const LABEL = {
  upload: (scan) => (scan ? "스캔 파일을 올리는 중" : "도면을 올리는 중"),
  wait: () => "받은 파일을 여는 중",
  convert: () => "스캔에서 벽·문·창을 읽는 중",
  read: () => "도면에서 벽·문·창을 읽는 중",
  scene: () => "3D 모형을 짓는 중",
  extra: () => "도면 치수로 길이를 맞추는 중",
  save: () => "답해 주신 내용을 넣는 중",
  done: () => "완성했어요. 집을 여는 중",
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
 *  집(project)을 돌려준다. 실패하면 화면을 닫고 오류를 던진다. */
export async function makeHome({ scan, plan, extra = null }) {
  addCss();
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
      <p class="mk-eyebrow"><i aria-hidden="true"></i>${scan ? "LiDAR 스캔" : "평면 도면"} → 3D</p>
      <h2 class="mk-title">우리 집을 3D로 만드는 중</h2>
      <div class="mk-stage" id="mkStage"></div>
      <div class="mk-gauge" role="progressbar" aria-labelledby="mkStep" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0">
        <div class="mk-gauge-top"><span id="mkStep">${esc(LABEL.upload(scan))}</span><b id="mkPct">0%</b></div>
        <div class="mk-bar"><i id="mkFill"></i></div>
        <ol class="mk-steps">${steps.map((t) => `<li>${t}</li>`).join("")}</ol>
      </div>
    </div>`;
  const mini = document.createElement("div");
  mini.className = "mk-mini";
  mini.setAttribute("aria-live", "polite");
  mini.innerHTML = `<span id="mkMiniText">3D 만드는 중</span><b id="mkMiniPct">0%</b><i><em id="mkMiniFill"></em></i>`;
  document.body.append(el, mini);
  const $ = (id) => document.getElementById(id);
  const scene = createScene($("mkStage"));
  const gauge = el.querySelector(".mk-gauge");
  const stepsEl = [...el.querySelectorAll(".mk-steps li")];

  let stage = "upload", since = performance.now(), upFrac = 0, shown = 0, finished = false, failed = null, raf = 0;
  const go = (s) => { if (s !== stage && segs[s]) { stage = s; since = performance.now(); } };
  const target = (now) => {
    if (finished) return 1;
    const [lo, hi, tau] = segs[stage];
    if (stage === "upload") return lo + (hi - lo) * upFrac;
    return lo + (hi - lo) * 0.92 * (1 - Math.exp(-(now - since) / 1000 / tau));
  };
  const order = scan ? ["upload", "convert", "scene", ...(extra ? ["extra"] : []), "done"] : ["upload", "read", "scene", "done"];
  const stepIndex = () => {
    const s = finished || stage === "save" ? "done" : stage === "wait" ? order[1] : stage;
    return Math.max(0, order.indexOf(s));
  };
  let last = performance.now();
  const loop = (now) => {
    const dt = Math.min(0.1, (now - last) / 1000);
    last = now;
    const t = target(now);
    shown = Math.max(shown, shown + (t - shown) * (1 - Math.exp(-dt / (finished ? 0.18 : 0.35))));
    if (finished && 1 - shown < 0.002) shown = 1;
    const pct = Math.floor(shown * 100);
    scene.set(shown);
    $("mkFill").style.transform = $("mkMiniFill").style.transform = `scaleX(${shown.toFixed(4)})`;
    $("mkPct").textContent = $("mkMiniPct").textContent = `${pct}%`;
    gauge.setAttribute("aria-valuenow", String(pct));
    const label = (finished ? (shown > 0.97 ? LABEL.done : LABEL[stage === "save" ? "scene" : stage]) : LABEL[stage])(scan); // 게이지가 다 차야 '완성'
    if ($("mkStep").textContent !== label) $("mkStep").textContent = label;
    const miniText = finished ? "3D 완성 · 설문을 마치면 바로 열어요" : `3D 만드는 중 · ${label}`;
    if ($("mkMiniText").textContent !== miniText) $("mkMiniText").textContent = miniText;
    const si = stepIndex();
    stepsEl.forEach((li, i) => { li.classList.toggle("on", i < si || (finished && i === si)); li.classList.toggle("now", i === si && !finished); });
    raf = requestAnimationFrame(loop);
  };
  raf = requestAnimationFrame(loop);
  const close = () => { cancelAnimationFrame(raf); scene.destroy(); el.remove(); mini.remove(); };

  // ---- 설문: 올리기와 동시에 띄운다. 집이 생기기 전이라 답은 들고 있다가 집이 생기면 넣는다 ----
  let answers = null, asked = false, surveyDone;
  const survey = new Promise((r) => (surveyDone = r)).then(() => { asked = true; el.classList.remove("mk-asking"); mini.classList.remove("on"); });
  el.classList.add("mk-asking");
  mini.classList.add("on");
  Promise.all([api("/api/home/template").catch(() => BLANK_HOME), api("/api/catalog")]).then(([home, catalog]) => {
    if (failed || !el.isConnected) return surveyDone();
    openOnboarding({
      home, catalog,
      save: async (a) => { answers = a; },
      later: async () => { answers = "later"; },
      onDone: () => surveyDone(),
    });
  }).catch(() => surveyDone()); // 설문을 못 띄워도 집은 만든다 (본 화면에서 다시 묻는다)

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
  // 설문이 아직이면 끝날 때까지 기다린다 (그동안 위 작은 막대가 '3D 완성'을 알려 준다)
  if (!asked) { finished = true; await survey; } else go("save");
  try {
    // 막 만든 집이라 이 브라우저가 아직 링크를 기억하지 못한다. 집 링크 토큰을 직접 붙여 보낸다
    const headers = { "x-share-token": p.share_token };
    if (answers === "later") await api(`/api/projects/${p.project_id}/home/skip`, { method: "POST", body: "{}", headers });
    else if (answers) await api(`/api/projects/${p.project_id}/home/profile`, { method: "PUT", body: JSON.stringify(answers), headers });
  } catch { /* 답을 못 넣어도 집은 연다. 본 화면에서 다시 묻는다 */ }
  finished = true;
  scene.finish();
  el.classList.add("mk-finish");
  await new Promise((r) => setTimeout(r, 1100));
  close();
  return p;
}
