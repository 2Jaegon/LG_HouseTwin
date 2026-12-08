// 주방 탭 '우리 집 추천 조합' 카드가 맞춤가구에서 고른 가전으로 만들어지는지 (시작 페이지 → 예시 집 → 가전 고르기 → 주방 탭).
// 미리보기 장면에도 고른 인덕션이 들어가는지, 고른 가전을 바꾸면 조합을 다시 만드는지 본다. 서버를 켠 뒤 실행:
//   uv run lgb-api            (다른 창, 복사본 STORAGE_DIR 권장)
//   node tests/e2e/kitchen_combos.js <주소> [스크린샷 폴더]
const { chromium } = require("playwright");
const path = require("path");

const [BASE = "http://localhost:8000", SHOTS = ""] = process.argv.slice(2);
const PICK = [["refrigerator", "G646MEE021"], ["dishwasher", "DUB61TBE"], ["cooktop", "BEI3HRBLE"]];
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: SHOTS ? 2 : 1 });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내 건너뛰기 */ } });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.stack || e).split("\n").slice(0, 3).join(" ")));
  const wait = (ms) => page.waitForTimeout(ms);
  const calls = []; // 카드가 부른 조합 API: 요청 본문과 받은 가전
  page.on("response", async (r) => {
    const m = new URL(r.url()).pathname.match(/\/assembly\/(candidates(?:\/preview)?)$/);
    if (!m) return;
    try {
      const j = await r.json();
      calls.push({ path: m[1], req: JSON.parse(r.request().postData() || "{}"), body: j });
    } catch { /* 본문 없음 */ }
  });
  const cardsDone = () => page.waitForFunction(() => {
    const hc = document.querySelector(".hc");
    return hc && !hc.querySelector("[data-hc-run][disabled]") && (hc.querySelector(".hc-card") || hc.querySelector(".hint-sm"));
  }, null, { timeout: 120000 });
  const openKitchenTab = async () => {
    await page.$eval('#libTabs [data-tab="lg"]', (b) => b.click()).catch(() => {});
    await wait(300);
    await page.$eval('#libTabs [data-tab="kitchen"]', (b) => b.click());
    await cardsDone();
    await wait(500);
  };

  await page.goto(`${BASE}/#/new`);
  await page.waitForSelector("[data-sample]", { timeout: 60000 });
  await page.$$eval("[data-sample]", (bs) => bs.find((b) => b.textContent.includes("거실과 주방이 이어진 집")).click());
  await page.waitForFunction(() => /#\/c\/p_/.test(location.hash), null, { timeout: 120000 });
  await page.waitForSelector("#libTabs", { state: "attached", timeout: 60000 });
  await wait(3000);
  for (const x of await page.$$("text=나중에 할게요")) await x.click().catch(() => {});

  // 1) 아무것도 고르기 전: 추천 제품으로 채운 조합이라고 말한다
  await openKitchenTab();
  const first = calls.filter((c) => c.path === "candidates").pop();
  check("고르기 전: 조합 요청에 고른 가전이 없다", first && !first.req.skus, JSON.stringify(first?.req));
  check("고르기 전: 추천 제품으로 채웠다고 알려 준다", (await page.$eval(".hc", (e) => e.innerText)).includes("추천 제품으로 채웠어요"));

  // 2) 맞춤가구에서 냉장고·식기세척기·인덕션을 고른다
  for (let i = 0; i < 5 && !(await page.$(".pfl")); i++) { await page.$eval("[data-run-new]", (b) => b.click()).catch(() => {}); await wait(1000); }
  await page.waitForSelector("[data-pf-cat]", { timeout: 10000 });
  for (const [cat, sku] of PICK) {
    await page.$eval(`[data-pf-cat="${cat}"]`, (b) => b.click()); await wait(150);
    await page.$eval(`[data-pf-add="${sku}"]`, (b) => b.click()); await wait(200);
  }
  const picked = await page.$$eval(".pfl-picked [data-pf-drop]", (bs) => bs.map((b) => b.dataset.pfDrop));
  check("맞춤가구에서 세 가전을 골랐다", PICK.every(([, s]) => picked.includes(s)), picked.join(","));

  // 3) 주방 탭: 고른 가전으로 다시 만든다
  const n0 = calls.length;
  await openKitchenTab();
  const again = calls.slice(n0).filter((c) => c.path === "candidates").pop();
  check("고른 뒤: 조합 요청에 고른 가전을 보낸다", again && PICK.every(([, s]) => (again.req.skus || []).includes(s)), JSON.stringify(again?.req));
  const cands = again?.body?.candidates || [];
  check("모든 조합 카드의 인덕션이 고른 BEI3HRBLE", cands.length > 0 && cands.every((c) => c.apps.cooktop?.sku === "BEI3HRBLE"), cands.map((c) => c.apps.cooktop?.sku).join(","));
  const text = await page.$eval(".hc", (e) => e.innerText);
  check("카드에 '고른 가전으로 만든 조합'", text.includes("고른 가전으로 만든 조합"));
  check("고른 가전에는 '추천 제품' 표시가 없다", !(await page.$(".hc-card .re-badge")));

  // 4) 미리보기 장면에도 고른 가전
  await page.$eval(".hc-card [data-hc-preview]", (b) => b.click());
  await page.waitForSelector(".hc-card [data-hc-apply]", { state: "attached", timeout: 60000 }); // 맞춤가구 패널이 열려 있으면 목록은 가려져 있다
  const pv = calls.filter((c) => c.path === "candidates/preview").pop();
  const sent = pv?.req?.apps?.cooktop?.sku;
  const drawn = await page.evaluate(() => window.__lgbScene().filter((p) => !p.cab).map((p) => p.sku));
  check("미리보기 요청에 카드의 가전을 보낸다", sent === "BEI3HRBLE", String(sent));
  check("미리보기 장면에 고른 인덕션·냉장고가 있다", drawn.includes("BEI3HRBLE") && drawn.includes("G646MEE021"), drawn.join(","));
  if (SHOTS) await page.screenshot({ path: path.join(SHOTS, "combo_chosen.png") });
  await page.$eval(".hc-card [data-hc-cancel]", (b) => b.click());
  await wait(500);

  // 5) 인덕션을 빼면 예전 조합을 버리고 다시 만든다 (인덕션 없는 조합)
  for (let i = 0; i < 5 && !(await page.$(".pfl")); i++) { await page.$eval("[data-run-new]", (b) => b.click()).catch(() => {}); await wait(1000); }
  await page.$eval('.pfl-picked [data-pf-drop="BEI3HRBLE"]', (b) => b.click()); await wait(200);
  const n1 = calls.length;
  await openKitchenTab();
  const third = calls.slice(n1).filter((c) => c.path === "candidates").pop();
  check("인덕션을 빼면 조합을 다시 만든다", third && !(third.req.skus || []).includes("BEI3HRBLE"), JSON.stringify(third?.req));
  const c3 = third?.body?.candidates || [];
  check("다시 만든 조합에 기본 인덕션을 몰래 넣지 않는다", c3.every((c) => !c.apps.cooktop), c3.map((c) => c.apps.cooktop?.sku || "-").join(","));

  check("페이지 오류 없음", errors.length === 0, errors.slice(0, 2).join(" | "));
  await browser.close();
  console.log(failed ? `\n${failed}개 실패` : "\n모두 통과");
  process.exit(failed ? 1 : 0);
})();
