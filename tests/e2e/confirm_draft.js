// '배치하기'·'넣어 보기' 뒤 미리 놓아 본 제품을 '배치 확정'으로 놓는다. 다른 e2e에서 쓴다.
// 자리가 막혀 확정이 꺼져 있으면 벽에 붙여 보고, 그래도 안 되면 사람처럼 끌어 빈 바닥을 찾는다. 놓았으면 true
module.exports = async function confirmDraft(page) {
  await page.waitForSelector("#draftConfirm", { timeout: 15000 });
  await page.waitForTimeout(1500);
  const off = () => page.isDisabled("#draftConfirm");
  if (await off()) { await page.click("#draftAlign"); await page.waitForTimeout(1500); }
  const steps = [];
  for (const r of [1.2, 2.4, 3.6]) for (const [dx, dz] of [[-1, 0], [0, 1], [1, 0], [0, -1]]) steps.push([dx * r, dz * r]);
  const start = await page.evaluate(() => window.__lgbCatalogPreview().state.pose?.center_xz);
  for (const [dx, dz] of steps) {
    if (!start || !(await off())) break;
    const c = await page.evaluate(() => window.__lgbCatalogPreview().state.pose.center_xz);
    const to = (p) => page.evaluate((p) => window.__lgbToScreen(p, 0.5), p);
    const [x0, y0] = await to(c), [x1, y1] = await to([start[0] + dx, start[1] + dz]);
    await page.mouse.move(x0, y0); await page.mouse.down(); await page.mouse.move(x1, y1, { steps: 12 }); await page.mouse.up();
    await page.waitForTimeout(1200);
  }
  if (await off()) { console.log("배치 확정이 꺼져 있다:", await page.evaluate(() => JSON.stringify(window.__lgbCatalogPreview().state))); return false; }
  await page.click("#draftConfirm");
  await page.waitForSelector("#draftConfirm", { state: "detached", timeout: 15000 }).catch(() => {});
  await page.waitForTimeout(1000);
  return true;
};
