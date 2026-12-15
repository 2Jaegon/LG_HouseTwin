// 영역·설비 창 되돌리기 점검: 욕실 세면대 급배수 후보 문구, '추정'을 눌러도 오른쪽 목록 스크롤이 그대로인지,
// 후보 누르기·핀 높이 고치기·핀 지우기·영역 지우기·직접 확인을 Ctrl+Z로 되돌리는지. 처음 만들 때 창과 편집기 둘 다.
//   STORAGE_DIR=<빈 폴더> CATALOG_INCLUDE_DEMO=1 SHARE_GATE=0 uv run python tests/e2e/home_undo_server.py 8054   (다른 창)
//   node tests/e2e/home_undo.js http://127.0.0.1:8054 [스크린샷 폴더]
// playwright가 없으면 playwright-core + CHROME_PATH(설치된 크롬)로 돈다.
let pw;
try { pw = require("playwright"); } catch { pw = require("playwright-core"); }
const path = require("path");

const BASE = process.argv[2] || "http://127.0.0.1:8054";
const SHOTS = process.argv[3] || path.join(__dirname, "out");
const PLAN = path.join(__dirname, "out", "area_zones_plan.png");
const fail = (m) => { throw new Error(m); };
const count = (page, sel) => page.evaluate((s) => document.querySelectorAll(s).length, sel);
const waitCount = (page, sel, n) => page.waitForFunction(([s, n]) => document.querySelectorAll(s).length === n, [sel, n], { timeout: 10000 });
const undo = async (page) => { await page.keyboard.press("Control+z"); await page.waitForTimeout(400); };
const toScreen = (page, x, y) => page.evaluate(([x, y]) => {
  const svg = document.querySelector("#hpPlan"), pt = svg.createSVGPoint();
  pt.x = x; pt.y = y;
  const s = pt.matrixTransform(svg.getScreenCTM());
  return [s.x, s.y];
}, [x, y]);
const clickAt = async (page, x, y) => { const [sx, sy] = await toScreen(page, x, y); await page.mouse.click(sx, sy); await page.waitForTimeout(300); };

