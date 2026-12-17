// 왼쪽 판(휴대폰은 아래 시트)의 접기 단추(‹)가 판 머리 글자·단추를 덮지 않는지 잰다.
//   node tests/e2e/dock_head.js "<집 화면 주소 #/c/p_…?t=…>" [스크린샷 폴더]
//   배포 전: LOCAL_WEB=apps/web 을 붙이면 운영 집 화면에 이 폴더의 CSS·JS를 끼워 잰다
// 판마다(도면에서 만든 가구·고른 제품·조작키·살아 보기) × 창 폭(PC·태블릿·휴대폰)마다,
// 접기 단추와 판 안의 글자·단추 상자가 겹치면 실패. 판 머리 띠(배경)는 단추가 그 위에 앉아도 된다.
let pw; try { pw = require("playwright"); } catch { pw = require("playwright-core"); }
const { chromium } = pw;
const URL_ = process.argv[2], SHOT = process.argv[3] || "";
const VPS = [[1440, 900], [1280, 720], [1024, 768], [820, 1180], [390, 844]];
const STATES = {
  builtin: async (p) => p.evaluate(() => window.__lgbSelectObj?.()),
  ...Object.fromEntries([0, 1, 2, 3].map((i) => [`placed${i}`, async (p) => p.evaluate((i) => { // 놓인 제품·맞춤장(고른 제품·세탁·맞춤장 판)
    const id = window.__lgbScene?.()?.filter((q) => !q.in_cab)[i]?.placement_id; if (id) window.__lgbSelect(id); return id; }, i)])),
  keys: async (p) => p.evaluate(() => { const b = document.getElementById("keysBtn"); if (!b || getComputedStyle(b).display === "none") return null; b.click(); return true; }),
  sim: async (p) => p.evaluate(() => { const b = document.querySelector('.simsw[data-sim="daylight"]'); if (!b) return null; b.click(); return true; }),
  ...Object.fromEntries([["wallFix", "wallFixBtn"], ["opFix", "opFixBtn"], ["zones", "pinBtn"]].map(([k, id]) => [k, async (p) => { // 벽 고치기·창·문·영역·설비
    const ok = await p.evaluate((id) => { const b = document.getElementById(id); if (!b || !b.offsetParent) return null; b.click(); return true; }, id);
    if (ok) await p.waitForTimeout(2500); // 영역·설비는 판을 그리는 데 조금 걸린다
    return ok;
  }])),
  multi: async (p) => { // 놓인 것 둘을 클릭 + Shift 클릭 → 고른 물건 여러 개 판
    const pts = await p.evaluate(() => { const s = (window.__lgbScene?.() || []).filter((q) => !q.in_cab); return [s[0], s.at(-1)].filter((q, i, a) => q && a.indexOf(q) === i).map((q) => window.__lgbToScreen(q.center_xz, 0.5)); }); // 서로 떨어진 첫·끝 것
    if (pts.length < 2 || pts.some((q) => !q)) return null;
    await p.mouse.click(pts[0][0], pts[0][1]); await p.waitForTimeout(500);
    await p.keyboard.down("Shift"); await p.mouse.click(pts[1][0], pts[1][1]); await p.keyboard.up("Shift");
    await p.waitForTimeout(800);
    return p.evaluate(() => !document.getElementById("selList")?.hidden || null);
  },
};
const reset = (p) => p.evaluate(() => {
  for (const id of ["wmClose", "hpClose", "hpSkip"]) document.getElementById(id)?.click();
  document.querySelector("#selList [data-selclear]")?.click();
  window.__lgbSelect?.(null); window.__lgbSelectObj?.(null);
  const k = document.getElementById("keysPop"); if (k && !k.hidden) document.getElementById("keysBtn").click();
  document.querySelectorAll('.simsw[aria-checked="true"]').forEach((b) => b.click());
});
(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, headless: true });
  let bad = 0, seen = 0;
  for (const [w, h] of VPS) {
    const ctx = await b.newContext({ viewport: { width: w, height: h }, isMobile: w < 500, hasTouch: w < 500, serviceWorkers: "block" });
    const p = await ctx.newPage();
    await p.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 계속 */ } });
    if (process.env.LOCAL_WEB) await p.route(/\.(css|js)(\?|$)/, async (rt) => {
      const u = new URL(rt.request().url()), f = require("path").join(process.env.LOCAL_WEB, u.pathname);
      if (u.host === new URL(URL_).host && !/config\.js$/.test(f) && require("fs").existsSync(f)) return rt.fulfill({ path: f });
      return rt.continue();
    });
    await p.goto(URL_, { waitUntil: "domcontentloaded" });
    await p.waitForSelector(".studio .canvas", { timeout: 60000 }); await p.waitForTimeout(9000);
    await p.evaluate(() => { document.querySelector(".tour")?.remove(); document.querySelector(".pf")?.querySelectorAll("button").forEach((x) => /닫기|취소/.test(x.textContent) && x.click()); });
    for (const [name, open] of Object.entries(STATES)) {
      await reset(p); await p.waitForTimeout(300);
      if (!(await open(p))) { console.log(`SKIP  ${w}x${h} ${name}`); continue; }
      await p.waitForTimeout(700);
      const r = await p.evaluate(() => {
        const vis = (e) => { const cs = getComputedStyle(e); if (cs.display === "none" || cs.visibility === "hidden" || e.closest("[hidden]")) return null;
          const q = e.getBoundingClientRect(); return q.width > 1 && q.height > 1 ? q : null; };
        const fold = [...document.querySelectorAll(".dock-fold, #simFold")].map(vis).find(Boolean);
        if (!fold) return { fold: false, hits: [] };
        const panel = [".side", "#selList", "#keysPop", "#simctl"].map((s) => document.querySelector(s)).filter((e) => e && vis(e));
        const hits = [];
        for (const pn of panel) for (const e of pn.querySelectorAll("*")) {
          if (e.matches(".dock-fold, #simFold") || e.closest(".dock-fold")) continue;
          const own = [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim()) || e.matches("button, input, select, img, svg");
          if (!own) continue;
          let q = vis(e); if (!q) continue;
          if (![...e.childNodes].every((n) => n.nodeType !== 3) && !e.matches("button, input, select, img, svg")) { // 글자는 실제 글자 상자로 잰다
            const rg = document.createRange(); rg.selectNodeContents(e); q = rg.getBoundingClientRect();
          }
          const ox = Math.min(q.right, fold.right) - Math.max(q.left, fold.left), oy = Math.min(q.bottom, fold.bottom) - Math.max(q.top, fold.top);
          if (ox > 0.5 && oy > 0.5) hits.push(`${e.tagName.toLowerCase()}.${[...e.classList].join(".")} "${(e.textContent || "").trim().slice(0, 20)}" (${ox | 0}×${oy | 0})`);
        }
        return { fold: true, hits, cls: [...document.querySelector(".studio").classList].filter((c) => /-sel$/.test(c)).join(",") };
      });
      if (!r.fold) { console.log(`SKIP  ${w}x${h} ${name} (접기 단추 없음)`); continue; }
      seen += 1;
      if (r.hits.length) bad += 1;
      console.log(`${r.hits.length ? "FAIL" : "PASS"}  ${w}x${h} ${name} [${r.cls}]${r.hits.length ? "  · " + r.hits.join(" | ") : ""}`);
      if (SHOT) await p.screenshot({ path: require("path").join(SHOT, `dock_${w}x${h}_${name}.png`) });
    }
    await ctx.close();
  }
  await b.close();
  console.log(`${seen}개 판 중 ${bad}개 겹침`);
  process.exit(bad || !seen ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
