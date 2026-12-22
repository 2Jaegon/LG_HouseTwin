// Run against a local HouseTwin web server. The upload routes are stubbed.
const assert = require("node:assert/strict");
let chromium;
try { ({ chromium } = require("playwright")); } catch { ({ chromium } = require("playwright-core")); }

const base = process.argv[2] || "http://localhost:8000";
const home = `${base}/#/new`;
const file = (name, mimeType, contents) => ({ name, mimeType, buffer: Buffer.from(contents) });
const scan = file("test-scan.usdz", "model/vnd.usdz+zip", "scan bytes");
const info = file("test-scan.json", "application/json", "{\"test\":true}");
const plan = file("test-plan.jpg", "image/jpeg", "plan bytes");
const replacement = file("new-plan.png", "image/png", "replacement bytes");

async function main() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
  try {
    const context = await browser.newContext({ serviceWorkers: "block", reducedMotion: "reduce" });
    const uploads = [];
    await context.route(/\/api\//, async (route) => {
      const request = route.request();
      if (request.method() === "POST") {
        const path = new URL(request.url()).pathname;
        uploads.push({ path, body: request.postDataBuffer().toString() });
        if (path === "/api/projects") {
          return route.fulfill({ json: { project_id: "remember-test", share_token: "test-token" } });
        }
      }
      await route.fulfill({ json: {} });
    });

    const page = await context.newPage();
    page.setDefaultTimeout(20000);
    page.on("pageerror", (error) => console.error(error.message));
    await page.goto(home);
    const remember = page.getByRole("checkbox", { name: "이 브라우저에서 파일 기억하기" });
    const saveStatus = page.locator("#rememberUploadStatus");
    const saved = saveStatus.filter({ hasText: /^저장됨$/ });
    const go = page.getByRole("button", { name: "3D로 만들기" });
    const scanSlot = page.locator('[data-slot="scan"]');
    const planSlot = page.locator('[data-slot="plan"]');
    assert(await go.isDisabled());
    await scanSlot.locator("input").setInputFiles([scan, info]);
    await planSlot.locator("input").setInputFiles(plan);
    await planSlot.getByText(plan.name, { exact: true }).waitFor();
    assert.equal(await remember.isChecked(), false);
    await remember.check();
    await saved.waitFor();

    await page.reload();
    await planSlot.getByText(plan.name, { exact: true }).waitFor();
    await scanSlot.getByText(`${scan.name} + ${info.name}`, { exact: true }).waitFor();
    assert(await go.isEnabled());

    await planSlot.locator("input").setInputFiles(replacement);
    await planSlot.getByText(replacement.name, { exact: true }).waitFor();
    await saved.waitFor();
    await page.goto(`${base}/#/r`);
    await page.goto(home);
    await planSlot.getByText(replacement.name, { exact: true }).waitFor();

    const reopened = await context.newPage();
    await reopened.goto(home);
    await reopened.getByText(replacement.name, { exact: true }).waitFor();
    await reopened.getByText(`${scan.name} + ${info.name}`, { exact: true }).waitFor();
    assert.deepEqual(uploads, []);
    const floorplan = reopened.waitForResponse((response) => response.url().endsWith("/remember-test/floorplan"));
    await reopened.getByRole("button", { name: "3D로 만들기" }).click();
    await floorplan;
    assert.equal(uploads.length, 2);
    assert.equal(uploads[0].path, "/api/projects");
    assert(uploads[0].body.includes("scan bytes"));
    assert(uploads[0].body.includes(`filename="${info.name}"`));
    assert.equal(uploads[1].path, "/api/projects/remember-test/floorplan");
    assert(uploads[1].body.includes(`filename="${replacement.name}"`));
    assert(uploads[1].body.includes("replacement bytes"));
    await reopened.close();

    await scanSlot.getByRole("button", { name: "스캔 파일 빼기" }).click();
    await saved.waitFor();
    await page.reload();
    await planSlot.getByText(replacement.name, { exact: true }).waitFor();
    assert.equal(await scanSlot.locator(".slot-file").isVisible(), false);
    await remember.uncheck();
    await saveStatus.filter({ hasText: /^기억 해제됨$/ }).waitFor();
    await page.reload();
    await remember.waitFor();
    await page.waitForFunction(() => !document.getElementById("rememberUpload")?.disabled);
    assert.equal(await remember.isChecked(), false);
    assert(await go.isDisabled());
    assert.equal(await planSlot.locator(".slot-file").isVisible(), false);
    console.log("파일 기억, 새로고침·다시 열기, 3D 만들기 요청, 파일 제거와 저장 해제 통과");
  } finally {
    await browser.close();
  }
}

main().catch((error) => { console.error(error); process.exitCode = 1; });
