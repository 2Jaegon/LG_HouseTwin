// 가전 문·서랍을 하나씩 여닫기를 실제 편집기에서: 서버를 켠 뒤 실행
//   uv run lgb-api            (다른 창)
//   node tests/e2e/door_parts.js [http://localhost:8000]
// 1) 냉장고(4도어) 두 대 중 한 대를 골라 왼쪽 위 문만 중간 → 완전 열림. 다른 문·다른 냉장고는 그대로, 본체 자리도 그대로
// 2) 서랍을 열면 붙은 문이 먼저 열리고 서랍이 나온다
// 3) 돌리고 옮겨도 문 상태가 이어지고 문은 제품을 따라간다
// 4) 새로고침하면 위치·SKU는 그대로, 문은 닫힌 채로 다시 조작된다
// 5) 식기세척기: 자동문열림 · 완전 열림이 다른 상태, 래크
// 6) 문 있는데 데이터 없는 세탁기는 '준비 중', 공기청정기는 문 칸 없음
const { chromium } = require("playwright");
const path = require("path");

const BASE = process.argv[2] || "http://localhost:8000";
const ROOT = path.resolve(__dirname, "../..");
const SHOT = process.env.SHOT_DIR || "";
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };
const FRIDGE = "G646GBB021", DW = "DUE6BGE", WASHER = "FX24KNTR", AIR = "AS186HWWL";
const deg = (r) => (r * 180) / Math.PI;

