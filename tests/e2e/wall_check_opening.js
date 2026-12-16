// 벽 확인 화면(처음 만들기·'벽 수정')에서 문·창 자리를 눌러도 문·창이 아니라 그 벽이 골라지는지.
// 지예(2026-12-16): 벽 제거·확장할 때 벽이 아니라 문이나 창이 골라져서 불편했다.
// 문·창은 창·문 모드에서 고치고, 벽을 고르는 곳에서는 문·창 자리를 눌러도 그 벽이다.
// 지예(12-16, 집도면+스캔): 그려진 문짝·여는 호를 누르면 옆 벽이 빠지거나 아무 일도 없었다. 문짝·호도 그 문의 벽이다.
// 지예(12-16): 제거하기에서 누른 자리에 문·창이 있으면 벽/문/창 중 지울 것을 고른다 (작은 메뉴). 문·창이 없으면 바로 벽.
//   uv run lgb-api   (다른 창)
//   node tests/e2e/wall_check_opening.js [http://localhost:8000]
// 서버의 벽 데이터는 쓰지 않는다: 벽 확인 API 응답을 이 스크립트가 정해 준다.
const { chromium } = require("playwright");

const BASE = process.argv[2] || "http://localhost:8000";
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

const WALLS = {
  needed: true, turn_deg: 0, labels: [], image: null,
  walls: [
    { id: "w1", start: [0, 0], end: [6, 0], thickness_m: 0.2, height_m: 2.4 },
    { id: "w2", start: [6, 0], end: [6, 4], thickness_m: 0.2, height_m: 2.4 },
    { id: "w3", start: [6, 4], end: [0, 4], thickness_m: 0.2, height_m: 2.4 },
    { id: "w4", start: [0, 4], end: [0, 0], thickness_m: 0.2, height_m: 2.4 },
    { id: "w5", start: [3, 0], end: [3, 4], thickness_m: 0.1, height_m: 2.4 },
    { id: "w6", start: [3, 1.35], end: [6, 1.35], thickness_m: 0.1, height_m: 2.4 }, // 문 경첩 바로 옆 벽
  ],
  openings: [
    { id: "d1", wall_id: "w5", type: "door", offset_m: 1.5, width_m: 0.9, height_m: 2.1, sill_m: 0 },
    { id: "win1", wall_id: "w1", type: "window", offset_m: 1, width_m: 3, height_m: 1.2, sill_m: 0.9 },
  ],
};

