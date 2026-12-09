// '3D로 만들기' 흐름.
// 스캔만: 누르면 설문이 뜨고, 그동안 게이지가 돌고, 집이 생기면 3D 화면을 밑에서 먼저 그린다. 설문을 마치면 바로 3D 화면.
// 도면(PLAN=그림 경로): 설문 전에 벽 확인 화면이 먼저 뜨고, 벽을 지우고 그린 것이 집에 저장된다.
//   uv run lgb-api   (다른 창)
//   node tests/e2e/make_flow.js [http://localhost:8000]      (OLD_SERVER=1 이면 서버가 예전일 때)
//   PLAN=도면.jpg node tests/e2e/make_flow.js [주소]          (도면 읽기 AI 키가 있어야 한다)
const { chromium } = require("playwright");
const path = require("path");

const BASE = process.argv[2] || "http://localhost:8000";
const SAMPLE = path.join(__dirname, "..", "..", "data", "samples", "apt_living_kitchen.usdz");
const PLAN = process.env.PLAN;

const fail = (m) => { throw new Error(m); };
const homeOf = (page, pid) => page.evaluate(async (pid) => (await fetch(`/api/projects/${pid}/home`)).json(), pid);
const pidOf = (page) => page.evaluate(() => location.hash.match(/#\/c\/([^?]+)/)[1]);

/** 3D가 밑에서 다 그려질 때까지 설문을 붙잡고 있다가 마친다. → 설문을 마친 뒤 3D 화면이 보이기까지(ms) */
async function finishUnderneath(page) {
  await page.waitForFunction(() => location.hash.startsWith("#/c/"), null, { timeout: 60000 });
  if (!(await page.locator(".mk").count()) || !(await page.locator(".onb").count())) fail("3D 화면은 만드는 중 화면·설문 밑에서 열려야 한다");
  await page.waitForFunction(() => document.getElementById("mkPct")?.textContent === "100%", null, { timeout: 60000 });
  if (!(await page.locator(".onb").count())) fail("3D가 다 그려져도 설문은 남아 있어야 한다");
  if (await page.locator(".pf, .tour").count()) fail("밑에서 안내창이 먼저 떴다");
  if (!(await page.locator("#viewer canvas").count())) fail("밑에 3D가 없다");
  await page.click('[data-people="3인"]');
  await page.click("#onbNext");
  await page.click('.onb [data-cat="dishwasher"]');
  for (let i = 0; i < 4; i++) await page.click("#onbNext");
  const t = Date.now();
  await page.click("#onbNext");
  await page.waitForSelector(".mk", { state: "detached", timeout: 10000 });
  return Date.now() - t;
}

async function checkAnswers(page) {
  const pid = await pidOf(page);
  await page.waitForTimeout(2500);
  const home = await homeOf(page, pid);
  if (home.pending || home.profile.people !== "3인" || !home.owned.some((o) => o.category === "dishwasher"))
    fail("설문 답이 집에 안 들어갔다: " + JSON.stringify(home.profile));
  if (await page.locator(".onb").count()) fail("본 화면에서 설문을 또 묻는다");
  return pid;
}

async function scanFlow(page) {
  // 변환이 금방 끝나도 기다리는 화면을 볼 수 있게 올리기를 4초 늦춘다
  await page.route("**/api/projects", async (r) => {
    if (r.request().method() !== "POST") return r.continue();
    await new Promise((s) => setTimeout(s, 4000));
    await r.continue();
  });
  await page.goto(BASE + "/#/new");
  await page.setInputFiles('[data-slot="scan"] input', SAMPLE);
  await page.click("#go");
  await page.waitForSelector(".onb");
  await page.waitForTimeout(6000); // 늦춘 4초 + 변환. 설문은 아직 열려 있다
  const pct = await page.locator("#mkPct").textContent();
  if (pct === "0%") fail("설문하는 동안 게이지가 멈춰 있다");
  // 도면을 같이 안 올렸으면 '도면 맞추기' 단계가 나오면 안 된다
  if ((await page.locator("#mkStep").textContent()).includes("도면")) fail("스캔만 올렸는데 도면 단계가 보인다");
  if (await page.locator(".wc").count()) fail("스캔만 올렸는데 벽 확인 화면이 뜬다");
  const ms = await finishUnderneath(page);
  const pid = await checkAnswers(page);
  console.log(`ok 스캔: 설문 중 ${pct} → 3D 미리 그림 → 설문 뒤 ${ms}ms → 집 ${pid}`);
}

async function planFlow(page) {
  await page.goto(BASE + "/#/new");
  await page.setInputFiles('[data-slot="plan"] input', PLAN);
  await page.click("#go");
  await page.waitForSelector(".wc", { timeout: 240000 });
  if (await page.locator(".onb").count()) fail("벽 확인 전에 설문이 떴다");
  const walls = await page.locator("[data-wall]").count();
  // 벽 하나를 키보드로 지우고 되돌렸다가 다시 지운다
  const first = page.locator("[data-wall]").first();
  const id = await first.getAttribute("data-wall");
  await first.press("Enter");
  if (!(await page.locator("#wcCount").textContent()).includes("지운 벽 1")) fail("벽이 지워지지 않았다");
  await page.click("#wcUndo");
  if (await page.locator("#wcCount").textContent()) fail("되돌리기가 안 된다");
  await page.locator(`[data-wall="${id}"]`).press("Enter");
  await page.click("#wcDone");
  await page.waitForSelector(".onb", { timeout: 60000 });
  const ms = await finishUnderneath(page);
  const pid = await checkAnswers(page);
  const room = await page.evaluate(async (pid) => (await fetch(`/api/projects/${pid}/room`)).json(), pid);
  if (room.walls.some((w) => w.wall_id === id)) fail("지운 벽이 room.json에 남아 있다");
  console.log(`ok 도면: 벽 ${walls}장 확인 → 1장 지움 → 설문 뒤 ${ms}ms → 집 ${pid}`);
}

(async () => {
  const b = await chromium.launch();
  const page = await (await b.newContext({ viewport: { width: 1280, height: 860 }, serviceWorkers: "block" })).newPage();
  const errs = [];
  page.on("pageerror", (e) => errs.push(String(e)));
  // OLD_SERVER=1: 웹만 먼저 배포되고 서버는 아직 예전일 때 (설문 표·단계·벽 확인 API가 404)
  if (process.env.OLD_SERVER) await page.route(/\/api\/(home\/template|progress\/|projects\/[^/]+\/walls\/check)/, (r) => r.fulfill({ status: 404, body: "{}" }));
  await (PLAN ? planFlow(page) : scanFlow(page));
  if (errs.length) fail(errs.join("\n"));
  await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