(async () => {
  const browser = await chromium.launch({ args: ["--ignore-gpu-blocklist", "--enable-gpu", "--use-angle=d3d11"] }); // 그림자·반사가 많아 그래픽 카드로 그린다
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.stack || e).split("\n").slice(0, 3).join(" ")));
  const api = (url, body, method = "POST") => page.evaluate(async ([u, b, m]) =>
    (await fetch(u, { method: m, headers: { "Content-Type": "application/json" }, body: b ? JSON.stringify(b) : undefined })).json(), [url, body, method]);
  const V = (fn, ...a) => page.evaluate(([f, a]) => document.getElementById("viewer").viewer[f](...a), [fn, a]);
  const toScreen = (c, y = 0) => V("toScreen", c, y);
  const onCanvas = (p) => page.evaluate(([x, y]) => document.elementFromPoint(x, y)?.tagName === "CANVAS", p);
  const panel = () => page.evaluate(() => document.querySelector("#actBar #doorPanel")?.innerText || "");
  const inspName = () => page.evaluate(() => document.querySelector("#insp .insp-name")?.textContent || "");
  const shot = async (name) => { if (SHOT) await page.screenshot({ path: path.join(SHOT, `${name}.png`), timeout: 90000 }).catch((e) => console.log(`  (사진 못 찍음: ${name})`, e.message.split("\n")[0])); };

  await page.goto(BASE + "/#/");
  await page.setInputFiles("#file", path.join(ROOT, "data/samples/ugscan_2026-11-18.usdz"));
  await page.click("#go");
  await page.waitForFunction(() => location.hash.startsWith("#/c/"), null, { timeout: 90000 });
  const pid = page.url().split("#/c/")[1].split("?")[0];
  const room = await api(`/api/projects/${pid}/room`, null, "GET");
  await api(`/api/projects/${pid}/home/skip`, {}); // 우리 집 정보 묻는 창은 넘긴다
  await api(`/api/projects/${pid}/objects/hidden`, { hidden: true, object_ids: room.objects.map((o) => o.object_id) }, "PUT");
  const put = async (sku, x, z, yaw = Math.PI / 2) => (await api(`/api/projects/${pid}/placements`, { sku, center_xz: [x, z], yaw_rad: yaw, snap: false })).placement;
  const A = await put(FRIDGE, -3.0, -2.2), B = await put(FRIDGE, -1.6, -2.2), D = await put(DW, -0.4, -2.2);
  const W = await put(WASHER, 0.6, -2.2), P = await put(AIR, -1.0, -0.9);
  const view = async () => { await V("setCamera", { pos: [-1.2, 2.6, 1.8], target: [-1.2, 0.8, -2.2] }); await page.waitForTimeout(1200); };
  const load = async () => {
    await page.reload();
    await page.waitForSelector("#libTabs", { state: "attached", timeout: 60000 });
    await page.waitForFunction(([a, d]) => { const v = document.getElementById("viewer").viewer; return v.doorsOf(a) && v.doorsOf(d); }, [A.placement_id, D.placement_id], { timeout: 90000 });
    await view();
  };
  await load();

  const select = async (c, name, h = 0.9) => {
    for (const [ox, oz] of [[0, 0.35], [0, 0.25], [0.15, 0.3], [-0.15, 0.3], [0, 0]]) {
      const q = await toScreen([c[0] + ox, c[1] + oz], h);
      if (!(await onCanvas(q))) continue;
      for (let i = 0; i < 3; i++) {
        await page.mouse.click(...q);
        await page.waitForTimeout(1200);
        if ((await inspName()).includes(name)) return true;
      }
    }
    return false;
  };
  // 진짜 마우스로 누른다. 3D가 계속 그려지는 화면이라 '움직임 멈춤'은 기다리지 않고 그 자리 가운데를 누른다
  const tap = async (css, text) => {
    const at = await page.evaluate(([c, t]) => {
      const b = [...document.querySelectorAll(c)].find((x) => !t || x.textContent.trim() === t);
      if (!b) return null;
      b.scrollIntoView({ block: "nearest" });
      const r = b.getBoundingClientRect(), hit = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
      return hit && (hit === b || b.contains(hit)) ? [r.x + r.width / 2, r.y + r.height / 2] : "가려짐";
    }, [css, text]);
    if (!Array.isArray(at)) throw new Error(`${css} ${text || ""}: ${at || "없음"}`);
    await page.mouse.click(...at);
  };
  const press = (part, label) => tap(`#actBar #doorPanel .dp-stop[data-part="${part}"]`, label);
  const openMore = async () => { if (!(await page.evaluate(() => document.querySelector("#actBar .dp-more")?.open))) await tap("#actBar .dp-more > summary"); };
  const doorBar = async () => { await tap("#actDoor"); await page.waitForSelector("#actBar #doorPanel", { timeout: 5000 }).catch(() => {}); };
  const done = () => tap("#dpDone");
  const node = (id, part) => V("doorNode", id, part);
  // 문은 그려지는 프레임마다 조금씩 움직인다 (느린 PC에서는 오래 걸린다). 목표 각도에 닿을 때까지 기다린다
  const settle = (id, part, ax, want) => page.waitForFunction(([i, p, a, w]) => {
    const n = document.getElementById("viewer").viewer.doorNode(i, p);
    return n && Math.abs(Math.abs(n.rot[a] * 180 / Math.PI) - w) < 1;
  }, [id, part, ax, want], { timeout: 15000 }).catch(() => {});
  const CATALOG = require(path.join(ROOT, "data/catalog/products.json")).products;
  const nameOf = async (sku) => CATALOG.find((q) => q.sku === sku)?.name || "";
  const fName = (await nameOf(FRIDGE)) || "냉장고";

  // 1) 한 대만, 한 문만
  check("냉장고 A를 고른다", await select(A.center_xz, fName.slice(0, 6)), await inspName());
  check("3D 위 메뉴에 '문 열기'가 있다", await page.evaluate(() => !!document.getElementById("actDoor")));
  await doorBar();
  const seen = await page.evaluate(() => { const r = document.querySelector("#actBar #doorPanel").getBoundingClientRect(); const b = document.querySelector("#actBar #doorPanel .dp-stop").getBoundingClientRect();
    const t = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2); return { r: [r.x, r.y, r.width, r.height].map(Math.round), hit: !!t?.closest("#actBar"), vh: innerHeight }; });
  check("문 칸이 화면에 보이고 누를 수 있다", seen.r[2] > 100 && seen.hit, JSON.stringify(seen));
  const t1 = await panel();
  check("문 넷이 이름으로 나온다", ["왼쪽 위 문", "오른쪽 위 문", "왼쪽 아래 문", "오른쪽 아래 문"].every((n) => t1.includes(n)), t1.split("\n").slice(0, 4).join(" | "));
  const body0 = (await node(A.placement_id, "door_upper_left")).body;
  await press("door_upper_left", "중간");
  await settle(A.placement_id, "door_upper_left", 1, 55);
  const mid = await node(A.placement_id, "door_upper_left");
  check("왼쪽 위 문이 중간(55°)까지 열린다", Math.abs(Math.abs(deg(mid.rot[1])) - 55) < 1, `${deg(mid.rot[1]).toFixed(1)}°`);
  check("패널에 55° 표시 (공식 각도 있는 문)", (await panel()).includes("55°"));
  await shot("door-mid");
  await press("door_upper_left", "완전 열림");
  await settle(A.placement_id, "door_upper_left", 1, 110);
  const full = await node(A.placement_id, "door_upper_left");
  check("완전 열림은 110°", Math.abs(Math.abs(deg(full.rot[1])) - 110) < 1, `${deg(full.rot[1]).toFixed(1)}°`);
  check("다른 문은 닫힌 채", Math.abs((await node(A.placement_id, "door_upper_right")).rot[1]) < 1e-6 && Math.abs((await node(A.placement_id, "door_lower_left")).rot[1]) < 1e-6);
  check("같은 SKU 다른 냉장고(B)는 그대로", Math.abs((await node(B.placement_id, "door_upper_left")).rot[1]) < 1e-6);
  const body1 = (await node(A.placement_id, "door_upper_left")).body;
  check("본체 자리·방향은 그대로", JSON.stringify(body0) === JSON.stringify(body1));
  const saved = (await api(`/api/projects/${pid}`, null, "GET")).scene_state.placements.find((q) => q.placement_id === A.placement_id);
  check("저장된 배치(위치·SKU·방향)는 문과 상관없음", saved.sku === FRIDGE && saved.center_xz[0] === A.center_xz[0] && saved.yaw_rad === A.yaw_rad);
  await shot("door-full");

  // 2) 서랍
  await openMore();
  await press("drawer_freezer_right_1", "완전 열림");
  await settle(A.placement_id, "door_lower_right", 1, 110);
  await page.waitForFunction((a) => document.getElementById("viewer").viewer.doorNode(a, "drawer_freezer_right_1").pos[2] > 0.2, A.placement_id, { timeout: 15000 }).catch(() => {});
  const lr = await node(A.placement_id, "door_lower_right"), dr = await node(A.placement_id, "drawer_freezer_right_1");
  check("서랍을 열면 붙은 오른쪽 아래 문이 먼저 열린다", Math.abs(deg(lr.rot[1])) > 89, `${deg(lr.rot[1]).toFixed(1)}°`);
  check("냉동 서랍이 앞으로 나온다", dr.pos[2] > 0.2, `${dr.pos[2].toFixed(3)} m`);
  await shot("door-drawer");

  // 3) 돌리고 옮겨도: 편집기 회전 버튼(90°)과 API 이동
  const w0 = await node(A.placement_id, "door_upper_left");
  await done();
  await page.waitForTimeout(400);
  await tap("#actRot");
  await page.waitForTimeout(1500);
  const w1 = await node(A.placement_id, "door_upper_left");
  check("돌린 뒤에도 문은 열린 채 (제품 기준 각도 같음)", w1 && Math.abs(w1.rot[1] - w0.rot[1]) < 1e-6, w1 ? `${deg(w1.rot[1]).toFixed(1)}°` : "노드 없음");
  check("문은 제품과 같이 돌았다", w1 && Math.abs(Math.abs(w1.body.yaw - w0.body.yaw) - Math.PI / 2) < 0.02 && Math.hypot(w1.world[0] - w0.world[0], w1.world[2] - w0.world[2]) > 0.1,
    w1 ? `본체 ${deg(w0.body.yaw).toFixed(0)}° → ${deg(w1.body.yaw).toFixed(0)}°` : "");
  await shot("door-rotated");

  // 4) 새로고침
  await load();
  const after = (await api(`/api/projects/${pid}`, null, "GET")).scene_state.placements;
  const a2 = after.find((q) => q.placement_id === A.placement_id);
  check("새로고침 후 가전 다섯 대·SKU 그대로", [A, B, D, W, P].every((x) => after.some((q) => q.placement_id === x.placement_id && q.sku === x.sku)));
  check("새로고침 후 문은 닫힌 채로 시작 (문 상태는 저장하지 않음)", !(await V("doorsOf", A.placement_id)).open);
  check("새로고침 후 다시 고르면 문 칸이 뜬다", (await select(a2.center_xz, fName.slice(0, 6))) && (await doorBar(), (await panel()).length > 0));
  await press("door_upper_right", "완전 열림");
  await settle(A.placement_id, "door_upper_right", 1, 110);
  check("새로고침 후에도 문이 열린다", Math.abs(deg((await node(A.placement_id, "door_upper_right")).rot[1])) > 109);

  // 5) 식기세척기
  const dName = (await nameOf(DW)) || "식기세척기";
  await done().catch(() => {});
  check("식기세척기를 고르면 문 칸이 뜬다", (await select(D.center_xz, dName.slice(0, 6), 0.5)) && (await doorBar(), (await panel()).length > 0), await inspName());
  const tD = await panel();
  check("자동문열림 단계가 따로 있다", tD.includes("자동문열림") && tD.includes("완전 열림"));
  await press("DoorHinge", "자동문열림");
  await settle(D.placement_id, "DoorHinge", 0, 10);
  const auto = await node(D.placement_id, "DoorHinge");
  await press("DoorHinge", "완전 열림");
  await settle(D.placement_id, "DoorHinge", 0, 90);
  const open = await node(D.placement_id, "DoorHinge");
  check("자동문열림(10°)과 완전 열림(90°)이 다르다", Math.abs(Math.abs(deg(auto.rot[0])) - 10) < 1 && Math.abs(Math.abs(deg(open.rot[0])) - 90) < 1,
    `${deg(auto.rot[0]).toFixed(1)}° / ${deg(open.rot[0]).toFixed(1)}°`);
  await openMore();
  await press("Rack_lower", "완전 열림");
  await page.waitForFunction((d) => document.getElementById("viewer").viewer.doorNode(d, "Rack_lower").pos[2] > 0.3, D.placement_id, { timeout: 15000 }).catch(() => {});
  check("아래 래크가 나온다", (await node(D.placement_id, "Rack_lower")).pos[2] > 0.3);
  check("문 간섭은 '확인 필요' (판정과 따로)", (await panel()).includes("확인 필요"));
  await shot("dishwasher");

  // 6) 준비 중 · 해당 없음
  await V("setCamera", { pos: [1.0, 2.4, 1.4], target: [1.0, 0.5, -2.2] });
  await page.waitForTimeout(1200);
  await done().catch(() => {});
  check("세탁기를 고르면", await select(W.center_xz, ((await nameOf(WASHER)) || "").slice(0, 4), 0.5), await inspName());
  await doorBar();
  check("세탁기는 '준비 중' (단추 없음)", (await panel()).includes("준비 중") && !(await page.evaluate(() => document.querySelector("#actBar .dp-stop"))));
  await shot("washer-pending");
  await done().catch(() => {});
  await V("setCamera", { pos: [-1.0, 2.0, 1.2], target: [-1.0, 0.3, -0.9] });
  await page.waitForTimeout(1200);
  check("공기청정기를 고르면", await select(P.center_xz, ((await nameOf(AIR)) || "").slice(0, 4), 0.5), await inspName());
  check("공기청정기는 메뉴에 '문 열기'가 없다", !(await page.evaluate(() => document.getElementById("actDoor"))));

  // 7) 맞춤장 안 식기세척기: 걸레받이를 문 밑보다 높이 이으면 문이 중간 각도에서 걸린다 (기존 판정 kitchen.js doorReport)
  const DW2 = "DUE6BGL2E";
  const cab = (await api(`/api/projects/${pid}/cabinets`, { kind: "dishwasher", sku: DW2 })).placement;
  await api(`/api/projects/${pid}/cabinets/${cab.placement_id}`, { parts: { kick_across: true, toe_kick: 180 } }, "PATCH");
  const inCab = (await api(`/api/projects/${pid}`, null, "GET")).scene_state.placements.find((q) => q.in_cab === cab.placement_id);
  await load();
  await page.waitForFunction((d) => document.getElementById("viewer").viewer.doorsOf(d), inCab.placement_id, { timeout: 60000 }).catch(() => {});
  await V("setCamera", { pos: [cab.center_xz[0], 2.2, cab.center_xz[1] + 2.4], target: [cab.center_xz[0], 0.4, cab.center_xz[1]] });
  await page.waitForTimeout(1200);
  const cabSel = async () => {
    await V("lookAt", cab.center_xz); await page.waitForTimeout(900);
    for (const [ox, oz] of [[0, 0], [0, 0.2]]) {
      const q = await toScreen([cab.center_xz[0] + ox, cab.center_xz[1] + oz], 0.45);
      if (!(await onCanvas(q))) continue;
      for (let i = 0; i < 3; i++) { await page.mouse.click(...q); await page.waitForTimeout(1500); if (await page.$(".cab-panel #doorPanel")) return true; }
    }
    // 3D에서 못 고르면 다른 검수(appliance_bay.js)처럼 고르기 훅으로
    await page.evaluate((id) => window.__lgbSelect?.(id), cab.placement_id);
    await page.waitForSelector(".cab-panel #doorPanel", { timeout: 15000 }).catch(() => {});
    return !!(await page.$(".cab-panel #doorPanel"));
  };
  const okSel = await cabSel();
  if (!okSel) console.log("  장", JSON.stringify(cab.center_xz), "안 가전", inCab?.sku, "패널", !!(await page.$(".cab-panel")), "문", JSON.stringify(await V("doorsOf", inCab.placement_id))?.slice(0, 80));
  await shot("cab-sel");
  check("맞춤장을 고르면 장 패널에 문 칸이 같이 뜬다", okSel);
  const hit = await page.evaluate(() => document.querySelector(".cab-panel #doorPanel .dp-check")?.className + " | " + document.querySelector(".cab-panel #doorPanel .dp-check")?.textContent);
  check("문이 중간 각도에서 걸리면 걸린 곳과 각도를 보여 준다 (판정 코드 결과)", /bad/.test(hit) && /°부터 걸려요/.test(hit), hit);
  await tap(`.cab-panel #doorPanel .dp-stop[data-part="DoorHinge"]`, "중간");
  await settle(inCab.placement_id, "DoorHinge", 0, 45);
  check("맞춤장 안에서도 문을 중간까지 열어 볼 수 있다", Math.abs(Math.abs(deg((await node(inCab.placement_id, "DoorHinge")).rot[0])) - 45) < 1);
  await shot("cab-door-hit");

  check("화면 오류 없음", errors.length === 0, errors.join(" / "));
  await browser.close();
  console.log(failed ? `${failed}개 실패` : "모두 통과");
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
