// '3D로 만들기'를 누른 뒤에 뜨는 벽 확인(도면), 영역·설비 표시, 우리 집 설문을 그대로 지나 3D 화면까지 간다. 다른 e2e에서 쓴다.
module.exports = async function passMaking(page, timeout = 240000) {
  const end = Date.now() + timeout;
  while (Date.now() < end) {
    if (page.url().includes("#/c/") && !(await page.locator(".mk").count())) return;
    for (const sel of ["#wcDone:enabled", "#hpSkip", "#onbSkip"]) await page.click(sel, { timeout: 500 }).catch(() => {});
    await page.waitForTimeout(300);
  }
  throw new Error("3D 화면까지 가지 못했다");
};
