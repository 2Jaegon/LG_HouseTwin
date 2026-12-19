// 노트북 세 대 시연 한 바퀴: 고객·설계·시공(기사)이 저마다 로그인해 한 집을 같이 본다.
// 고객이 코드로 보내면 받은 집에 뜨고, 답·잰 값·새 기준본이 새로고침 없이 서로의 화면에 나타나는지.
//   uv run lgb-api            (다른 창. 계정을 만드니 시험용 STORAGE_DIR로 켠다)
//   node tests/e2e/handover_three.js [http://localhost:8000] [그림 저장 폴더]
let pw; try { pw = require("playwright"); } catch { pw = require("playwright-core"); }
const fs = require("fs");
const path = require("path");

const BASE = process.argv[2] || "http://localhost:8000", SHOTS = process.argv[3];
if (!/^http:\/\/(localhost|127\.0\.0\.1)(:|\/|$)/.test(BASE)) { console.error("계정을 만드는 점검이라 내 컴퓨터 서버에서만 돌린다"); process.exit(2); }
const ROOT = path.resolve(__dirname, "../.."), STAMP = Date.now().toString(36);
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

(async () => {
  const browser = await pw.chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  const errors = [];
  let pid, auth;
  const req = async (method, url, body) => {
    const r = await fetch(BASE + url, { method, headers: { authorization: `Bearer ${auth}`, "content-type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
    return { status: r.status, body: r.status === 204 ? null : await r.json().catch(() => null) };
  };
  const shot = async (p, name) => { if (SHOTS) await p.screenshot({ path: path.join(SHOTS, `${name}.png`) }); };
  /** 노트북 한 대: 첫 화면에서 가입 창을 열고 그 종류로 가입한다 */
  const laptop = async (role, name) => {
    const c = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    await c.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내 건너뛰기 */ } });
    const p = await c.newPage();
    p.on("pageerror", (e) => errors.push(`${name}: ${e.stack || e}`));
    await p.goto(`${BASE}/#/new`, { waitUntil: "domcontentloaded" });
    await p.click("#acctLogin");
    await p.click(`dialog.auth [data-go="signup:${role}"]`);
    await p.fill("#aEmail", `${role}-${STAMP}@example.com`);
    await p.fill("#aPw", `pw-${STAMP}-${role}`);
    await p.fill("#aName", name);
    if (role === "technician") { await p.fill("#aCenter", "시험 센터"); await p.fill("#aNo", "T-1"); await p.fill("#aPhone", "010-0000-0000"); }
    await p.click("dialog.auth .auth-go");
    await p.waitForSelector("#acctBtn");
    return p;
  };
  try {
    const cust = await laptop("customer", "김고객");
    await cust.click("dialog.survey [data-skip]");
    const des = await laptop("designer", "이설계"), tech = await laptop("technician", "박시공");
    for (const [p, who] of [[des, "설계"], [tech, "시공"]]) {
      await p.waitForSelector(".ho-code b");
      check(`${who}: 로그인하면 받은 집이 먼저 보임`, (await p.evaluate(() => location.hash)) === "#/me" && (await p.textContent("h1")) === "받은 집");
    }
    const codes = { designer: await des.textContent(".ho-code b"), installer: await tech.textContent(".ho-code b") };
    check("받는 사람 코드 여섯 글자", Object.values(codes).every((c) => /^[A-Z2-9]{3} [A-Z2-9]{3}$/.test(c)));
    await shot(des, "1-design-empty");

    // 고객 집: 샘플 스캔을 고객 계정으로 올리고 제품을 하나 놓는다
    auth = await cust.evaluate(() => JSON.parse(Object.entries(localStorage).find(([, v]) => /"token"/.test(v) && /"user"/.test(v))[1]).token);
    const form = new FormData();
    form.append("file", new Blob([fs.readFileSync(path.join(ROOT, "data/samples/apt_living_kitchen.usdz"))]), "apt.usdz");
    form.append("name", "시연 집");
    form.append("scanned_by", "customer");
    const made = await (await fetch(`${BASE}/api/projects`, { method: "POST", body: form, headers: { authorization: `Bearer ${auth}` } })).json();
    pid = made.project_id;
    const spot = await req("POST", `/api/projects/${pid}/auto-spot`, { sku: "M876GBB231" });
    const put = await req("POST", `/api/projects/${pid}/placements`, { sku: "M876GBB231", center_xz: spot.body.pose.center_xz, yaw_rad: spot.body.pose.yaw_rad });
    check("고객 집에 냉장고 놓기", put.status === 200, String(put.status));
    await cust.goto(`${BASE}/#/c/${pid}?t=${made.share_token}`, { waitUntil: "domcontentloaded" });
    await cust.waitForFunction(() => !!document.getElementById("handoverBtn")?.onclick, null, { timeout: 90000 });
    await cust.click("#handoverBtn");
    await cust.click('.mv.ho [data-journey="remodel"]');
    await cust.waitForSelector('.mv.ho [data-journey="remodel"][aria-pressed="true"]');

    // 고객이 코드로 보낸다 → 두 노트북의 받은 집에 저절로 뜬다
    await cust.fill('.mv.ho [data-send="installer"] input', codes.designer);
    await cust.click('.mv.ho [data-send="installer"] button');
    await cust.waitForFunction(() => /설계 계정 코드예요/.test(document.body.innerText));
    check("역할이 다른 코드는 까닭을 알려 주고 안 보냄", !(await cust.$(".mv.ho [data-cut]")));
    for (const [role, p, name] of [["designer", des, "이설계"], ["installer", tech, "박시공"]]) {
      await cust.fill(`.mv.ho [data-send="${role}"] input`, codes[role].toLowerCase());
      await cust.click(`.mv.ho [data-send="${role}"] button`);
      await cust.waitForFunction(([r, n]) => document.querySelector(`.mv.ho .ho-role[data-role="${r}"]`)?.textContent.includes(`${n}님`), [role, name]);
      await p.waitForSelector(".ho-inbox a", { timeout: 10000 });
      check(`${name}: 보낸 집이 저절로 뜸`, /시연 집[\s\S]*v1[\s\S]*남은 확인 \d/.test(await p.textContent(".ho-inbox a")));
    }
    await shot(cust, "2-customer-sent"); await shot(tech, "2-tech-inbox");

    // 설계·시공이 연다. 계정 단추가 남아 있어 누구 화면인지 보인다
    for (const p of [des, tech]) { await p.click(".ho-inbox a"); await p.waitForSelector(".ho-row"); }
    check("역할마다 자기 몫", (await des.textContent(".ho-title")).includes("설계") && (await tech.textContent(".ho-title")).includes("시공·설치"));
    check("기준본 화면에도 계정이 보임", await des.isVisible("#acctBtn") && await tech.isVisible("#acctBtn"));
    await shot(des, "3-design-home");

    // 설계가 확인, 시공이 잰 값 → 고객 화면에 저절로
    await cust.click('.mv.ho [data-tab="status"]');
    await des.click(".ho-row button[value=ok]");
    await cust.waitForFunction(() => /설계, v1/.test(document.querySelector(".mv.ho [role=tabpanel]")?.textContent), null, { timeout: 10000 });
    check("설계 확인이 고객 화면에 저절로 뜸", true);
    const id = await tech.$eval(".ho-mm", (x) => x.closest(".ho-row").dataset.id);
    await tech.fill(`.ho-row[data-id="${id}"] input[name=h_mm]`, "2350");
    await tech.click(`.ho-row[data-id="${id}"] button[value=ok]`);
    await cust.waitForSelector(".mv.ho [data-apply]", { timeout: 10000 });
    check("시공이 잰 값이 고객 화면에 저절로 뜸", (await cust.textContent(".mv.ho [role=tabpanel]")).includes("2,350"));
    await shot(cust, "4-customer-status");

    // 고객이 받아들이고 새 기준본을 보낸다. 쓰던 글은 지워지지 않는다
    const note = await des.$$eval(".ho-row", (r) => r[1].dataset.id);
    await des.click(`.ho-row[data-id="${note}"] [data-issue]`);
    await des.fill(`.ho-row[data-id="${note}"] textarea`, "쓰는 중인 메모");
    await cust.click(".mv.ho [data-apply]");
    await cust.waitForSelector("#hoFreeze", { timeout: 20000 });
    await cust.click("#hoFreeze");
    await tech.waitForFunction(() => document.querySelector(".ho-ver")?.textContent === "v2", null, { timeout: 10000 });
    check("시공 화면이 저절로 v2, 잰 자리는 다시 확인", (await tech.textContent(`.ho-row[data-id="${id}"] .ho-st`)) === "다시 확인" && !!(await tech.$(".ho-changes")));
    await shot(tech, "5-tech-v2");
    await des.waitForFunction(() => document.querySelector(".ho-ver")?.textContent === "v2", null, { timeout: 10000 });
    check("설계 화면도 v2가 되고 쓰던 메모는 그대로", (await des.inputValue(`.ho-row[data-id="${note}"] textarea`)) === "쓰는 중인 메모");
    await des.click(`.ho-row[data-id="${note}"] button[value=issue]`);
    await cust.waitForFunction(() => /쓰는 중인 메모/.test(document.querySelector(".mv.ho [role=tabpanel]")?.textContent), null, { timeout: 10000 });
    check("설계가 남긴 문제가 고객 화면에 저절로 뜸", true);

    // 받은 집으로 돌아가기, 끊기
    await des.click("#acctBtn"); await des.click('.acct-menu a[href="#/me"]');
    await des.waitForSelector(".ho-inbox a");
    check("계정 메뉴로 받은 집에 돌아감", (await des.textContent(".ho-inbox a")).includes("v2"));
    await cust.click('.mv.ho [data-tab="send"]');
    await cust.click('.mv.ho .ho-role[data-role="installer"] [data-cut]');
    await tech.waitForSelector(".ho-empty", { timeout: 10000 });
    check("끊으면 시공 화면이 저절로 닫힘", (await tech.textContent(".ho-empty")).includes("끊었어요"));
    const w = await fetch(`${BASE}/api/projects/${pid}/placements`, { method: "POST", headers: { "content-type": "application/json",
      authorization: `Bearer ${await des.evaluate(() => JSON.parse(Object.entries(localStorage).find(([, v]) => /"token"/.test(v) && /"user"/.test(v))[1]).token)}` }, body: JSON.stringify({ sku: "M876GBB231", center_xz: [1, 1] }) });
    check("설계 계정으로 집 쓰기는 막힘", w.status === 403, String(w.status));
  } catch (e) {
    check("점검이 끝까지 돌았음", false, String(e.message || e).split("\n").slice(0, 3).join(" "));
  } finally {
    if (pid) check("시험 집 지우기", (await req("DELETE", `/api/projects/${pid}`)).status === 204);
    check("화면 오류 없음", !errors.length, errors[0] || "");
    await browser.close();
    console.log(failed ? `\n${failed}개 실패` : "\n모두 통과");
    process.exit(failed ? 1 : 0);
  }
})();
