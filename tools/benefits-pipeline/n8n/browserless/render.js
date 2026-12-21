// Browserless v2 `/function` 엔드포인트에서 실행되는 렌더 스크립트 (Puppeteer page).
// context: { url, shots, more } — shots=true 면 화면을 최대 3장 JPEG(base64)로 찍는다 (이미지 배너형 혜택용 Vision 입력).
//   more=true(발견 때만) 면 목록의 '더보기' 를 끝까지 눌러 다음 쪽 항목까지 펼친다.
// 반환: { status, finalUrl, title, text, links, xhr:[{url, body}], shots:[base64], images:[큰 본문 이미지 src], productCards, tabProducts(상품 탭별 목록), eventBlocks:[{title, pairs:[{label, value, items}], notes}],
//        purchaseBenefits(상품 상세만: '구매 혜택 안내' 구조 데이터 또는 null) }

// 페이지의 이동 대상 주소 모으기 (브라우저 안에서 문자열로 실행된다 — 바깥 변수를 쓰지 말 것).
// 일반 링크 + data-href(LG.com 카드형 배너) + 베스트샵 이벤트 카드(data-event-no → /event/detail/EV…). 11/30 누락 점검
export function collectLinks(doc) {
  const base = doc.location.href;
  const abs = (u) => {
    if (!u || /^(javascript:|#)/i.test(u)) return null;
    try { return new URL(u, base).href; } catch (e) { return null; }
  };
  const out = [];
  for (const a of doc.querySelectorAll("a[href]")) if (a.href && !/^javascript:/i.test(a.href)) out.push(a.href);
  for (const e of doc.querySelectorAll("[data-href]")) { const u = abs(e.getAttribute("data-href")); if (u) out.push(u); }
  for (const e of doc.querySelectorAll("a[data-event-no]")) {
    const no = e.getAttribute("data-event-no");
    if (/^EV\d+$/.test(no || "")) out.push(doc.location.origin + "/event/detail/" + no);
  }
  return out;
}

// 목록의 '더보기' 중 같은 자리에 항목을 더 붙이는 것만 (브라우저 안에서 문자열로 실행된다).
// 다른 페이지로 가는 링크는 누르지 않는다 — 11/30 라이브 허브: href="javascript:crossDomainGl.goUrl('/livecommerce/replay')"
export function isLoadMore(e) {
  if (!/^\s*더보기\s*$/.test(e.innerText || "") || !e.offsetParent || e.closest("header, nav, footer")) return false;
  if (e.tagName === "BUTTON") return true;
  const href = (e.getAttribute("href") || "").trim();
  return href === "" || href === "#" || /^javascript:\s*(void\(0\)|;)?\s*;?\s*$/i.test(href);
}

// 상품 탭을 누를 때마다 목록을 따로 불러오는 기획전(다품목 혜택관 PE00356001, 12/03): 화면에는 첫 탭(TV)만 있어
// TV 36개만 저장되고 냉장고·세탁기 등 나머지 27개 탭의 대상 모델을 놓쳤다. 탭 onclick 'categoryProductListAjax(번호, '이름')'
// 의 실제 분류 이름(탭 글자 '청소기 A9' 이 아니라 '청소기')으로 페이지가 쓰는 같은 목록 요청을 보내 모두 모은다.
// (브라우저 안에서 문자열로 실행된다 — 바깥 변수를 쓰지 말 것. 같은 출처 요청이라 fetch 를 넘겨받는다)
export async function fetchTabProducts(doc, fetchFn) {
  const ev = (String((doc.location && doc.location.pathname) || "").match(/PE\d+/) || [])[0];
  if (!ev) return [];
  const names = [];
  for (const e of doc.querySelectorAll("[onclick*='categoryProductListAjax']")) {
    const m = String(e.getAttribute("onclick") || "").match(/categoryProductListAjax\(\s*\d+\s*,\s*'([^']+)'/);
    if (m && !names.includes(m[1])) names.push(m[1]);
  }
  const out = [];
  for (const n of names.slice(0, 40)) {
    try {
      const r = await fetchFn("/benefits/exhibitions/exhibitionDetailMltpl.lgajax?planEventId=" + ev + "&categoryName=" + encodeURIComponent(n) + "&partnerType=B2C",
        { headers: { "X-Requested-With": "XMLHttpRequest" } });
      const j = await r.json();
      for (const m of (j && Array.isArray(j.data) ? j.data : [])) {
        if (!m || !m.modelName) continue;
        out.push({ model_code: m.modelName, name: m.modelDisplayName || null, category: m.categoryName || null, sub_category: m.subCategoryName || null,
          category_eng: m.categoryEngName || null, url: m.modelUrlPath || null, selling_price: m.obsSellingPrice == null ? null : m.obsSellingPrice,
          original_price: m.obsOriginalPrice == null ? null : m.obsOriginalPrice, status: m.modelStatusCode || null, tab: n });
      }
    } catch (e) { /* 한 탭 실패는 건너뛴다 */ }
  }
  return out;
}

// 텍스트에 금액/할인율이 3건 미만인 이미지 중심 페이지일 때만 스크린샷을 찍는다.
export function shouldCaptureShots(shotsFlag, text) {
  if (!shotsFlag) return false;
  const hits = (String(text || "").match(/\d[\d,]*\s*(만\s*)?원|\d+(\.\d+)?\s*%/g) || []).length;
  return hits < 3;
}

// 상품 상세의 '구매 혜택 안내'(결제일 할인·제휴카드·무이자·간편결제 — 모델마다 다름, 12/02 확인) 구조 데이터.
// Next.js 가 페이지 HTML 의 script 태그에 self.__next_f.push([1,"조각"]) 로 나눠 싣는다 → 조각을 이어 붙여 객체 하나를 꺼낸다.
// (화면 팝업은 탭을 눌러야 내용이 바뀌어 글로는 한 탭만 읽힌다. 렌더 뒤 self.__next_f 배열은 비워질 수 있어 script 태그를 읽는다)
const PURCHASE_DROP = new Set(["cardImgUrl", "onlyCardImgDispYn", "bannerHtml", "bodyTable", "iconUrl", "imageUrl", "images"]);
export function readPurchaseBenefits(scripts) {
  const parts = [];
  for (const t of scripts || []) {
    const s = String(t || "");
    const a = s.indexOf("self.__next_f.push(");
    if (a < 0) continue;
    try {
      const arr = JSON.parse(s.slice(a + 19, s.lastIndexOf(")")));
      if (Array.isArray(arr) && typeof arr[1] === "string") parts.push(arr[1]);
    } catch (e) { /* 데이터 조각이 아닌 script */ }
  }
  const s = parts.join("");
  const j = s.indexOf('{"title":"구매 혜택 안내"');
  if (j < 0) return null;
  let depth = 0, inStr = false, esc = false;
  for (let p = j; p < s.length; p++) {
    const c = s[p];
    if (inStr) {
      if (esc) esc = false;
      else if (c === "\\") esc = true;
      else if (c === '"') inStr = false;
      continue;
    }
    if (c === '"') inStr = true;
    else if (c === "{") depth++;
    else if (c === "}" && --depth === 0) {
      try { return JSON.parse(s.slice(j, p + 1), (k, v) => (PURCHASE_DROP.has(k) ? undefined : v)); } catch (e) { return null; }
    }
  }
  return null;
}

export default async function ({ page, context }) {
  const xhr = [];
  page.on("response", async (res) => {
    try {
      const ct = (res.headers()["content-type"] || "").toLowerCase();
      const u = res.url();
      if (ct.includes("json") && /lge\.co\.kr/.test(u) && xhr.length < 25) {
        const body = await res.text();
        if (body.length > 20 && body.length < 300000) xhr.push({ url: u, body });
      }
    } catch (e) { /* 본문 없는 응답 무시 */ }
  });
  await page.setViewport({ width: 1280, height: 1800 });
  await page.setExtraHTTPHeaders({ "Accept-Language": "ko-KR,ko;q=0.9" });
  let status = 0;
  try {
    // networkidle 은 라이브 영상·롱폴링 페이지에서 끝나지 않으므로, DOM 로드 후 최대 12초만 기다린다
    const resp = await page.goto(context.url, { waitUntil: "domcontentloaded", timeout: 30000 });
    status = resp ? resp.status() : 0;
    await page.waitForNetworkIdle({ idleTime: 1000, timeout: 12000 }).catch(() => {});
  } catch (e) {
    return { data: { status: 0, finalUrl: page.url(), error: String(e && e.message || e) }, type: "application/json" };
  }
  // 지연 로딩 이미지/탭 콘텐츠를 위해 끝까지 스크롤
  await page.evaluate(async () => {
    for (let y = 0; y < document.body.scrollHeight && y < 24000; y += 1200) {
      window.scrollTo(0, y);
      await new Promise((r) => setTimeout(r, 150));
    }
    window.scrollTo(0, 0);
  });
  await new Promise((r) => setTimeout(r, 1200));
  // '유의사항' 펼치기: 카드 대상·한도·제외·기간 같은 조건이 클릭해야 나타나는 영역에 있다(11/23 확인).
  // ('.c-img-accordion__trigger-btn--payment-benefit' 은 클릭 시 기본 노출 4종 카드 혜택이 가려지고 숨은 1종만 남으며,
  //  숨은 패널 내용은 아래 '[aria-controls]' 수집기가 '[숨은 탭: 더보기]'로 이미 읽으므로 클릭하지 않는다.)
  // 페이지를 떠나지 않는 버튼·링크(#, javascript:, href 없음)만 누른다.
  if (!context.isPdp) {
    await page.evaluate(async () => {
      const els = [...document.querySelectorAll("button, a")].filter((e) => {
        if (!/유의\s*사항/.test(e.innerText || "")) return false;
        if (e.closest("header, nav, footer")) return false;
        const href = e.tagName === "A" ? (e.getAttribute("href") || "") : "";
        return e.tagName === "BUTTON" || !href || href.startsWith("#") || href.startsWith("javascript");
      }).slice(0, 12);
      for (const e of els) {
        try { e.click(); } catch (err) {}
        await new Promise((r) => setTimeout(r, 600));
      }
    }).catch(() => {});
  }
  // 상품 상세의 '번들 상품 목록 더보기': 누르면 같은 자리에 짝 제품이 더 나온다(11/24 확인, 김치냉장고·와인셀러 등)
  await page.evaluate(async () => {
    for (let k = 0; k < 5; k++) {
      const b = [...document.querySelectorAll("button, a")].find((e) => /번들\s*상품\s*목록/.test(e.innerText || "") && /더보기/.test(e.innerText || ""));
      if (!b) break;
      try { b.click(); } catch (err) { break; }
      await new Promise((r) => setTimeout(r, 1200));
    }
  }).catch(() => {});
  // 발견 때만: 목록의 '더보기' 를 더 안 보일 때까지 누른다 (베스트샵 이벤트 목록은 12개씩 2쪽, 11/30 확인)
  if (context.more) {
    await page.evaluate("(async (isLoadMore) => {" +
      "for (let k = 0; k < 10; k++) {" +
      "  const b = [...document.querySelectorAll('button, a')].find(isLoadMore);" +
      "  if (!b) break;" +
      "  try { b.click(); } catch (err) { break; }" +
      "  await new Promise((r) => setTimeout(r, 1500));" +
      "}})(" + isLoadMore.toString() + ")").catch(() => {});
  }
  await new Promise((r) => setTimeout(r, 800));
  const text = await page.evaluate(() => {
    const alts = Array.from(document.querySelectorAll("img[alt]")).map((i) => i.alt).filter((a) => a && a.length > 3);
    // 숨은 탭·아코디언 패널: innerText 는 화면에 안 보이는 탭(display:none)을 빼므로 따로 모은다.
    // (예: 카드혜택 페이지의 "구독 제휴카드"·"베스트샵 제휴카드" 탭, 카드사별 하위 탭, 유의사항 아코디언)
    const isHidden = (el) => el.getClientRects().length === 0;
    const BLOCK = /^(DIV|P|LI|UL|OL|TR|TABLE|SECTION|ARTICLE|H[1-6]|DT|DD|DL|BR|HEADER|FOOTER)$/;
    // 블록 요소마다 줄바꿈, 표의 한 행은 "셀 | 셀 | 셀" 한 줄로
    const blockText = (root) => {
      let out = "";
      const walk = (n) => {
        if (n.nodeType === 3) { out += n.nodeValue; return; }
        if (n.nodeType !== 1 || /^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE)$/.test(n.tagName)) return;
        if (n.tagName === "IMG" && n.alt) out += " " + n.alt + " ";
        if (n.tagName === "TR") {
          const cells = Array.from(n.children).map((c) => blockText(c).replace(/\s+/g, " ").trim());
          out += "\n" + cells.join(" | ") + "\n";
          return;
        }
        const block = BLOCK.test(n.tagName);
        if (block) out += "\n";
        for (const c of n.childNodes) walk(c);
        if (block) out += "\n";
      };
      walk(root);
      return out.replace(/[ \t]*\n\s*/g, "\n").replace(/[  ]+/g, " ").trim();
    };
    const panelFor = (ctrl) => {
      const ids = [ctrl.getAttribute("aria-controls"), (ctrl.getAttribute("href") || "").replace(/^#/, "")].filter(Boolean);
      for (const id of ids) {
        for (const cand of [id, id + "-tabpanel", id + "-tabpanel-content", id + "-panel"]) {
          const el = document.getElementById(cand);
          if (el) return el;
        }
      }
      return null;
    };
    const taken = [];
    const hiddenParts = [];
    for (const ctrl of document.querySelectorAll('[role="tab"], [aria-controls]')) {
      // 상단 메뉴·검색창 드롭다운은 혜택 내용이 아니므로 뺀다
      if (ctrl.closest('header, nav, [role="navigation"]')) continue;
      const panel = panelFor(ctrl);
      if (!panel || !isHidden(panel) || taken.some((t) => t === panel || t.contains(panel))) continue;
      const body = blockText(panel);
      if (body.length < 20) continue;
      taken.push(panel);
      hiddenParts.push("[숨은 탭: " + (ctrl.innerText || ctrl.textContent || "").trim().replace(/\s+/g, " ").slice(0, 60) + "]\n" + body);
    }
    return (document.body ? document.body.innerText : "") +
      (hiddenParts.length ? "\n" + hiddenParts.join("\n") : "") +
      "\n[이미지 대체텍스트]\n" + alts.join("\n");
  });
  const links = await page.evaluate("(" + collectLinks.toString() + ")(document)");
  // 이벤트 안내 블록: 혜택 이미지(대체텍스트 없음) 옆 화면에 안 보이는 글(div.blind)의 '제목 + 라벨(strong)·값' 구조와
  // 바로 옆 유의사항 토글. 글 줄로만 넘기면 라벨과 값의 짝이 흐려지므로 구조 그대로 넘긴다 (11/24, LLM 없이 규칙으로 읽기)
  const eventBlocks = context.isPdp ? [] : await page.evaluate(() => {
    const clean = (s) => String(s || "").replace(/\s+/g, " ").trim();
    const out = [];
    for (const b of document.querySelectorAll(".blind")) {
      const lis = [...b.querySelectorAll("li")].filter((li) => li.querySelector(":scope > strong"));
      const h = b.querySelector("h2, h3, h4, h5") || b.querySelector(":scope > p, :scope > strong");
      if (!h || !lis.length) continue;
      const pairs = lis.map((li) => {
        const k = li.querySelector(":scope > strong");
        const items = [...li.querySelectorAll(":scope > ul > li, :scope > ol > li")].map((x) => clean(x.textContent)).filter(Boolean);
        const value = clean([...li.childNodes].filter((n) => n !== k && !(n.nodeType === 1 && /^(UL|OL)$/.test(n.tagName))).map((n) => n.textContent).join(" "));
        return { label: clean(k.textContent), value, items };
      });
      const notes = [];
      const parent = b.parentElement;
      if (parent) {
        for (const el of parent.querySelectorAll(":scope > .c-toggle .c-toggle__content li, :scope > .c-toggle .c-toggle__content p")) {
          const t = clean(el.textContent);
          if (t) notes.push(t);
        }
      }
      out.push({ title: clean(h.textContent), pairs, notes: notes.slice(0, 40) });
      if (out.length >= 30) break;
    }
    return out;
  }).catch(() => []);
  // 큰 본문 이미지(혜택 내용이 이미지에만 있는 페이지 — 베스트샵 이벤트 등). 숨은 모바일용 이미지는 너비 0 이라 빠진다 (11/30)
  const bigImages = context.isPdp ? [] : await page.evaluate(() => [...document.querySelectorAll("img")]
    .filter((i) => !i.closest("header, nav, footer") && i.naturalWidth >= 400 && i.naturalHeight >= 400 && i.getBoundingClientRect().width >= 300)
    .map((i) => { const b = i.getBoundingClientRect(); return { src: i.currentSrc || i.src, x: b.left + window.scrollX, y: b.top + window.scrollY, w: b.width, h: b.height }; })
  ).catch(() => []);
  const images = [...new Set(bigImages.map((b) => b.src))];
  const shots = [];
  const wantShots = !context.isPdp && shouldCaptureShots(context.shots, text);
  if (wantShots && bigImages.length) {
    // 화면에 붙어 있는 버튼·띠(position fixed/sticky, 예: 베스트샵 '상담 예약하기')가 이미지 글자를 가리지 않게 숨긴다
    await page.evaluate(() => {
      for (const el of document.querySelectorAll("body *")) {
        const p = getComputedStyle(el).position;
        if (p === "fixed" || p === "sticky") el.style.setProperty("visibility", "hidden", "important");
      }
    }).catch(() => {});
    // 이미지 영역만 1,800px 높이씩 잘라 찍는다 (최대 4장). 화면 위쪽 메뉴를 찍느라 이미지 글자를 놓치지 않게
    for (const b of bigImages) {
      for (let y = b.y; y < b.y + b.h && shots.length < 4; y += 1800) {
        const clip = { x: Math.max(0, b.x), y, width: Math.min(b.w, 1280), height: Math.min(1800, b.y + b.h - y) };
        try { shots.push(await page.screenshot({ type: "jpeg", quality: 70, encoding: "base64", clip, captureBeyondViewport: true })); } catch (e) { break; }
      }
      if (shots.length >= 4) break;
    }
  } else if (wantShots) {
    const h = await page.evaluate(() => document.body.scrollHeight);
    for (let y = 0; y < h && shots.length < 3; y += 1800) {
      await page.evaluate((yy) => window.scrollTo(0, yy), y);
      await new Promise((r) => setTimeout(r, 400));
      shots.push(await page.screenshot({ type: "jpeg", quality: 60, encoding: "base64" }));
    }
  }
  // 화면의 상품 카드에서 제품명·모델코드를 읽는다.
  // 상품 목록 응답(retrieveMultipleModelInfo)을 쓰지 않는 기획전에서도 대상 모델을 얻기 위해서다.
  // 1순위: LGE.COM 상품 카드 구조(.c-product__item 의 c-product__name / c-product__model-id)
  // 2순위: 상품 상세 링크(/분류/모델코드)
  const productCards = await page.evaluate(() => {
    const SKIP = /^(benefits|story|support|sustainability|company|my-page|category|search|event|events|livecommerce|liveshow|care-solutions|business|cart|login|member|mkt|evt|shop)$/i;
    const out = new Map();
    for (const item of document.querySelectorAll(".c-product__item, [class*='product__item'], .product-info, [class*='product-item']")) {
      if (item.closest("header, nav, footer, [class*='new-header'], [class*='gnb-panel'], [class*='gnb__'], [class*='footer']")) continue;
      const codeEl = item.querySelector("[class*='model-id'], [class*='modelId'], [class*='model_id'], .sku em, .sku, [class*='sku']");
      let code = codeEl ? codeEl.innerText.replace(/모델명/g, "").trim().split(/\s+/)[0] : "";
      const a = item.querySelector("a[href]") || item.closest("a[href]");
      if (!code && a) {
        const ec = a.getAttribute("data-ec-product") || "";
        const m = ec.match(/\/\s*([A-Z0-9][A-Z0-9.-]{4,})\s*\//);
        if (m) code = m[1];
      }
      if (!code || !/\d/.test(code)) continue;
      code = code.toUpperCase();
      // 제품명은 .c-product__name 을 먼저 (그냥 [class*=name] 은 리뷰 수 칸 등에 걸려 숫자가 잡혔다)
      const nameEl = item.querySelector(".c-product__name, [class*='product__name'], .product-name, [class*='product-name']") || item.querySelector("strong[class*='name'], [class*='name'], .name, .tit");
      let name = ((nameEl && nameEl.innerText) || "").trim().split("\n")[0].slice(0, 80);
      if (!/[가-힣A-Za-z]{2,}/.test(name)) name = "";
      let path = "", href = "";
      if (a) {
        try {
          const u = new URL(a.href, location.href);
          href = u.origin + u.pathname;
          const segs = u.pathname.split("/").filter(Boolean);
          path = ((segs[0] === "care-solutions" || segs[0] === "product") && segs[1]) ? segs[1] : (segs[0] || "");
        } catch (e) {}
      }
      const badgeBox = item.closest("li, [class*='product'], [class*='item'], [class*='card']") || item;
      const badgeText = [...badgeBox.querySelectorAll("[class*='badge'], [class*='flag'], [class*='tag'], [class*='label']")].map((e) => e.innerText || "").join(" ");
      const flags = {};
      if (/쿠폰/.test(badgeText)) flags.coupon = true;
      if (/다품목/.test(badgeText)) flags.combo = true;
      if (/사은품/.test(badgeText)) flags.gift = true;
      if (!out.has(code)) out.set(code, { model_code: code, category_path: path, name, url: href, ...(Object.keys(flags).length ? { flags } : {}) });
      if (out.size >= 200) break;
    }
    if (out.size) return [...out.values()];
    for (const a of document.querySelectorAll("a[href]")) {
      let u;
      try { u = new URL(a.href, location.href); } catch (e) { continue; }
      if (!/(^|\.)lge\.co\.kr$/.test(u.hostname)) continue;
      const m = u.pathname.match(/^\/(?:(?:product|care-solutions)\/)?([a-z][a-z0-9-]+)\/([A-Za-z0-9][A-Za-z0-9.-]*\d[A-Za-z0-9.-]*)\/?$/);
      if (!m || SKIP.test(m[1]) || m[2].length < 5) continue;
      if (a.closest("header, nav, footer, [class*='new-header'], [class*='gnb-panel'], [class*='gnb__'], [class*='footer']")) continue;
      const card = a.closest("li, [class*='product'], [class*='item'], [class*='card']") || a;
      // 글자가 든 첫 후보를 제품명으로 (리뷰 수 같은 숫자 칸은 건너뜀)
      const cands = [...card.querySelectorAll(".c-product__name, [class*='product__name'], [class*='name'], [class*='tit'], strong, h3, h4")]
        .map((el) => (el.innerText || "").trim().split("\n")[0]).concat([a.getAttribute("aria-label") || "", (a.innerText || "").trim().split("\n")[0]]);
      const name = (cands.find((t) => /[가-힣A-Za-z]{2,}/.test(t)) || "").slice(0, 80);
      const code = m[2].toUpperCase();
      if (!out.has(code) || (!out.get(code).name && name)) out.set(code, { model_code: code, category_path: m[1], name, url: u.origin + u.pathname });
      if (out.size >= 200) break;
    }
    return [...out.values()];
  });
  const purchaseBenefits = context.isPdp
    ? readPurchaseBenefits(await page.evaluate(() => [...document.querySelectorAll("script")].map((s) => s.textContent || "").filter((t) => t.includes("self.__next_f.push("))).catch(() => []))
    : null;
  // 상품 탭마다 따로 불러오는 목록 (다품목 혜택관, 12/03). 탭이 없는 페이지는 요청 없이 빈 목록
  const tabProducts = context.isPdp ? [] : await page.evaluate("(" + fetchTabProducts.toString() + ")(document, fetch.bind(window))").catch(() => []);
  return {
    data: { status, finalUrl: page.url(), title: await page.title(), text, links, xhr, shots, images, productCards, tabProducts, eventBlocks, purchaseBenefits },
    type: "application/json",
  };
}
