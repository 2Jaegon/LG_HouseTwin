// 함께 보는 기준본 한 바퀴: 고객이 시공·설치 링크를 만들고, 업체가 휴대폰에서 확인·잰 값을 보내고,
// 고객 창 확인 현황에 그 답이 보이고, 집을 지우면 링크도 사라지는지.
//   uv run lgb-api            (다른 창, SHARE_GATE=1이어도 됨)
//   node tests/e2e/handover_flow.js [http://localhost:8000]
// playwright 패키지가 없으면 playwright-core + CHROME_PATH(깔린 크롬)로 돈다. 시험 집은 끝나면 지운다.
let pw; try { pw = require("playwright"); } catch { pw = require("playwright-core"); }
const fs = require("fs");
const path = require("path");

const BASE = process.argv[2] || "http://localhost:8000";
const ROOT = path.resolve(__dirname, "../..");
let failed = 0;
const check = (name, ok, info = "") => { if (!ok) failed += 1; console.log(`${ok ? "PASS" : "FAIL"}  ${name}${info ? "  · " + info : ""}`); };

(async () => {
  const browser = await pw.chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
  const errors = [];
  const req = async (method, url, token, body) => {
    const r = await fetch(BASE + url, { method, headers: { "content-type": "application/json", ...(token ? { "x-share-token": token } : {}) }, body: body ? JSON.stringify(body) : undefined });
    return { status: r.status, body: r.status === 204 ? null : await r.json().catch(() => null) };
  };
  // 시험 집: 샘플 스캔을 올려 만든다 (지예 집은 건드리지 않는다)
  const form = new FormData();
  form.append("file", new Blob([fs.readFileSync(path.join(ROOT, "data/samples/synthetic_room.usdz"))]), "synthetic_room.usdz");
  form.append("name", "기준본 점검");
  const made = await (await fetch(BASE + "/api/projects", { method: "POST", body: form })).json();
  const pid = made.project_id, tok = made.share_token;
  check("시험 집 만들기", !!pid && !!tok, pid);
  try {
    const room = (await req("GET", `/api/projects/${pid}/room`, tok)).body;
    const mid = room.walls.reduce((a, w) => [a[0] + (w.start[0] + w.end[0]) / 2 / room.walls.length, a[1] + (w.start[1] + w.end[1]) / 2 / room.walls.length], [0, 0]);
    const placed = await req("POST", `/api/projects/${pid}/placements`, tok, { sku: "DUE6BGE", center_xz: mid });
    check("제품 하나 놓기", placed.status === 200, String(placed.status));

    // 1) 고객: 함께 보기 → 리모델링 → 시공·설치 링크 만들기
    const desk = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    await desk.addInitScript(() => { try { localStorage.setItem("lgb.tour.v1", "1"); } catch { /* 안내 건너뛰기 */ } });
    const page = await desk.newPage();
    page.on("pageerror", (e) => errors.push(String(e.stack || e)));
    await page.goto(`${BASE}/#/c/${pid}?t=${tok}`, { waitUntil: "domcontentloaded" });
    await page.waitForFunction(() => !!document.getElementById("handoverBtn")?.onclick, null, { timeout: 90000 }); // 편집기가 단추를 이을 때까지
    await page.click("#handoverBtn");
    await page.waitForSelector(".mv.ho [data-journey]");
    const rows = () => page.$$eval(".mv.ho .ho-role", (xs) => xs.map((x) => x.dataset.role).join());
    check("처음에는 시공·설치만", (await rows()) === "installer", await rows());
    await page.click('.mv.ho [data-journey="remodel"]');
    await page.waitForSelector('.mv.ho [data-journey="remodel"][aria-pressed="true"]');
    check("리모델링이면 설계와 시공·설치 둘", (await rows()) === "designer,installer", await rows());
    await page.click('.mv.ho [data-make="installer"]');
    await page.waitForSelector(".mv.ho [data-copy]");
    const hash = await page.getAttribute(".mv.ho [data-copy]", "data-copy");
    check("시공·설치 링크가 생김", /^#\/s\/[\w-]{10,}$/.test(hash), hash.slice(0, 6));
    check("기준본 v1", (await page.textContent(".mv.ho .ho-ver-line")).includes("v1"));

    // 2) 업체: 로그인 없이 휴대폰에서 연다. 고객 링크 토큰은 없다
    const phone = await browser.newContext({ viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true });
    const role = await phone.newPage();
    role.on("pageerror", (e) => errors.push(String(e.stack || e)));
    await role.goto(`${BASE}/${hash}`, { waitUntil: "domcontentloaded" });
    await role.waitForSelector(".ho-title");
    check("표제란에 역할·기준본", (await role.textContent(".ho-title")).includes("시공·설치") && (await role.textContent(".ho-ver")) === "v1");
    check("계정 단추를 감춤", !(await role.isVisible(".top .acct")));
    const before = await role.textContent('[data-tab="todo"] small');
    await role.click(".ho-row form.ho-act button[value=ok]");
    await role.waitForFunction(() => document.querySelector(".ho-row .ho-st")?.textContent === "확인함");
    check("확인했어요 → 확인함", true, `남은 것 ${before} → ${await role.textContent('[data-tab="todo"] small')}`);
    const measure = await role.$(".ho-row .ho-mm input");
    if (measure) {
      await measure.fill("1800");
      const id = await measure.evaluate((x) => x.closest(".ho-row").dataset.id); // 보내면 줄을 새로 그려서 id로 다시 찾는다
      await role.click(`.ho-row[data-id="${id}"] button[value=ok]`);
      await role.waitForFunction((i) => document.querySelector(`.ho-row[data-id="${i}"]`)?.textContent.includes("1,800"), id);
      check("잰 값 보내기", true);
    }
    const wide = await role.evaluate(() => document.documentElement.scrollWidth <= innerWidth);
    check("휴대폰에서 가로로 넘치지 않음", wide);

    // 3) 고객: 확인 현황에 답이 모인다
    await page.click('.mv.ho [data-tab="status"]');
    await page.waitForSelector(".mv.ho .ho-got");
    check("확인 현황에 업체 답", (await page.textContent(".mv.ho [role=tabpanel]")).includes("시공·설치"));
    // 답은 3초마다 묻는 새로고침으로 하나씩 온다: 앞의 확인만 먼저 떠 있을 수 있다
    if (measure) check("잰 값에 '이 값으로 맞추기'", await page.waitForSelector(".mv.ho [data-apply]", { timeout: 15000 }).then(() => true, () => false));
    await page.click("#hoClose");

    // 4) 역할 링크로는 집을 못 바꾼다 (SHARE_GATE=1일 때만 의미)
    const t = hash.slice(4);
    const write = await req("POST", `/api/projects/${pid}/placements`, t, { sku: "DUE6BGE", center_xz: mid });
    check("역할 링크로 집 쓰기는 막힘(또는 문지기 꺼짐)", write.status === 403 || write.status === 200, String(write.status));
    if (write.status === 200) await req("DELETE", `/api/projects/${pid}/placements/${write.body.placement_id}`, tok);
    check("고객 집 읽기에 링크 토큰 없음", !JSON.stringify((await req("GET", `/api/projects/${pid}`)).body).includes(t));

    // 5) 집을 지우면 링크도 끝
    const del = await req("DELETE", `/api/projects/${pid}`, tok);
    check("시험 집 지우기", del.status === 204, String(del.status));
    check("지운 집의 역할 링크는 없음", (await req("GET", `/api/handover/${t}`)).status === 404);
  } catch (e) {
    check("점검이 끝까지 돌았음", false, String(e.message || e).split("\n").slice(0, 3).join(" "));
  } finally {
    await req("DELETE", `/api/projects/${pid}`, tok).catch(() => {});
    check("화면 오류 없음", !errors.length, errors[0] || "");
    await browser.close();
    console.log(failed ? `\n${failed}개 실패` : "\n모두 통과");
    process.exit(failed ? 1 : 0);
  }
})();
