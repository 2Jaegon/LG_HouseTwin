// '최근에 만든 집'은 로그인한 사람의 집만. 로그아웃하면 보이지 않고, 다른 사람으로 로그인하면 그 사람 집만.
// 지예: "로그아웃했을 때에도 최근에 만든 집 리스트가 뜨면 안 될 것 같아. 고객마다 개인 데이터라 로그인 주체에 따라 바뀌어야 해."
//   uv run lgb-api            (다른 창)
//   node tests/e2e/recent_homes.js [http://localhost:8000]
const { chromium } = require("playwright");
const path = require("path");

const BASE = process.argv[2] || "http://localhost:8000";
const ROOT = path.resolve(__dirname, "../..");
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };
const signup = async (email) => (await (await fetch(BASE + "/api/auth/signup", { method: "POST", headers: { "content-type": "application/json" },
  body: JSON.stringify({ email, password: "pass-word-1", name: email.split("@")[0], role: "customer" }) })).json());

(async () => {
  const a = await signup(`a${Date.now()}@example.com`), b = await signup(`b${Date.now()}@example.com`);
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 860 } });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 계속 */ } });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  const login = (auth) => page.evaluate((x) => localStorage.setItem("lgb.auth", JSON.stringify(x)), auth);
  const names = () => page.$$eval("#projects .proj b", (bs) => bs.map((x) => x.textContent));

  // A로 로그인해서 집 하나 만들기
  await page.goto(BASE + "/#/");
  await login(a);
  await page.reload();
  await page.setInputFiles("#file", path.join(ROOT, "data/samples/synthetic_room.usdz"));
  await page.click("#go");
  await page.waitForFunction(() => location.hash.startsWith("#/c/"), null, { timeout: 60000 });
  await page.waitForSelector("#libTabs", { state: "attached", timeout: 60000 }); // 집 화면이 다 뜬 뒤에 나간다
  // 집 화면이 다 뜬 뒤(저장 막대까지) 첫 화면으로 돌아간다
  await page.waitForFunction(() => document.querySelector(".save-state.live"), null, { timeout: 60000 });
  await page.waitForTimeout(1500);
  const later = page.locator("text=나중에 할게요"); // 새 집이면 '몇 인 가구인가요?'를 먼저 묻는다
  if (await later.isVisible().catch(() => false)) await later.click();
  await page.evaluate(() => { location.hash = "#/new"; }); // "#/"는 마지막 집으로 바로 간다
  await page.waitForSelector("#projects", { timeout: 20000 });
  await page.waitForSelector("#projects .proj", { timeout: 20000 }).catch(() => {});
  check("로그인하면 내 집이 보인다", (await names()).length === 1, JSON.stringify(await names()));

  // 이 집을 연 적이 없는 새 브라우저(다른 노트북, 로그아웃했다 다시 로그인)에서도 집 그림이 보인다. PC·휴대폰 둘 다
  for (const [name, viewport] of [["PC", { width: 1440, height: 900 }], ["휴대폰", { width: 390, height: 844 }]]) {
    const fresh = await browser.newContext({ viewport });
    await fresh.addInitScript((x) => { localStorage.setItem("lgb.auth", JSON.stringify(x)); localStorage.setItem("lgb.tour.v1", "1"); }, a);
    const q = await fresh.newPage();
    await q.goto(BASE + "/#/new");
    await q.waitForSelector("#projects .proj", { timeout: 20000 });
    await q.waitForFunction(() => document.querySelector("#projects .home-pic img")?.complete, null, { timeout: 10000 }).catch(() => {});
    const pic = await q.evaluate(() => { const i = document.querySelector("#projects .home-pic img"), r = i?.getBoundingClientRect(); return i ? { real: i.naturalWidth, w: Math.round(r.width) } : null; });
    check(`새 브라우저에서도 집 그림이 보인다 (${name})`, pic?.real > 0 && pic.w >= 140, JSON.stringify(pic));
    await fresh.close();
  }

  // 로그아웃: 목록이 사라지고 로그인 안내만
  await page.click("#acctBtn");
  await page.click("text=로그아웃");
  await page.waitForTimeout(800);
  const out = await page.textContent("#projects");
  check("로그아웃하면 목록이 안 보인다", !(await page.$("#projects .proj")) && out.includes("로그인하면"), out.trim());
  check("로그아웃하면 이 브라우저 기억도 지운다", await page.evaluate(() => !localStorage.getItem("lgb.homes") && !localStorage.getItem("lgb.home")));

  // B로 로그인: A의 집은 안 보인다
  await login(b);
  await page.reload();
  await page.waitForTimeout(1500);
  check("다른 사람으로 로그인하면 그 사람 집만", !(await page.$("#projects .proj")), JSON.stringify(await names()));

  check("화면 오류 없음", !errors.length, errors.join("\n"));
  await browser.close();
  console.log(failed ? `${failed}개 실패` : "모두 통과");
  process.exit(failed ? 1 : 0);
})();
