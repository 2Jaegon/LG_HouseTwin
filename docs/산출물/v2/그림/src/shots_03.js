// 시스템 구성도(03_시스템구성도.html)를 PNG로 찍는다.
// 쓰기: NODE_PATH=<전역 node_modules> node docs/산출물/v2/그림/src/shots_03.js
// Playwright와 설치된 Chrome을 쓴다. 인자로 .svg나 .html 경로와 결과 경로를 주면 그 파일을 찍는다 (그림 겹침 확인용).
const path = require('path');
const { pathToFileURL } = require('url');
const { chromium } = require('playwright');

const here = __dirname;
const src = path.resolve(process.argv[2] || path.join(here, '03_시스템구성도.html'));
const out = path.resolve(process.argv[3] || path.join(here, '..', '03_시스템구성도.png'));

(async () => {
  const browser = await chromium.launch({ channel: 'chrome' });
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 }, deviceScaleFactor: 2 });
  await page.goto(pathToFileURL(src).href);
  await page.waitForLoadState('networkidle');
  const target = (await page.$('#fig')) || (await page.$('svg'));
  await target.screenshot({ path: out });
  await browser.close();
  console.log(out);
})();
