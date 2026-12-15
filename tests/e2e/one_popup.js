// 새 집을 도면과 같이 올렸을 때 창이 한 번에 하나만 뜨는지 (도면 맞추기 → 우리 집 맞추기 안내 → 둘러보기 안내 차례로).
// 12-15부터 벽 확인·영역·설문은 만들 때 묻지 않고 본 화면 안내 카드에서 한다.
// 지예 고객 점검(2026-12-04): 도면 맞추기·'몇 인 가구인가요?'·둘러보기 안내가 한꺼번에 떠서 안내가 엉뚱한 칸을 가리켰다.
//   uv run python tests/e2e/plan_fit_server.py 8011   (다른 창, AI 대신 정해 둔 도면 읽기)
//   node tests/e2e/one_popup.js [http://localhost:8011]
let pw;
try { pw = require("playwright"); } catch { pw = require("playwright-core"); }
const { chromium } = pw;
const path = require("path");

const BASE = process.argv[2] || "http://localhost:8011";
const ROOT = path.resolve(__dirname, "../..");
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
  for (const [label, vp] of [["PC", { width: 1440, height: 900 }], ["폰", { width: 390, height: 844 }]]) {
    const page = await (await browser.newContext({ viewport: vp })).newPage(); // 둘러보기 안내도 처음 보는 사람처럼
    const errors = [];
    page.on("pageerror", (e) => errors.push(String(e)));
    const open = () => page.evaluate(() => ({ pf: !!document.querySelector(".pf"), onb: !!document.querySelector(".onb"),
      tour: !!document.querySelector(".tour"), guide: !!document.querySelector(".setup-guide"), modal: !!document.querySelector(".wc, .hp") }));
    await page.goto(BASE + "/#/new");
    await page.setInputFiles("#file", path.join(ROOT, "data/samples/synthetic_room.usdz"));
    await page.setInputFiles("#fp", path.join(__dirname, "out/plan_fit_plan.png"));
    await page.click("#go");
    await page.waitForFunction(() => location.hash.startsWith("#/c/"), null, { timeout: 90000 });
    await page.waitForSelector(".pf", { timeout: 60000 });
    await page.waitForTimeout(1500);
    let o = await open();
    check(`${label}: 다 만들면 도면 맞추기 창 하나만`, o.pf && !o.onb && !o.tour && !o.guide && !o.modal, JSON.stringify(o));
    await page.click("#pfClose");
    await page.waitForSelector(".setup-guide", { timeout: 10000 }).catch(() => {});
    await page.waitForTimeout(1200);
    o = await open();
    check(`${label}: 도면 창을 닫으면 우리 집 맞추기 안내만 (설문·둘러보기는 안 뜬다)`, !o.pf && !o.onb && !o.tour && o.guide, JSON.stringify(o));
    await page.click(".setup-guide [data-guide-close]");
    await page.waitForSelector(".tour", { timeout: 10000 }).catch(() => {});
    o = await open();
    check(`${label}: 안내를 '나중에'로 닫으면 둘러보기 안내`, !o.pf && !o.onb && o.tour && !o.guide, JSON.stringify(o));
    check(`${label}: 화면 오류 없음`, !errors.length, errors.join("\n"));
    await page.context().close();
  }
  await browser.close();
  console.log(failed ? `${failed}개 실패` : "모두 통과");
  process.exit(failed ? 1 : 0);
})();
