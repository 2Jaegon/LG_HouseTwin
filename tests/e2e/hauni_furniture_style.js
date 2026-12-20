// 하우니 가구 제안 점검 (실제 편집기): 영역 고르기 → 카드 → 3D 미리 보기 → 취소 → 적용 → 새로 고침 → 되돌리기.
//   STORAGE_DIR=<빈 폴더> uv run python tests/e2e/furniture_style_server.py 8031   (다른 창, 고객 주소를 찍는다)
//   node tests/e2e/hauni_furniture_style.js "<고객 주소>" [스크린샷 폴더]
// 사진 해석은 점검 서버의 고정 관찰값(푸른 그림 = 거실, 붉은 그림 = 주방)이다. 실제 AI는 부르지 않는다.
let pw;
try { pw = require("playwright"); } catch { pw = require("playwright-core"); }
const fs = require("fs");
const path = require("path");
const zlib = require("zlib");

const START = process.argv[2];
if (!START) throw new Error("고객 주소를 주세요 (furniture_style_server.py가 찍는다)");
const SHOTS = process.argv[3] || path.join(__dirname, "out", "furniture_style");
const BASE = new URL(START).origin;
const PID = START.split("#/c/")[1].split("?")[0];
let failed = 0;
const report = { scenarios: [] };
const check = (name, ok, info = "") => {
  if (!ok) failed += 1;
  report.scenarios.push({ name, ok: !!ok, info });
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`);
};

// 한 가지 색으로 채운 PNG (사진 대신)
const png = (r, g, b, n = 64) => {
  const crcT = Array.from({ length: 256 }, (_, i) => { let c = i; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c >>> 0; });
  const crc = (buf) => { let c = 0xffffffff; for (const x of buf) c = crcT[(c ^ x) & 0xff] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
  const chunk = (type, data) => { const len = Buffer.alloc(4); len.writeUInt32BE(data.length); const td = Buffer.concat([Buffer.from(type), data]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([len, td, c]); };
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(n, 0); ihdr.writeUInt32BE(n, 4); ihdr[8] = 8; ihdr[9] = 2;
  const row = Buffer.concat([Buffer.from([0]), Buffer.from(Array.from({ length: n }, () => [r, g, b]).flat())]);
  return Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), chunk("IHDR", ihdr),
    chunk("IDAT", zlib.deflateSync(Buffer.concat(Array(n).fill(row)))), chunk("IEND", Buffer.alloc(0))]);
};

const project = async () => (await fetch(`${BASE}/api/projects/${PID}`)).json();
const room = async () => (await fetch(`${BASE}/api/projects/${PID}/room`)).json();
const lgSkus = (ss) => ss.placements.filter((x) => !String(x.sku).startsWith("decor:")).map((x) => x.sku).sort();
const sceneKey = (ss) => JSON.stringify([ss.placements.map((x) => [x.placement_id, x.sku, x.center_xz, x.yaw_rad]), [...(ss.hidden_objects || [])].sort()]);

(async () => {
  fs.mkdirSync(SHOTS, { recursive: true });
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.stack || e).split("\n").slice(0, 3).join(" ")));
  page.on("console", (m) => { if (/모델을 못 불러와/.test(m.text())) errors.push(m.text()); });
  const shot = (n) => page.screenshot({ path: path.join(SHOTS, `${n}.png`) });
  const toScreen = (pt, y = 0) => page.evaluate(([t, h]) => document.getElementById("viewer").viewer.toScreen(t, h), [pt, y]);
  const open = async () => {
    await page.goto(START);
    await page.waitForSelector("#libTabs", { state: "attached", timeout: 60000 });
    await page.waitForFunction(() => !!document.getElementById("viewer")?.viewer, null, { timeout: 60000 });
    await page.waitForTimeout(7000);  // 집 모델을 받고 화면이 다 그려질 때까지
    const later = page.locator("button", { hasText: "나중에" });
    if (await later.count()) await later.first().click().catch(() => {});
  };
  const assist = () => page.waitForResponse((r) => r.url().includes(`/api/projects/${PID}/assist`) && r.request().method() === "POST", { timeout: 60000 });
  const openBot = async () => {  // 집을 막 읽은 뒤에는 화면이 패널을 한 번 닫을 수 있어, 열린 채로 1초 버티는지 본다
    for (let i = 0; i < 4; i += 1) {
      if (!(await page.isVisible("#botIn"))) {
        await page.click("#botBtn");
        await page.waitForSelector("#botIn", { state: "visible", timeout: 8000 }).catch(() => {});
      }
      await page.waitForTimeout(1000);
      if (await page.isVisible("#botIn")) return;
    }
    await shot("fail-open-chat");
    throw new Error("하우니 대화 창이 열리지 않아요");
  };
  const say = async (text, image = null) => {
    await openBot();
    if (image) await page.setInputFiles("#botPhoto", { name: "photo.png", mimeType: "image/png", buffer: image });
    if (image) await page.waitForSelector("#botPhotoPrev:not([hidden]) img");
    const res = assist();
    await page.fill("#botIn", text);
    await page.press("#botIn", "Enter");
    return (await res).json();
  };
  // 미리 보기에 더한 모델이 임시 상자가 아니라 GLB로 그려졌는지 (viewer.drawnBoxes는 임시 상자를 빼고 센다)
  // 걸린 시간도 적는다: PC가 느려 늦게 뜬 것과 끝내 안 뜬 것을 가른다 (다른 기다리기와 같은 60초)
  const drawnAsModels = async (name, skus) => {
    const t0 = Date.now();
    const ok = await page.waitForFunction((want) => {
      const got = new Set(document.getElementById("viewer").viewer.drawnBoxes().map((b) => b.sku));
      return want.every((s) => got.has(s));
    }, skus, { timeout: 60000 }).then(() => true, () => false);
    check(name, ok, `${((Date.now() - t0) / 1000).toFixed(1)}초 · ${skus.join(",")}`);
  };
  const lastBubble = () => page.locator("#botLog .msg").last();
  const status = () => lastBubble().locator("[data-fs-status]").textContent();
  const waitStatus = (re) => page.waitForFunction((src) => {
    const all = [...document.querySelectorAll("#botLog [data-fs-status]")];
    return new RegExp(src).test(all.at(-1)?.textContent || "");
  }, re.source, { timeout: 60000 });

  await open();
  const r0 = await room();
  const sofaObj = r0.objects.find((o) => o.category === "sofa");
  const before = (await project()).scene_state;

  // 1) 말로: 영역이 없으면 3D에서 고르게 하고, 고르면 같은 말로 이어서 카드
  const nz = await say("북유럽풍으로 꾸며줘");
  check("영역을 안 골랐으면 3D에서 고르게 한다 (needs_zone)", nz.type === "furniture_style" && nz.status === "needs_zone", nz.status);
  await shot("01-needs-zone");
  const nordicRes = assist();
  const [zx, zy] = await toScreen([5.0, 2.0]);
  await page.mouse.click(zx, zy);
  const nordic = await (await nordicRes).json();
  await page.waitForSelector("#botLog .fs-card", { timeout: 30000 });
  check("영역을 고르면 사진·말을 다시 보내지 않고 이어서 카드", nordic.status === "ready" && nordic.proposals.length >= 1, `${nordic.proposals.length}안 · ${nordic.zone_id}`);
  await shot("02-nordic-cards");

  // 2) 미리 보기는 저장하지 않고, 취소하면 원래대로
  await lastBubble().locator("[data-fs-preview]").first().click();
  await waitStatus(/미리 보기예요/);
  const nordicAdds = nordic.proposals[0].ops.filter((o) => o.op === "add").map((o) => o.sku);
  await drawnAsModels("미리 보기는 상세 모델(GLB)로 그린다", nordicAdds);
  await page.waitForTimeout(1000);
  await shot("03-nordic-preview");
  check("미리 보기는 저장하지 않는다", sceneKey((await project()).scene_state) === sceneKey(before));
  await lastBubble().locator("[data-fs-cancel]").click();
  await waitStatus(/취소했어요/);
  await page.waitForTimeout(1500);
  await shot("04-cancel");
  check("취소 뒤에도 저장된 장면 그대로", sceneKey((await project()).scene_state) === sceneKey(before));

  // 3) 같은 공간에서 클래식 유럽풍과 북유럽풍은 다른 모델
  const classic = await say("클래식 유럽풍으로 꾸며줘");
  await page.waitForSelector("#botLog .msg:last-child .fs-card", { timeout: 30000 }).catch(() => {});
  const skus = (d) => new Set(d.proposals.flatMap((p) => p.ops.filter((o) => o.op === "add").map((o) => o.sku)));
  const a = skus(classic), b = skus(nordic);
  check("클래식 유럽풍 ≠ 북유럽풍 (실제 모델 ID가 다르다)", classic.status === "ready" && a.size && b.size && [...a].every((s) => !b.has(s)), `클래식 ${[...a].join(",")} / 북유럽 ${[...b].join(",")}`);
  report.classic = [...a]; report.nordic = [...b];
  await shot("05-classic-cards");

  // 4) 같은 사진 + '색만 바꿔줘'는 가구 제안으로 가지 않는다 (모델·좌표 유지)
  const BLUE = png(40, 80, 200);
  const colorOnly = await say("사진처럼 색만 바꿔줘", BLUE);
  check("사진 + 색만 바꿔줘 → 가구를 바꾸지 않는다", colorOnly.type !== "furniture_style" && sceneKey((await project()).scene_state) === sceneKey(before), colorOnly.type);
  await page.waitForTimeout(1000);

  // 5) 사진 + 가구까지 → 기존 소파를 비슷한 상세 소파로 바꾸고 3D에는 소파 하나
  const photo = await say("가구까지 이 느낌으로 바꿔줘", BLUE);
  await page.waitForSelector("#botLog .msg:last-child .fs-card", { timeout: 30000 }).catch(() => {});
  const p0 = photo.proposals?.[0];
  const hides = p0?.ops.filter((o) => o.op === "hide").map((o) => o.object_id) || [];
  const sofaAdd = p0?.ops.find((o) => o.op === "add" && o.category === "sofa");
  check("사진 + 가구까지 → 기존 소파를 상세 소파로 교체", photo.status === "ready" && hides.includes(sofaObj.object_id) && !!sofaAdd, `${p0?.summary}`);
  await shot("06-photo-cards");
  await lastBubble().locator("[data-fs-preview]").first().click();
  await waitStatus(/미리 보기예요/);
  const photoAdds = p0.ops.filter((o) => o.op === "add").map((o) => o.sku);
  await drawnAsModels("사진 안 미리 보기도 상세 모델(GLB)로 그린다", photoAdds);
  await page.waitForTimeout(1000);
  await shot("07-photo-preview");
  await lastBubble().locator("[data-fs-apply]").click();
  await waitStatus(/적용했어요/);
  await page.waitForTimeout(3000);
  await shot("08-applied");
  const applied = (await project()).scene_state;
  const sofas = (ss) => ss.placements.filter((x) => /^decor:sofa_/.test(x.sku)).length
    + r0.objects.filter((o) => o.category === "sofa" && !(ss.hidden_objects || []).includes(o.object_id)).length;
  check("적용하면 저장되고 소파는 하나", applied.hidden_objects.includes(sofaObj.object_id) && sofas(applied) === 1, `소파 ${sofas(applied)}개`);
  check("LG 가전은 더하거나 바꾸지 않는다", JSON.stringify(lgSkus(applied)) === JSON.stringify(lgSkus(before)));
  report.applied = p0.ops.filter((o) => o.op === "add").map((o) => ({ sku: o.sku, glb: o.glb, replaces: o.replaces || null }));
  report.replaced = hides;

  // 6) 새로 고쳐도 그대로, 되돌리기 한 번에 교체한 모델과 자리가 원래대로
  await open();
  check("새로 고쳐도 적용 결과 그대로", sceneKey((await project()).scene_state) === sceneKey(applied));
  await shot("09-reloaded");
  check("새로 고친 뒤에도 되돌리기가 켜져 있다", !(await page.isDisabled("#undo")));
  await page.click("#undo");
  await page.waitForFunction(async ([base, pid, id]) => {
    const p = await (await fetch(`${base}/api/projects/${pid}`)).json();
    return !(p.scene_state.hidden_objects || []).includes(id);
  }, [BASE, PID, sofaObj.object_id], { timeout: 30000 });
  await page.waitForTimeout(3000);
  await shot("10-undone");
  const undone = (await project()).scene_state;
  check("되돌리기 한 번 → 원래 소파와 자리", sceneKey(undone) === sceneKey(before) && sofas(undone) === 1);

  // 7) 주방: 우드 톤 + 아일랜드 사진 → 장 모양·자리를 반영하고, 통로가 막히면 다른 길, 가전은 그대로
  const first = await say("주방을 이 사진처럼 가구까지 바꿔줘", png(200, 60, 40));
  const living = first.zone_id;  // 새로 고친 뒤에도 거실 영역이 골라져 있다
  check("거실 영역에 주방 사진 → 주방 영역을 고르게 한다 (거실에 아일랜드를 넣지 않는다)",
    first.status === "needs_zone" && first.want === "kitchen" && !first.proposals, first.message);
  const res = assist();
  const [kx, ky] = await toScreen([3.7, 1.2]);
  await page.mouse.click(kx, ky);
  const nz2 = await (await res).json();
  check("주방 영역을 누르면 사진을 다시 올리지 않고 주방에서 이어서", nz2.zone_id && nz2.zone_id !== living && nz2.status === "ready", nz2.zone_id);
  await page.waitForTimeout(1500);
  await shot("11-kitchen");
  const kitchenAdds = (nz2.proposals || []).flatMap((p) => p.ops.filter((o) => o.op === "add"));
  const leftOut = (nz2.proposals || []).flatMap((p) => p.left_out);
  check("주방 사진 → 오크 장·아일랜드 후보 또는 통로 까닭", nz2.type === "furniture_style"
    && (kitchenAdds.some((o) => o.category === "island") || leftOut.some((x) => /통로/.test(x))), `${(nz2.proposals || []).map((p) => p.summary).join(" | ")} || ${leftOut.join(" · ")}`);
  check("주방 제안에 가전 없음", kitchenAdds.every((o) => String(o.sku).startsWith("decor:")));
  report.kitchen = { summaries: (nz2.proposals || []).map((p) => p.summary), left_out: leftOut, kept: nz2.kept };
  if (nz2.proposals?.length) {
    await lastBubble().locator("[data-fs-preview]").first().click();
    await waitStatus(/미리 보기예요/);
    const kAdds = nz2.proposals[0].ops.filter((o) => o.op === "add").map((o) => o.sku);
    await drawnAsModels("주방 미리 보기도 상세 모델(GLB)로 그린다", kAdds);
    await page.waitForTimeout(1000);
    await shot("12-kitchen-preview");
    await lastBubble().locator("[data-fs-cancel]").click();
    await waitStatus(/취소했어요/);
    check("주방 미리 보기·취소도 저장하지 않는다", sceneKey((await project()).scene_state) === sceneKey(undone));
  }

  check("화면 오류 없음", errors.length === 0, errors.slice(0, 3).join(" | "));
  fs.writeFileSync(path.join(SHOTS, "report.json"), JSON.stringify(report, null, 2));
  await browser.close();
  console.log(failed ? `${failed}개 실패` : "모두 통과");
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
