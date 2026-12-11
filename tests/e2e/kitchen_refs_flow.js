// 주방 레퍼런스 편집기 점검 (docs/builtin-layout/kitchen-photo-refs-2026-12-08.plan.md 작업 10).
// 실제 편집기 화면을 누르고, 값은 API로 확인한다. 스크린샷은 두 번째 인자 폴더에.
// 레퍼런스는 하우니와 설계하기 창 머리의 '스타일: … 바꾸기'에서 고른다 (2026-12-08 jaegon 병합 뒤. 주방 탭 추천 조합 패널은 빠졌다).
//   1. 폭 2곳: 중간(3.8 m)·넓은(6.0 m) 집에 K1 미리보기 → 적용. 가전 장 폭은 같고 수납장·틈막이판만 다르다
//   2. 벽 한 면: 같은 집에서 벽 하나만 다시 적용 → 다른 벽 장 위치 그대로
//   3. 간섭: 문 앞·창 앞을 막는 장 없음, 창 벽만으로는 안 맞는다는 이유, 섬 배치안(고른 카드만 적용), 수납형 아일랜드의 '서랍을 연 통로'
//   4. 색만 바꾸기: 마감 조합 K1 → K7. 장 위치·외경·판정 그대로, 화면 색이 바뀐다. 그 뒤 폭·종류·지우기·부위별 색
//   5. 저장 복원: 수납형 아일랜드를 방향키로 옮김 → 새로고침 → 같은 위치. 벽 쪽으로 밀면 통로 '좁음'
//   6. 안 맞는 집: 작은 집(2.8 × 1.8 m)에 K1 → 적용 안 됨, 이유가 화면에 뜬다
//   uv run python tests/e2e/kitchen_refs_server.py 8023      (다른 창: 도면 대신 정해 둔 집, 따로 쓰는 저장소)
//   node tests/e2e/kitchen_refs_flow.js [http://localhost:8023] [스크린샷 폴더]
const { chromium } = require("playwright");
const path = require("path");
const fs = require("fs");

const BASE = process.argv[2] || "http://localhost:8023";
const SHOTS = process.argv[3] || "";
const K1 = "ref_k01_marble_island", K7 = "ref_k07_warmwhite_l", P1 = "pal_k01_marble_oak", P7 = "pal_k07_warmwhite_greige";
const PLANNED = [{ category: "refrigerator", sku: "G646MEE021" }, { category: "dishwasher", sku: "DUB61TBE" }, { category: "cooktop", sku: "BEY3SRBLE" }];
const SKUS = PLANNED.map((x) => x.sku);
const APP_KINDS = ["fridge", "dishwasher", "cooktop_base", "sink", "oven_tall"];
const ISLAND = { island_functions: ["storage", "sink", "cooktop", "mixed"], island_seating: 0, island_shapes: ["rectangle", "waterfall", "l_return", "peninsula"] };
let failed = 0;
const T0 = Date.now();
const check = (name, ok, info = "") => {
  if (!ok) failed += 1;
  console.log(`${ok ? "PASS" : "FAIL"}  [${Math.round((Date.now() - T0) / 1000)}s] ${name}${info ? "  · " + info : ""}`);
};

