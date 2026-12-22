// 기사 화면(#/t 목록, #/t/<집> 한 집)을 기능별 탭으로 나눈 뒤 깨지기 쉬운 곳: 탭 전환, 주소로 바로 열기,
// 다른 탭으로 보내는 단추(스캔 올리기·평면도 벽), 3D에 넘긴 제품, 고른 요소의 판정·메모, 휴대폰 가로 스크롤.
// API 답은 tech_screens.fixture.json(내 PC 시험 서버에서 받아 둔 것)으로 지어 준다. 진짜 집·계정은 건드리지 않는다.
//   node tests/e2e/tech_screens.js                                  화면 파일은 apps/web에서 그대로
//   node tests/e2e/tech_screens.js https://lg-housetwin.pages.dev   배포된 화면 파일 + 같은 가짜 API
let pw; try { pw = require("playwright"); } catch { pw = require("playwright-core"); }
const fs = require("fs");
const path = require("path");

const WEB = path.resolve(__dirname, "../../apps/web");
const SITE = process.argv[2] || "";
const BASE = SITE || "https://lgb.test";
const FX = JSON.parse(fs.readFileSync(path.join(__dirname, "tech_screens.fixture.json"), "utf8"));
const MIME = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".json": "application/json", ".png": "image/png", ".webp": "image/webp" };
const TECH = { user_id: "u_001", email: "tech@example.test", name: "박시공", role: "technician", status: "approved", center: "시험 센터" };
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${!ok && info ? "  · " + info : ""}`); };

const API = {
  "/api/requests": FX.requests, "/api/projects/p_001": FX.project, "/api/projects/p_001/room": FX.room,
  "/api/projects/p_001/zones": FX.zones, "/api/projects/p_001/closets": FX.closets,
  "/api/projects/p_001/install-check": FX.install_check, "/api/projects/p_001/handover": FX.handover,
  "/api/auth/me": TECH, "/api/projects/p_001/notes": FX.notes, "/api/projects/p_001/home": FX.home, "/api/me/handovers": FX.handovers, "/api/notes/counts": FX.note_counts,
  "/api/cabinet/kinds": FX.cabinet_kinds, "/api/finishes": { finishes: [] }, "/api/projects/p_001/rooms": { rooms: [], sides: {} },
  "/api/ceiling-lights/models": { models: [] }, "/api/curtains/models": { models: [] }, "/api/doors/models": { models: [] },
  // p_002: 고객이 맞춤장을 남색으로 고른 집 (함께 보기로 받은 집에서 색이 빠지던 것, 지예 12-22). 나머지 답은 p_001과 같다
  "/api/projects/p_002": { ...FX.project, project_id: "p_002", scene_state: { ...FX.project.scene_state, placements: [...FX.project.scene_state.placements, FX.cab_placement] } },
};
const answer = (p) => API[p] ?? API[p.replace("/p_002/", "/p_001/")];
const got = []; // 화면이 GET한 주소
const posted = []; // 화면이 보낸 POST·PATCH (메모 남기기 등). 답은 빈 값

(async () => {
  const browser = await pw.chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  const open = async (hash, width = 1280) => {
    const c = await browser.newContext({ serviceWorkers: "block", viewport: { width, height: 860 } });
    await c.addInitScript((u) => localStorage.setItem("lgb.auth", JSON.stringify({ token: "T", user: u })), TECH);
    const p = await c.newPage(), errors = [];
    p.setDefaultTimeout(9000);
    p.on("pageerror", (e) => errors.push(String(e.message)));
    await c.route("**/*", async (r) => {
      const u = new URL(r.request().url());
      if (u.pathname.startsWith("/api/")) {
        if (r.request().method() !== "GET") {
          let body = null;
          try { body = r.request().postDataJSON(); } catch {}
          posted.push([r.request().method(), u.pathname, body]);
          return r.fulfill({ status: 201, contentType: "application/json", body: "{}" });
        }
        got.push(u.pathname);
        const body = answer(u.pathname);
        return body === undefined ? r.fulfill({ status: 404, contentType: "application/json", body: "{}" }) : r.fulfill({ contentType: "application/json", body: JSON.stringify(body) });
      }
      if (SITE) return u.origin === new URL(SITE).origin ? r.continue() : r.abort();
      if (u.hostname !== "lgb.test") return r.abort();
      const f = path.join(WEB, u.pathname === "/" ? "index.html" : decodeURIComponent(u.pathname));
      return fs.existsSync(f) ? r.fulfill({ contentType: MIME[path.extname(f)] || "application/octet-stream", body: fs.readFileSync(f) }) : r.fulfill({ status: 404, body: "" });
    });
    await p.goto(`${BASE}/${hash}`, { waitUntil: "domcontentloaded", timeout: 30000 });
    return { p, c, errors };
  };
  const shown = (p, pane) => p.$eval(`[data-pane="${pane}"]`, (e) => !e.hidden && e.offsetParent !== null).catch(() => false);
  const tabText = (p, k) => p.$eval(`[data-pane-tab="${k}"]`, (e) => e.textContent.replace(/\s+/g, " ").trim()).catch(() => "");
  const noSideScroll = (p) => p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  const step = async (name, fn) => { try { await fn(); } catch (e) { check(name, false, e.message.split("\n")[0]); } };

  await step("기사 목록", async () => {
    const { p, c, errors } = await open("#/t");
    await p.waitForSelector('[data-pane-tab="visits"]');
    check("목록: 탭 넷 (내 일정·새 신청·받은 집·스캔 올리기)", (await p.$$eval("[data-pane-tab]", (b) => b.map((x) => x.dataset.paneTab).join())) === "visits,new,sent,scan");
    check("목록: 탭에 건수", /1/.test(await tabText(p, "visits")) && /2/.test(await tabText(p, "new")) && /1/.test(await tabText(p, "sent")), [await tabText(p, "visits"), await tabText(p, "new"), await tabText(p, "sent")].join("|"));
    check("목록: 처음엔 내 일정만", (await shown(p, "visits")) && !(await shown(p, "new")) && !(await shown(p, "scan")));
    check("목록: 끝난 방문은 그 집으로", !!(await p.$('[data-pane="visits"] a[href="#/t/p_001"]')));
    check("목록: 집에 남긴 메모 수", /메모 1/.test(await p.$eval('[data-pane="visits"]', (e) => e.textContent)));
    await p.click('[data-pane-tab="new"]');
    check("목록: 새 신청 탭에 방문·설치 모두 맡기", (await shown(p, "new")) && !(await shown(p, "visits")) && !!(await p.$('[data-pane="new"] [data-take="r_003"]')) && !!(await p.$('[data-pane="new"] [data-take="r_004"]')));
    check("목록: 설치 신청은 그 집을 볼 수 있음", !!(await p.$('[data-pane="new"] [data-rid="r_004"] a[href="#/t/p_001"]')));
    check("목록: 고른 탭이 주소에 남음", /[?&]tab=new/.test(await p.evaluate(() => location.hash)));
    await p.click('[data-pane-tab="visits"]');
    await p.click('[data-pick-rid="r_002"]');
    check("목록: 스캔 올리기 단추는 스캔 탭을 그 신청으로", (await shown(p, "scan")) && (await p.inputValue("#rid")) === "r_002");
    await p.click('[data-pane-tab="sent"]');
    check("목록: 기사 모두에게 온 집은 맡기 단추", !!(await p.$('[data-pane="sent"] [data-take-ho="TOKEN"]')));
    await p.click('[data-take-ho="TOKEN"]');
    await p.waitForTimeout(300);
    check("목록: 맡기는 그 집을 맡는 요청", posted.some(([m, u]) => m === "POST" && u === "/api/me/handovers/TOKEN/take"), JSON.stringify(posted));
    check("목록: 설명 문단 없음", !(await p.$('[data-pane="scan"] p.sub')));
    check("목록: 화면 오류 없음", !errors.length, errors[0]);
    await c.close();
  });

  await step("신청 번호로 열기", async () => {
    const { p, c } = await open("#/t?rid=r_002");
    await p.waitForSelector("#rid", { state: "attached" });
    check("rid 주소: 스캔 탭이 열리고 그 신청", (await shown(p, "scan")) && (await p.inputValue("#rid")) === "r_002");
    await c.close();
  });

  await step("한 집", async () => {
    const { p, c, errors } = await open("#/t/p_001");
    await p.waitForSelector("#plan [data-wall]", { state: "attached" });
    const h1 = await p.textContent("h1");
    check("한 집: 제목은 집 이름 (내부 번호 아님)", h1.includes("김고객 집") && !h1.includes("p_001"), h1);
    check("한 집: 탭 여섯", (await p.$$eval("[data-pane-tab]", (b) => b.map((x) => x.dataset.paneTab).join())) === "view,check,walls,notes,handover,plan");
    check("한 집: 처음엔 집 보기 (3D)", (await shown(p, "view")) && !!(await p.$('[data-pane="view"] #viewer')) && !(await shown(p, "walls")));
    await p.waitForFunction(() => !document.getElementById("cust").hidden, null, { timeout: 5000 }).catch(() => {});
    check("한 집: 고객 이름·전화가 머리에", /김고객/.test(await p.textContent("#cust")) && !!(await p.$('#cust a[href^="tel:"]')));
    await p.waitForFunction(() => /2/.test(document.querySelector('[data-pane-tab="check"]')?.textContent || ""), null, { timeout: 5000 }).catch(() => {});
    check("한 집: 설치 확인 탭에 걸린 수", /2/.test(await tabText(p, "check")), await tabText(p, "check"));
    check("한 집: 벽 실측 탭에 잰 벽 수", /0\s*\/\s*4/.test(await tabText(p, "walls")), await tabText(p, "walls"));
    await p.waitForFunction(() => /1/.test(document.querySelector('[data-pane-tab="notes"]')?.textContent || ""), null, { timeout: 5000 }).catch(() => {});
    check("한 집: 메모 탭에 안 끝낸 메모 수", /1/.test(await tabText(p, "notes")), await tabText(p, "notes"));
    const n = FX.project.scene_state.placements.length;
    check("한 집: 놓은 제품을 3D에 모두 넘김", (await p.getAttribute("#viewer", "data-placed")) === String(n));
    check("한 집: 평면도에도 놓은 제품", (await p.$$("#plan [data-pl]")).length >= n);
    check("한 집: 옆 칸 제품 목록에 판정", (await p.$$('#side [data-pick^="placement:"] .badge')).length >= n);
    await p.click('#side [data-pick^="placement:"]');
    check("한 집: 제품을 고르면 판정·남은 확인", /부적격|확인 필요|사전 적격/.test(await p.textContent("#side")) && !!(await p.$("#side .ic-checks")));
    await p.fill("#noteText", "문 열림 방향 다시 보기");
    await p.click("#noteAdd button");
    await p.waitForTimeout(300);
    const note = posted.find(([m, u]) => m === "POST" && u === "/api/projects/p_001/notes");
    check("한 집: 고른 제품에 메모 남기기", !!note && note[2]?.kind === "placement" && note[2]?.text === "문 열림 방향 다시 보기" && !!note[2]?.label, JSON.stringify(note));
    await p.click("#utilOnly");
    check("한 집: 설비만 보기는 가구·제품을 숨김", (await p.getAttribute("#viewer", "data-placed")) === "0" && (await p.$$("#plan [data-pl]")).length === 0 && (await p.$$("#plan [data-obj]")).length === 0);
    check("한 집: 설비만 보기는 콘센트·급수·배수 핀만", (await p.$$("#plan [data-pin]")).length === FX.home.pins.length && /설비\s*3/.test(await p.textContent("#side .side-h")), await p.textContent("#side"));
    await p.click("#utilOnly");
    check("한 집: 설비만 보기를 끄면 그대로", (await p.getAttribute("#viewer", "data-placed")) === String(n) && (await p.$$("#plan [data-pin]")).length === 0);
    await p.click('[data-stage="plan"]');
    await p.$eval('#plan [data-wall="w1"]', (e) => e.dispatchEvent(new MouseEvent("click", { bubbles: true })));
    check("한 집: 평면도 벽을 누르면 옆 칸에 그 벽과 메모", /벽/.test(await p.textContent("#side .side-h")) && /배관/.test(await p.textContent("#side")));
    check("한 집: 벽을 누르면 길이 칸에 바로 커서", (await p.evaluate(() => document.activeElement?.name)) === "length_m");
    await p.keyboard.type("2950");
    await p.keyboard.press("Enter");
    await p.waitForTimeout(300);
    const wm = posted.find(([m, u]) => m === "PUT" && u === "/api/projects/p_001/walls/w1/measured");
    check("한 집: 집 보기에서 바로 실측 저장", !!wm && wm[2]?.length_m === 2.95 && wm[2]?.by === "technician", JSON.stringify(wm));
    await p.click('[data-pane-tab="walls"]');
    check("한 집: 고른 탭이 주소에 남음", /[?&]tab=walls/.test(await p.evaluate(() => location.hash)));
    await p.click('[data-pane-tab="notes"]');
    check("한 집: 메모 탭은 요소마다, 없어진 요소 표시", (await p.$$("#noteBox .note-group")).length === 2 && /없어진 요소/.test(await p.textContent("#noteBox")));
    check("한 집: 화면 오류 없음", !errors.length, errors[0]);
    await c.close();
  });

  await step("고객이 고른 꾸밈", async () => {
    const { p, c, errors } = await open("#/t/p_002");
    await p.waitForSelector("#plan [data-wall]", { state: "attached" });
    // 맞춤장 앞판 재질이 고객이 고른 마감색(남색 무광)이어야 한다. 마감표를 안 받으면 기본 #eeeeee로 그려졌다
    const front = await p.waitForFunction(() => {
      let hex = null;
      document.getElementById("viewer")?.viewer?.scene?.traverse((o) => { if (!hex && o.isMesh && o.material?.name === "cab_front") hex = "#" + o.material.color.getHexString(); });
      return hex;
    }, null, { timeout: 8000 }).then((h) => h.jsonValue()).catch(() => null);
    const want = FX.cabinet_kinds.finishes.panel.find((f) => f.id === "navy_matte").hex.toLowerCase();
    check("꾸밈: 맞춤장 앞판이 고객이 고른 색", front === want, `${front} ≠ ${want}`);
    check("꾸밈: 옆 칸에 맞춤장 이름 (decor:cab_… 아님)", /하부장/.test(await p.textContent("#side")) && !/decor:cab_/.test(await p.textContent("#side")), await p.textContent("#side"));
    await p.waitForTimeout(500);
    for (const u of ["/api/cabinet/kinds", "/api/finishes", "/api/projects/p_002/rooms", "/api/ceiling-lights/models", "/api/curtains/models", "/api/doors/models"])
      check(`꾸밈: ${u} 받음 (벽지·바닥·조명·커튼·문 디자인도 고객 화면처럼)`, got.includes(u));
    check("꾸밈: 화면 오류 없음", !errors.length, errors[0]);
    await c.close();
  });

  await step("한 집 탭 주소", async () => {
    const { p, c } = await open("#/t/p_001?tab=check");
    await p.waitForSelector("#icBox .ic-item", { state: "attached" });
    check("tab 주소: 설치 확인 탭이 바로 열림", (await shown(p, "check")) && !(await shown(p, "view")));
    await c.close();
  });

  for (const [hash, tab] of [["#/t", "visits"], ["#/t?tab=scan", "scan"], ["#/t?tab=sent", "sent"], ["#/t/p_001", "view"], ["#/t/p_001?tab=walls", "walls"], ["#/t/p_001?tab=check", "check"], ["#/t/p_001?tab=notes", "notes"]]) {
    await step(`휴대폰 ${hash}`, async () => {
      const { p, c } = await open(hash, 390);
      await p.waitForSelector(`[data-pane="${tab}"]`, { state: "attached" });
      await p.waitForTimeout(600);
      const over = await noSideScroll(p);
      check(`휴대폰 390: ${hash} 가로 스크롤 없음`, over <= 0, `${over}px 넘침`);
      await c.close();
    });
  }

  await browser.close();
  console.log(failed ? `\n${failed}개 실패` : "\n모두 통과");
  process.exit(failed ? 1 : 0);
})();
