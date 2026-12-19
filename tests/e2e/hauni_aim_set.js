// 하우니 포인터로 붙이기로 만든 장 누르기: 세트 전체가 골라지고, 그 번호로 옮기기·지우기·되돌리기가 세트째. 시험 집은 새로 만들고 끝나면 지운다.
//   node tests/e2e/hauni_aim_set.js [http://localhost:8000] [찍은 화면을 둘 폴더]
let pw; try { pw = require("playwright"); } catch { pw = require("playwright-core"); } // playwright-core면 CHROME_PATH로 깔린 크롬을 쓴다
const fs = require("fs"), path = require("path");

const BASE = (process.argv[2] || "http://localhost:8000").replace(/\/$/, ""), SHOTS = process.argv[3];
const SCAN = path.resolve(__dirname, "../../data/samples/ugscan_2026-11-18.usdz");
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

(async () => {
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ["--ignore-gpu-blocklist", "--enable-gpu", "--use-angle=d3d11"] });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, serviceWorkers: "block" });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
  const page = await ctx.newPage(), errors = [];
  page.on("pageerror", (e) => { if (!/isReady/.test(e.message) && !/install\.js/.test(e.stack)) errors.push(e.message); }); // isReady: 이 기능 전부터 있는 three.js 오류. install.js: 점검에서 서비스 워커를 막아 나는 오류
  await page.goto(`${BASE}/#/new`, { waitUntil: "domcontentloaded" });
  const API = await page.evaluate(() => window.LGB_API || location.origin);
  let pid, token;
  const api = async (url, body, method = body ? "POST" : "GET") => {
    const r = await fetch(API + url, { method, headers: { ...(body instanceof FormData ? {} : { "Content-Type": "application/json" }), "X-Share-Token": token || "" },
      body: body instanceof FormData ? body : body ? JSON.stringify(body) : undefined });
    if (!r.ok) throw new Error(`${method} ${url} ${r.status} ${(await r.text()).slice(0, 200)}`);
    return r.status === 204 ? null : r.json();
  };
  const shot = async (name) => { if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `${name}.png`) }); };
  try {
    const form = new FormData();
    form.append("file", new Blob([fs.readFileSync(SCAN)]), "hauni-aim-set.usdz");
    form.append("scanned_by", "customer");
    ({ project_id: pid, share_token: token } = await api("/api/projects", form));
    console.log("시험 집", pid);
    await api(`/api/projects/${pid}/home/skip`, {}).catch(() => {});
    const room = await api(`/api/projects/${pid}/room`);
    await api(`/api/projects/${pid}/objects/hidden`, { hidden: true, object_ids: room.objects.map((o) => o.object_id) }, "PUT");
    const mid = (await api(`/api/projects/${pid}/cabinets`, { kind: "drawer", center_xz: [-1.5, -2.2], yaw_rad: Math.PI / 2, snap: false })).placement;
    for (const side of [1, -1]) await api(`/api/projects/${pid}/cabinets/${mid.placement_id}/beside`, { kind: "drawer", side });
    const scene = async () => (await api(`/api/projects/${pid}`)).scene_state;
    const set = (await scene()).groups[0], at = async () => Object.fromEntries((await scene()).placements.map((x) => [x.placement_id, x.center_xz]));
    check("붙이기로 세 칸이 한 세트", set.ids.length === 3);

    await page.goto(`${BASE}/#/c/${pid}?t=${token}`, { waitUntil: "domcontentloaded" });
    await page.waitForFunction(() => window.__lgbToScreen && window.__lgbScene?.().length >= 3 && document.querySelector("#viewer canvas"), null, { timeout: 90000 });
    await page.waitForTimeout(8000);
    await page.evaluate(() => document.getElementById("botBtn").click());
    const aim = async (modifiers = []) => { // 포인터로 왼쪽 끝 장 윗면을 누르고 입력란에 들어간 번호
      await page.fill("#botIn", "");
      await page.click("#botAim");
      const q = (await scene()).placements.find((x) => x.placement_id === set.ids[2]);
      const [x, y] = await page.evaluate(([xz, h]) => window.__lgbToScreen(xz, h), [q.center_xz, q.size_m[1]]);
      for (const m of modifiers) await page.keyboard.down(m);
      await page.mouse.click(x, y);
      for (const m of modifiers) await page.keyboard.up(m);
      await page.waitForTimeout(500);
      return (await page.inputValue("#botIn")).trim();
    };
    const marked = () => page.evaluate(() => window.__lgbMulti().sort());
    const say = async (text, re) => {
      await page.type("#botIn", text); await page.press("#botIn", "Enter");
      await page.waitForFunction((s) => new RegExp(s).test([...document.querySelectorAll("#botLog .msg.hb")].at(-1)?.textContent || ""), re, { timeout: 60000 });
    };

    const one = await aim(["Control"]);
    check("Ctrl+클릭은 그 장 하나만", /^#[0-9a-f]{5,8}$/.test(one), one);
    const tag = await aim();
    check("그냥 누르면 세트 번호", /^#[0-9a-f]{5,8}$/.test(tag) && tag !== one, tag);
    check("3D에서 세트 전체가 골라짐", JSON.stringify(await marked()) === JSON.stringify([...set.ids].sort()), String(await marked()));
    check("하우니 창은 그대로", await page.isVisible("#botIn"));
    await shot("aim_set_pick");

    const was = await at();
    await say("앞으로 20cm 옮겨 줘", "옮겼어요");
    const now = await at(), d = set.ids.map((i) => Math.hypot(now[i][0] - was[i][0], now[i][1] - was[i][1]));
    check("세트가 같은 만큼 옮겨짐", d.every((v) => Math.abs(v - 0.2) < 0.01), d.map((v) => v.toFixed(3)).join());
    await aim();
    await say("지워 줘", "뺐어요");
    check("세트 전체가 빠짐", !(await scene()).placements.some((x) => set.ids.includes(x.placement_id)));
    await shot("aim_set_removed");
    await page.evaluate(() => document.getElementById("undo").click());
    await page.waitForTimeout(5000);
    const back = await scene();
    check("되돌리면 세트째 돌아옴", set.ids.every((i) => back.placements.some((x) => x.placement_id === i)) && back.groups?.[0]?.ids.length === 3);
    check("화면 오류 없음", !errors.length, errors.join(" | "));
  } finally {
    if (pid) await api(`/api/projects/${pid}`, undefined, "DELETE").then(() => console.log("시험 집 지움"), (e) => console.log("시험 집 못 지움", e.message));
    await browser.close();
  }
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