(async () => {
  require("fs").mkdirSync(SHOTS, { recursive: true });
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
  const page = await browser.newPage({ viewport: { width: 1280, height: 460 } }); // 오른쪽 목록이 스크롤되게 낮은 창
  page.on("pageerror", (e) => console.log("pageerror", e.stack));
  let pid = null, basinModel = false;
  page.on("response", (r) => { if (r.url().includes("/models/furniture/basin.glb") && r.ok()) basinModel = true; });
  page.on("request", (r) => { const m = r.url().match(/\/api\/projects\/(p_[^/?]+)/); if (m) pid = m[1]; });
  const pins = () => page.evaluate(async (pid) => (await (await fetch(`/api/projects/${pid}/home`)).json()).pins, pid);
  await page.goto(BASE + "/#/new", { waitUntil: "domcontentloaded" });
  await page.setInputFiles('[data-slot="plan"] input', PLAN);
  await page.click("#go");
  // 12-15부터 만들 때 창 없이 본 화면 → '우리 집 맞추기' 안내에서 영역·설비(2D 평면도 창)를 연다
  await page.waitForSelector(".setup-guide", { timeout: 120000 });
  await page.waitForSelector(".mk", { state: "detached", timeout: 60000 });
  await page.click('.setup-guide [data-guide-step="zone"]');
  await page.waitForSelector(".hp-first .hp-zone-btn", { timeout: 60000 });

  // 1) 욕실 개수대 후보는 '욕실 세면대 근처' (급수 탭에 나온다)
  await page.click('[data-tab="water"]');
  await page.keyboard.press("Escape"); // 탭은 그대로, 찍기만 끈다
  const labels = await page.locator("[data-sugg-pin]").allInnerTexts();
  console.log("급배수 후보:", labels.join(" | "));
  if (!labels.length || !labels.every((t) => t.includes("욕실 세면대 근처")) || labels.some((t) => t.includes("싱크대"))) fail("욕실 개수대가 세면대로 나와야 한다");

  // 2) '추정' 눌러도 오른쪽 목록은 보던 자리 그대로
  const side = () => page.evaluate(() => { const s = document.querySelector(".hp-side"); return { top: s.scrollTop, max: s.scrollHeight - s.clientHeight }; });
  await page.evaluate(() => document.querySelector("[data-sugg-pin]").scrollIntoView({ block: "center" }));
  const s0 = await side();
  console.log("목록 스크롤 전:", s0);
  if (!(s0.top > 0)) fail("점검하려면 오른쪽 목록이 스크롤돼 있어야 한다 (창을 더 낮게)");
  await page.screenshot({ path: path.join(SHOTS, "undo_1_before.png") });
  await page.evaluate(() => document.querySelector("[data-sugg-pin]").click());
  await waitCount(page, "#hpPlan .hp-pin", 1);
  await page.waitForTimeout(300);
  const s1 = await side();
  console.log("목록 스크롤 뒤:", s1);
  if (s1.top < Math.min(s0.top, s1.max) - 2) fail(`추정을 누르면 목록이 위로 올라갔다 (${s0.top} → ${s1.top})`);
  await page.screenshot({ path: path.join(SHOTS, "undo_2_after_estimate.png") });
  await undo(page);
  await waitCount(page, "#hpPlan .hp-pin", 0);

  // 3) 핀 찍기 → 높이 고치기 → 지우기, 거꾸로 하나씩 되돌린다
  await page.click('[data-tab="water"]');
  await clickAt(page, 6.0, 0.12);
  await waitCount(page, "#hpPlan .hp-pin", 1);
  await page.keyboard.press("Escape");
  await page.waitForSelector("#hpH", { timeout: 5000 });
  await page.fill("#hpH", "0.9");
  await Promise.all([page.waitForResponse((r) => r.request().method() === "PATCH" && r.url().includes("/pins/")), page.locator("#hpH").blur()]); // 사람처럼 칸을 벗어나면 저장된다
  await page.waitForFunction(() => document.querySelector("#hpH")?.value === "0.9", null, { timeout: 10000 });
  await page.click("#hpDel");
  await waitCount(page, "#hpPlan .hp-pin", 0);
  await undo(page); // 지운 핀이 다시 생긴다 (높이도 그대로)
  await waitCount(page, "#hpPlan .hp-pin", 1);
  await page.waitForFunction(() => document.querySelector("#hpH")?.value === "0.9", null, { timeout: 10000 });
  await undo(page); // 높이 고친 것
  await page.waitForFunction(() => document.querySelector("#hpH")?.value === "", null, { timeout: 10000 });
  await undo(page); // 찍은 것
  await waitCount(page, "#hpPlan .hp-pin", 0);

  // 4) 영역 지우기 되돌리기
  await page.click('[data-tab="zone"]');
  const zones = await count(page, ".hp-zone-btn");
  await page.locator(".hp-zone-btn").first().click();
  await page.click("#hpZDel");
  await waitCount(page, ".hp-zone-btn", zones - 1);
  await undo(page);
  await waitCount(page, ".hp-zone-btn", zones);
  // 5) 추정 핀을 '직접 확인' → 되돌리면 확인 전(추정, 스캔 출처)으로
  await page.click('[data-tab="water"]');
  await page.keyboard.press("Escape");
  await page.evaluate(() => document.querySelector("[data-sugg-pin]").click());
  await waitCount(page, "#hpPlan .hp-pin", 1);
  { const b = await page.locator(".hp-pin").first().boundingBox(); await page.mouse.click(b.x + b.width / 2, b.y + b.height / 2); }
  await page.waitForSelector("#hpConfirm", { timeout: 5000 });
  await page.click("#hpConfirm");
  await page.waitForFunction(() => !document.querySelector("#hpConfirm"), null, { timeout: 10000 });
  if ((await pins())[0].status !== "existing") fail("직접 확인하면 기존 위치가 돼야 한다");
  await undo(page);
  await page.waitForSelector("#hpConfirm", { timeout: 10000 });
  const back = await pins();
  console.log("확인 되돌린 핀:", back.map((p) => `${p.kind}/${p.status}/${p.source}`).join(", "));
  if (back.length !== 1 || back[0].status !== "estimated" || back[0].source !== "scan") fail("확인을 되돌리면 추정·스캔 출처 핀 하나로 돌아와야 한다");
  await undo(page); // 후보 누른 것
  await waitCount(page, "#hpPlan .hp-pin", 0);
  await page.screenshot({ path: path.join(SHOTS, "undo_3_done.png") });
  if (await page.locator("#hpUndo:not([disabled])").count()) fail("다 되돌리면 되돌리기 버튼이 꺼져야 한다");

  // 6) 편집기에서 연 같은 창: '추정' 스크롤 그대로, Ctrl+Z
  await page.click("#hpDone");
  await page.click(".setup-guide [data-guide-close]");
  await page.waitForSelector("#lib .prod", { timeout: 60000 });
  await page.waitForTimeout(3000);
  for (let i = 0; i < 3 && (await page.locator(".tour").count()); i++) { await page.locator(".tour button", { hasText: "건너뛰기" }).first().click().catch(() => {}); await page.waitForTimeout(500); }
  await page.waitForTimeout(3000);
  if (!basinModel) fail("편집기 3D가 욕실 개수대를 세면대 모델(basin.glb)로 그려야 한다");
  await page.screenshot({ path: path.join(SHOTS, "undo_3b_editor_3d.png") });
  await page.evaluate(() => document.getElementById("pinBtn").click()); // 2D 평면도 창으로 열린다
  await page.waitForSelector(".hp:not(.hp-first) [data-tab]", { timeout: 30000 });
  await page.click('[data-tab="water"]');
  await page.keyboard.press("Escape");
  await page.waitForSelector(".hp:not(.hp-first) [data-sugg-pin]", { timeout: 30000 });
  await page.evaluate(() => document.querySelector("[data-sugg-pin]").scrollIntoView({ block: "center" }));
  const e0 = await side();
  console.log("편집기 목록 스크롤 전:", e0);
  if (!(e0.top > 0)) fail("편집기 창에서도 오른쪽 목록이 스크롤돼 있어야 한다");
  await page.evaluate(() => document.querySelector("[data-sugg-pin]").click());
  await waitCount(page, "#hpPlan .hp-pin", 1);
  await page.waitForTimeout(2500); // 편집기 다시 읽기(2초)가 지나도 그대로인지
  const e1 = await side();
  console.log("편집기 목록 스크롤 뒤:", e1);
  if (e1.top < Math.min(e0.top, e1.max) - 2) fail(`편집기에서 추정을 누르면 목록이 위로 올라갔다 (${e0.top} → ${e1.top})`);
  await undo(page);
  await waitCount(page, "#hpPlan .hp-pin", 0);
  await page.screenshot({ path: path.join(SHOTS, "undo_4_editor.png") });
  await browser.close();
  console.log("OK");
})().catch((e) => { console.error(e); process.exit(1); });
