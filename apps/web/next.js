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
