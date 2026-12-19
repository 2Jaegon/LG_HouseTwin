// 함께 보기 화면이 저절로 바뀌는 동안 깨지기 쉬운 곳: 쓰던 값, 떠난 화면, 끊긴 링크, 만료된 로그인.
// 서버 없이 돈다. 화면 파일은 apps/web에서 그대로 읽고 API 답은 여기서 지어 준다 (늦게 오는 답을 마음대로 만들려고).
//   node tests/e2e/handover_screens.js
let pw; try { pw = require("playwright"); } catch { pw = require("playwright-core"); }
const fs = require("fs");
const path = require("path");

const WEB = path.resolve(__dirname, "../../apps/web");
const MIME = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".json": "application/json" };
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${!ok && info ? "  · " + info : ""}`); };

const AT = "2026-12-19T05:00:00Z", TECH = { user_id: "u_1", email: "t@example.com", name: "박시공", role: "technician", status: "approved" };
const item = (id, o = {}) => ({ id: `installer:${id}:measure`, role: "installer", kind: "measure", label: "놓을 자리", placement_id: id, check_type: null, sig: "s1", axes: ["w_mm", "h_mm", "d_mm"], state: "open", answer: null, ...o });
const role = (name, n, rev, items) => ({ rev, project_name: name, role: "installer", role_name: "시공·설치", version: { n, at: AT }, changes: [], room: { walls: [], openings: [] }, zones: [], products: [], pins: [], items, profile: {}, contact: { phone: "010-1" } });
const LINK = { lid: "a", token: "t", url_hash: "#/s/t", with_contact: true, to: "박시공" };
const cust = (rev, links = {}, profile = {}) => ({ rev, journey: "remodel", profile, version: { n: 1, at: AT }, drift: [], items: [], products: [],
  roles: ["designer", "installer"].map((r) => ({ role: r, name: r, link: links[r] || null, counts: { open: 1, ok: 0, issue: 0, recheck: 0 } })) });
const inbox = { code: "K7M4QX", items: [] };
const answered = (b) => ({ ...item(b.item_id.split(":")[1]), state: b.status, answer: { status: b.status, values: b.values, note: b.note } });

(async () => {
  const browser = await pw.chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  /** 화면 하나를 새로 연다. api(method, path, body)가 [상태, 몸통]이나 몸통을 준다 */
  const run = async (name, { api, user, hash }, fn) => {
    const c = await browser.newContext({ serviceWorkers: "block", viewport: { width: 1280, height: 800 } });
    if (user) await c.addInitScript((u) => { if (!sessionStorage.x) { sessionStorage.x = 1; localStorage.setItem("lgb.auth", JSON.stringify({ token: "T", user: u })); } }, user);
    const p = await c.newPage(), log = [], errors = [];
    p.setDefaultTimeout(9000);
    p.on("pageerror", (e) => errors.push(String(e.message)));
    await c.route("**/*", async (r) => {
      const u = new URL(r.request().url());
      if (u.hostname !== "lgb.test") return r.abort();
      if (u.pathname.startsWith("/api/")) {
        log.push(`${r.request().method()} ${u.pathname}`);
        const out = await api(r.request().method(), u.pathname, r.request().postDataJSON?.() ?? null);
        const [status, body] = Array.isArray(out) && typeof out[0] === "number" ? out : [200, out];
        return r.fulfill({ status, contentType: "application/json", body: status === 204 ? "" : JSON.stringify(body) }).catch(() => {});
      }
      const f = path.join(WEB, u.pathname === "/" ? "index.html" : decodeURIComponent(u.pathname));
      return fs.existsSync(f) ? r.fulfill({ contentType: MIME[path.extname(f)] || "application/octet-stream", body: fs.readFileSync(f) }) : r.fulfill({ status: 404, body: "" });
    });
    try { await p.goto(`https://lgb.test/${hash}`, { waitUntil: "domcontentloaded", timeout: 30000 }); await fn(p, log); check(`${name}: 화면 오류 없음`, !errors.length, errors[0]); }
    catch (e) { check(name, false, e.message.split("\n")[0]); }
    await c.close();
  };
  const openCust = (p) => p.evaluate(() => import("/js/handoverview.js").then((m) => m.openHandover("p_001")));
  const go = (p, h) => p.evaluate((x) => { location.hash = x; }, h);
  const asked = async (log, line) => { while (!log.includes(line)) await wait(30); };
  const H = "/api/projects/p_001/handover";

  let sent = {};
  await run("고객 창", { hash: "#/r", api: (m, u) => {
    if (m === "POST") { sent = { designer: { ...LINK, with_contact: false, to: "이설계" } }; return { to: "이설계" }; }
    return u === H ? cust(sent.designer ? "2" : "1", sent, { access: { elevator: "stairs" } }) : u === `${H}/rev` ? { rev: sent.designer ? "2" : "1" } : [401, {}]; } }, async (p) => {
    await openCust(p);
    await p.fill('[data-role="designer"] input[name=code]', "AAA111");
    await p.fill('[data-role="installer"] input[name=code]', "BBB222");
    await p.uncheck('[data-role="installer"] input[type=checkbox]');
    await p.click('[data-role="designer"] form button');
    await p.waitForSelector("[data-cut]");
    check("한 사람에게 보내도 다른 칸에 적은 코드는 남음", (await p.inputValue('[data-role="installer"] input[name=code]')) === "BBB222");
    check("끈 연락처 보여 주기가 다시 켜지지 않음", !(await p.isChecked('[data-role="installer"] input[type=checkbox]')));
    await p.click('[data-tab="info"]'); await p.waitForSelector("#hoInfo");
    await p.selectOption("[name=elevator]", ""); await p.fill("[name=door_mm]", "900");
    await p.click('[data-tab="send"]'); await p.waitForSelector("[data-cut]");
    check("탭을 옮겼다 와도 끈 연락처는 그대로", !(await p.isChecked('[data-role="installer"] input[type=checkbox]')));
    await p.click('[data-tab="info"]'); await p.waitForSelector("#hoInfo");
    check("모름으로 되돌린 칸과 쓰던 치수도 그대로", (await p.inputValue("[name=elevator]")) === "" && (await p.inputValue("[name=door_mm]")) === "900");
  });

  let cutAt = 0;
  await run("느린 답이 오는 사이 끊기", { hash: "#/r", api: async (m, u) => {
    if (m === "DELETE") { cutAt = 2; return [204, null]; }
    if (u === `${H}/rev`) return { rev: String(cutAt) };
    if (u !== H) return [401, {}];
    if (cutAt !== 1) return cust(String(cutAt), cutAt ? {} : { installer: LINK });
    await wait(1500); return cust("1", { installer: LINK }); } }, async (p, log) => {
    await openCust(p); await p.waitForSelector("[data-cut]");
    log.length = 0; cutAt = 1;
    await asked(log, `GET ${H}`);
    await p.click("[data-cut]"); await p.waitForSelector('[data-make="installer"]');
    await wait(2000);
    check("끊은 링크가 다시 나타나지 않음", !(await p.$("[data-cut]")));
  });

  await run("업체 화면: 여러 칸", { hash: "#/s/A", api: (m, u, b) => (m === "POST" ? answered(b) : u.endsWith("/rev") ? { rev: "1" } : u === "/api/handover/A" ? role("집A", 1, "1", [item("p1"), item("p2")]) : [401, {}]) }, async (p) => {
    await p.waitForSelector(".ho-row");
    const row = (i) => p.locator(".ho-row").nth(i);
    await row(0).locator("[name=w_mm]").fill("600"); await row(1).locator("[name=w_mm]").fill("912");
    await row(0).locator("button[value=ok]").click();
    await p.waitForSelector(".ho-row .s-fit");
    check("한 줄을 보내도 다른 줄에 잰 값은 남음", (await row(1).locator("[name=w_mm]").inputValue()) === "912");
  });

  let v2 = false;
  await run("업체 화면: 보던 숫자가 바뀜", { hash: "#/s/A", api: (m, u) => { if (m === "POST") { v2 = true; return [409, { detail: "그사이 새 기준본이 왔어요" }]; } return u.endsWith("/rev") ? { rev: v2 ? "2" : "1" } : u === "/api/handover/A" ? role("집A", v2 ? 2 : 1, v2 ? "2" : "1", [item("p1")]) : [401, {}]; } }, async (p) => {
    await p.waitForSelector(".ho-row");
    for (const [k, x] of [["w_mm", "601"], ["h_mm", "1800"], ["d_mm", "700"]]) await p.fill(`[name=${k}]`, x);
    await p.click("button[value=ok]");
    await p.waitForFunction(() => document.querySelector(".ho-ver")?.textContent === "v2");
    check("새 기준본이 떠도 잰 값 셋은 그대로", (await p.$$eval(".ho-mm input", (x) => x.map((i) => i.value).join())) === "601,1800,700");
  });

  let n = 1;
  await run("업체 화면: 칸에 커서를 둔 채 새 기준본", { hash: "#/s/A", api: (m, u) => (u.endsWith("/rev") ? { rev: String(n) } : u === "/api/handover/A" ? role("집A", n, String(n), [item("p1")]) : [401, {}]) }, async (p) => {
    await p.waitForSelector(".ho-row");
    await p.click("[data-issue]"); await p.keyboard.type("배관이 막힘"); await p.keyboard.press("ArrowLeft");
    n = 2;
    await p.waitForFunction(() => document.querySelector(".ho-ver")?.textContent === "v2");
    await p.keyboard.type("!");
    check("화면은 v2가 되고 쓰던 글과 커서는 그대로", (await p.inputValue("textarea")) === "배관이 막!힘", await p.inputValue("textarea"));
  });

  // 실제 서버처럼 sig가 다르면 409
  const sigs = []; let m2 = 1;
  await run("업체 화면: 재는 사이 자리가 바뀜", { hash: "#/s/A", api: (m, u, b) => {
    if (m === "POST") { sigs.push(b.sig); return b.sig === `s${m2}` ? answered(b) : [409, { detail: "그사이 새 기준본이 왔어요" }]; }
    return u.endsWith("/rev") ? { rev: String(m2) } : u === "/api/handover/A" ? role("집A", m2, String(m2), [item("p1", { sig: `s${m2}` }), item("p2")]) : [401, {}]; } }, async (p) => {
    await p.waitForSelector(".ho-row");
    const row = (i) => p.locator(".ho-row").nth(i);
    await row(0).locator("[name=h_mm]").fill("2350"); await row(1).locator("[name=h_mm]").fill("2100");
    m2 = 2;
    await p.waitForFunction(() => document.querySelector(".ho-ver")?.textContent === "v2");
    check("바뀐 줄에만 알림", /숫자가 바뀌었어요/.test(await row(0).textContent()) && !/숫자가 바뀌었어요/.test(await row(1).textContent()));
    await row(0).locator("button[value=ok]").click();
    await p.waitForFunction(() => document.querySelector("#toast").className.includes("err"));
    check("예전 자리에서 잰 값은 새 자리 값으로 들어가지 않음", sigs.join() === "s1" && (await row(0).locator("[name=h_mm]").inputValue()) === "2350", sigs.join());
    await row(0).locator("button[value=ok]").click();
    await p.waitForSelector(".ho-row .s-fit");
    check("알고 다시 보내면 들어감", sigs.join() === "s1,s2", sigs.join());
  });

  let ime = 1;
  await run("업체 화면: 한글 조합 중", { hash: "#/s/A", api: (m, u) => (u.endsWith("/rev") ? { rev: String(ime) } : u === "/api/handover/A" ? role("집A", ime, String(ime), [item("p1")]) : [401, {}]) }, async (p) => {
    await p.waitForSelector(".ho-row"); await p.click("[data-issue]");
    const cdp = await p.context().newCDPSession(p);
    await cdp.send("Input.imeSetComposition", { text: "막히", selectionStart: 2, selectionEnd: 2 });
    ime = 2; await wait(5000);
    await cdp.send("Input.imeSetComposition", { text: "막힘", selectionStart: 2, selectionEnd: 2 });
    await cdp.send("Input.insertText", { text: "막힘" });
    check("조합하던 글자가 깨지지 않음", (await p.inputValue("textarea")) === "막힘", await p.inputValue("textarea"));
    await p.waitForFunction(() => document.querySelector(".ho-ver")?.textContent === "v2", null, { timeout: 16000 });
    check("다 쓰면 새 기준본이 뜸", (await p.inputValue("textarea")) === "막힘");
  });

  let late = 0;
  await run("업체 화면: 답이 늦게 오는 사이 끊김", { hash: "#/s/A", api: async (m, u, b) => {
    if (m === "POST") { late = 1; await wait(4500); return answered(b); }
    return late ? [410, {}] : u.endsWith("/rev") ? { rev: "1" } : u === "/api/handover/A" ? role("집A", 1, "1", [item("p1")]) : [401, {}]; } }, async (p) => {
    await p.waitForSelector(".ho-row"); await p.click("button[value=ok]");
    await p.waitForSelector(".ho-empty"); await wait(5000);
    check("닫힌 화면이 다시 열리지 않음", !(await p.$(".ho-row")));
  });

  let date = 1;
  await run("고객 창: 날짜를 치는 사이 답이 옴", { hash: "#/r", api: (m, u) => (u === H ? { ...cust(String(date)), journey: "move_new" } : u === `${H}/rev` ? { rev: String(date) } : [401, {}]) }, async (p) => {
    await openCust(p); await p.click('[data-tab="info"]'); await p.waitForSelector("#hoInfo");
    // 연·월·일 차례는 PC 언어마다 달라 화살표로 한 칸씩 채운다. 셋이 다 차야 값이 생긴다
    await p.focus("[name=move_date]"); await p.keyboard.press("ArrowUp"); await p.keyboard.press("ArrowRight"); await p.keyboard.press("ArrowUp");
    date = 2; await wait(4500);
    await p.keyboard.press("ArrowRight"); await p.keyboard.press("ArrowUp");
    check("반쯤 친 날짜가 지워지지 않음", /^\d{4}-\d\d-\d\d$/.test(await p.inputValue("[name=move_date]")), await p.inputValue("[name=move_date]"));
  });

  let sending = {};
  await run("고객 창: 보내는 사이 탭 옮기기", { hash: "#/r", api: async (m, u) => {
    if (m === "POST") { await wait(1200); sending = { installer: LINK }; return { to: "박시공" }; }
    if (m === "DELETE") { sending = {}; return [204, null]; }
    return u === H ? cust(JSON.stringify(sending), sending) : u === `${H}/rev` ? { rev: JSON.stringify(sending) } : [401, {}]; } }, async (p) => {
    await openCust(p); await p.fill('[data-role="installer"] input[name=code]', "BBB222");
    await p.click('[data-role="installer"] form button'); await p.click('[data-tab="info"]'); await p.waitForSelector("#hoInfo");
    await wait(1600);
    await p.click('[data-tab="send"]'); await p.click("[data-cut]"); await p.waitForSelector('[data-make="installer"]');
    check("끊은 뒤 예전 코드가 다시 채워지지 않음", (await p.inputValue('[data-role="installer"] input[name=code]')) === "");
  });

  await run("고객 창: 이사", { hash: "#/r", api: (m, u) => (u === H ? { ...cust("1"), journey: "move_new", roles: cust("1").roles.slice(1) } : u === `${H}/rev` ? { rev: "1" } : [401, {}]) }, async (p) => {
    await openCust(p); await p.waitForSelector('[data-role="installer"]');
    check("이사 집에는 시공·설치 한 줄만, '다른 역할' 없음", (await p.$$(".ho-role")).length === 1 && !(await p.textContent(".mv.ho")).includes("다른 역할"));
  });

  let cut = false;
  const cutApi = (m, u) => (cut ? [410, { detail: "고객이 링크를 끊었어요" }] : u.endsWith("/rev") ? { rev: "1" } : u === "/api/handover/A" ? role("집A", 1, "1", [item("p1")]) : [401, {}]);
  await run("업체 화면: 칸에 커서를 둔 채 끊김", { hash: "#/s/A", api: cutApi }, async (p) => {
    await p.waitForSelector(".ho-row"); await p.click("[data-issue]"); await p.fill("textarea", "메모");
    cut = true;
    await p.waitForSelector(".ho-empty");
    check("쓰던 중이어도 끊기면 닫힘", !(await p.$(".ho-row")));
  });
  cut = false;
  await run("업체 화면: 끊긴 링크에 보내기", { hash: "#/s/A", api: cutApi }, async (p) => {
    await p.waitForSelector(".ho-row"); cut = true;
    await p.click("button[value=ok]");
    await p.waitForSelector(".ho-empty", { timeout: 1500 });
    check("보내다 끊긴 걸 알면 바로 닫힘", true);
  });

  await run("업체 화면: 서버가 아직 예전 것", { hash: "#/s/A", api: (m, u) => (u.endsWith("/rev") ? [404, { detail: "Not Found" }] : u === "/api/handover/A" ? role("집A", 1, undefined, [item("p1")]) : [401, {}]) }, async (p) => {
    await p.waitForSelector(".ho-row"); await wait(3800);
    check("새로고침 주소가 없어도 화면은 닫히지 않음", !!(await p.$(".ho-row")));
  });

  await run("다 열리기 전에 나가기", { user: TECH, hash: "#/me", api: async (m, u) => { if (u === "/api/handover/A") { await wait(700); return role("집A", 1, "1", [item("p1")]); } return u.endsWith("/rev") ? { rev: "1" } : u === "/api/me/handovers" ? inbox : u === "/api/me/projects" ? [] : TECH; } }, async (p, log) => {
    await p.waitForSelector(".ho-code");
    await go(p, "#/s/A"); await asked(log, "GET /api/handover/A"); await go(p, "#/me");
    await wait(1200);
    check("받은 집 위에 기준본이 덮어 그려지지 않음", !(await p.$(".ho-page")) && (await p.textContent("h1")) === "받은 집");
    log.length = 0; await wait(3500);
    check("나간 집은 더 묻지 않음", !log.some((x) => x.includes("/handover/A")));
  });

  let slow = false;
  await run("다른 집으로 옮기기", { user: TECH, hash: "#/s/A", api: async (m, u) => {
    if (u === "/api/handover/A") { if (slow) await wait(1200); return role("집A", slow ? 2 : 1, slow ? "2" : "1", [item("p1")]); }
    if (u === "/api/handover/B") return role("집B", 1, "9", [item("p9")]);
    return u === "/api/handover/A/rev" ? { rev: slow ? "2" : "1" } : u.endsWith("/rev") ? { rev: "9" } : TECH; } }, async (p, log) => {
    await p.waitForSelector(".ho-row"); slow = true; log.length = 0;
    await asked(log, "GET /api/handover/A");
    await go(p, "#/s/B"); await wait(2000);
    check("늦게 온 앞 집이 지금 집을 덮지 않음", (await p.textContent(".ho-title")).includes("집B"));
  });

  let ok = false;
  await run("로그인이 만료된 기사", { user: TECH, hash: "#/", api: (m, u) => {
    if (u === "/api/auth/login") { ok = true; return { token: "T2", user: TECH }; }
    if (u === "/api/auth/google/config") return { client_id: null };
    return !ok ? [401, { detail: "로그인이 필요합니다" }] : u === "/api/me/handovers" ? inbox : u === "/api/me/projects" ? [] : TECH; } }, async (p, log) => {
    await p.waitForSelector(".gate");
    check("멈춘 화면 대신 로그인 안내", true);
    log.length = 0; await wait(3500);
    check("로그인 안내에서는 받은 집을 묻지 않음", !log.some((x) => x.includes("handovers")));
    await p.click("#acctLogin"); await p.fill("#aEmail", "t@example.com"); await p.fill("#aPw", "pw-123456"); await p.click(".auth-go");
    await p.waitForSelector(".ho-code");
    check("위 단추로 다시 로그인하면 받은 집이 열림", true);
  });

  let bad = true;
  await run("받은 집만 못 읽을 때", { user: TECH, hash: "#/me", api: (m, u) => (u === "/api/me/handovers" ? (bad ? [500, { detail: "잠시 안 돼요" }] : inbox)
    : u === "/api/me/projects" ? [{ project_id: "p_1", share_token: "x", name: "맡은 집", scan: {}, scene_state: { placements: [] } }] : TECH) }, async (p) => {
    await p.waitForSelector("#homes a");
    check("내가 맡은 집은 그대로 보임", (await p.textContent("#homes")).includes("맡은 집"));
    bad = false;
    await p.waitForSelector(".ho-code");
    check("서버가 돌아오면 받은 집도 저절로 뜸", true);
  });

  await browser.close();
  console.log(failed ? `\n${failed}개 실패` : "\n모두 통과");
  process.exit(failed ? 1 : 0);
})();
