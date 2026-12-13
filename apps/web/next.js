// 새 화면 시험본(?ui=next)에서만 실린다. 화면 기능은 건드리지 않고, 빈 자리에 그림 하나만 붙인다.
// 최근에 만든 집이 하나도 없을 때(로그인 전 포함) 목록 위에 빈 빌트인 장 그림을 둔다.
// 그림은 Hairline(vendor/hairline, MIT) 엔진과 그 위에 그린 niche.js. 마우스를 올린 칸의 문이 열리고 비어 있는 걸 보여 준다.
(function () {
  var figure = null, handle = null;

  function mountInto(box) {
    if (!figure || !window.HL) return;
    if (handle) { try { handle.destroy(); } catch (e) { /* 이미 지워진 그림 */ } handle = null; }
    HL.inject(document);
    box.innerHTML = '<span class="nx-niche-read" aria-hidden="true"></span><div class="nx-niche-stage"></div>';
    var readEl = box.firstChild, stage = box.lastChild;
    stage.setAttribute("data-hairline", figure.name);
    stage.setAttribute("data-hairline-theme", "light");
    stage.setAttribute("role", "img");
    stage.setAttribute("aria-label", "빈 빌트인 장 그림. 아직 만든 집이 없어요.");
    var svg = HL.mk("svg", { viewBox: "0 0 400 320", "aria-hidden": "true" }, stage);
    var text = "";
    var read = {
      get textContent() { return text; },
      set textContent(v) { text = v == null ? "" : String(v); readEl.textContent = text === "rest" ? "" : text; },
    };
    handle = figure.mount({ stage: stage, svg: svg, read: read }, figure.range[1]);
  }

  // niche.js 끝의 hairline({...})가 이 함수를 부른다
  window.hairline = function (fig) { figure = fig; var box = document.querySelector(".nx-niche"); if (box) mountInto(box); };

  function load(src, then, module) {
    var s = document.createElement("script");
    if (module) s.type = "module"; // 그림 파일의 이름들이 전역에 새지 않게
    s.src = src; s.onload = then;
    document.head.appendChild(s);
  }

  function addNiche() {
    var list = document.getElementById("projects");
    var box = document.querySelector(".nx-niche");
    var empty = list && !list.querySelector("li:not(.muted)");
    if (!empty) { if (box) { box.remove(); if (handle) { handle.destroy(); handle = null; } } return; }
    if (box) return;
    box = document.createElement("div");
    box.className = "nx-niche";
    list.parentNode.insertBefore(box, list);
    if (figure) mountInto(box);
    else if (!window.HL) load("vendor/hairline/kernel.js", function () { load("vendor/hairline/niche.js", null, true); });
  }

  function start() {
    addNiche();
    new MutationObserver(addNiche).observe(document.getElementById("app"), { childList: true, subtree: true });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();

// 첫 화면 주인공 그림: "3D로 만드는 중" 화면의 아나토미 작업대(js/makescene.js)를 첫 화면 가운데에 크게 놓고 계속 돌린다.
// 도면이 들어오고 → 스캐너가 지나가며 벽이 서고 → 가전이 내려앉는다. 보여 주기용이고 판정·계산과는 상관없다.
(function () {
  var scene = null, box = null, frame = 0, t0 = 0, seen = true, io = null;
  var RUN = 7.2, HOLD = 1.8, FADE = 0.5; // 초: 만들기 · 다 된 모습 · 사라졌다 다시 시작
  var STEPS = [[0, "도면이나 스캔을 올리면"], [0.12, "스캐너가 지나가며 벽이 서고"], [0.8, "LG 가전을 놓아 볼 수 있어요"]];
  var still = matchMedia("(prefers-reduced-motion: reduce)").matches;

  function stop() {
    cancelAnimationFrame(frame); frame = 0;
    if (io) { io.disconnect(); io = null; }
    if (scene) { scene.destroy(); scene = null; }
    box = null;
  }

  function stepAt(p) { var n = 0; for (var i = 0; i < STEPS.length; i++) if (p >= STEPS[i][0]) n = i; return n; }

  function tick(now) {
    frame = requestAnimationFrame(tick);
    if (!scene || !seen || document.hidden) { t0 += 16; return; } // 안 보이는 동안은 시계를 멈춘다
    var t = ((now - t0) / 1000) % (RUN + HOLD + FADE);
    var p = Math.min(1, t / RUN);
    scene.set(p);
    // 다시 시작할 때 번쩍 바뀌지 않게: 끝에서 흐려졌다가 처음에 같은 길이로 다시 또렷해진다
    var fade = t > RUN + HOLD ? 1 - (t - RUN - HOLD) / FADE : Math.min(1, t / FADE);
    box.style.setProperty("--nx-fig-fade", fade.toFixed(3));
    var n = stepAt(p);
    var lis = box.querySelectorAll(".nx-fig-steps li");
    for (var i = 0; i < lis.length; i++) lis[i].classList.toggle("on", i === n);
  }

  function mount(hero) {
    box = document.createElement("figure");
    box.className = "nx-fig";
    box.setAttribute("aria-label", "도면을 스캐너가 지나가면 벽이 서고 가전이 놓이는 그림");
    box.innerHTML = '<div class="nx-fig-stage iso"></div><ol class="nx-fig-steps">' +
      STEPS.map(function (s) { return "<li>" + s[1] + "</li>"; }).join("") + "</ol>";
    var bg = hero.querySelector(".hero-bg");
    hero.insertBefore(box, bg || hero.firstChild);
    var mine = box;
    import("./js/makescene.js").then(function (m) {
      if (box !== mine) return; // 그새 다른 화면으로 갔다
      if (!document.querySelector("style[data-anatomy]")) {
        var st = document.createElement("style"); st.dataset.anatomy = ""; st.textContent = m.ISO_CSS; document.head.prepend(st);
      }
      scene = m.createScene(box.querySelector(".nx-fig-stage"));
      if (still) { scene.set(1); box.querySelectorAll(".nx-fig-steps li")[2].classList.add("on"); return; }
      io = new IntersectionObserver(function (es) { seen = es[0].isIntersecting; });
      io.observe(box);
      t0 = performance.now();
      frame = requestAnimationFrame(tick);
    });
  }

  function check() {
    var hero = document.querySelector("#app .hero");
    if (!hero) { if (box) stop(); return; }
    if (box && hero.contains(box)) return;
    if (box) stop();
    mount(hero);
  }

  function start() { check(); new MutationObserver(check).observe(document.getElementById("app"), { childList: true }); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
