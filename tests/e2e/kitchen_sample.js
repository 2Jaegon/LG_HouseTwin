// 시작 페이지 → '거실과 주방이 이어진 집' 예시 → 주방 전체 배치안(쓸 벽·벽 앞 가구 치우기) → 미리보기 → 적용까지 실제 흐름 점검.
// 내부 상태를 미리 넣지 않고 사용자가 누르는 순서 그대로 간다. 서버를 켠 뒤 실행:
//   uv run lgb-api            (다른 창, 복사본 STORAGE_DIR 권장)
//   node tests/e2e/kitchen_sample.js <주소> [스크린샷 폴더]
const { chromium } = require("playwright");
const path = require("path");
const fs = require("fs");

const [BASE = "http://localhost:8000", SHOTS = ""] = process.argv.slice(2);
const SKUS = ["G646MEE021", "DUB61TBE", "BEI3HRBLE"]; // 냉장고 · 식기세척기 · 인덕션
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: SHOTS ? 2 : 1 });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내 건너뛰기 */ } });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.stack || e).split("\n").slice(0, 3).join(" ")));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  const wait = (ms) => page.waitForTimeout(ms);
  // 운영처럼 웹(Pages)과 API 주소가 다르면 window.LGB_API로 부르고, 주소의 링크 토큰을 같이 보낸다
  const get = (u) => page.evaluate(async (u) => {
    const base = String(window.LGB_API || "").replace(/\/+$/, "");
    const t = (location.hash.match(/[?&]t=([^&]+)/) || [])[1];
    return (await fetch(base + u, { headers: t ? { "x-share-token": decodeURIComponent(t) } : {} })).json();
  }, u);
  const shot = async (name) => { if (SHOTS) { fs.mkdirSync(SHOTS, { recursive: true }); await page.screenshot({ path: path.join(SHOTS, name) }); } };

  // 1. 시작 페이지에서 예시 집
  await page.goto(`${BASE}/#/new`);
  await page.waitForSelector("[data-sample]", { timeout: 60000 });
  await page.$$eval("[data-sample]", (bs) => bs.find((b) => b.textContent.includes("거실과 주방이 이어진 집")).click());
  await page.waitForFunction(() => /#\/c\/p_/.test(location.hash), null, { timeout: 120000 });
  const hash = await page.evaluate(() => location.hash);
  const pid = hash.match(/p_\d+/)[0];
  check("예시 집 주소에 실제 링크 토큰", /[?&]t=[^&]+/.test(hash) && !/t=undefined/.test(hash), hash);
  // 로그인 없이 시작 페이지에서 같은 예시 집을 다시 열어도 이 기기에 적어 둔 링크 토큰으로 연다 (예전: t=undefined)
  await page.goto(`${BASE}/#/new`); await page.reload();
  await page.waitForSelector("[data-sample]", { timeout: 60000 });
  await page.$$eval("[data-sample]", (bs) => bs.find((b) => b.textContent.includes("거실과 주방이 이어진 집")).click());
  await page.waitForFunction(() => /#\/c\/p_/.test(location.hash), null, { timeout: 120000 });
  const again = await page.evaluate(() => location.hash);
  check("같은 예시 집을 다시 열어도 같은 집, 같은 토큰", again === hash, again);
  await page.reload();
  await page.waitForSelector("#libTabs", { state: "attached", timeout: 60000 });
  await wait(3500);
  const later = await page.$$("text=나중에 할게요");
  if (later.length) { await later[0].click(); await wait(500); }

  // 2. 맞춤가구 → 주방 전체 → 한 영역 → 가전 고르기
  await page.$eval('#libTabs [data-tab="kitchen"]', (b) => b.click());
  await page.waitForSelector("[data-run-new]", { timeout: 60000 });
  for (let i = 0; i < 5 && !(await page.$(".pfl")); i++) { await page.$eval("[data-run-new]", (b) => b.click()).catch(() => {}); await wait(1000); }
  // 설계 범위 → 한 주방 영역 → 기존 가구·설비 → 가전. 시작 벽은 선택하지 않는다.
  await page.$eval('[data-pf-scope="kitchen"]', b=>b.click());
  await page.waitForSelector('[data-ka-new]', {timeout:30000});
  if (await page.$('[data-pf-zone]')) await page.$eval('[data-pf-zone]', b=>b.click());
  else { await page.$eval('[data-ka-new]', b=>b.click()); await page.$eval('[data-ka-ok]', b=>b.click()); }
  await page.waitForSelector('#pfQ', {timeout:30000});
  check("전체 주방은 시작 벽 없이 영역으로 시작", !(await page.$('[data-pf-range]')) && !!(await page.$('[data-pf-zone][aria-pressed="true"]')));
  for (const s of SKUS) {
    const cat = s.startsWith("DU") ? "dishwasher" : s.startsWith("BE") ? "cooktop" : "refrigerator";
    await page.$eval(`[data-pf-cat="${cat}"]`, (b) => b.click()); await wait(150);
    await page.fill("#pfQ", s); await wait(200);
    await page.$eval(`[data-pf-add="${s}"]`, (b) => b.click()); await wait(200);
  }
  await page.fill("#pfQ", ""); await wait(150);
  const room = await get(`/api/projects/${pid}/room`);
  const kw = room.walls.find((w) => Math.abs(w.start[1]) < 0.05 && Math.abs(w.end[1]) < 0.05); // 주방 벽 (z = 0)
  await page.$eval("[data-pf-run]", (b) => b.click());
  await page.waitForFunction(() => { const b = document.querySelector("[data-pf-run]"); return b && !b.disabled && (document.querySelector(".pfl-count") || document.querySelector(".pfl-err")); }, null, { timeout: 120000 });
  await wait(300);
  const CARD = ".pfl-cards .pfl-card, .pfl-clear .pfl-card";
  const cards = await page.$$eval(CARD, (els) => els.map((e) => e.innerText.replace(/\n/g, " | ")));
  console.log("cards:", JSON.stringify(cards, null, 1));
  const shapes = await page.$$eval(CARD, (els) => [...new Set(els.map((e) => e.querySelector("header b")?.textContent))]);
  check("주방 전체: 서로 다른 형태 2개 이상 (치우면 되는 안 포함)", shapes.length >= 2, shapes.join("·"));
  check("쓸 벽 칩이 보인다", (await page.$$("[data-pf-wall-toggle]")).length >= 2);
  const front = await page.$$eval("[data-pf-clear]", (bs) => bs.map((b) => b.dataset.pfClear));
  check("벽 앞 가구 목록이 보인다", front.length >= 1, front.join(","));
  await page.$eval(".pfl-clear", (d) => { d.open = true; }).catch(() => {});
  for (const b of await page.$$("text=나중에 할게요")) await b.click().catch(() => {}); // 설문 창이 뜨면 닫는다 (가리면 칩을 못 누른다)
  await page.$eval(".pfl-area", (e) => e.scrollIntoView({ block: "start" })).catch(() => {}); await wait(400);
  await shot("k0_area.png");
  await page.$eval(".pfl-clear", (e) => e.scrollIntoView({ block: "start" })).catch(() => {}); await wait(400);
  await shot("k0_clear.png");

  // 2-1. 벽 하나를 끄면 다시 계산, 다시 켜서 돌려놓는다
  const off = await page.$eval("[data-pf-wall-toggle][aria-pressed='true']:not([disabled])", (b) => b.dataset.pfWallToggle).catch(() => null);
  if (off) {
    await page.click(`[data-pf-wall-toggle="${off}"]`); // 사람이 누르듯 (가려져 있으면 여기서 실패)
    await page.waitForFunction((w) => { const b = document.querySelector(`[data-pf-wall-toggle="${w}"]`); return b && b.getAttribute("aria-pressed") === "false" && !b.disabled; }, off, { timeout: 120000 });
    check("벽을 끄면 '직접 고른 벽'으로 다시 계산", /직접 고른 벽/.test(await page.$eval(".pfl-count", (e) => e.textContent)));
    await page.$eval(`[data-pf-wall-toggle="${off}"]`, (b) => b.click());
    await page.waitForFunction((w) => { const b = document.querySelector(`[data-pf-wall-toggle="${w}"]`); return b && b.getAttribute("aria-pressed") === "true" && !b.disabled; }, off, { timeout: 120000 });
  }

  // 3. 첫 카드(없으면 치우면 되는 안) 미리보기 → 장면에 있는 것
  const clearCard = !(await page.$(".pfl-cards .pfl-card"));
  if (clearCard) await page.$eval(".pfl-clear", (d) => { d.open = true; });
  await page.$eval(clearCard ? ".pfl-clear .pfl-card" : ".pfl-cards .pfl-card", (c) => c.click());
  await page.waitForSelector("[data-pf-apply]", { timeout: 60000 }); await wait(3000);
  const items = await page.evaluate(() => window.__lgbScene().map((x) => ({ sku: x.sku, kind: x.cab?.kind, at: x.center_xz?.map((v) => +v.toFixed(3)), base: x.base_m, preview: !!x.preview })));
  if (SHOTS) fs.writeFileSync(path.join(SHOTS, "preview_items.json"), JSON.stringify(items, null, 1));
  const skus = new Set(items.map((i) => i.sku).filter(Boolean));
  for (const s of SKUS) check(`미리보기 장면에 ${s}`, skus.has(s));
  await page.evaluate((c) => document.getElementById("viewer").viewer.lookAt?.(c), [(kw.start[0] + kw.end[0]) / 2, 0.6]); await wait(1500);
  await shot("k1_preview.png");

  // 4. 적용 → 저장된 설계
  await page.$eval("[data-pf-apply]", (b) => b.click());
  await page.waitForFunction(() => !document.querySelector(".pfl"), null, { timeout: 90000 }).catch(() => {});
  await wait(3000);
  const proj = await get(`/api/projects/${pid}`);
  if (SHOTS) fs.writeFileSync(path.join(SHOTS, "applied_scene.json"), JSON.stringify(proj.scene_state, null, 1));
  const placed = new Set((proj.scene_state.placements || []).map((p) => p.sku).filter(Boolean));
  for (const s of SKUS) check(`적용 뒤 저장된 배치에 ${s}`, placed.has(s));
  if (clearCard) check("치우면 되는 안을 적용하면 그 가구만 숨김", (proj.scene_state.hidden_objects || []).length >= 1, JSON.stringify(proj.scene_state.hidden_objects));
  await shot("k2_applied.png");

  // 5. 화면에 그린 크기 = 검사에 쓰는 크기 (⑥). 배치 상자(size_m·base_m)와 장면에서 잰 모델 외곽을 견준다
  const drawn = await page.evaluate(() => document.getElementById("viewer").viewer.drawnBoxes());
  const byId = new Map((proj.scene_state.placements || []).map((p) => [p.placement_id, p]));
  const rows = drawn.filter((d) => byId.has(d.placement_id)).map((d) => {
    const p = byId.get(d.placement_id), [w, h, dd] = p.size_m, y0 = (p.base_m || 0) - (p.drop_m || 0), mm = (v) => Math.round(v * 1000);
    const e = { front: 0, top: 0, left: 0, right: 0, ...(p.env_m || {}) }; // 겹침 검사 외곽 = 본체 + 손잡이·마감판·수전·큰 모델 (collide.body)
    return { sku: p.sku, kind: p.cab?.kind, asm: !!p.cab?.asm?.counter, drawn: [mm(d.w), mm(d.h), mm(d.d), mm(d.y0), mm(d.y1)],
      check: [mm(w + e.left + e.right), mm(h + e.top), mm(dd + e.front), mm(y0), mm(y0 + h + e.top)], off: [mm(d.cx), mm(d.cz)], front: mm(e.front) };
  });
  if (SHOTS) fs.writeFileSync(path.join(SHOTS, "drawn_vs_check.json"), JSON.stringify(rows, null, 1));
  for (const r of rows) console.log("dims", r.sku, "drawn", r.drawn.join("/"), "check", r.check.join("/"), "off", r.off.join("/"));
  for (const s of SKUS) {
    const r = rows.find((q) => q.sku === s);
    check(`${s}: 화면 모델 = 검사 상자 (폭·높이·깊이·밑면·윗면 3 mm 안)`, r && r.drawn.every((v, i) => Math.abs(v - r.check[i]) <= 3), r && `화면 ${r.drawn.join("/")} · 검사 ${r.check.join("/")}`);
  }
  // 장은 본체가 검사 치수다. 밖으로 나온 손잡이·마감판·수전 말고는 화면과 같다 (폭은 늘 같다)
  // 장: 폭·깊이(손잡이 포함)는 겹침 외곽과 같다. 높이는 연속 상판을 장 밖에서 한 장으로 그리는 장(asm)이면 상판 두께만큼 낮게 잰다
  const cabRows = rows.filter((r) => r.sku.startsWith("decor:cab_"));
  const cabBad = cabRows.filter((r) => Math.abs(r.drawn[0] - r.check[0]) > 3 || Math.abs(r.drawn[2] - r.check[2]) > 3 || (!r.asm && Math.abs(r.drawn[4] - r.check[4]) > 3));
  check("장: 화면 외곽 = 겹침 검사 외곽 (손잡이·천장 마감판·수전 포함)", cabRows.length > 5 && !cabBad.length, cabBad.map((r) => `${r.kind} ${r.drawn.join("/")} vs ${r.check.join("/")}`).join(" | "));

  // 6. 고른 인덕션의 '검사 치수' 칸과 장의 '본체 밖 부재'
  // 적용하면 벽면 세트 편집기가 열려 있다. 사람처럼 '닫기'를 눌러야 오른쪽에 고른 가전 패널이 보인다
  const closeRun = page.locator("#runEd button").filter({ hasText: /^\s*닫기\s*$/ }).first();
  if (await closeRun.count()) { await closeRun.click().catch(() => {}); await wait(800); }
  const ck = proj.scene_state.placements.find((p) => p.sku === "BEI3HRBLE");
  await page.evaluate((id) => window.__lgbSelect(id), ck.placement_id); await wait(800);
  await page.evaluate((c) => document.getElementById("viewer").viewer.lookAt?.(c), ck.center_xz); await wait(1500);
  // 웹 화면은 오른쪽 패널이 없다 (지예). 고른 가전의 검사 치수는 3D 메뉴 '상세' 창에서 보인다. 눈에 보이는지까지 본다
  await page.$eval("#actInfo", (b) => b.click()).catch(() => {}); await wait(800);
  const pd = page.locator(".pd-modal .dims-basis:visible").first();
  const ckText = (await pd.count()) ? await pd.innerText() : "";
  check("인덕션: 상세 창에 검사 치수 (상판 아래 높이까지, 화면에 보임)", /검사 치수/.test(ckText) && /855 ~ 914/.test(ckText) && /같은 크기·높이/.test(ckText), ckText.replace(/\n/g, " / "));
  await page.$eval(".pd-modal .dims-basis", (e) => e.scrollIntoView({ block: "center" })).catch(() => {}); await wait(300);
  await shot("k3_cooktop_dims.png");
  await page.$eval("#pdClose", (b) => b.click()).catch(() => {}); await wait(500);
  await page.evaluate((id) => window.__lgbSelect(id), ck.placement_id); await wait(800); // 상세를 닫으면 선택이 풀릴 수 있다
  // 상판 높이에서 비스듬히: 선택 테두리(검사 상자)가 상판에 묻힌 인덕션 몸통과 같은 높이인지 눈으로 본다
  const [ckx, ckz] = ck.center_xz;
  await page.evaluate((c) => document.getElementById("viewer").viewer.setCamera?.(c), { pos: [ckx + 0.45, 1.12, ckz + 0.9], target: [ckx, 0.9, ckz] }); await wait(1500);
  await shot("k3c_cooktop_close.png");
  const fc = proj.scene_state.placements.find((p) => p.cab?.kind === "fridge");
  await page.evaluate((id) => window.__lgbSelect(id), fc.placement_id); await wait(800);
  const fcText = await page.locator("#insp:visible").first().innerText().catch(() => ""); // 맞춤장은 오른쪽 장 패널에 보인다
  check("냉장고장: 본체 밖 부재에 손잡이·천장 마감판", /본체 밖 부재/.test(fcText) && /손잡이/.test(fcText) && /천장 마감판/.test(fcText), fcText.split("\n").filter((l) => /검사|화면|부재/.test(l)).join(" / "));
  check("냉장고장 안 냉장고 검사 치수도 보인다", /검사 치수/.test(fcText) && /914 × 1,860 × 709/.test(fcText));
  await shot("k4_fridgecab_dims.png");
  check("페이지 오류 없음", errors.length === 0, errors.slice(0, 3).join(" || "));
  console.log("pid", pid);
  await browser.close();
  process.exit(failed ? 1 : 0);
})();
