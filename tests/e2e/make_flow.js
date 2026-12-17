// '3D로 만들기' 흐름 (지예 12-15): 누르면 게이지가 돌고, 집이 생기면 3D 화면을 밑에서 먼저 그린다. 다 그려지면 바로 본 화면.
// 벽 수정·영역/설비 창은 그 사이에 뜨지 않고, 본 화면 오른쪽 아래 '우리 집 맞추기' 안내 카드에서 차례로 한다.
// 스캔만: 안내 첫 단계가 '벽 치수 입력'(치수 재기 창). 우리 집 질문은 어디에도 없다 (지예 12-17).
// 도면(PLAN=그림 경로): 안내 첫 단계 '벽 수정'이 벽 확인 화면을 열고, 벽을 지우고 그린 것이 집에 저장된다.
//   uv run lgb-api   (다른 창)
//   node tests/e2e/make_flow.js [http://localhost:8000]      (OLD_SERVER=1 이면 서버가 예전일 때)
//   PLAN=도면.jpg node tests/e2e/make_flow.js [주소]          (도면 읽기 AI 키가 있어야 한다)
let pw;
try { pw = require("playwright"); } catch { pw = require("playwright-core"); }
const { chromium } = pw;
const path = require("path");

const BASE = process.argv[2] || "http://localhost:8000";
const SAMPLE = path.join(__dirname, "..", "..", "data", "samples", "apt_living_kitchen.usdz");
const PLAN = process.env.PLAN;

const fail = (m) => { throw new Error(m); };
const pidOf = (page) => page.evaluate(() => location.hash.match(/#\/c\/([^?]+)/)[1]);

/** 3D가 밑에서 다 그려지면 중간 창 없이 본 화면과 안내 카드가 보인다 */
async function openedStraight(page) {
  await page.waitForFunction(() => location.hash.startsWith("#/c/"), null, { timeout: 60000 });
  if (!(await page.locator(".mk").count())) fail("3D 화면은 만드는 중 화면 밑에서 열려야 한다");
  if (await page.locator(".wc, .hp, .onb").count()) fail("만드는 중에 벽 확인·영역·설문 창이 떴다");
  await page.waitForSelector(".mk", { state: "detached", timeout: 90000 });
  await page.waitForSelector(".setup-guide", { timeout: 30000 });
  if (await page.locator(".wc, .hp, .onb, .pf, .tour").count()) fail("본 화면에서 안내 말고 다른 창이 먼저 떴다");
  if (!(await page.locator("#viewer canvas").count())) fail("3D가 없다");
}

/** 우리 집 질문은 뺐다 (지예 12-17): 안내에도, 편집기 버튼에도 없고 창도 뜨지 않는다 */
async function noSurvey(page) {
  const pid = await pidOf(page);
  const keys = await page.$$eval(".setup-guide [data-guide-step]", (bs) => bs.map((b) => b.dataset.guideStep));
  if (keys.includes("survey")) fail("안내에 우리 집 질문이 남아 있다: " + keys);
  if (await page.locator("#homeBtn").count()) fail("편집기에 '우리 집 정보' 버튼이 남아 있다");
  if (await page.locator(".onb:not(.comparison-brief)").count()) fail("우리 집 질문 창이 떴다");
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
  await page.waitForTimeout(6000); // 늦춘 4초 + 변환
  const pct = await page.locator("#mkPct").textContent();
  if (pct === "0%") fail("만드는 동안 게이지가 멈춰 있다");
  // 도면을 같이 안 올렸으면 '도면 맞추기' 단계가 나오면 안 된다
  if ((await page.locator("#mkStep").textContent()).includes("도면")) fail("스캔만 올렸는데 도면 단계가 보인다");
  await openedStraight(page);
  if ((await page.locator('.setup-guide [data-guide-step="wall"] b').textContent()) !== "벽 치수 입력") fail("스캔 집 첫 단계는 벽 치수 입력이어야 한다");
  await page.click('.setup-guide [data-guide-step="wall"]');
  await page.waitForSelector('.mv [data-tab="wall"]');
  if (await page.locator(".wc").count()) fail("스캔만 올렸는데 벽 확인 화면이 뜬다");
  await page.click("#mvClose");
  const pid = await noSurvey(page);
  console.log(`ok 스캔: 게이지 ${pct} → 바로 본 화면 → 안내로 치수 → 질문 없음 → 집 ${pid}`);
}

async function planFlow(page) {
  await page.goto(BASE + "/#/new");
  await page.setInputFiles('[data-slot="plan"] input', PLAN);
  await page.click("#go");
  await page.waitForFunction(() => location.hash.startsWith("#/c/"), null, { timeout: 240000 });
  await openedStraight(page);
  await page.click('.setup-guide [data-guide-step="wall"]');
  await page.waitForSelector(".wc", { timeout: 60000 });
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
  await page.waitForSelector('.setup-guide li.done [data-guide-step="wall"]', { timeout: 60000 });
  const pid = await noSurvey(page);
  const room = await page.evaluate(async (pid) => (await fetch(`/api/projects/${pid}/room`)).json(), pid);
  if (room.walls.some((w) => w.wall_id === id)) fail("지운 벽이 room.json에 남아 있다");
  console.log(`ok 도면: 바로 본 화면 → 안내로 벽 ${walls}장 확인 → 1장 지움 → 질문 없음 → 집 ${pid}`);
}

(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
  const page = await (await b.newContext({ viewport: { width: 1280, height: 860 }, serviceWorkers: "block" })).newPage();
  const errs = [];
  page.on("pageerror", (e) => errs.push(String(e)));
  // OLD_SERVER=1: 웹만 먼저 배포되고 서버는 아직 예전일 때 (설문 표·단계·벽 확인 API가 404)
  if (process.env.OLD_SERVER) await page.route(/\/api\/(home\/template|progress\/|projects\/[^/]+\/walls\/check)/, (r) => r.fulfill({ status: 404, body: "{}" }));
  await (PLAN ? planFlow(page) : scanFlow(page));
  if (errs.length) fail(errs.join("\n"));
  await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