(async () => {
  const browser = await chromium.launch({ channel: process.env.PW_CHANNEL, executablePath: process.env.CHROME_PATH });
  for (const [label, opts] of [["PC", { viewport: { width: 1280, height: 800 } }], ["폰", { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true }]]) {
    const ctx = await browser.newContext({ ...opts, serviceWorkers: "block" });
    const page = await ctx.newPage();
    await page.route("**/api/projects/p_test/walls/check", (r) => r.fulfill({ json: WALLS }));
    await page.goto(BASE + "/", { waitUntil: "domcontentloaded" });
    await page.evaluate(() => import("/js/wallcheck.js").then((m) => { m.openWallCheck({ pid: "p_test", again: true }); }));
    await page.waitForSelector('.wc-wall[data-wall="w5"]', { state: "attached" });
    // 문·창 가운데 점 (화면 좌표): 벽 선 위 그 자리
    const at = (id) => page.evaluate((id) => {
      const el = [...document.querySelectorAll("#wcOpenings .wc-op")].find((x) => x.getAttribute("aria-label")?.startsWith(id === "d1" ? "문" : "창"));
      const b = el.getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2];
    }, id);
    const tap = async (p) => { if (opts.hasTouch) await page.touchscreen.tap(...p); else await page.mouse.click(...p); await page.waitForTimeout(200); };
    const cls = (w) => page.locator(`.wc-wall[data-wall="${w}"]`).getAttribute("class");
    const menu = () => page.evaluate(() => [...document.querySelectorAll(".rm-choice [data-rm]")].map((b) => b.textContent));
    const choose = async (k) => { await page.locator(".rm-choice [data-rm]").nth(k === "wall" ? 0 : 1).click(); await page.waitForTimeout(150); }; // 벽 다음이 그 벽의 문·창
    const opGone = (lab) => page.evaluate((lab) => [...document.querySelectorAll("#wcOpenings .wc-op")].some((x) => x.getAttribute("aria-label")?.startsWith(lab) && x.classList.contains("gone")), lab);

    // 제거하기: 문 자리를 누르면 그 벽이 지워진다 (문만 빠지지 않는다)
    // 처음은 제거하기 (단추는 누르지 않는다: 화면이 좁으면 도면 위에 겹쳐 있다)
    // 문·창 없는 벽 자리는 메뉴 없이 바로 벽
    await tap(await page.evaluate(() => { const l = document.querySelector('.wc-wall[data-wall="w2"]'), q = l.ownerSVGElement.createSVGPoint(); q.x = 6; q.y = 3.5; const r = q.matrixTransform(l.getScreenCTM()); return [r.x, r.y]; }));
    check(`${label}: 문·창 없는 자리는 고르기 없이 바로 벽이 지워진다`, (await cls("w2")).includes("gone") && !(await menu()).length, await cls("w2"));
    await page.evaluate(() => document.querySelector('.wc-wall[data-wall="w2"]').dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true })));
    // 문 달린 벽은 문 자리가 아닌 곳을 눌러도 벽·문 중 고른다 (지예 12-16: 벽을 누르면 창·문도 지울 수 있게)
    const w5End = await page.evaluate(() => { const l = document.querySelector('.wc-wall[data-wall="w5"]'), q = l.ownerSVGElement.createSVGPoint(); q.x = +l.getAttribute("x1") + (+l.getAttribute("x2") - +l.getAttribute("x1")) * 0.2; q.y = +l.getAttribute("y1") + (+l.getAttribute("y2") - +l.getAttribute("y1")) * 0.2; const r = q.matrixTransform(l.getScreenCTM()); return [r.x, r.y]; });
    await tap(w5End);
    check(`${label}: 문 달린 벽의 문 아닌 곳을 눌러도 벽·문 중 고르는 메뉴`, JSON.stringify(await menu()) === JSON.stringify(["벽 지우기", "문 지우기"]) && !(await cls("w5")).includes("gone"), JSON.stringify(await menu()));
    await page.keyboard.press("Escape"); await page.waitForTimeout(150);
    await tap(await at("d1"));
    check(`${label}: 문 자리를 누르면 벽·문 중 고르는 메뉴`, JSON.stringify(await menu()) === JSON.stringify(["벽 지우기", "문 지우기"]), JSON.stringify(await menu()));
    await choose("op");
    check(`${label}: '문 지우기'는 문만 빠지고 벽은 남는다`, (await opGone("문")) && !(await cls("w5")).includes("gone"), await cls("w5"));
    await page.locator("#wcUndo").click(); await page.waitForTimeout(150);
    check(`${label}: 되돌리기로 문이 돌아온다`, !(await opGone("문")), "");
    await tap(await at("d1"));
    await page.keyboard.press("Escape"); await page.waitForTimeout(150);
    check(`${label}: Esc는 아무것도 안 지우고 메뉴만 닫는다`, !(await menu()).length && !(await cls("w5")).includes("gone") && !(await opGone("문")), "");
    await tap(await at("d1")); await choose("wall");
    check(`${label}: '벽 지우기'는 그 벽이 지워진다`, (await cls("w5")).includes("gone"), await cls("w5"));
    await tap(await page.evaluate(() => { const b = document.querySelector('.wc-wall[data-wall="w5"]').getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]; }));
    check(`${label}: 다시 누르면 벽이 살아난다`, !(await cls("w5")).includes("gone"), await cls("w5"));
    // 문짝(경첩 쪽)과 여는 호: 화면에 그린 선 위 점
    const swing = (f) => page.evaluate((f) => { const s = document.querySelector("#wcOpenings .wc-swing"), q = s.getPointAtLength(s.getTotalLength() * f), r = q.matrixTransform(s.getScreenCTM()); return [r.x, r.y]; }, f);
    for (const [name, f] of [["문짝", 0.15], ["여는 호", 0.7]]) {
      const p = await swing(f);
      if (!opts.hasTouch) { await page.mouse.move(...p); check(`${label}: ${name}에 마우스를 올리면 문이 달린 벽이 칠해진다`, (await cls("w5")).includes("hot") && !(await cls("w6")).includes("hot"), `${await cls("w5")} · ${await cls("w6")}`); }
      await tap(p); await choose("wall");
      check(`${label}: ${name}을 누르고 벽을 고르면 문이 달린 벽이 지워진다 (옆 벽 아님)`, (await cls("w5")).includes("gone") && !(await cls("w6")).includes("gone"), `${await cls("w5")} · ${await cls("w6")}`);
      await page.evaluate(() => { for (const w of ["w5", "w6"]) { const l = document.querySelector(`.wc-wall[data-wall="${w}"]`); if (l.classList.contains("gone")) l.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true })); } });
    }
    await tap(await at("win1"));
    check(`${label}: 창 자리를 누르면 벽·창 중 고르는 메뉴`, JSON.stringify(await menu()) === JSON.stringify(["벽 지우기", "창 지우기"]), JSON.stringify(await menu()));
    await choose("wall");
    check(`${label}: 창 자리에서 벽을 고르면 그 벽이 지워진다`, (await cls("w1")).includes("gone"), await cls("w1"));
    await tap(await at("win1").catch(() => null) || [0, 0]).catch(() => {});
    await page.close();

    // 확장·높이: 창 자리를 누르면 창이 아니라 그 벽이 골라진다
    const p2 = await ctx.newPage();
    await p2.route("**/api/projects/p_test/walls/check", (r) => r.fulfill({ json: WALLS }));
    await p2.goto(BASE + "/", { waitUntil: "domcontentloaded" });
    await p2.evaluate(() => import("/js/wallcheck.js").then((m) => { m.openWallCheck({ pid: "p_test", again: true }); }));
    await p2.waitForSelector('.wc-wall[data-wall="w1"]', { state: "attached" });
    await p2.evaluate(() => document.querySelector('[data-mode="expand"]').click());
    const win = await p2.evaluate(() => { const el = [...document.querySelectorAll("#wcOpenings .wc-op")].find((x) => x.getAttribute("aria-label")?.startsWith("창")); const b = el.getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]; });
    if (opts.hasTouch) await p2.touchscreen.tap(...win); else await p2.mouse.click(...win);
    await p2.waitForTimeout(200);
    const head = await p2.locator("#wcCard h3").textContent().catch(() => null);
    const sel = await p2.locator('.wc-wall[data-wall="w1"]').getAttribute("class");
    check(`${label}: 확장·높이에서 창 자리를 누르면 그 벽 카드`, head === "벽 고치기" && sel.includes("sel"), `${head} · ${sel}`);
    await ctx.close();
  }
  await browser.close();
  console.log(failed ? `${failed}개 실패` : "모두 통과");
  process.exit(failed ? 1 : 0);
})();
