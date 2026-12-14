// 폼보드용 시스템 구성도: 문서용(03_시스템구성도.html)보다 글을 줄이고 글씨를 키웠다.
// 쓰기: NODE_PATH=<전역 node_modules> node docs/산출물/v2/그림/src/board_03.js
// 로고는 03_시스템구성도.html에 있는 SVG를 이름(aria-label)으로 가져온다. 인쇄용이라 PNG는 4배로 찍는다.
// SVG도 같이 만든다 (python에 PyMuPDF가 있어야 한다).
const { execFileSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { chromium } = require('playwright');

const base = fs.readFileSync(path.join(__dirname, '03_시스템구성도.html'), 'utf8');
const out = path.join(__dirname, '..', '03_시스템구성도_폼보드.png');

const logo = (name) => {
  const m = base.match(new RegExp(`<svg class="ic[^"]*" viewBox="[^"]+" role="img" aria-label="${name}">.*?</svg>`));
  if (!m) throw new Error(`로고가 없다: ${name}`);
  return m[0];
};
const node = (name, title, sub, style, cls = '') =>
  `<div class="node ${cls}" style="${style}">${name ? logo(name) : ''}<div><b>${title}</b><span>${sub}</span></div></div>`;
const logos = (row, sub, style) => `<div class="node col" style="${style}"><div class="row">${row}</div><span>${sub}</span></div>`;
const box = (x, y, w, h) => `left:${x}px;top:${y}px;width:${w}px;height:${h}px`;
const zone = (cls, title, x, y, w, h) => `<div class="zone ${cls}" style="${box(x, y, w, h)}"><h2>${title}</h2></div>`;

const html = `<!DOCTYPE html><html lang="ko"><meta charset="utf-8"><style>
  * { box-sizing: border-box; margin: 0; }
  body { background: #fff; font-family: 'Noto Sans KR', 'Pretendard', 'Malgun Gothic', sans-serif; color: #1c2430; }
  #fig { position: relative; width: 1588px; height: 888px; }
  #in { position: absolute; left: 20px; top: 20px; }
  .zone, .node { position: absolute; }
  .zone { border: 4px solid; border-radius: 22px; }
  .zone h2 { position: absolute; left: 16px; top: 10px; font-size: 40px; font-weight: 700; line-height: 1.35; letter-spacing: -1px; }
  .user { background: #f4f5f7; border-color: #c9ced6; } .web { background: #fff5e9; border-color: #f1c48f; }
  .srv { background: #eef4fd; border-color: #9dbbe6; } .ext { background: #f7f3ec; border-color: #d8c9a8; }
  .db { background: #edf7f0; border-color: #9ccfae; } .dep { background: #f3f3f5; border-color: #c4c6ce; }
  .node { background: #fff; border: 3px solid #c3c9d2; border-radius: 14px; padding: 0 14px; display: flex; align-items: center; gap: 14px; white-space: nowrap; }
  .node.core { border: 4px solid #3d6fc0; }
  .node b, .node span { display: block; letter-spacing: -0.8px; }
  .node b { font-size: 32px; font-weight: 700; line-height: 1.2; }
  .node span { font-size: 26px; color: #515c6b; line-height: 1.3; }
  .node.col { flex-direction: column; align-items: flex-start; justify-content: center; gap: 4px; padding-left: 18px; }
  .row { display: flex; align-items: center; gap: 14px; }
  svg.ic { width: 52px; height: 52px; flex: none; } .row svg.ic { width: 40px; height: 40px; }
  #w { position: absolute; left: 0; top: 0; } #w path { fill: none; stroke: #5a6472; stroke-width: 5; }
</style><div id="fig"><div id="in">
${zone('user', '사용자', 0, 0, 300, 410)}
${node('Google Chrome', '웹 브라우저', '고객·기사', box(16, 84, 268, 146))}
${node('Apple', 'LiDAR 스캔', 'USDZ 파일', box(16, 246, 268, 146))}
${zone('web', '웹', 380, 0, 320, 410)}
${node('Three.js', '3D 편집기', 'JS · three.js', box(396, 84, 288, 146))}
${node('Cloudflare Pages', 'Cloudflare', 'Pages로 제공', box(396, 246, 288, 146))}
${zone('dep', '배포', 0, 438, 700, 410)}
${node('GitHub', 'GitHub', '코드 머지', box(16, 603, 240, 146))}
${node('Cloudflare Pages', 'Cloudflare Pages', '웹 자동 배포', box(316, 522, 368, 146))}
${node('GitHub Actions', 'GitHub Actions', 'API 서버 갱신', box(316, 684, 368, 146))}
${zone('srv', 'API 서버', 780, 0, 356, 848)}
${node('FastAPI', 'FastAPI', '요청·권한 확인', box(796, 84, 324, 112))}
${node('Python', '서비스 계층', '집 만들기·놓기·저장', box(796, 236, 324, 112), 'core')}
${node('', '설치 판정·추천', '치수·점수를 코드가 계산', box(796, 388, 324, 100))}
${node('', '스캔·도면 변환', 'USDZ·도면 → 3D 집', box(796, 500, 324, 100))}
${node('', '살아 보기', '채광·와이파이·동선', box(796, 612, 324, 100))}
${node('', 'AI 연결', '실패하면 규칙으로 처리', box(796, 724, 324, 100))}
${zone('ext', '외부 서비스', 1216, 0, 332, 410)}
${logos(`${logo('Google Gemini')}${logo('Claude')}<b>OpenAI</b>`, 'AI: 말·그림 해석, 실사', box(1232, 84, 300, 96))}
${node('Google Sheets', '할인 정보', '구글 시트', box(1232, 192, 300, 96))}
${node('LG', 'LGE.COM', '추후 연결 예정', box(1232, 300, 300, 96))}
${zone('db', '저장', 1216, 438, 332, 410)}
${logos(`${logo('SQLite')}${logo('Supabase')}${logo('PostgreSQL')}`, 'SQLite · Supabase', box(1232, 522, 300, 96))}
${node('', '집 폴더', '스캔·도면·3D 파일', box(1232, 630, 300, 96))}
${node('', '카탈로그', 'LG 제품 1,258개', box(1232, 738, 300, 96))}
<svg id="w" width="1548" height="848"><defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="4.4" markerHeight="4.4" orient="auto"><path d="M0 0L10 5L0 10z" style="fill:#5a6472;stroke:none"/></marker></defs>
${['M300 205H380', 'M700 140H796', 'M958 196V236', 'M958 348V388', 'M1120 292H1216', 'M1176 292V643H1216', 'M256 676H284V595H316', 'M284 676V757H316']
    .map((d) => `<path d="${d}" marker-end="url(#a)"/>`).join('')}</svg>
</div></div></html>`;

(async () => {
  const browser = await chromium.launch({ channel: 'chrome' });
  const page = await browser.newPage({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 4 });
  await page.setContent(html);
  await page.evaluate(() => document.fonts.ready);
  // 글이 상자를 넘치면 알린다
  const over = await page.$$eval('.node', (ns) => ns.filter((n) => n.scrollWidth > n.clientWidth || n.scrollHeight > n.clientHeight).map((n) => n.textContent.trim()));
  if (over.length) console.error('넘침:', over);
  await (await page.$('#fig')).screenshot({ path: out });
  // SVG: 벡터 PDF로 뽑아 PyMuPDF로 바꾼다. 글자를 윤곽선으로 바꿔 글꼴이 없는 PC에서도 똑같이 보인다
  const pdf = path.join(os.tmpdir(), 'lgb_board_03.pdf'), svg = out.replace(/\.png$/, '.svg');
  await page.pdf({ path: pdf, width: '1588px', height: '888px', printBackground: true, pageRanges: '1' });
  execFileSync('python', ['-X', 'utf8', '-c', "import sys,fitz;open(sys.argv[2],'w',encoding='utf-8',newline='\\n').write(fitz.open(sys.argv[1])[0].get_svg_image(text_as_path=True))", pdf, svg]);
  fs.unlinkSync(pdf);
  await browser.close();
  console.log(out, svg);
})();
