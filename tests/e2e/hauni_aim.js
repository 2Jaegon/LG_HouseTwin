// 하우니 포인터: 단추 → 3D에서 의자 누르기 → 입력란에 #번호 → "오른쪽으로 20cm 옮겨" → 그 의자만 옮겨짐
//   node tests/e2e/hauni_aim.js "<집 화면 주소 #/c/p_…?t=…>" <의자 placement_id> <x> <z> [스크린샷 폴더]
let pw; try { pw = require("playwright"); } catch { pw = require("playwright-core"); }
const { chromium } = pw;
const [URL_, PL, X, Z, SHOTS] = process.argv.slice(2);
const ok = (c, m) => { if (!c) { console.error("실패:", m); process.exit(1); } console.log("ok:", m); };

(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, headless: true, args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
  const p = await b.newPage({ viewport: { width: 1440, height: 900 } });
  p.on("pageerror", (e) => console.error("pageerror:", e.message));
  await p.goto(URL_, { waitUntil: "domcontentloaded" });
  await p.waitForFunction(() => window.__lgbToScreen && document.querySelector("#viewer canvas"), null, { timeout: 60000 });
  await p.waitForTimeout(8000);
  const api = new URL(URL_).origin, pid = URL_.match(/p_\d+/)[0], tok = new URL(URL_.replace("#", "")).searchParams.get("t");
  const pos = async () => (await (await fetch(`${api}/api/projects/${pid}`, { headers: { "X-Share-Token": tok } })).json()).scene_state.placements.find((x) => x.placement_id === PL).center_xz;
  const before = await pos();
  await p.click("#botBtn");
  await p.click("#botAim");
  ok(await p.getAttribute("#botAim", "aria-pressed") === "true", "포인터 단추 눌림");
  const s = await p.evaluate(([x, z]) => window.__lgbToScreen([x, z], 0.45), [+X, +Z]);
  const box = { x: 0, y: 0 }; // __lgbToScreen은 페이지 좌표를 준다
  const under = await p.evaluate(([x, y]) => { const e = document.elementFromPoint(x, y); return e && (e.id || e.className || e.tagName); }, [box.x + s[0], box.y + s[1]]);
  console.log("누를 자리", s, "그 위 요소", under, "눌림", await p.getAttribute("#botAim", "aria-pressed"));
  if (SHOTS) await p.screenshot({ path: `${SHOTS}/hauni_aim_before.png` });
  await p.mouse.click(box.x + s[0], box.y + s[1]);
  const v = await p.inputValue("#botIn");
  ok(/^#[0-9a-f]{5,8} $/.test(v), `입력란에 번호 들어감 (${JSON.stringify(v)})`);
  ok(await p.getAttribute("#botAim", "aria-pressed") === "false", "고른 뒤 포인터 꺼짐");
  if (SHOTS) await p.screenshot({ path: `${SHOTS}/hauni_aim_pick.png` });
  await p.type("#botIn", "오른쪽으로 20cm 옮겨 줘");
  await p.press("#botIn", "Enter");
  await p.waitForFunction(() => [...document.querySelectorAll("#botLog .msg.hb p")].some((e) => /옮겼어요|막혀서/.test(e.textContent)), null, { timeout: 30000 });
  const after = await pos();
  ok(Math.abs(Math.hypot(after[0] - before[0], after[1] - before[1]) - 0.2) < 0.01, `의자만 20cm 옮겨짐 ${before} → ${after}`);
  if (SHOTS) await p.screenshot({ path: `${SHOTS}/hauni_aim_done.png` });
  // Esc로 고르기 취소
  await p.click("#botAim"); await p.keyboard.press("Escape");
  ok(await p.getAttribute("#botAim", "aria-pressed") === "false", "Esc로 포인터 취소");
  await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
