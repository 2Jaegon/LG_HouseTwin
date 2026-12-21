// 벽지·바닥 탭에서 누른 자리의 영역(방) 전체가 칠할 곳으로 골라지는지 본다 (가구·세운 벽·스캔 벽 하나만 골라지면 안 된다).
//   node tests/e2e/paint_area_pick.js "<집 화면 주소 #/c/p_…?t=…>" [스크린샷 폴더]
//   배포 전: LOCAL_WEB=apps/web 을 붙이면 운영 집 화면에 이 폴더의 JS를 끼워 본다
// 시험 집에 소파 하나·세운 벽 하나를 놓는다. 지예 실제 집에는 돌리지 않는다.
let pw; try { pw = require("playwright"); } catch { pw = require("playwright-core"); }
const { chromium } = pw;
const URL_ = process.argv[2], SHOT = process.argv[3] || "";
const pid = URL_.match(/p_[\w-]+/)[0], tok = new URL(URL_.replace("#", "")).searchParams.get("t") || "";
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, headless: true });
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, serviceWorkers: "block" });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내 건너뛰기 */ } });
  const p = await ctx.newPage();
  const errors = [];
  p.on("pageerror", (e) => errors.push(String(e.stack || e).slice(0, 400)));
  if (process.env.LOCAL_WEB) await p.route(/\.(css|js)(\?|$)/, async (rt) => {
    const u = new URL(rt.request().url()), f = require("path").join(process.env.LOCAL_WEB, u.pathname);
    if (u.host === new URL(URL_).host && !/config\.js$/.test(f) && require("fs").existsSync(f)) return rt.fulfill({ path: f });
    return rt.continue();
  });
  await p.goto(URL_, { waitUntil: "domcontentloaded" });
  await p.waitForSelector(".studio .canvas", { timeout: 90000 });
  await p.waitForTimeout(9000);
  await p.evaluate(() => { const pf = document.querySelector(".pf"); if (pf) [...pf.querySelectorAll("button")].find((x) => /닫기|취소/.test(x.textContent))?.click(); document.querySelector(".tour")?.remove(); });
  const api = (path, body, method = "GET") => p.evaluate(async ([path, body, method, tok]) => {
    const r = await fetch(`${window.LGB_API || ""}${path}`, { method, headers: { "Content-Type": "application/json", "X-Share-Token": tok }, body: body ? JSON.stringify(body) : undefined });
    return r.json();
  }, [path, body, method, tok]);

  // 칠할 곳(영역, 없으면 방) 목록: 화면과 같은 paintPlaces로
  const places = async () => p.evaluate(async ([pid, tok]) => {
    const h = { headers: { "X-Share-Token": tok } }, base = window.LGB_API || "";
    const [rs, zs] = await Promise.all([fetch(`${base}/api/projects/${pid}/rooms`, h).then((r) => r.json()), fetch(`${base}/api/projects/${pid}/zones`, h).then((r) => r.json())]);
    const { paintPlaces } = await import("/js/areas.js");
    return paintPlaces(rs, zs.zones || zs || []).places;
  }, [pid, tok]);
  let pls = await places();
  check("칠할 곳이 둘 이상", pls.length > 1, pls.map((q) => q.name).join(", "));
  const big = [...pls].sort((a, c) => c.area_m2 - a.area_m2)[0];
  const mid = big.polygon.reduce((a, q) => [a[0] + q[0] / big.polygon.length, a[1] + q[1] / big.polygon.length], [0, 0]);

  // 가장 넓은 곳 가운데에 소파, 그 옆에 세운 벽
  await api(`/api/projects/${pid}/placements`, { sku: "decor:sofa_slim_cream_m", center_xz: mid, yaw_rad: 0, snap: false }, "POST");
  await api(`/api/projects/${pid}/placements`, { sku: "decor:wall", center_xz: [mid[0], mid[1] + 0.8], yaw_rad: 0, size_m: [1.2, 2.4, 0.1], snap: false }, "POST");
  await p.evaluate(() => location.reload());
  await p.waitForSelector(".studio .canvas", { timeout: 90000 });
  await p.waitForTimeout(9000);
  await p.evaluate(() => { document.querySelector(".tour")?.remove(); const pf = document.querySelector(".pf"); if (pf) [...pf.querySelectorAll("button")].find((x) => /닫기|취소/.test(x.textContent))?.click(); });
  await p.click('#libTabs [data-tab="finish"]');
  await p.waitForTimeout(800);
  const onChip = () => p.evaluate(() => document.querySelector("#decorLib .room-pick .on")?.dataset.room ?? "-");
  const reset = () => p.evaluate(() => document.querySelector('#decorLib [data-room=""]')?.click());

  // 화면 위 한 점: 놓은 것(placement) 메시 가운데
  const meshAt = (want) => p.evaluate((want) => {
    const v = document.getElementById("viewer").viewer, out = [];
    v.scene.traverse((o) => {
      if (!o.isMesh || !o.visible) return;
      let n = o; while (n && !n.userData?.placementId) n = n.parent;
      if (!n) return;
      const sku = window.__lgbScene?.()?.find((q) => q.placement_id === n.userData.placementId)?.sku;
      if (sku !== want) return;
      o.geometry.computeBoundingBox(); const c = o.geometry.boundingBox.getCenter(o.position.clone()).applyMatrix4(o.matrixWorld);
      out.push([c.x, c.y, c.z]);
    });
    const c = out[0]; if (!c) return null;
    return v.toScreen([c[0], c[2]], c[1]);
  }, want);
  const clickAt = async (xy) => { const r = await p.locator("#viewer canvas").first().boundingBox(); await p.mouse.click(xy[0] + (xy[0] < r.x ? r.x : 0), xy[1] + (xy[1] < r.y ? r.y : 0)); await p.waitForTimeout(700); };

  // 1) 소파를 누르면 소파가 아니라 그 자리 영역 전체
  await reset();
  let xy = await meshAt("decor:sofa_slim_cream_m");
  check("소파가 화면에 보인다", !!xy, JSON.stringify(xy));
  if (xy) { await clickAt(xy); check("소파를 누르면 그 영역이 칠할 곳으로", await onChip() === big.room_id, `${await onChip()} / ${big.room_id}`); }
  check("소파가 따로 골라지지 않는다 (고른 제품 막대 없음)", await p.evaluate(() => document.getElementById("actBar")?.hidden !== false));
  if (SHOT) await p.screenshot({ path: `${SHOT}/1-sofa.png` });

  // 2) 세운 벽을 누르면 이쪽 영역 전체
  await reset();
  xy = await meshAt("decor:wall");
  if (xy) { await clickAt(xy); const on = await onChip(); check("세운 벽을 누르면 영역 하나가 칠할 곳으로", on && on !== "-" && on !== "", on); }
  else check("세운 벽이 화면에 보인다", false);

  // 3) 스캔·도면 벽(kind wall)을 누르면 그 벽 앞 영역
  await reset();
  xy = await p.evaluate(() => {
    const v = document.getElementById("viewer").viewer; let best = null;
    v.scene.traverse((o) => { if (best || !o.isMesh || !o.visible || o.userData?.kind !== "wall") return; o.geometry.computeBoundingBox(); const c = o.geometry.boundingBox.getCenter(o.position.clone()).applyMatrix4(o.matrixWorld); const s = v.toScreen([c.x, c.z], c.y); if (s && s[0] > 200 && s[0] < 1200 && s[1] > 120 && s[1] < 800) best = s; });
    return best;
  });
  if (xy) { await clickAt(xy); const on = await onChip(); check("벽을 누르면 영역 하나가 칠할 곳으로", on && on !== "-" && on !== "", on); }

  // 3-1) 스캔·도면 가구(kind object)를 눌러도 가구가 아니라 영역
  await reset();
  xy = await p.evaluate(() => {
    const v = document.getElementById("viewer").viewer; let best = null;
    v.scene.traverse((o) => { if (best || !o.isMesh || !o.visible || o.userData?.kind !== "object") return; o.geometry.computeBoundingBox(); const c = o.geometry.boundingBox.getCenter(o.position.clone()).applyMatrix4(o.matrixWorld); const s = v.toScreen([c.x, c.z], c.y); if (s && s[0] > 320 && s[0] < 1100 && s[1] > 200 && s[1] < 620) best = s; });
    return best;
  });
  if (xy) { await clickAt(xy); const on = await onChip(); check("집 가구를 누르면 영역 하나가 칠할 곳으로", on && on !== "-" && on !== "", on); check("집 가구가 따로 골라지지 않는다", await p.evaluate(() => document.getElementById("actBar")?.hidden !== false)); }
  else console.log("SKIP  화면 안에 집 가구 없음");

  // 4) 같은 곳을 다시 누르면 풀린다
  await reset();
  xy = await meshAt("decor:sofa_slim_cream_m");
  if (xy) { await clickAt(xy); await clickAt(xy); check("같은 영역을 다시 누르면 집 전체로", (await onChip()) === "", await onChip()); }

  // 5) 평면도에서 영역 안을 누르면 그 영역
  await reset();
  await p.evaluate(() => document.querySelector('.toolbar [data-view="plan"]')?.click());
  await p.waitForTimeout(1200);
  const other = pls.find((q) => q.room_id !== big.room_id);
  const o2 = other.polygon.reduce((a, q) => [a[0] + q[0] / other.polygon.length, a[1] + q[1] / other.polygon.length], [0, 0]);
  const sxy = await p.evaluate(([x, y]) => { // plan.js toScreen과 같은 계산
    const svg = document.getElementById("plan"), layer = svg.querySelector("#planLayer") || svg, pt = svg.createSVGPoint();
    pt.x = x; pt.y = y; const q = pt.matrixTransform(layer.getScreenCTM()); return [q.x, q.y];
  }, o2);
  { await p.mouse.click(sxy[0], sxy[1]); await p.waitForTimeout(700); check("평면도에서 누른 영역이 칠할 곳으로", (await onChip()) === other.room_id, `${await onChip()} / ${other.room_id}`); }
  if (SHOT) await p.screenshot({ path: `${SHOT}/5-plan.png` });

  check("페이지 오류 없음", !errors.length, errors.slice(0, 3).join(" | "));
  await b.close();
  console.log(failed ? `\n실패 ${failed}` : "\n모두 통과");
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
