// 할인: 같이 놓은 두 제품의 단짝 번들가가 합계에 들어가고, 결제 수단을 고르면 그 기준 '최대 ○○원 더'가 바뀐다
//   uv run lgb-api            (다른 창)
//   node tests/e2e/benefits_cart.js [http://localhost:8000]
const { chromium } = require("playwright");
const path = require("path");

const BASE = process.argv[2] || "http://localhost:8000";
const ROOT = path.resolve(__dirname, "../..");
const SHOT = process.env.SHOT_DIR || "";
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };
const SKUS = ["X326GB7", "Z326GB7", "BEF3AMB4E"]; // 냉장고+김치냉장고(단짝 번들), 인덕션

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: SHOT ? 2 : 1 });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.stack || e).split("\n").slice(0, 3).join(" ")));
  const api = (url, body) => page.evaluate(async ([u, b]) =>
    (await fetch(u, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) })).json(), [url, body]);

  await page.goto(BASE + "/#/");
  await page.setInputFiles("#file", path.join(ROOT, "data/samples/ugscan_2026-11-18.usdz"));
  await page.click("#go");
  await page.waitForFunction(() => location.hash.startsWith("#/c/"), null, { timeout: 60000 });
  const pid = page.url().split("#/c/")[1].split("?")[0];
  await page.waitForSelector("#libTabs", { state: "attached", timeout: 60000 });
  await api(`/api/projects/${pid}/home/skip`, {}); // 몇 인 가구 설문이 화면을 덮지 않게
  for (const sku of SKUS) await api(`/api/projects/${pid}/auto-place`, { sku });
  await page.reload();
  await page.waitForFunction(() => /LG 가전/.test(document.getElementById("orderFoldText")?.textContent || ""), null, { timeout: 60000 });
  if (await page.$("#orderBar.folded")) await page.click("#orderFold"); // 구매·설치 카드는 접혀 있다 (지예 12-09)
  await page.waitForSelector("#orderTotal:not([hidden])", { timeout: 60000 });

  const side = await page.textContent("#orderTotal");
  check("오른쪽 합계에 단짝 번들이 들어간다", /단짝 번들 -/.test(side), side.replace(/\s+/g, " ").slice(0, 160));
  check("오른쪽 합계에 결제 수단 한 줄", /결제 시.*최대 [\d,]+원 더/.test(side));
  check("오른쪽 합계에는 고르기 칸이 없다", (await page.locator("#orderTotal select").count()) === 0);

  await page.click("#orderBtn");
  await page.waitForSelector("#orderSheet [data-bn-method]");
  if (SHOT) await page.screenshot({ path: path.join(SHOT, "1-order-auto.png") });
  const auto = await page.textContent("#orderSheet .bn-total");
  check("신청 창: 다품목 혜택 안내", /여러 제품을 같이 사면/.test(auto));
  check("신청 창: 확인 필요 혜택 접힌 목록", (await page.locator("#orderSheet details.bn-others").count()) === 1);
  const before = auto.match(/최대 ([\d,]+)원 더/)?.[1];
  await page.selectOption("#orderSheet [data-bn-method]", "토스페이");
  await page.waitForFunction(() => /토스페이로 결제 시/.test(document.querySelector("#orderSheet .bn-total")?.textContent || ""));
  const toss = await page.textContent("#orderSheet .bn-total");
  check("토스페이로 바꾸면 금액이 바뀐다", toss.match(/최대 ([\d,]+)원 더/)?.[1] !== before, `${before} → ${toss.match(/최대 ([\d,]+)원 더/)?.[1]}`);
  check("오른쪽 합계도 같은 결제 수단", /토스페이로 결제 시/.test(await page.textContent("#orderTotal")));
  check("고른 칸에 초점이 남는다", await page.evaluate(() => document.activeElement?.matches("[data-bn-method]")));
  await page.check("#orderSheet [data-bn-aff]");
  await page.selectOption("#orderSheet [data-bn-method]", "auto");
  await page.waitForFunction(() => document.querySelector("#orderSheet [data-bn-method]")?.value === "auto");
  if (SHOT) { await page.locator("#orderSheet details.bn-others summary").click(); await page.screenshot({ path: path.join(SHOT, "2-order-affiliate.png") }); }
  check("제휴카드를 켜면 자동이 제휴카드도 본다", (await page.locator('#orderSheet [data-bn-method] option[value="LGE.COM 신한카드"]').count()) === 1);
  check("화면 오류 없음", errors.length === 0, errors.join(" | "));
  await browser.close();
  console.log(failed ? `${failed}개 실패` : "모두 통과");
  process.exit(failed ? 1 : 0);
})();
