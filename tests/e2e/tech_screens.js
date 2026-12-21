// 기사 화면(#/t 목록, #/t/<집> 한 집)을 기능별 탭으로 나눈 뒤 깨지기 쉬운 곳: 탭 전환, 주소로 바로 열기,
// 다른 탭으로 보내는 단추(스캔 올리기·평면도 벽), 휴대폰 가로 스크롤.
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
  "/api/auth/me": TECH,
};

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
        const body = API[u.pathname];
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
    check("목록: 탭 넷 (내 방문·새 신청·설치 신청·스캔 올리기)", (await p.$$eval("[data-pane-tab]", (b) => b.map((x) => x.dataset.paneTab).join())) === "visits,new,installs,scan");
    check("목록: 탭에 건수", /1/.test(await tabText(p, "visits")) && /1/.test(await tabText(p, "new")) && /1/.test(await tabText(p, "installs")), [await tabText(p, "visits"), await tabText(p, "new")].join("|"));
    check("목록: 처음엔 내 방문만", (await shown(p, "visits")) && !(await shown(p, "new")) && !(await shown(p, "scan")));
    check("목록: 스캔 끝난 방문은 그 집으로", !!(await p.$('[data-pane="visits"] a[href="#/t/p_001"]')));
    await p.click('[data-pane-tab="new"]');
    check("목록: 새 신청 탭", (await shown(p, "new")) && !(await shown(p, "visits")) && !!(await p.$('[data-pane="new"] [data-take="r_003"]')));
    check("목록: 고른 탭이 주소에 남음", /[?&]tab=new/.test(await p.evaluate(() => location.hash)));
    await p.click('[data-pane-tab="visits"]');
    await p.click('[data-pick-rid="r_002"]');
    check("목록: 스캔 올리기 단추는 스캔 탭을 그 신청으로", (await shown(p, "scan")) && (await p.inputValue("#rid")) === "r_002");
    await p.click('[data-pane-tab="installs"]');
    check("목록: 설치 신청은 그 집 설치 확인으로", !!(await p.$('[data-pane="installs"] a[href="#/t/p_001?tab=check"]')));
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
    check("한 집: 탭 다섯", (await p.$$eval("[data-pane-tab]", (b) => b.map((x) => x.dataset.paneTab).join())) === "view,check,walls,handover,plan");
    check("한 집: 처음엔 집 보기 (평면도·3D)", (await shown(p, "view")) && !!(await p.$('[data-pane="view"] #viewer')) && !(await shown(p, "walls")));
    await p.waitForFunction(() => /2/.test(document.querySelector('[data-pane-tab="check"]')?.textContent || ""), null, { timeout: 5000 }).catch(() => {});
    check("한 집: 설치 확인 탭에 걸린 수", /2/.test(await tabText(p, "check")), await tabText(p, "check"));
    check("한 집: 벽 실측 탭에 잰 벽 수", /0\s*\/\s*4/.test(await tabText(p, "walls")), await tabText(p, "walls"));
    await p.$eval('#plan [data-wall="w1"]', (e) => e.dispatchEvent(new MouseEvent("click", { bubbles: true })));
    await p.waitForFunction(() => !document.querySelector('[data-pane="walls"]').hidden, null, { timeout: 4000 }).catch(() => {});
    check("한 집: 평면도 벽을 누르면 벽 실측 탭의 그 벽", (await shown(p, "walls")) && (await p.evaluate(() => document.activeElement?.closest("[data-row]")?.dataset.row)) === "w1");
    check("한 집: 고른 탭이 주소에 남음", /[?&]tab=walls/.test(await p.evaluate(() => location.hash)));
    check("한 집: 화면 오류 없음", !errors.length, errors[0]);
    await c.close();
  });

  await step("한 집 탭 주소", async () => {
    const { p, c } = await open("#/t/p_001?tab=check");
    await p.waitForSelector("#icBox .ic-item", { state: "attached" });
    check("tab 주소: 설치 확인 탭이 바로 열림", (await shown(p, "check")) && !(await shown(p, "view")));
    await c.close();
  });

  for (const [hash, tab] of [["#/t", "visits"], ["#/t?tab=scan", "scan"], ["#/t/p_001?tab=walls", "walls"], ["#/t/p_001?tab=check", "check"]]) {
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
