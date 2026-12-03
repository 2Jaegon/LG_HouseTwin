// 문 데이터가 있는 모델(rigs/<SKU>.json + handoff.js RIG_MAKERS) 전부를 실제 편집기에 놓고 문마다 끝까지 열어 본다.
// docs/door-support.md의 '웹 개폐 확인'이 정말 화면에서 움직이는지 보는 검수. 서버를 켠 뒤 실행
//   uv run lgb-api            (다른 창)
//   node tests/e2e/door_all.js [http://localhost:8000]
// 모델마다: 문 칸이 생기고, 문마다 완전 열림으로 바꾸면 그 문 노드가 움직이고, 본체 자리는 그대로, 모두 닫으면 처음 자리로
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const BASE = process.argv[2] || "http://localhost:8000";
const ROOT = path.resolve(__dirname, "../..");
const BATCH = 6;
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

const index = JSON.parse(fs.readFileSync(path.join(ROOT, "apps/web/models/products/index.json"), "utf8")).models;
const handoff = fs.readFileSync(path.join(ROOT, "apps/web/js/rigs/handoff.js"), "utf8");
const SKUS = Object.keys(index).filter((k) => index[k].rig && new RegExp(`\\b${k}\\b`).test(handoff)).sort();

(async () => {
  const browser = await chromium.launch({ args: ["--ignore-gpu-blocklist", "--enable-gpu", "--use-angle=d3d11"] });
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1 });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.stack || e).split("\n").slice(0, 2).join(" ")));
  const api = (url, body, method = "POST") => page.evaluate(async ([u, b, m]) =>
    (await fetch(u, { method: m, headers: { "Content-Type": "application/json" }, body: b ? JSON.stringify(b) : undefined })).json(), [url, body, method]);
  const V = (fn, ...a) => page.evaluate(([f, a]) => document.getElementById("viewer").viewer[f](...a), [fn, a]);

  await page.goto(BASE + "/#/");
  await page.setInputFiles("#file", path.join(ROOT, "data/samples/ugscan_2026-11-18.usdz"));
  await page.click("#go");
  await page.waitForFunction(() => location.hash.startsWith("#/c/"), null, { timeout: 90000 });
  const pid = page.url().split("#/c/")[1].split("?")[0];
  const room = await api(`/api/projects/${pid}/room`, null, "GET");
  await api(`/api/projects/${pid}/home/skip`, {});
  await api(`/api/projects/${pid}/objects/hidden`, { hidden: true, object_ids: room.objects.map((o) => o.object_id) }, "PUT");
  console.log(`문 데이터 있는 모델 ${SKUS.length}개`);

  for (let i = 0; i < SKUS.length; i += BATCH) {
    const batch = SKUS.slice(i, i + BATCH);
    const pls = [];
    for (const [k, sku] of batch.entries()) {
      pls.push((await api(`/api/projects/${pid}/placements`, { sku, center_xz: [-3.0 + k * 1.1, -2.2], yaw_rad: Math.PI / 2, snap: false })).placement);
    }
    await page.reload();
    await page.waitForSelector("#libTabs", { state: "attached", timeout: 60000 });
    await page.waitForFunction((ids) => ids.every((d) => document.getElementById("viewer").viewer.doorsOf(d)), pls.map((p) => p.placement_id), { timeout: 120000 }).catch(() => {});
    for (const p of pls) {
      const d = await V("doorsOf", p.placement_id);
      if (!d) { check(`${p.sku}: 문 칸이 생긴다`, false, "doorsOf 없음"); continue; }
      const doors = d.parts.filter((q) => q.kind === "door");
      const before = {};
      for (const q of doors) before[q.id] = await V("doorNode", p.placement_id, q.id);
      const body0 = before[doors[0]?.id]?.body;
      for (const q of doors) await V("setDoorPart", p.placement_id, q.id, q.max);
      // 소프트웨어로 그리면 프레임이 느려서 다 열릴 때까지 기다린다
      const stuck = [];
      for (const q of doors) {
        const ok = before[q.id] && await page.waitForFunction(([id, part, b]) => {
          const n = document.getElementById("viewer").viewer.doorNode(id, part);
          return n && (n.rot.some((v, i) => Math.abs(v - b.rot[i]) > 0.02) || n.pos.some((v, i) => Math.abs(v - b.pos[i]) > 0.005));
        }, [p.placement_id, q.id, before[q.id]], { timeout: 20000 }).then(() => true).catch(() => false);
        if (!ok) stuck.push(q.id);
      }
      const after = await V("doorNode", p.placement_id, doors[0]?.id);
      const still = body0 && after && body0.pos.every((v, k) => Math.abs(v - after.body.pos[k]) < 1e-6) && Math.abs(body0.yaw - after.body.yaw) < 1e-6;
      check(`${p.sku}: 문 ${doors.length}개 모두 움직이고 본체는 그대로`, stuck.length === 0 && !!still, stuck.length ? `안 움직임 ${stuck.join(",")}` : still ? "" : "본체가 움직임");
      await V("setDoorsOpen", p.placement_id, false);
      const back = await page.waitForFunction(([id, parts, bs]) => parts.every((part) => {
        const n = document.getElementById("viewer").viewer.doorNode(id, part), b = bs[part];
        return n && b && n.rot.every((v, i) => Math.abs(v - b.rot[i]) < 0.02);
      }), [p.placement_id, doors.map((q) => q.id), before], { timeout: 20000 }).then(() => true).catch(() => false);
      check(`${p.sku}: 모두 닫으면 처음 자리로`, back);
    }
    for (const p of pls) await api(`/api/projects/${pid}/placements/${p.placement_id}`, null, "DELETE");
  }
  check("화면 오류 없음", errors.length === 0, errors.slice(0, 3).join(" / "));
  await browser.close();
  console.log(failed ? `${failed}개 실패` : "모두 통과");
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
