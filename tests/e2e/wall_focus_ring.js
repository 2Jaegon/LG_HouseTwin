// 벽 고치기 화면에서 벽을 누를 때 커다란 검은 알약이 뜨지 않는지.
// 지예 점검(2026-12-08): 벽을 지우려고 누르면 이상한 검은 버튼이 크게 보였다.
// 원인: 벽(SVG 선)은 키보드로도 고르게 tabindex가 있어 누르면 초점을 받는데, 브라우저 초점 테두리가
// 도면 좌표(m) 그대로 그려져 1 px 테두리가 1 m 굵기가 됐다.
//   uv run lgb-api   (다른 창)
//   node tests/e2e/wall_focus_ring.js [http://localhost:8000]
// 서버의 벽 데이터는 쓰지 않는다: 벽 확인 API 응답을 이 스크립트가 정해 준다.
const { chromium } = require("playwright");

const BASE = process.argv[2] || "http://localhost:8000";
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

const WALLS = {
  needed: true, turn_deg: 0, labels: [], openings: [], image: null,
  walls: [
    { id: "w1", start: [0, 0], end: [6, 0], thickness_m: 0.2, height_m: 2.4 },
    { id: "w2", start: [6, 0], end: [6, 4], thickness_m: 0.2, height_m: 2.4 },
    { id: "w3", start: [6, 4], end: [0, 4], thickness_m: 0.2, height_m: 2.4 },
    { id: "w4", start: [0, 4], end: [0, 0], thickness_m: 0.2, height_m: 2.4 },
    { id: "w5", start: [3, 0], end: [3, 4], thickness_m: 0.1, height_m: 2.4 },
  ],
};

(async () => {
  const browser = await chromium.launch({ channel: process.env.PW_CHANNEL }); // PW_CHANNEL=chrome 이면 PC에 깔린 Chrome
  for (const [label, opts] of [["PC", { viewport: { width: 1280, height: 800 } }], ["폰", { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true }]]) {
    const page = await (await browser.newContext(opts)).newPage();
    await page.route("**/api/projects/p_test/walls/check", (r) => r.fulfill({ json: WALLS }));
    await page.goto(BASE + "/");
    await page.evaluate(() => import("/js/wallcheck.js").then((m) => { m.openWallCheck({ pid: "p_test", again: true }); }));
    await page.waitForSelector('.wc-wall[data-wall="w5"]', { state: "attached" });
    // 세로 벽은 폭이 0인 상자라 Playwright가 '안 보임'으로 본다: 가운데 점을 직접 잰다
    const at = await page.evaluate(() => { const b = document.querySelector('.wc-wall[data-wall="w5"]').getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]; });
    const ring = () => page.evaluate(() => {
      const a = document.activeElement, s = getComputedStyle(a);
      return { tag: a.tagName, wall: a.dataset?.wall || null, outline: s.outlineStyle, width: s.outlineWidth, stroke: s.stroke,
        tap: getComputedStyle(document.querySelector(".wc-stage svg")).webkitTapHighlightColor };
    });

    // 누르고 있는 동안(지우기 전) 벽에 초점이 가도 테두리는 없어야 한다
    await page.mouse.move(...at);
    await page.mouse.down();
    let r = await ring();
    check(`${label}: 벽을 누르는 동안 초점 테두리 없음`, r.outline === "none", JSON.stringify(r));
    await page.mouse.up();
    const gone = await page.locator('.wc-wall[data-wall="w5"]').getAttribute("class");
    check(`${label}: 누르면 벽이 지워진다 (기능 그대로)`, gone.includes("gone"), gone);
    check(`${label}: 손가락으로 눌러도 회색 덮개가 안 생긴다`, r.tap === "rgba(0, 0, 0, 0)", r.tap);

    // 키보드로 고를 때는 테두리 대신 벽 선 색으로 보여 준다
    await page.locator('.wc-wall[data-wall="w1"]').focus();
    await page.keyboard.press("Tab");
    r = await ring();
    check(`${label}: 키보드 초점도 m 단위 테두리 없음`, r.tag === "line" && r.outline === "none", JSON.stringify(r));
    await page.close();
  }
  await browser.close();
  console.log(failed ? `${failed}개 실패` : "모두 통과");
  process.exit(failed ? 1 : 0);
})();
