// 영역 고정 점검: 버튼 하나의 글이 길어져도 같은 줄의 다른 버튼과 옆 영역 크기가 그대로인지 본다.
// (글이 길어지면 옆 버튼이 두꺼워지거나 좁아지던 것. 왼쪽 탭이 두 줄로 접히던 것)
//   uv run lgb-api            (다른 창)
//   node tests/e2e/fixed_regions.js [http://localhost:8000] [p_004]
const { chromium } = require("playwright");

const BASE = process.argv[2] || "http://localhost:8000";
const PID = process.argv[3] || "p_004";
let failed = 0;
const check = (name, ok, info = "") => {
  if (!ok) failed++;
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`);
};

// 고정한 줄들. 이 안의 버튼 글을 늘려 본다
const ROWS = ["#libTabs", ".stage .toolbar .tool-main", ".dgrid", ".catalog-groups", "#installSeg", ".sim-switches", ".prod .card-foot", ".file-bar", ".view-stack", ".re-wallbar"];

const probe = (rows) => {
  const vis = (e) => { const r = e.getBoundingClientRect(); return r.width > 2 && r.height > 2 && getComputedStyle(e).visibility !== "hidden"; };
  const size = (e) => { const r = e.getBoundingClientRect(); return [r.width, r.height]; };
  const bad = [];
  for (const sel of rows) {
    for (const row of [...document.querySelectorAll(sel)].filter(vis).slice(0, 3)) {
      const kids = [...row.children].filter(vis);
      const btns = kids.filter((e) => e.matches("button, .chip, select, input"));
      const near = row.parentElement ? [...row.parentElement.children].filter((e) => e !== row && vis(e)) : [];
      for (const t of btns) {
        const w = document.createTreeWalker(t, NodeFilter.SHOW_TEXT);
        let tn = null; while (w.nextNode()) if (w.currentNode.nodeValue.trim().length > (tn?.nodeValue.trim().length || 0)) tn = w.currentNode;
        if (!tn) continue;
        const b0 = btns.map(size), n0 = near.map(size);
        const old = tn.nodeValue; tn.nodeValue = old + " 길게 늘림";
        const b1 = btns.map(size), n1 = near.map(size);
        tn.nodeValue = old;
        btns.forEach((b, i) => { if (b !== t && (Math.abs(b1[i][0] - b0[i][0]) > 1 || Math.abs(b1[i][1] - b0[i][1]) > 1)) bad.push(`${sel}: "${old.trim()}"가 길어지면 옆 버튼 크기가 바뀜`); });
        if (n1.some((r, i) => Math.abs(r[1] - n0[i][1]) > 1)) bad.push(`${sel}: "${old.trim()}"가 길어지면 옆 영역 높이가 바뀜`);
      }
    }
  }
  return [...new Set(bad)];
};

(async () => {
  const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  for (const vp of [{ k: "PC", width: 1440, height: 900 }, { k: "폰", width: 390, height: 844, mobile: true }]) {
    const ctx = await browser.newContext({ viewport: { width: vp.width, height: vp.height }, isMobile: !!vp.mobile, hasTouch: !!vp.mobile });
    await ctx.addInitScript(() => { try { localStorage.clear(); localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
    const page = await ctx.newPage();
    await page.goto(`${BASE}/#/c/${PID}`, { waitUntil: "domcontentloaded" });
    await page.waitForSelector("#lib .prod");
    await page.waitForTimeout(2500);
    await page.evaluate(() => document.querySelectorAll(".onb").forEach((e) => e.remove()));
    const tabsH = await page.evaluate(() => document.getElementById("libTabs").getBoundingClientRect().height);
    check(`${vp.k}: 왼쪽 탭이 한 줄`, tabsH < 60, `높이 ${tabsH.toFixed(0)}px`);
    for (const tab of ["lg", "furniture", "decor"]) {
      await page.evaluate((t) => document.querySelector(`#libTabs [data-tab="${t}"]`)?.click(), tab);
      await page.waitForTimeout(1200);
      const bad = await page.evaluate(probe, ROWS);
      check(`${vp.k} ${tab} 탭: 글이 길어져도 옆 버튼·영역 그대로`, !bad.length, bad.slice(0, 4).join(" / "));
    }
    if (vp.mobile) {
      // 탭을 누르면 서랍(시트)이 열려 도구줄이 숨는다: 서랍을 닫고 잰다
      await page.evaluate(() => { if (document.querySelector(".studio").classList.contains("lib-open")) document.getElementById("libMore")?.click(); });
      await page.waitForTimeout(400);
      const tb = await page.evaluate(() => { const r = document.querySelector(".stage .toolbar").getBoundingClientRect(); return r.height; });
      check("폰: 도구줄은 두 줄 (글 버튼 한 줄 + 아이콘 한 줄)", tb > 60 && tb < 120, `높이 ${tb.toFixed(0)}px`);
    }
    await ctx.close();
  }
  await browser.close();
  console.log(failed ? `${failed} FAIL` : "ALL PASS");
  process.exit(failed ? 1 : 0);
})();