(async () => {
  if (SHOTS) fs.mkdirSync(SHOTS, { recursive: true });
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.stack || e).split("\n").slice(0, 3).join(" ")));
  page.on("console", (m) => { if (m.type() === "error" && !/422|400|409/.test(m.text())) errors.push(m.text()); });
  const wait = (ms) => page.waitForTimeout(ms);
  const tok = {}, Z = {}; // 집마다 고객 링크 토큰과 주방 영역 id
  const api = (url, body, method = "POST", pid = null) => page.evaluate(async ([u, b, m, t]) => {
    const h = { "Content-Type": "application/json" };
    if (t) h["X-Share-Token"] = t;
    const r = await fetch(u, { method: m, headers: h, body: b ? JSON.stringify(b) : undefined });
    return r.json();
  }, [url, body, method, pid ? tok[pid] : null]);
  const project = (pid) => api(`/api/projects/${pid}`, null, "GET");
  const asmOf = async (pid) => (await project(pid)).scene_state.kitchen_assembly || null;
  const cabsOf = async (pid) => (await project(pid)).scene_state.placements.filter((x) => x.cab);
  const shot = async (name) => { if (SHOTS) await page.screenshot({ path: path.join(SHOTS, name) }); };
  const toast = () => page.evaluate(() => [...document.querySelectorAll(".toast,#toast,[role=status],[role=alert]")].map((t) => t.textContent.trim()).filter(Boolean).join(" | "));
  const until = async (fn, ms = 120000) => { const end = Date.now() + ms; while (Date.now() < end) { const v = await fn(); if (v) return v; await wait(1000); } return null; };

  // 집 만들기: 도면 파일 이름(mid·wide·tiny)으로 정해 둔 집. 온보딩에서 고른 것처럼 구매 예정 가전을 둔다
  await page.goto(BASE + "/#/");
  const mk = async (name) => {
    const d = await page.evaluate(async (n) => {
      const fd = new FormData();
      fd.append("file", new Blob([new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10])], { type: "image/png" }), `${n}.png`);
      fd.append("name", `점검 ${n}`);
      return (await fetch("/api/projects/from-plan", { method: "POST", body: fd })).json();
    }, name);
    tok[d.project_id] = d.share_token;
    await api(`/api/projects/${d.project_id}/home/profile`, { people: "2인", planned: PLANNED }, "PUT", d.project_id);
    // 주방 전체 범위는 가전을 고른 채로 계산하면 주방 영역이 있어야 한다: 방 벽의 바깥 사각형을 주방 영역으로 둔다
    const p = await project(d.project_id);
    const walls = (p.room || await api(`/api/projects/${d.project_id}/room`, null, "GET")).walls || [];
    const xs = walls.flatMap((w) => [w.start[0], w.end[0]]), zs = walls.flatMap((w) => [w.start[1], w.end[1]]);
    const [x0, x1, z0, z1] = [Math.min(...xs), Math.max(...xs), Math.min(...zs), Math.max(...zs)];
    Z[d.project_id] = (await api(`/api/projects/${d.project_id}/zones`, { purpose: "kitchen", polygon_m: [[x0, z0], [x1, z0], [x1, z1], [x0, z1]], name: "주방" }, "POST", d.project_id)).zone_id;
    return d.project_id;
  };
  const H = { wide: await mk("wide"), mid: await mk("mid"), tiny: await mk("tiny") };
  check("점검용 집 3개 (넓은·중간·작은)", Object.values(H).every(Boolean), JSON.stringify(H));

  const open = async (pid) => {
    await page.goto(`${BASE}/#/c/${pid}?t=${tok[pid]}`);
    await page.reload();
    await page.waitForSelector("#libTabs", { state: "attached", timeout: 60000 });
    await page.locator("[data-hd-open]:visible:not([disabled])").first().waitFor({ timeout: 60000 }).catch(() => {});
    await wait(1500);
  };
  // 맞춤가구 설계 창: 주방 전체 → 주방 영역 → 머리 '스타일: … 바꾸기'를 펼친다 (주방 탭 추천 조합 패널은 jaegon에서 빠졌다)
  const openDesign = async () => {
    await page.locator("[data-hd-open]:visible:not([disabled])").first().click();
    await page.locator('#runEd [data-pf-scope="kitchen"]').click();
    await page.locator("#runEd [data-pf-zone]").first().click();
    await page.waitForFunction(() => document.querySelectorAll("#runEd [data-rg-select]").length > 2, null, { timeout: 60000 }).catch(() => {});
    await page.$eval('#runEd [data-panel-section="reference"]', (d) => { if (d.tagName === "DETAILS") d.open = true; }).catch(() => {});
  };
  const resultText = () => page.$eval('#runEd [data-panel-section="results"]', (e) => e.innerText.replace(/\s+/g, " ")).catch(() => "");
  // 사진 스타일 카드 → 배치안 보기 → 첫 배치안 3D 미리보기 → 이 배치안 적용 (화면 버튼). 레퍼런스 마감 조합도 함께 입힌다
  const applyRef = async (id) => {
    await openDesign();
    await page.$eval(`#runEd [data-rg-select="${id}"]`, (b) => b.click());
    await wait(1000);
    await page.$eval("#runEd [data-pf-run]", (b) => b.click());
    await page.waitForFunction(() => { const b = document.querySelector("#runEd [data-pf-run]"); return b && !/만드는 중/.test(b.textContent); }, null, { timeout: 180000 }).catch(() => {});
    const card = await page.$("#runEd [data-pf-card]");
    if (!card) return { ok: false, toast: await resultText() };
    await card.click();
    const ap = await page.waitForSelector("#runEd [data-pf-apply]", { timeout: 180000 }).catch(() => null);
    if (!ap) return { ok: false, toast: await resultText() };
    await shot(`preview_${id}.png`);
    await ap.click();
    await page.waitForSelector("#runEd[hidden]", { state: "attached", timeout: 180000 }).catch(() => {});
    await wait(1500);
    return { ok: true, toast: await toast() };
  };
  const appWidths = (asm) => {
    const m = {};
    for (const r of asm.runs) for (const c of r.cabinets) if (APP_KINDS.includes(c.kind)) (m[c.kind] ||= new Set()).add(Math.round(c.w));
    return Object.fromEntries(Object.entries(m).map(([k, v]) => [k, [...v].sort((a, b) => a - b).join(",")]));
  };
  const varWidths = (asm) => asm.runs.flatMap((r) => r.cabinets.filter((c) => c.variable || c.kind === "filler").map((c) => Math.round(c.w))).sort((a, b) => a - b);
  const snap = (cabs) => Object.fromEntries(cabs.map((x) => [x.placement_id, { c: x.center_xz.map((v) => Math.round(v * 1000)), o: x.cab.outer_mm, v: x.cab_check?.verdict ?? null, f: x.cab.finish }]));

  // ---- 1. 폭 2곳 ----
  await open(H.wide);
  await openDesign();
  const cards = await page.$$eval("#runEd [data-rg-select]", (els) => els.map((e) => e.dataset.rgSelect).filter(Boolean));
  const badges = await page.$$eval("#runEd .rg-badge", (els) => els.length);
  check("갤러리: 주방 레퍼런스 10개, 대표 2개(K1·K7)가 맨 앞", cards.filter((c) => c.startsWith("ref_k")).length === 10 && cards[0] === K1 && cards[1] === K7 && badges === 2, cards.slice(0, 3).join(","));
  const imgs = await page.evaluate(async (ids) => Promise.all(ids.map(async (id) => { const r = await fetch(`/img/kitchen-references/${id}.webp`); return r.ok && (r.headers.get("content-type") || "").includes("webp"); })), cards.filter((c) => c.startsWith("ref_k")));
  check("갤러리 썸네일 10장이 모두 열린다 (우리 렌더 WebP)", imgs.length === 10 && imgs.every(Boolean));
  await shot("01_gallery.png");
  await page.$eval("#reCancel", (b) => b.click()).catch(() => {});
  await page.waitForSelector("#runEd[hidden]", { state: "attached", timeout: 60000 }).catch(() => {});
  const rW = await applyRef(K1);
  const aW = await asmOf(H.wide);
  check("넓은 집: K1 미리보기 → 적용, 마감 조합이 K1", rW.ok && aW?.palette_id === P1, rW.toast);
  await shot("02_wide_k1.png");
  await open(H.mid);
  const rM = await applyRef(K1);
  const aM = await asmOf(H.mid);
  check("중간 집: K1 미리보기 → 적용, 마감 조합이 K1", rM.ok && aM?.palette_id === P1, rM.toast);
  await shot("03_mid_k1.png");
  if (aW && aM) {
    const w = appWidths(aW), m = appWidths(aM), both = Object.keys(w).filter((k) => k in m);
    check("두 집에서 같은 가전 장 폭은 같다 (가전 공식 기준)", both.length >= 2 && both.every((k) => w[k] === m[k]), both.map((k) => `${k} ${w[k]}/${m[k]}`).join(" "));
    check("길이 차이는 수납장·틈막이판 폭이 맡는다", varWidths(aW).join() !== varWidths(aM).join(), `${varWidths(aW).join(",")} / ${varWidths(aM).join(",")}`);
  }

  // ---- 2. 벽 한 면만 (중간 집, 화면과 같은 미리보기 → 적용 API) ----
  if (aM) {
    const target = aM.runs[0].wall_id;
    const others = new Set(aM.runs.filter((r) => r.wall_id !== target).flatMap((r) => r.cabinets.map((c) => c.placement_id)).filter(Boolean));
    const before = snap((await cabsOf(H.mid)).filter((x) => others.has(x.placement_id)));
    const body = { reference_id: K7, scope: "wall", wall_id: target, skus: SKUS };
    const pv = await api(`/api/projects/${H.mid}/assembly/reference/preview`, body, "POST", H.mid);
    const ap = pv.ok ? await api(`/api/projects/${H.mid}/assembly/reference`, { ...body, conditions_revision: pv.conditions_revision, reference_revision: pv.reference_revision }, "POST", H.mid) : pv;
    const after = snap((await cabsOf(H.mid)).filter((x) => others.has(x.placement_id)));
    const same = Object.keys(before).length > 0 && Object.entries(before).every(([id, b]) => after[id] && after[id].c.join() === b.c.join() && JSON.stringify(after[id].o) === JSON.stringify(b.o));
    check(`벽 한 면(${target})만 다시 적용하면 다른 벽 장 ${Object.keys(before).length}개는 그대로`, pv.ok && ap.ok !== false && same, pv.ok ? "" : JSON.stringify(pv.issues));
    await open(H.mid); await shot("04_mid_wall_only.png");
  }

  // ---- 3. 간섭 (넓은 집: 문 w4, 창 w1) ----
  const room = await api(`/api/projects/${H.wide}/room`, null, "GET");
  if (aW) {
    const hits = [];
    for (const r of aW.runs) for (const o of room.openings.filter((x) => x.wall_id === r.wall_id)) {
      const a = o.offset_m * 1000, b = a + o.width_m * 1000;
      for (const c of r.cabinets) {
        const s0 = r.span_mm[0] + c.s0, s1 = s0 + c.w, tallOrWall = c.tier === "wall" || c.h > 1500;
        if (s0 < b - 1 && s1 > a + 1 && (o.type === "door" || tallOrWall)) hits.push(`${c.kind}@${r.wall_id}`);
      }
    }
    check("K1 적용 결과: 문 앞·창 앞을 막는 키큰장·상부장 없음", hits.length === 0, hits.join(" "));
  }
  const win = await api(`/api/projects/${H.wide}/assembly/reference/preview`, { reference_id: K1, scope: "wall", wall_id: "w1", skus: SKUS }, "POST", H.wide);
  check("창 있는 벽(w1)만으로는 안 맞는다 · 모자란 mm가 이유로 나온다", win.ok === false && /mm가 더 필요/.test(JSON.stringify(win.issues)), JSON.stringify(win.issues || "").slice(0, 120));
  // 섬: 같은 집에 주방 영역을 두고 레퍼런스 배치안 중 섬 카드를 미리보기 → 적용 (설계 흐름 카드와 같은 API)
  const plans = await api(`/api/projects/${H.wide}/assembly/plans`, { scope: "kitchen", zone_id: Z[H.wide], skus: SKUS, ...ISLAND, clear: [], reference_id: K1 }, "POST", H.wide);
  const isl = (plans.candidates || []).find((c) => c.layout === "island");
  check("넓은 집 레퍼런스 배치안에 섬 카드가 있다 (자동으로 넣지 않고 고르게 둔다)", !!isl, (plans.candidates || []).map((c) => c.layout).join(","));

  if (isl) {
    await api(`/api/projects/${H.wide}/assembly/candidates/preview`, { spec: isl.spec, apps: isl.apps }, "POST", H.wide);
    const done = await api(`/api/projects/${H.wide}/assembly/candidates/apply`, { spec: isl.spec, apps: isl.apps }, "POST", H.wide);
    await api(`/api/projects/${H.wide}/assembly/palette`, { palette_id: P1 }, "POST", H.wide);
    const asm = await asmOf(H.wide);
    check("섬 배치안 적용 (고른 카드만)", done.ok !== false && !!asm?.island, asm?.island ? `${asm.island.w}×${asm.island.d} mm · 통로 ${asm.island.aisle_mm} mm` : "");
  }
  // '서랍을 연 통로'는 단독 수납형 아일랜드 장(island_storage)에 뜬다. 배치안 섬은 하부장 모듈이라 통로는 배치안의 aisle_mm로 본다
  const solo = (await api(`/api/projects/${H.wide}/placements`, { sku: "decor:cab_island_storage", center_xz: [3.0, 1.0], yaw_rad: 0 }, "POST", H.wide)).placement;
  const island = solo || null;
  // 고르기는 3D 클릭과 같은 경로인 화면 훅으로 (화면 좌표 계산 없이)
  const pick = async (x) => { await page.evaluate((id) => window.__lgbSelect(id), x.placement_id); await wait(1500); };
  const aisleText = () => page.$eval('.cab-panel [aria-label="서랍을 연 통로"]', (e) => e.textContent.replace(/\s+/g, " ")).catch(() => "");
  if (island) {
    await open(H.wide);
    await pick(island);
    const aisle = await aisleText();
    check("수납형 아일랜드를 고르면 '서랍을 연 통로'와 통과 여부가 뜬다", /서랍을 연 통로/.test(aisle) && /(지나갈 수 있음|좁음)/.test(aisle), aisle.slice(0, 80));
    await shot("05_island_aisle.png");
  }

  // ---- 4. 색만 바꾸기 (넓은 집, 벽면 편집기의 마감 조합 카드) ----
  await open(H.wide);
  // 설계안의 장 하나를 고르고 '벽면 세트 편집'으로 연다 (3D에서 장을 눌렀을 때와 같은 길)
  const runCab = (await asmOf(H.wide))?.runs?.[0]?.cabinets?.find((x) => x.placement_id && x.kind !== "filler");
  if (runCab) {
    await pick(runCab);
    await page.waitForSelector("#cabRunEdit", { timeout: 20000 }).then((b) => b.click()).catch(() => {});
  }
  const pal = await page.waitForSelector(".re-asm-pal [data-pal]", { timeout: 60000 }).catch(() => null);
  check("벽면 편집기에 마감 조합 카드가 뜨고 지금 조합(K1)이 눌려 있다", !!pal && await page.$eval(`[data-pal="${P1}"]`, (b) => b.getAttribute("aria-pressed")).catch(() => "") === "true");
  await shot("06_palette_cards.png");
  if (pal) {
    const view = async () => page.$eval("#viewer canvas", (c) => c.toDataURL("image/png")).catch(() => "");
    const before = snap(await cabsOf(H.wide)), img0 = await view();
    await page.$eval(`[data-pal="${P7}"]`, (b) => b.click());
    const ok = await until(async () => (await asmOf(H.wide))?.palette_id === P7, 60000);
    await wait(4000);
    const after = snap(await cabsOf(H.wide)), img1 = await view();
    const ids = Object.keys(before);
    const kept = ids.length > 0 && ids.every((id) => after[id] && after[id].c.join() === before[id].c.join() && JSON.stringify(after[id].o) === JSON.stringify(before[id].o) && after[id].v === before[id].v);
    const recoloured = ids.filter((id) => JSON.stringify(after[id]?.f) !== JSON.stringify(before[id].f)).length;
    check("마감 조합 K1 → K7: 장 위치·외경·판정은 그대로", !!ok && kept, `장 ${ids.length}개`);
    check("마감 조합 K1 → K7: 마감이 바뀌고 화면 색도 바뀐다", recoloured > 0 && img0 && img1 && img0 !== img1, `마감 바뀐 장 ${recoloured}개`);
    await shot("07_palette_k7.png");
    // 팔레트 뒤 개별 편집: 고른 장 폭 · 종류 · 지우기 (벽면 편집기 버튼)
    const verOf = () => page.evaluate(() => document.getElementById("runEd")?.dataset.ver || "");
    const act = async (fn) => { const v = await verOf(); await fn(); await page.waitForFunction((x) => (document.getElementById("runEd")?.dataset.ver || "") !== x, v, { timeout: 60000 }).catch(() => {}); await wait(1500); };
    const pickMod = async () => {
      const asm = await asmOf(H.wide);
      const c = asm.runs.flatMap((r) => r.cabinets).find((x) => x.variable && x.tier === "base" && x.placement_id);
      if (!c) return null;
      await page.evaluate((pid) => { const g = [...document.querySelectorAll(".el-mod")].find((e) => e.dataset.mid && e.dataset.mid.includes(pid)) || document.querySelector(".el-mod"); g?.focus(); g?.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true })); }, c.placement_id);
      await page.waitForSelector("#reAsmW", { timeout: 20000 }).catch(() => {});
      return c;
    };
    let c = await pickMod();
    if (c && await page.$("#reAsmW:not([disabled])")) {
      const sel = await page.$eval("#reAsmW", (e) => e.closest(".re-asm-mod")?.querySelector("h4 small")?.textContent || "");
      const want = Math.max(Number(await page.$eval("#reAsmW", (e) => e.min)), Number(await page.$eval("#reAsmW", (e) => e.value)) - 50);
      await act(async () => { await page.$eval("#reAsmW", (e, v) => { e.value = String(v); }, want); await page.$eval("#reAsmWOk", (b) => b.click()); });
      const cabs = (await asmOf(H.wide)).runs.flatMap((r) => r.cabinets);
      check("팔레트 뒤 고른 장 폭 바꾸기", cabs.some((x) => Math.round(x.w) === Math.round(want)), `${sel} → ${want} mm`);
      c = await pickMod();
      const opt = await page.$eval("#reAsmKind", (s) => [...s.options].map((o) => o.value).find(Boolean)).catch(() => null);
      if (opt) {
        await act(() => page.selectOption("#reAsmKind", opt));
        check("팔레트 뒤 고른 장 종류 바꾸기", (await cabsOf(H.wide)).some((x) => x.cab.preset === opt), opt);
      } else check("팔레트 뒤 고른 장 종류 바꾸기", false, "바꿀 종류 없음");
      c = await pickMod();
      const n0 = (await cabsOf(H.wide)).length;
      if (await page.$('[data-asm-del="gap"]:not([disabled])')) {
        await act(() => page.$eval('[data-asm-del="gap"]', (b) => b.click()));
        check("팔레트 뒤 고른 장 지우기 (비워 두기)", (await cabsOf(H.wide)).length === n0 - 1, `${n0} → ${(await cabsOf(H.wide)).length}`);
      } else check("팔레트 뒤 고른 장 지우기 (비워 두기)", false, "버튼 없음");
    } else check("팔레트 뒤 벽면 편집기에서 장을 고를 수 있다", false, c ? "폭 입력 없음" : "가변 하부장 없음");
    await page.$eval("#reCancel", (b) => b.click()).catch(() => {});
    await page.waitForSelector("#runEd[hidden]", { state: "attached", timeout: 60000 }).catch(() => {});
    await wait(2500);
    // 부위별 색: 3D에서 하부장 하나를 골라 도어 색만 바꾼다 → 그 장만 바뀐다
    const base = (await cabsOf(H.wide)).find((x) => ["base", "drawer"].includes(x.cab.kind) && !x.in_cab);
    if (base) {
      await pick(base, 0.5);
      const sw = await page.waitForSelector('.cab-panel [data-fpart="front"]:not(.on)', { timeout: 45000 }).catch(() => null);
      const fid = sw && await sw.getAttribute("data-fin");
      const others0 = snap((await cabsOf(H.wide)).filter((x) => x.placement_id !== base.placement_id));
      if (sw) { await sw.click(); await until(async () => (await cabsOf(H.wide)).find((x) => x.placement_id === base.placement_id)?.cab.finish.front === fid, 45000); }
      const others1 = snap((await cabsOf(H.wide)).filter((x) => x.placement_id !== base.placement_id));
      const mine = (await cabsOf(H.wide)).find((x) => x.placement_id === base.placement_id);
      check("팔레트 뒤 부위별 색: 고른 장 도어 색만 바뀐다", !!fid && mine?.cab.finish.front === fid && JSON.stringify(others0) === JSON.stringify(others1), fid || "도어 색 견본 없음");
      await shot("08_part_colour.png");
    } else check("팔레트 뒤 부위별 색", false, "하부장 없음");
  }

  // ---- 5. 저장 복원: 수납형 아일랜드를 편집기 방향키(10 cm씩)로 옮김 → 새로고침 → 같은 위치. 벽 쪽으로 더 밀면 통로 '좁음' ----
  if (island) {
    await open(H.wide);
    const isl0 = (await cabsOf(H.wide)).find((x) => x.placement_id === island.placement_id);
    await pick(isl0);
    for (let i = 0; i < 4; i++) { await page.keyboard.press("ArrowRight"); await wait(250); }
    const moved = await until(async () => { const x = (await cabsOf(H.wide)).find((q) => q.placement_id === island.placement_id); return x && Math.hypot(x.center_xz[0] - isl0.center_xz[0], x.center_xz[1] - isl0.center_xz[1]) > 0.15 ? x : null; }, 30000);
    check("수납형 아일랜드를 옮기면 저장된다", !!moved, moved ? moved.center_xz.map((v) => v.toFixed(2)).join(",") : "");
    if (moved) {
      await open(H.wide);
      const back = (await cabsOf(H.wide)).find((q) => q.placement_id === island.placement_id);
      const inView = await page.evaluate((id) => (window.__lgbScene?.() || []).find((q) => q.placement_id === id)?.center_xz, island.placement_id);
      const same = (a, b) => a && b && Math.hypot(a[0] - b[0], a[1] - b[1]) < 0.005;
      check("새로고침해도 옮긴 자리 그대로 (저장값·화면 장면)", same(back.center_xz, moved.center_xz) && same(inView, moved.center_xz));
      await shot("09_moved_reload.png");
      await pick(back);
      for (let i = 0; i < 15 && !/좁음/.test(await aisleText()); i++) { await page.keyboard.press("ArrowRight"); await wait(400); }
      const narrow = await aisleText();
      check("벽 쪽으로 밀면 '서랍을 연 통로'가 좁음으로 바뀐다", /좁음/.test(narrow), narrow.slice(0, 80));
    }
  }

  // ---- 6. 안 맞는 집 ----
  await open(H.tiny);
  const rT = await applyRef(K1);
  const aT = await asmOf(H.tiny);
  check("작은 집에 K1: 적용하지 않고(섬도 없음) 이유가 화면에 뜬다", !rT.ok && !aT && /(없어|모자|더 필요|적용할 수 없어)/.test(rT.toast), rT.toast.slice(0, 120));
  await shot("10_tiny_nofit.png");

  check("화면 오류 없음", errors.length === 0, errors.slice(0, 3).join(" / "));
  await browser.close();
  console.log(failed ? `\n${failed}개 실패` : "\n모두 통과");
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(2); });
