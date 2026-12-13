// 걸어 보기 마우스 고정: 들어가면 고정돼 마우스를 움직이는 대로 돌고, Esc면 풀려 끌기로 둘러보고, 한 번 누르면 다시 고정.
// 창 유리 뒤에 그림이 없는지도 같이 본다. 서버를 켠 뒤 실행:
//   uv run lgb-api            (다른 창)
//   node tests/e2e/walk_lock.js [http://localhost:8000] [찍은 화면을 둘 폴더]
const { chromium } = require("playwright");

const BASE = process.argv[2] || "http://localhost:8000", SHOTS = process.argv[3];
const results = [];
const check = (name, ok, info = "") => {
  results.push({ name, ok: !!ok });
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`);
};

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 760 } });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
  const page = await ctx.newPage();
  page.setDefaultTimeout(20000);
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  const wait = (ms) => page.waitForTimeout(ms);
  const viewer = (fn, ...a) => page.evaluate(([f, args]) => document.getElementById("viewer").viewer[f](...args), [fn, a]);
  const info = () => viewer("walkInfo");
  const shot = async (name) => { if (SHOTS) await page.screenshot({ path: `${SHOTS}/${name}.png` }); };
  const hud = () => page.evaluate(() => { const h = document.querySelector(".walk-hud"); return h && !h.hidden ? h.textContent : ""; });

  await page.goto(`${BASE}/#/new`);
  await page.click("[data-sample='0']");
  await page.waitForFunction(() => location.hash.startsWith("#/c/"));
  await page.waitForSelector("#lib .prod");
  await wait(2500);
  if (await page.$("#onbSkip")) await page.click("#onbSkip"); // 우리 집 정보 묻기는 건너뛴다
  await wait(400);
  await page.click("#walk");
  await wait(1200);
  await viewer("setLite", true);

  let w = await info();
  check("걸어 보기에 들어가면 마우스가 고정된다", w?.locked, `locked=${w?.locked}`);
  check("고정 중 안내에 Esc로 푸는 법이 있다", /Esc/.test(await hud()), await hud());
  await shot("walk-lock-1-locked");

  const canvas = await page.$("#viewer canvas");
  const box = await canvas.boundingBox();
  const cx = box.x + box.width / 2, cy = box.y + box.height / 2;
  const yaw0 = w.yaw;
  // 고정 중에는 화면 좌표가 아니라 움직인 양(movementX)만 온다. 헤드리스 Playwright는 이 값을 안 채워서 직접 보낸다
  const nudge = (dx) => page.evaluate((d) => document.dispatchEvent(new MouseEvent("mousemove", { movementX: d, movementY: 0 })), dx);
  for (let i = 0; i < 10; i++) await nudge(15); // 누르지 않고 움직이기만
  await wait(300);
  w = await info();
  check("고정 중에는 누르지 않고 마우스만 움직여도 돈다", Math.abs(w.yaw - yaw0) > 0.05, `yaw ${yaw0} → ${w.yaw}`);

  // 진짜 브라우저는 Esc를 누르면 스스로 고정을 푼다. 헤드리스는 키를 흉내 내도 안 풀어서 같은 일을 직접 한다
  const esc = async () => { await page.keyboard.press("Escape"); await page.evaluate(() => document.exitPointerLock()); };
  await esc();
  await wait(600);
  w = await info();
  check("Esc를 누르면 마우스가 풀린다", w && !w.locked, `locked=${w?.locked}`);
  check("Esc를 눌러도 걸어 보기는 그대로다", await viewer("walking"));
  check("풀린 뒤 안내는 '누르면 고정'", /누르/.test(await hud()), await hud());

  const yaw1 = w.yaw;
  await page.mouse.move(cx, cy);
  await page.mouse.down();
  for (let i = 1; i <= 12; i++) { await page.mouse.move(cx - i * 15, cy); await wait(16); }
  await page.mouse.up();
  await wait(600);
  w = await info();
  check("풀린 뒤에는 누른 채 끌어서 둘러본다 (끌기로는 고정 안 됨)", Math.abs(w.yaw - yaw1) > 0.05 && !w.locked, `yaw ${yaw1} → ${w.yaw}, locked=${w.locked}`);

  await wait(1200); // Esc 직후 잠깐은 브라우저가 다시 고정을 거절한다
  await page.mouse.click(cx, cy);
  await wait(600);
  w = await info();
  check("화면을 한 번 누르면 다시 고정된다", w?.locked, `locked=${w?.locked}`);

  await esc();
  await wait(400);
  await page.click("#viewTop"); // 위에서 보기로 돌아가기 (풀린 뒤라 단추를 누를 수 있다)
  await wait(600);
  check("걸어 보기를 나오면 고정이 없다", !(await viewer("walking")) && !(await page.evaluate(() => !!document.pointerLockElement)));

  check("페이지 오류 없음", !errors.length, errors.join(" | "));
  await browser.close();
  const bad = results.filter((r) => !r.ok);
  console.log(`\n${results.length - bad.length}/${results.length} 통과`);
  process.exit(bad.length ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
