// 스캔으로 만든 3D가 room.json(=스캔 원본, tests/unit/test_scan_truth.py가 mm로 대조)과 같은지 화면 속 3D를 직접 잰다.
// 벽 길이·두께·높이·자리, 문·창·트인 곳 구멍 자리·크기, 가구 자리·크기·앞쪽, 바닥이 스캔 바닥을 다 덮는지. 서버를 켠 뒤 실행:
//   uv run lgb-api            (다른 창)
//   node tests/e2e/scan_truth.js [http://localhost:8000] [스크린샷 폴더] [스캔 파일]
const { chromium } = require("playwright");
const path = require("path");

const BASE = process.argv[2] || "http://localhost:8000";
const SHOTS = process.argv[3] || null;
const ROOT = path.resolve(__dirname, "../..");
const SCAN = process.argv[4] || path.join(ROOT, "data/samples/ugscan_2026-11-18.usdz");
const TOL = 0.01; // 10 mm
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내만 건너뛴다 */ } });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e.stack || e)));

  // 올리기는 API로 바로 (설문·변환 화면은 make_flow.js가 본다)
  const fd = new FormData();
  fd.append("file", new Blob([require("fs").readFileSync(SCAN)]), path.basename(SCAN));
  fd.append("scanned_by", "customer");
  const made = await (await fetch(BASE + "/api/projects", { method: "POST", body: fd })).json();
  const pid = made.project_id;
  await page.goto(`${BASE}/#/c/${pid}?t=${made.share_token}`);
  await page.waitForSelector("#libTabs", { state: "attached", timeout: 60000 });
  // 가구 모델은 따로 내려받는다: 모든 가구가 모델로 바뀔 때까지 기다린다
  const want = (await (await fetch(`${BASE}/api/projects/${pid}/room`)).json()).objects.map((o) => o.object_id);
  await page.waitForFunction((want) => {
    const v = document.getElementById("viewer")?.viewer;
    if (!v?.scene) return false;
    const got = new Set();
    v.scene.traverse((o) => { if (o.userData?.objectId) got.add(o.userData.objectId); });
    return want.every((id) => got.has(id));
  }, want, { timeout: 90000, polling: 1000 });
  await page.waitForTimeout(1500);

  const res = await page.evaluate(async (pid) => {
    const room = await (await fetch(`/api/projects/${pid}/room`)).json();
    const scene = document.getElementById("viewer").viewer.scene;
    const V = scene.position.constructor;
    // 메시 꼭짓점을 월드로 옮겨 (원점 o, 축 u·n)으로 잰 범위
    const span = (meshes, o, u, n) => {
      const r = { u: [1e9, -1e9], n: [1e9, -1e9], y: [1e9, -1e9] }, p = new V();
      for (const m of meshes) {
        m.updateWorldMatrix(true, false);
        const P = m.geometry.attributes.position;
        for (let i = 0; i < P.count; i++) {
          p.fromBufferAttribute(P, i).applyMatrix4(m.matrixWorld);
          const du = (p.x - o[0]) * u[0] + (p.z - o[1]) * u[1], dn = (p.x - o[0]) * n[0] + (p.z - o[1]) * n[1];
          r.u = [Math.min(r.u[0], du), Math.max(r.u[1], du)];
          r.n = [Math.min(r.n[0], dn), Math.max(r.n[1], dn)];
          r.y = [Math.min(r.y[0], p.y), Math.max(r.y[1], p.y)];
        }
      }
      return r;
    };
    const meshesNamed = (name, kind) => { const out = []; scene.traverse((o) => { if (o.isMesh && o.name === name && o.userData?.kind === kind) out.push(o); }); return out; };
    const walls = room.walls.map((w) => {
      const L = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]);
      const u = [(w.end[0] - w.start[0]) / L, (w.end[1] - w.start[1]) / L], n = [-u[1], u[0]];
      const ms = meshesNamed(w.wall_id, "wall");
      const H = (w.measured?.height_m) || w.scanned.height_m;
      const holes = ms[0]?.userData.holes || [];
      return { id: w.wall_id, L, H, t: w.thickness_m, found: ms.length, s: ms.length ? span(ms, w.start, u, n) : null,
        holes: holes.map(([u0, u1, v0, v1]) => [u0 + L / 2, u1 + L / 2, v0 + H / 2, v1 + H / 2]) };
    });
    const objects = [];
    for (const o of room.objects) {
      const groups = [];
      scene.traverse((g) => { if (g.userData?.objectId === o.object_id) groups.push(g); });
      const u = [Math.cos(o.yaw_rad), Math.sin(o.yaw_rad)], f = [-Math.sin(o.yaw_rad), Math.cos(o.yaw_rad)];
      const meshes = [];
      groups.forEach((g) => g.traverse((m) => { if (m.isMesh) meshes.push(m); }));
      const back = []; // 의자·소파 등받이 (모델 부품 이름 back)
      groups.forEach((g) => g.traverse((m) => { if (m.isMesh && m.userData.name === "back") back.push(m); }));
      const c = [o.position[0], o.position[2]];
      objects.push({ id: o.object_id, cat: o.category, w: o.bbox_m.w, d: o.bbox_m.d, h: o.bbox_m.h, y0: o.position[1] - o.bbox_m.h / 2,
        s: meshes.length ? span(meshes, c, u, f) : null, back: back.length ? span(back, c, u, f) : null });
    }
    // 바닥: 깐 바닥 면 넓이 = 바닥 모양(glb outline·outlines) 넓이, 바닥 모양이 스캔 바닥을 다 덮는지
    const shoelace = (r) => Math.abs(r.reduce((s, p, i) => { const q = r[(i + 1) % r.length]; return s + p[0] * q[1] - q[0] * p[1]; }, 0)) / 2;
    let box = null, laid = 0;
    scene.traverse((o) => {
      if (!o.isMesh || o.userData?.kind !== "floor") return;
      if (o.userData.outline || o.scale.y < 0.05 && o.geometry.type === "BoxGeometry") box ??= o;
      if (o.geometry.type === "ShapeGeometry" || o.geometry.type === "PlaneGeometry") {
        const P = o.geometry.attributes.position, I = o.geometry.index, s = new V(1, 1, 1).copy(o.scale);
        const tri = (a, b, c) => Math.abs((P.getX(b) - P.getX(a)) * (P.getY(c) - P.getY(a)) - (P.getX(c) - P.getX(a)) * (P.getY(b) - P.getY(a))) / 2;
        if (I) for (let i = 0; i < I.count; i += 3) laid += tri(I.getX(i), I.getX(i + 1), I.getX(i + 2)) * s.x * s.y;
        else for (let i = 0; i < P.count; i += 3) laid += tri(i, i + 1, i + 2) * s.x * s.y;
      }
    });
    const rings = box?.userData.outlines || (box?.userData.outline ? [box.userData.outline] : null);
    const floor = { laid, want: rings ? rings.reduce((s, r) => s + shoelace(r), 0) : box ? box.scale.x * box.scale.z : 0, n: rings?.length || 0 };
    return { room, walls, objects, floor };
  }, pid);

  for (const w of res.walls) {
    if (!w.s) { check(`${w.id} 3D 벽이 있다`, false); continue; }
    const len = w.s.u[1] - w.s.u[0], mid = (w.s.u[0] + w.s.u[1]) / 2, thick = w.s.n[1] - w.s.n[0], nmid = (w.s.n[0] + w.s.n[1]) / 2;
    check(`${w.id} 길이 ${w.L.toFixed(3)} m`, Math.abs(len - w.L) < TOL && Math.abs(mid - w.L / 2) < TOL, `3D ${len.toFixed(4)} 가운데 ${(mid - w.L / 2).toFixed(4)}`);
    check(`${w.id} 두께·자리`, Math.abs(thick - w.t) < TOL && Math.abs(nmid) < TOL, `3D ${thick.toFixed(4)} 옆 ${nmid.toFixed(4)}`);
    check(`${w.id} 높이 ${w.H.toFixed(3)} m`, Math.abs(w.s.y[0]) < TOL && Math.abs(w.s.y[1] - w.H) < TOL, `3D ${w.s.y[0].toFixed(3)}~${w.s.y[1].toFixed(3)}`);
  }
  for (const op of res.room.openings) {
    const w = res.walls.find((x) => x.id === op.wall_id);
    const a = op.offset_m, b = op.offset_m + op.width_m, top = Math.min(op.sill_m + op.height_m, w.H);
    const hole = w.holes.find((h) => Math.abs(h[0] - a) < TOL && Math.abs(h[1] - b) < TOL);
    check(`${op.opening_id}(${op.type}) 벽 구멍 자리·폭`, !!hole, hole ? "" : JSON.stringify(w.holes.map((h) => h.map((v) => +v.toFixed(3)))));
    if (hole) check(`${op.opening_id} 문턱·높이`, Math.abs(hole[2] - op.sill_m) < TOL && Math.abs(hole[3] - top) < TOL,
      `3D ${hole[2].toFixed(3)}~${hole[3].toFixed(3)} / ${op.sill_m}~${top.toFixed(3)}`);
  }
  for (const o of res.objects) {
    if (!o.s) { check(`${o.id}(${o.cat}) 3D 가구가 있다`, false); continue; }
    const cu = (o.s.u[0] + o.s.u[1]) / 2, cf = (o.s.n[0] + o.s.n[1]) / 2;
    const W = o.s.u[1] - o.s.u[0], D = o.s.n[1] - o.s.n[0], H = o.s.y[1] - o.s.y[0];
    // 스캔 상자 밖으로 나오는 부품: 싱크 수전(위), 오븐 문 손잡이(앞 5 cm까지). 몸통 아래·옆은 스캔 그대로
    const tallOk = o.cat === "sink" ? H >= o.h - TOL : Math.abs(H - o.h) < TOL;
    const deepOk = o.cat === "oven" ? D >= o.d - TOL && D - o.d < 0.05 && cf >= -TOL : Math.abs(D - o.d) < TOL && Math.abs(cf) < TOL;
    check(`${o.id}(${o.cat}) 자리·크기`, Math.abs(cu) < TOL && Math.abs(W - o.w) < TOL && deepOk
      && Math.abs(o.s.y[0] - o.y0) < TOL && tallOk,
    `가운데 ${cu.toFixed(3)},${cf.toFixed(3)} 폭 ${W.toFixed(3)}/${o.w} 깊이 ${D.toFixed(3)}/${o.d} 높이 ${o.s.y[0].toFixed(3)}~${o.s.y[1].toFixed(3)}/${o.y0.toFixed(3)}+${o.h}`);
    if (o.back) check(`${o.id}(${o.cat}) 등받이가 뒤`, (o.back.n[0] + o.back.n[1]) / 2 < 0, ((o.back.n[0] + o.back.n[1]) / 2).toFixed(3));
  }
  const f = res.floor, scanRings = res.room.floors || (res.room.floor ? [res.room.floor] : []);
  check("깐 바닥 넓이 = 바닥 모양 넓이", Math.abs(f.laid - f.want) < 0.01 * Math.max(1, f.want), `${f.laid.toFixed(3)} / ${f.want.toFixed(3)} m² (${f.n}개)`);
  if (scanRings.length) check("스캔 바닥을 하나도 빼지 않고 깐다", f.n === scanRings.length, `${f.n} / ${scanRings.length}`);
  if (SHOTS) {
    const later = page.getByText("나중에 할게요");
    if (await later.count()) { await later.first().click(); await page.waitForTimeout(500); }
    await page.screenshot({ path: path.join(SHOTS, "scan-3d.png") });
    // 위에서 내려다본 모습 (바닥이 비거나 틀어진 곳이 있는지)
    await page.evaluate(() => {
      const v = document.getElementById("viewer").viewer, b = { x: [1e9, -1e9], z: [1e9, -1e9] };
      v.scene.traverse((o) => { if (o.isMesh && o.userData?.kind === "wall") { b.x = [Math.min(b.x[0], o.position.x), Math.max(b.x[1], o.position.x)]; b.z = [Math.min(b.z[0], o.position.z), Math.max(b.z[1], o.position.z)]; } });
      const cx = (b.x[0] + b.x[1]) / 2, cz = (b.z[0] + b.z[1]) / 2, span = Math.max(b.x[1] - b.x[0], b.z[1] - b.z[0]);
      v.setCamera({ pos: [cx, span * 1.4 + 3, cz + 0.01], target: [cx, 0, cz] });
    });
    await page.waitForTimeout(1500);
    await page.screenshot({ path: path.join(SHOTS, "scan-top.png") });
  }
  check("페이지 오류 없음", errors.length === 0, errors[0] || "");
  await browser.close();
  console.log(failed ? `\n${failed}개 실패` : "\n모두 통과");
  process.exit(failed ? 1 : 0);
})();
