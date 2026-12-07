// '3D로 만들기' 흐름: 누르면 작업대 그림과 게이지가 바로 돌고(설문이 가리지 않는다), 다 차면 집이 열린다.
// 설문은 집이 열린 뒤 본 화면에서 묻고, 답하면 집에 들어간다.
//   uv run lgb-api   (다른 창)
//   node tests/e2e/make_flow.js [http://localhost:8000]      (OLD_SERVER=1 이면 서버가 예전일 때)
const { chromium } = require("playwright");
const path = require("path");

const BASE = process.argv[2] || "http://localhost:8000";
const SAMPLE = path.join(__dirname, "..", "..", "data", "samples", "apt_living_kitchen.usdz");

(async () => {
  const b = await chromium.launch();
  const page = await (await b.newContext({ viewport: { width: 1280, height: 860 } })).newPage();
  const errs = [];
  page.on("pageerror", (e) => errs.push(String(e)));
  // 변환이 금방 끝나도 기다리는 화면을 볼 수 있게 올리기를 4초 늦춘다
  await page.route("**/api/projects", async (r) => {
    if (r.request().method() !== "POST") return r.continue();
    await new Promise((s) => setTimeout(s, 4000));
    await r.continue();
  });
  // OLD_SERVER=1: 웹만 먼저 배포되고 서버는 아직 예전일 때 (단계 API가 404). 그래도 게이지가 돌고 집이 열려야 한다
  if (process.env.OLD_SERVER) await page.route("**/api/progress/**",(r) => r.fulfill({ status: 404, body: "{}" }));
  await page.goto(BASE + "/");
  await page.setInputFiles('[data-slot="scan"] input', SAMPLE);
  await page.click("#go");
  await page.waitForSelector(".mk .mk-stage svg");
  await page.waitForTimeout(2000);
  if (await page.locator(".onb").count()) throw new Error("만드는 중 화면을 설문이 가린다");
  const pct = await page.locator("#mkPct").textContent();
  if (pct === "0%" || pct === "100%") throw new Error("게이지가 과정을 보여 주지 않는다: " + pct);
  // 도면을 같이 안 올렸으면 '도면 맞추기' 단계가 나오면 안 된다
  await page.waitForFunction(() => parseInt(document.getElementById("mkPct")?.textContent || "100") >= 78, null, { timeout: 15000 }).catch(() => {});
  const late = (await page.locator("#mkStep").textContent().catch(() => "")) || "";
  if (late.includes("도면")) throw new Error("스캔만 올렸는데 도면 단계가 보인다: " + late);
  await page.waitForFunction(() => location.hash.startsWith("#/c/"), null, { timeout: 30000 });
  const pid = await page.evaluate(() => location.hash.match(/#\/c\/([^?]+)/)[1]);
  // 설문은 집이 열린 뒤에 묻는다
  await page.waitForSelector(".onb", { timeout: 15000 });
  await page.click('[data-people="3인"]');
  await page.click("#onbNext");
  await page.click('.onb [data-cat="dishwasher"]');
  for (let i = 0; i < 5; i++) await page.click("#onbNext");
  await page.waitForSelector(".onb", { state: "detached" });
  const home = await page.evaluate(async (pid) => (await fetch(`/api/projects/${pid}/home`)).json(), pid);
  if (home.pending || home.profile.people !== "3인" || !home.owned.some((o) => o.category === "dishwasher"))
    throw new Error("설문 답이 집에 안 들어갔다: " + JSON.stringify(home.profile));
  if (errs.length) throw new Error(errs.join("\n"));
  console.log(`ok: 그림(${pct}) → 집 ${pid} → 설문`);
  await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
