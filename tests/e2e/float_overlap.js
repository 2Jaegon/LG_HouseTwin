// 화면 위에 떠 있는 단추·카드(하우니 단추·말풍선, 구매·설치, 우리 집 맞추기, 3D 위 도구줄 등)가 서로 겹치지 않는지 잰다.
//   node tests/e2e/float_overlap.js "<집 화면 주소 #/c/p_…?t=…>" [스크린샷 폴더]
//   배포 전: LOCAL_WEB=apps/web 을 붙이면 운영 집 화면에 이 폴더의 CSS·JS를 끼워 잰다
// 창 폭(PC·태블릿·휴대폰) × 사이드바 펼침·접힘 × 구매·설치 접힘·펼침 × 맞추기 카드 있음·없음마다 본다.
// 하우니 말풍선은 억지로 띄워 둔 채 잰다 (뜰 수 있는 때 겹치면 안 되니까). 놓인 제품이 있으면 첫 제품을 골라 도구 막대도 띄운다.
// 한 상자가 다른 상자를 통째로 품은 경우(도구줄 안의 스위치 등)는 겹침으로 치지 않는다.
let pw; try { pw = require("playwright"); } catch { pw = require("playwright-core"); }
const { chromium } = pw;
const URL_ = process.argv[2], SHOT = process.argv[3] || "";
const SEL = [".bot-btn", ".bot-hint", ".side .order-bar", ".setup-guide", ".canvas .minimap", ".fit-badge", ".need-tag",
  ".view-stack .vbtn", ".canvas > .sim-switches", "#simctl", "#simFold", "#actBar", ".toast", ".lib-fold", ".kit-bar", ".sheet-fold"];
const VPS = [[1440, 900], [1280, 720], [1024, 768], [960, 640], [820, 1180], [768, 1024], [390, 844]];
(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, headless: true });
  const bad = [];
  for (const [w, h] of VPS) {
    const ctx = await b.newContext({ viewport: { width: w, height: h }, isMobile: w < 500, hasTouch: w < 500, serviceWorkers: "block" });
    const p = await ctx.newPage();
    if (process.env.LOCAL_WEB) await p.route(/\.(css|js)(\?|$)/, async (rt) => { // 배포 전 확인: 운영 집에 이 폴더의 웹 파일을 끼워 본다
      const f = require("path").join(process.env.LOCAL_WEB, new URL(rt.request().url()).pathname);
      if (new URL(rt.request().url()).host === new URL(URL_).host && !/config\.js$/.test(f) && require("fs").existsSync(f)) return rt.fulfill({ path: f });
      return rt.continue();
    });
    await p.goto(URL_, { waitUntil: "domcontentloaded" });
    await p.waitForSelector(".studio .canvas", { timeout: 60000 }); await p.waitForTimeout(9000);
    await p.evaluate(() => { // 도면 맞추기 창·둘러보기 안내는 닫는다
      const pf = document.querySelector(".pf"); if (pf) [...pf.querySelectorAll("button")].find((x) => /닫기|취소/.test(x.textContent))?.click();
      document.querySelector(".tour")?.remove();
    });
    await p.waitForTimeout(600);
    const pl = await p.evaluate(() => window.__lgbScene?.()?.[0]?.placement_id || null).catch(() => null);
    const guideHtml = await p.evaluate(() => document.querySelector(".setup-guide")?.outerHTML || "");
    const app = await p.evaluate(() => document.querySelector(".studio").classList.contains("app"));
    for (const fold of app ? [false] : [false, true]) for (const ofold of [false, true]) for (const guide of [true, false]) for (const sel of pl ? [false, true] : [false]) {
      await p.evaluate(({ fold, ofold, guide, guideHtml }) => {
        const st = document.querySelector(".studio");
        if (!st.classList.contains("app") && st.classList.contains("lib-folded") !== fold) document.getElementById("libFold")?.click();
        const ob = document.getElementById("orderBar");
        if (ob && ob.classList.contains("folded") !== ofold) document.getElementById("orderFold")?.click();
        const g = document.querySelector(".setup-guide");
        if (!guide) g?.remove(); else if (!g && guideHtml) st.querySelector(".canvas").insertAdjacentHTML("beforeend", guideHtml);
        const hint = document.getElementById("botHint");
        if (hint) { hint.hidden = false; hint.querySelector("span").textContent = "주방에 맞는 냉장고를 골라 봤어요"; }
      }, { fold, ofold, guide, guideHtml });
      if (pl) await p.evaluate((id) => window.__lgbSelect?.(id), sel ? pl : null);
      await p.waitForTimeout(350);
      const r = await p.evaluate((SEL) => {
        const st = document.querySelector(".studio");
        const vis = (e) => { const cs = getComputedStyle(e); if (cs.display === "none" || cs.visibility === "hidden" || cs.opacity === "0" || e.closest("[hidden]")) return null;
          const q = e.getBoundingClientRect(); return q.width > 1 && q.height > 1 ? q : null; };
        const boxes = [];
        for (const k of SEL) document.querySelectorAll(k).forEach((e, i) => { const q = vis(e); if (q) boxes.push([k + (i ? `#${i}` : ""), q, e]); });
        const hits = [];
        for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
          const [a, A, ea] = boxes[i], [c, C, ec] = boxes[j];
          if (ea.contains(ec) || ec.contains(ea) || a.split("#")[0] === c.split("#")[0]) continue;
          const ox = Math.min(A.right, C.right) - Math.max(A.left, C.left), oy = Math.min(A.bottom, C.bottom) - Math.max(A.top, C.top);
          if (ox > 0.5 && oy > 0.5) hits.push(`${a} × ${c} (${ox | 0}×${oy | 0}px)`);
        }
        return { app: st.classList.contains("app"), hits };
      }, SEL);
      const name = `${w}x${h}${r.app ? "-app" : ""}_lib${fold ? "접힘" : "펼침"}_구매${ofold ? "접힘" : "펼침"}_맞추기${guide ? "있음" : "없음"}${sel ? "_제품고름" : ""}`;
      if (r.hits.length) { bad.push(`${name}: ${r.hits.join("; ")}`); if (SHOT) await p.screenshot({ path: `${SHOT}/${name}.png` }); }
      console.log(`${r.hits.length ? "FAIL" : "PASS"}  ${name}${r.hits.length ? "  · " + r.hits.join("; ") : ""}`);
    }
    await ctx.close();
  }
  console.log(`\n겹침 ${bad.length}곳`);
  await b.close();
  process.exit(bad.length ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
