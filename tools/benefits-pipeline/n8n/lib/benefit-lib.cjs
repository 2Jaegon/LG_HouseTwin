// LG 혜택 파이프라인 공용 로직.
// n8n Code 노드에 그대로 인라인되므로 외부 모듈/require 없이 순수 JS 로만 작성한다.
// (build.mjs 가 이 파일 + entries/*.js 를 합쳐 Code 노드 jsCode 로 넣는다)

const LGB = (() => {
  // ---------------------------------------------------------------- 텍스트/해시
  function normalizeText(s) {
    return String(s || "")
      .replace(/ /g, " ")
      .replace(/[ \t]+/g, " ")
      .replace(/\n\s*\n+/g, "\n")
      .trim();
  }

  // 비교용 압축: 공백·쉼표·따옴표 제거, 소문자
  function squash(s) {
    return String(s || "").replace(/[\s,'"“”‘’·|]/g, "").toLowerCase();
  }

  // 내부 스크래핑 표기('[숨은 탭: ...]', '(숨은 탭)') 제거
  function sanitizeBenefitTitle(s) {
    return String(s || "").replace(/^\s*[\[(]숨은\s*탭(?:\s*[:：][^\]\)]*)?[\])]\s*/g, "").trim();
  }

  // 페이지 상단/전체에서 행사·이벤트 기간을 추출한다 (원문 줄 그대로 quote 반환)
  function extractPagePeriod(text) {
    const lines = normalizeText(text || "").split("\n").map((l) => l.trim()).filter(Boolean);
    const LABELED = /(?:프로모션|행사|이벤트|진행|혜택|기획전|운영|참여)\s*기간\s*[:：]?\s*\(?\s*(20\d{2})\s*\.\s*(\d{1,2})\s*\.\s*(\d{1,2})[^~∼\-\n]{0,20}[~∼\-]\s*(?:(20\d{2})\s*\.\s*)?(\d{1,2})\s*\.\s*(\d{1,2})/;
    const RANGE_ONLY = /(20\d{2})\s*\.\s*(\d{1,2})\s*\.\s*(\d{1,2})\s*(?:\([^)]*\))?\s*[~∼\-]\s*(?:(20\d{2})\s*\.\s*)?(\d{1,2})\s*\.\s*(\d{1,2})/;
    const HEAD_LABEL = /^(?:프로모션|행사|이벤트|진행|혜택|기획전)\s*기간\s*[:：]?$/;
    const toPeriod = (m, quote) => {
      if (!m) return null;
      const y1 = Number(m[1]), mo1 = Number(m[2]), d1 = Number(m[3]);
      const mo2 = Number(m[5]), d2 = Number(m[6]);
      const y2 = m[4] ? Number(m[4]) : (mo2 < mo1 ? y1 + 1 : y1);
      if (mo1 < 1 || mo1 > 12 || mo2 < 1 || mo2 > 12 || d1 < 1 || d1 > 31 || d2 < 1 || d2 > 31) return null;
      const p2 = (n) => String(n).padStart(2, "0");
      return { from: `${y1}-${p2(mo1)}-${p2(d1)}`, until: `${y2}-${p2(mo2)}-${p2(d2)}`, quote };
    };
    for (const l of lines) {
      if (l.length > 160 || LEGAL_NOISE.test(l)) continue;
      const m = l.match(LABELED);
      const r = toPeriod(m, l);
      if (r) return r;
    }
    for (let i = 0; i + 1 < lines.length; i++) {
      if (HEAD_LABEL.test(lines[i])) {
        const m = lines[i + 1].match(RANGE_ONLY);
        const r = toPeriod(m, lines[i + 1]);
        if (r) return r;
      }
    }
    for (const l of lines.slice(0, 30)) {
      if (l.length > 60 || LEGAL_NOISE.test(l)) continue;
      const m = l.match(/^(?:기간\s*[:：]?\s*)?(20\d{2})\s*\.\s*(\d{1,2})\s*\.\s*(\d{1,2})\s*(?:\([^)]*\))?\s*[~∼\-]\s*(?:(20\d{2})\s*\.\s*)?(\d{1,2})\s*\.\s*(\d{1,2})(?:\s*\([^)]*\))?$/);
      const r = toPeriod(m, l);
      if (r) return r;
    }
    return null;
  }

  // cyrb53 (crypto 모듈 없이 변경 감지용 해시)
  function contentHash(str) {
    let h1 = 0xdeadbeef, h2 = 0x41c6ce57;
    for (let i = 0; i < str.length; i++) {
      const ch = str.charCodeAt(i);
      h1 = Math.imul(h1 ^ ch, 2654435761);
      h2 = Math.imul(h2 ^ ch, 1597334677);
    }
    h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
    h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
    return (4294967296 * (2097151 & h2) + (h1 >>> 0)).toString(16);
  }

  // 해시용 본문 정규화. 실제 LGE.COM 에서 같은 페이지를 연달아 렌더하면
  //  - 상품 카드 스펙 순서가 바뀌고("2등급 · 100㎡" ↔ "100㎡ · 2등급")
  //  - 상품 목록 순서가 바뀌고, 카운트다운·조회수가 바뀐다.
  // 그래서 줄마다 '숫자 덩어리(정렬) + 나머지 글자(정렬)'로 바꾸고 줄 집합을 정렬해 비교한다.
  // 숫자는 덩어리째 유지하므로 "15만 → 51만" 같은 실제 변경은 잡힌다.
  function canonicalLine(line) {
    const nums = (line.match(/\d+(?:\.\d+)?/g) || []).sort();
    const rest = line.replace(/\d+(?:\.\d+)?/g, "").replace(/[\s·,|/()\[\]]/g, "").split("").sort().join("");
    return nums.join(",") + "|" + rest;
  }
  function stableTextForHash(text) {
    const lines = normalizeText(text)
      .replace(/\d{1,2}:\d{2}(:\d{2})?/g, "")
      .replace(/남은\s*시간[^\n]*/g, "")
      .replace(/조회\s*\d[\d,]*/g, "")
      .split("\n")
      .map((l) => canonicalLine(l.trim()))
      .filter((l) => l !== "|");
    return [...new Set(lines)].sort().join("\n");
  }

  // ---------------------------------------------------------------- XHR 정리
  // 혜택과 무관하고 요청마다 바뀌는 응답(상단 메뉴, 로그인·장바구니·찜, 조회 기록, 상품 가격 목록 등).
  // 2026-11-22 실제 LGE.COM·베스트샵 렌더에서 확인한 것들.
  const XHR_NOISE = [
    /layoutsvc\//i, /\/gnb\//i, /memberInfo/i, /loginInfo/i, /miniCart/i, /addWish/i, /checkDownTimeInfo/i,
    /manifest\.json/i, /\/lottie\//i, /eventDspEventFlag/i, /HistoryView/i, /insertEvent/i,
    /retrieveMultipleModelInfo/i, /recentView/i, /liveShowCalendar/i, /chatbot/i, /analytics|\/log\b|beacon/i,
    // 기획전 상품 목록: 지연 로딩이라 렌더마다 잡혔다 안 잡혔다 하고, 16만 자짜리라 Claude 입력 한도를 혼자 차지한다.
    // 혜택 조건은 본문에 있으므로 뺀다.
    /exhibitionDetailMltpl/i, /productList|modelList|ModelInfo/i,
    // 렌더마다 바뀌는 세션·접속 시각, 다른 기획전 추천 목록 (11/26: 내용 해시가 매번 달라져 게시 페이지를 20~50분마다 LLM 재추출)
    /getSessionId/i, /retrieveRecommendEventList/i,
  ];
  // 이보다 큰 응답은 상품 카탈로그로 보고 뺀다 (혜택 조건 응답은 수 KB 수준이었다)
  const XHR_MAX_BODY = 50000;
  const VOLATILE_KEYS = /^(_|timestamp|servertime|currenttime|nowtime|now|systime|token|csrf.*|nonce|random.*|sessionid|requestid|traceid|responsetime)$/i;

  function canonicalJson(v) {
    if (Array.isArray(v)) return v.map(canonicalJson).map((x) => JSON.stringify(x)).sort().map((s) => JSON.parse(s));
    if (v && typeof v === "object") {
      const o = {};
      for (const k of Object.keys(v).sort()) if (!VOLATILE_KEYS.test(k)) o[k] = canonicalJson(v[k]);
      return o;
    }
    return v;
  }

  // 렌더 결과의 xhr 목록 → { kept, forHash, forLlm }
  //  kept   : 잡음을 뺀 응답 목록
  //  forHash: URL(캐시 버스터 제거)·정렬된 JSON 으로 만든 비교용 문자열 (순서 무관)
  //  forLlm : Claude 에 넘길 본문 (원본 그대로, 최대 maxChars)
  function prepareXhr(xhr, maxChars) {
    const kept = (xhr || []).filter((x) => x && x.url && String(x.body || "").length <= XHR_MAX_BODY
      && !XHR_NOISE.some((re) => re.test(x.url)) && robotsAllowed(x.url));
    const forHash = kept
      .map((x) => {
        const url = String(x.url).replace(/([?&])_=\d+&?/, "$1").replace(/[?&]$/, "");
        let body;
        try { body = JSON.stringify(canonicalJson(JSON.parse(x.body))); } catch (e) { body = String(x.body); }
        return url + "\n" + body;
      })
      .sort()
      .join("\n");
    const forLlm = kept.map((x) => x.body).join("\n").slice(0, maxChars || 120000);
    return { kept, forHash, forLlm };
  }

  // ---------------------------------------------------------------- URL
  // n8n Code 노드 샌드박스에는 URL 전역이 없을 수 있어서 정규식으로 처리한다.
  const URL_RE = /^(https?):\/\/([^/?#]+)([^?#]*)(\?[^#]*)?(#.*)?$/i;
  function parseUrl(s) {
    const m = URL_RE.exec(String(s || "").trim());
    if (!m) return null;
    return { protocol: m[1].toLowerCase(), host: m[2].toLowerCase(), path: m[3] || "/", query: m[4] ? m[4].slice(1) : "" };
  }
  function hostOf(s) {
    const u = parseUrl(s);
    return u ? u.host.replace(/:\d+$/, "") : "";
  }
  function resolveHref(href, base) {
    const h = String(href || "").trim();
    if (/^https?:\/\//i.test(h)) return h;
    const b = parseUrl(base);
    if (!b) return null;
    if (h.startsWith("//")) return b.protocol + ":" + h;
    if (h.startsWith("/")) return b.protocol + "://" + b.host + h;
    if (!h || /^[a-z][a-z0-9+.-]*:/i.test(h)) return null; // javascript:, mailto:, tel: 등
    if (h.startsWith("#")) return null;
    const dir = b.path.replace(/[^/]*$/, "");
    return b.protocol + "://" + b.host + dir + h;
  }

  function normalizeUrl(href, base) {
    const abs = resolveHref(href, base);
    const u = abs && parseUrl(abs);
    if (!u) return null;
    // 추적 파라미터와 tab=(같은 기획전의 다른 탭)은 제거, 의미 있는 파라미터는 유지
    const kept = u.query
      .split("&")
      .filter((kv) => kv && !/^(utm_|fbclid|gclid|n_|scrapn|kw|src|twins|num|page|inflow|entrypoint|tab=|tab$)/i.test(kv));
    return u.protocol + "://" + u.host + u.path + (kept.length ? "?" + kept.join("&") : "");
  }

  // robots.txt 준수 (2026-11-24 스냅샷). 우리 렌더러(헤드리스 크롬)는 이름 있는 봇이 아니므로 'User-agent: *' 규칙을 따른다.
  // bestshop.lge.co.kr 는 '*' 규칙이 없고 apiv2.lge.co.kr 는 robots.txt 가 없다 → 제한 없음. 규칙이 바뀌면 여기를 고친다.
  const ROBOTS_DISALLOW = {
    "www.lge.co.kr": ["/shop/", "/add-to-cart/", "/my-page*", "/business/my-page", "/category/ricecooker", "/category/small-kitchen-appliances",
      "/mkt/ajax/", "/mkt/commonModule/", "/mkt/*.lgajax", "/mkt/review/", "/search/result", "/m/sch", "/sch", "/m/search", "/search"],
  };
  const robotsRe = (rule) => new RegExp("^" + rule.replace(/[.+?^${}()|[\]\\]/g, "\\$&").replace(/\*/g, ".*"));
  const ROBOTS_RE = Object.fromEntries(Object.entries(ROBOTS_DISALLOW).map(([h, rules]) => [h, rules.map(robotsRe)]));
  // new URL() 은 n8n 샌드박스에 없어서 쓰지 않는다 (있다고 가정하면 모든 링크가 '금지'가 됨 — 11/24~26 발견 0건)
  function robotsAllowed(url) {
    const u = parseUrl(url);
    if (!u) return false;
    const rules = ROBOTS_RE[u.host.replace(/:\d+$/, "")] || [];
    const path = u.path + (u.query ? "?" + u.query : "");
    return !rules.some((re) => re.test(path));
  }

  function extractLinks(hrefs, base, pattern) {
    const re = pattern ? new RegExp(pattern) : null;
    const seen = new Set();
    for (const h of hrefs || []) {
      const n = normalizeUrl(h, base);
      if (!n) continue;
      if (re && !re.test(n)) continue;
      if (!robotsAllowed(n)) continue;
      seen.add(n);
    }
    return [...seen];
  }

  const OFFICIAL_DOMAINS = [
    "lge.co.kr", "lg.co.kr", "lglifecare.com", "kepco.co.kr", "bokjiro.go.kr", "go.kr",
    "shinhancard.com", "hyundaicard.com", "kbcard.com", "lottecard.co.kr", "hanacard.co.kr",
    "wooricard.com", "card.nonghyup.com", "samsungcard.com", "uplusumobile.com", "gmarket.co.kr",
    "coupang.com", "11st.co.kr", "lotteimall.com",
  ];
  const PRESS_DOMAINS = [
    "etnews.com", "asiae.co.kr", "hankyung.com", "mk.co.kr", "chosun.com", "joongang.co.kr", "donga.com",
    "yna.co.kr", "newsis.com", "edaily.co.kr", "fnnews.com", "metroseoul.co.kr", "heraldcorp.com",
    "insight.co.kr", "epnc.co.kr", "koreadaily.com", "korea.kr", "seoul.co.kr", "daum.net",
  ];
  function domainTrust(url) {
    const host = hostOf(url);
    if (!host) return "UNOFFICIAL";
    const match = (list) => list.some((d) => host === d || host.endsWith("." + d));
    if (match(OFFICIAL_DOMAINS)) return "OFFICIAL";
    if (match(PRESS_DOMAINS)) return "PRESS";
    return "UNOFFICIAL";
  }

  // Browserless v2 /function 은 { data: {...} } 로 감싸서 돌려준다. 감싸지 않은 응답도 받는다.
  function unwrapRender(json) {
    const j = json || {};
    if (j.data && typeof j.data === "object" && ("status" in j.data || "error" in j.data)) return j.data;
    return j;
  }

  // ---------------------------------------------------------------- 종료/링크 판정
  const ENDED_PATTERNS = [
    /종료된\s*(이벤트|기획전|행사)/,
    /(기획전|이벤트|행사)(이|가)?\s*종료되었습니다/,
    // "소진된 경우 조기 종료될 수 있습니다"(유의사항)는 종료가 아니다 → 소진됐다고 말하는 문장만
    /준비된\s*수량이\s*(모두\s*)?소진(되었|됐|되어)/,
    /예산(이)?\s*(모두\s*)?소진되어/,
    /신청(이)?\s*마감되었습니다/,
    /조기\s*(종료|마감)되었습니다/,
  ];
  function detectEnded(text) {
    const t = normalizeText(text);
    for (const re of ENDED_PATTERNS) {
      const m = t.match(re);
      if (m) return m[0];
    }
    return null;
  }

  function isHomeUrl(u) {
    const x = parseUrl(u);
    if (!x) return false;
    return /(^|\.)lge\.co\.kr$/.test(x.host) && (x.path === "/" || /^\/(home|index\.jsp|m\/home)\/?$/.test(x.path));
  }

  // render 결과 → 링크 판정
  function classifyHealth({ url, status, finalUrl, text, error }) {
    if (error || !status) return { url, http_status: status || null, final_url: finalUrl || null, verdict: "FETCH_FAILED", matched: error ? String(error).slice(0, 200) : null };
    if (status === 404 || status === 410 || status >= 500) return { url, http_status: status, final_url: finalUrl, verdict: "HTTP_ERROR", matched: null };
    if (finalUrl && !isHomeUrl(url) && isHomeUrl(finalUrl)) return { url, http_status: status, final_url: finalUrl, verdict: "REDIRECT_HOME", matched: null };
    const ended = detectEnded(text);
    if (ended) return { url, http_status: status, final_url: finalUrl, verdict: "ENDED", matched: ended };
    return { url, http_status: status, final_url: finalUrl, verdict: "OK", matched: null };
  }

  function checkBlacklist(text, patterns) {
    const t = normalizeText(text);
    for (const p of patterns || []) {
      const src = typeof p === "string" ? p : p.pattern;
      try {
        const m = t.match(new RegExp(src, "i"));
        if (m) return { pattern: src, matched: m[0], reason: (p && p.reason) || null };
      } catch (e) { /* 잘못된 패턴은 무시 */ }
    }
    return null;
  }

  // 본문에 금액/율 표기가 거의 없으면 이미지 배너형 → Vision 필요
  function needsVision(text) {
    const t = normalizeText(text);
    const hits = (t.match(/\d[\d,]*\s*(만\s*)?원|\d+(\.\d+)?\s*%/g) || []).length;
    return hits < 3;
  }

  // ---------------------------------------------------------------- 한국어 금액/율/날짜 파싱
  function parseKrwAmounts(s) {
    const out = [];
    const t = String(s || "").replace(/,/g, "");
    // 1억 2,000만 원 / 3천만 / 100만 / 25만원 / 2.5만
    const re = /(\d+(?:\.\d+)?)\s*(억|천만|백만|만|천)?\s*(\d+(?:\.\d+)?\s*(?:천만|백만|만|천))?\s*(원|포인트|P|p)?/g;
    let m;
    const unit = { "억": 1e8, "천만": 1e7, "백만": 1e6, "만": 1e4, "천": 1e3 };
    while ((m = re.exec(t))) {
      if (!m[2] && !m[4]) continue; // 단위 없는 숫자는 금액으로 보지 않음
      let v = parseFloat(m[1]) * (m[2] ? unit[m[2]] : 1);
      if (m[3]) {
        if (m[2] === "억") {
          // "1억 2000만" 만 한 금액으로 합친다
          const mm = m[3].match(/(\d+(?:\.\d+)?)\s*(천만|백만|만|천)/);
          if (mm) v += parseFloat(mm[1]) * unit[mm[2]];
        } else {
          // "100만 50만" 은 별개 금액 → 두 번째 숫자부터 다시 읽는다
          re.lastIndex = m.index + m[0].indexOf(m[3]);
        }
      }
      out.push(Math.round(v));
    }
    return out;
  }

  function parsePercents(s) {
    return (String(s || "").match(/\d+(?:\.\d+)?\s*%/g) || []).map((x) => parseFloat(x));
  }

  function dateAppearsIn(dateStr, quote) {
    const m = String(dateStr || "").match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (!m) return false;
    const mo = String(parseInt(m[2], 10)), d = String(parseInt(m[3], 10));
    const q = squash(quote);
    const mm = m[2], dd = m[3];
    const variants = [
      `${m[1]}-${mm}-${dd}`, `${m[1]}.${mm}.${dd}`, `${mm}.${dd}`, `${mo}.${d}`, `${mo}/${d}`, `${mm}/${dd}`,
      `${mo}월${d}일`, `${m[1]}년${mo}월${d}일`,
    ];
    return variants.some((v) => q.includes(squash(v)));
  }

  // ---------------------------------------------------------------- 근거(evidence) 검증
  // 숫자·날짜 필드는 원문 인용이 페이지에 실제로 있고, 그 인용 안에 값이 들어 있어야 통과.
  const EVIDENCE_REQUIRED = ["max_benefit_amount", "discount_rate_max", "valid_from", "valid_until"];
  const CARD_NUM_FIELDS = ["rate", "flat_amount", "cap", "min_spend", "prev_month_spend", "commitment_spend"];
  const BUNDLE_NUM_FIELDS = ["discount_rate", "flat_amount", "per_item_amount", "cap", "min_total_spend"];

  function getPath(obj, path) {
    return path.split(/[.\[\]]+/).filter(Boolean).reduce((o, k) => (o == null ? undefined : o[k]), obj);
  }
  function setPath(obj, path, value) {
    const ks = path.split(/[.\[\]]+/).filter(Boolean);
    let o = obj;
    for (let i = 0; i < ks.length - 1; i++) { if (o[ks[i]] == null) return; o = o[ks[i]]; }
    o[ks[ks.length - 1]] = value;
  }

  function valueMatchesQuote(field, value, quote) {
    const leaf = field.split(/[.\[\]]+/).filter(Boolean).pop();
    if (leaf === "valid_from" || leaf === "valid_until") return dateAppearsIn(value, quote);
    if (leaf === "rate" || leaf === "discount_rate" || leaf === "discount_rate_max") {
      const pct = leaf === "discount_rate_max" ? value : value * 100;
      return parsePercents(quote).some((p) => Math.abs(p - pct) < 0.01);
    }
    // 금액
    const amounts = parseKrwAmounts(quote);
    return amounts.some((a) => a === value);
  }

  function requiredEvidenceFields(benefit) {
    const f = EVIDENCE_REQUIRED.filter((k) => benefit[k] != null);
    (benefit.card_offers || []).forEach((c, i) => {
      for (const k of CARD_NUM_FIELDS) if (c[k] != null) f.push(`card_offers[${i}].${k}`);
    });
    // 다품목 규칙의 금액·비율도 원문 근거가 있어야 한다 (개수 min_items 는 금액 파서로 확인할 수 없어 제외)
    (benefit.bundle_rules || []).forEach((r, i) => {
      for (const k of BUNDLE_NUM_FIELDS) if (r[k] != null) f.push(`bundle_rules[${i}].${k}`);
    });
    return f;
  }

  // 날짜 인용이 광고 심의필·인증서 유효기간 줄에만 있으면 혜택 기간이 아니다 (11/24: 심의필 2027-09-09 를 종료일로 저장한 사례)
  const LEGAL_DATE_LINE = /심의필|준법감시|인증서/;
  function legalOnlyDate(quote, pageText) {
    const q = squash(quote);
    const lines = normalizeText(pageText || "").split("\n").filter((l) => squash(l).includes(q));
    return lines.length > 0 && lines.every((l) => LEGAL_DATE_LINE.test(l));
  }

  // 날짜가 한 줄 안에 숫자 경계로 들어 있는가 ('12.1' 이 '12.15' 안에서 잡히지 않게)
  function dateInLine(dateStr, line) {
    const m = String(dateStr || "").match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (!m) return false;
    const mo = String(parseInt(m[2], 10)), d = String(parseInt(m[3], 10));
    const q = squash(line);
    const variants = [`${m[1]}-${m[2]}-${m[3]}`, `${m[1]}.${m[2]}.${m[3]}`, `${m[2]}.${m[3]}`, `${mo}.${d}`, `${mo}/${d}`, `${m[2]}/${m[3]}`, `${mo}월${d}일`];
    const isDigit = (ch) => ch >= "0" && ch <= "9";
    return variants.some((v) => {
      for (let i = q.indexOf(v); i >= 0; i = q.indexOf(v, i + 1)) {
        if (!isDigit(q.charAt(i - 1)) && !isDigit(q.charAt(i + v.length))) return true;
      }
      return false;
    });
  }
  // 날짜 근거 다시 보기 (12/02 검증 대기 14건 중 6건): LLM 인용이 원문 그대로가 아니어도 같은 날짜가 원문의 기간 줄(심의필 줄 제외)에
  //  있으면 그 줄로 확인한다. 원문(심의필 줄 제외) 어디에도 없으면 지어낸 날짜라 버린다(dropped: 값 비움 → 종료일 없음 규칙을 따름).
  //  날짜가 원문에 있는데 기간 줄로 확인되지 않으면 null (보수적으로 실패 유지)
  const DATE_FIELD = /(^|\.)valid_(from|until)$/;
  const PERIOD_LINE = /~|까지|기간|부터|년|월/;
  function recheckDate(value, pageText) {
    const lines = normalizeText(pageText || "").split("\n").filter((l) => !LEGAL_DATE_LINE.test(l));
    const line = lines.find((l) => l.length <= 200 && PERIOD_LINE.test(l) && dateInLine(value, l));
    if (line) return { ok: true, why: "page_line", quote: line.trim() };
    if (!lines.some((l) => dateAppearsIn(value, l))) return { ok: null, why: "date_not_in_page", quote: null, dropped: true };
    return null;
  }

  // pageText: 렌더 본문 + XHR 본문 (+ 이미지 페이지면 '[이미지 판독]' 판독문).
  // 이미지에서 읽은 값(source=image)은 따로 받은 판독문(두 번째 읽기)에 같은 인용이 있고 값이 들어 있을 때만 통과 (11/30)
  function verifyEvidence(benefit, pageText) {
    const page = squash(pageText);
    const ev = Array.isArray(benefit.evidence) ? benefit.evidence : [];
    const out = JSON.parse(JSON.stringify(benefit));
    const results = [];
    let imageOnly = false;
    for (const field of requiredEvidenceFields(benefit)) {
      const value = getPath(benefit, field);
      let e = ev.find((x) => x && x.field === field);
      if (!e || !e.quote) {
        const pm = field.match(/^card_offers\[(\d+)\]\.prev_month_spend$/);
        if (pm) {
          const siblingVal = getPath(benefit, `card_offers[${pm[1]}].min_spend`);
          if (siblingVal != null && Number(siblingVal) === Number(value)) {
            const sibEv = ev.find((x) => x && x.field === `card_offers[${pm[1]}].min_spend` && x.quote);
            if (sibEv) e = sibEv;
          }
        }
      }
      let ok = false, why = "no_quote", quote = e ? e.quote : null;
      if (e && e.quote) {
        if (e.source === "image") {
          ok = page.includes(squash(e.quote)) && valueMatchesQuote(field, value, e.quote);
          why = ok ? "image_confirmed" : "image_unconfirmed";
          if (ok) imageOnly = true;
        } else if (!page.includes(squash(e.quote))) {
          why = "quote_not_in_page";
        } else if (/(^|\.)valid_(from|until)$/.test(field) && legalOnlyDate(e.quote, pageText)) {
          why = "legal_notice_date";
        } else if (!valueMatchesQuote(field, value, e.quote)) {
          why = "value_not_in_quote";
        } else {
          ok = true; why = "ok";
        }
      }
      if (!ok && DATE_FIELD.test(field)) {
        const r = recheckDate(value, pageText);
        if (r) { ok = r.ok; why = r.why; quote = r.quote; }
      }
      results.push({ field, value, quote, ok, why });
      if (!ok) setPath(out, field, null);
    }
    const failed = results.filter((r) => r.ok === false).map((r) => r.field);
    return { benefit: out, evidence: results, failed, imageOnly };
  }

  // ---------------------------------------------------------------- 버전 비교/반영 판단
  const MATERIAL_FIELDS = [
    "max_benefit_amount", "discount_rate_max", "conditions", "target_audience", "channels", "purchase_type", "eligible_products", "eligibility",
    "acquisition_type", "required_verification", "stackable_rules", "valid_from", "card_offers", "bundle_rules", "stack",
  ];
  const COSMETIC_FIELDS = ["title", "benefit_summary", "how_to_claim", "trap_warnings", "sub_category", "landing_url"];

  function canon(v) {
    if (Array.isArray(v)) return v.map(canon);
    if (v && typeof v === "object") {
      const o = {};
      for (const k of Object.keys(v).sort()) if (k !== "evidence") o[k] = canon(v[k]);
      return o;
    }
    if (typeof v === "string") return v.replace(/\s+/g, " ").trim();
    return v === undefined ? null : v;
  }
  function same(a, b) { return JSON.stringify(canon(a)) === JSON.stringify(canon(b)); }

  function diffBenefit(prev, next) {
    const changed = [];
    for (const k of [...MATERIAL_FIELDS, ...COSMETIC_FIELDS, "valid_until"]) {
      if (!same(prev ? prev[k] : undefined, next[k])) changed.push({ field: k, before: prev ? prev[k] ?? null : null, after: next[k] ?? null });
    }
    return changed;
  }

  function today(tz) {
    // Asia/Seoul 기준 YYYY-MM-DD
    const d = new Date(Date.now() + 9 * 3600 * 1000);
    return d.toISOString().slice(0, 10);
  }

  // 반영 결정: AUTO(자동 게시) / REVIEW(사람 검토) / UNCHANGED / REJECTED / EXPIRED
  function decide({ isNew, prevPayload, next, trust, verification, blacklistHit, todayStr, warnings, autoApprove }) {
    const t = todayStr || today();
    if (blacklistHit) return { decision: "REJECTED", reason: `블랙리스트: ${blacklistHit.matched}`, diff: [] };
    if (next.valid_until && next.valid_until < t) return { decision: "EXPIRED", reason: `종료일 경과(${next.valid_until})`, diff: [] };
    const diff = isNew ? [] : diffBenefit(prevPayload, next);
    if (!isNew && diff.length === 0) return { decision: "UNCHANGED", reason: null, diff };
    const reasons = [];
    if (isNew) reasons.push("신규 혜택");
    if (trust !== "OFFICIAL") reasons.push(`비공식 출처(${trust})`);
    if (verification && verification.failed.length) reasons.push(`근거 확인 실패: ${verification.failed.join(", ")}`);
    if (verification && verification.imageOnly) reasons.push("이미지에서 읽은 값");
    const material = diff.filter((d) => MATERIAL_FIELDS.includes(d.field)).map((d) => d.field);
    if (material.length) reasons.push(`조건 변경: ${material.join(", ")}`);
    const onlyExtension = diff.length > 0 && diff.every((d) => d.field === "valid_until" || COSMETIC_FIELDS.includes(d.field))
      && (!diff.find((d) => d.field === "valid_until") || (diff.find((d) => d.field === "valid_until").after || "9999") >= (diff.find((d) => d.field === "valid_until").before || "0000"));
    if (reasons.length === 0 && onlyExtension) return { decision: "AUTO", reason: "기간 연장/문구 변경", diff };
    if (warnings && warnings.length) reasons.push("규칙 검사: " + warnings.join(" / "));
    // 자동 승인: 공식 출처 + 숫자 근거 모두 확인 + 이미지 아님 + 규칙 경고 없음 + 종료일 명시 (신규·조건 변경 모두)
    const evOk = verification && verification.failed.length === 0 && !verification.imageOnly && (verification.evidence || []).some((e) => e.ok);
    if (autoApprove === "all") {
      const c = assessConfidence({ payload: next, evidence: (verification && verification.evidence) || [], trust, warnings });
      return { decision: "AUTO", reason: `자동 등록(신뢰도 ${c.level})` + (c.reasons.length ? ": " + c.reasons.join(" · ") : ""), diff };
    }
    if (autoApprove && trust === "OFFICIAL" && evOk && !(warnings && warnings.length) && next.valid_until) {
      return { decision: "AUTO", reason: "자동 승인: " + (reasons.length ? reasons.join(" · ") + " → " : "") + "근거 모두 확인", diff };
    }
    if (reasons.length === 0) reasons.push("변경 감지");
    return { decision: "REVIEW", reason: reasons.join(" · "), diff };
  }

  // ---------------------------------------------------------------- 프로그램 ID
  function slug(s) {
    return String(s || "").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "").slice(0, 40);
  }
  function resolveProgramId(proposed, existingIds, url, idx) {
    if (proposed && existingIds.includes(proposed)) return proposed;
    let base = slug(proposed);
    if (!base || !/^lge?_|^bs_|^gov_|^partner_|^card_|^evt_/.test(base)) {
      const tail = (String(url).match(/(PE\d+|LE\d+|IN\d+|\d{6,})/) || [])[1] || contentHash(url).slice(0, 6);
      base = `lgb_${slug(tail)}_${base || "b" + idx}`.slice(0, 60);
    }
    let id = base, n = 2;
    while (existingIds.includes(id)) id = `${base}_${n++}`;
    return id;
  }

  // ---------------------------------------------------------------- Claude 추출 요청
  const ENUMS = {
    category: ["BUNDLE", "SINGLE", "SUBSCRIPTION", "PAYMENT", "SPECIAL_GOV", "USAGE_REWARD", "PROMOTION"],
    acquisition_type: ["DIRECT_ONLINE", "AUTH_GATED", "OFFLINE_VISIT", "EXTERNAL_PARTNER", "POST_PURCHASE_CLAIM"],
    channels: ["LGE.COM", "BESTSHOP", "DEPARTMENT_STORE", "ECOMMERCE", "WELFARE_MALL", "ALL"],
    purchase_type: ["LUMP_SUM", "INSTALLMENT", "SUBSCRIPTION"],
    target_audience: ["ALL", "NEW_MEMBER", "WEDDING", "MOVING", "MILITARY_GOV", "STUDENT", "EMPLOYEE", "B2B", "WELFARE"],
    card_kind: ["BILLING_DISCOUNT", "INSTANT_DISCOUNT", "CASHBACK", "PREPAID_DISCOUNT", "POINT", "INTEREST_FREE", "INSTALLMENT_DISCOUNT", "SUBSCRIPTION_MONTHLY"],
    issuer: ["SHINHAN", "HYUNDAI", "KB", "LOTTE", "HANA", "WOORI", "NH", "SAMSUNG", "BC", "IBK", "KAKAOPAY", "NAVERPAY", "TOSSPAY", "PAYCO", "OTHER"],
    excludes: ["CHECK_CARD", "CORPORATE", "POINT_FULL_DEDUCT", "GIFT_CARD"],
    // 어떤 가전을 살 때 받을 수 있는 혜택인지 (서비스에서 "이 가전을 사려면" 추천에 쓴다)
    product: ["ALL", "REFRIGERATOR", "KIMCHI_REFRIGERATOR", "WASHER", "DRYER", "STYLER", "SHOE_CARE", "DISHWASHER",
      "COOKING", "WATER_PURIFIER", "AIR_CONDITIONER", "AIR_PURIFIER", "DEHUMIDIFIER", "VACUUM", "TV", "AUDIO",
      "PC_MONITOR", "PROJECTOR", "BEAUTY", "MASSAGE", "PLANT", "FURNITURE", "OTHER"],
    // 중복 적용 판단용 혜택 유형
    stack_type: ["CARD_DISCOUNT", "COUPON", "BUNDLE_DISCOUNT", "POINT", "CASHBACK_EVENT", "GIFT", "MEMBER_PRICE", "OTHER_PROMOTION"],
    // 혜택을 받는 조건 유형 (현황 페이지 열·서비스 안내에 그대로 쓴다)
    condition: ["MIN_PURCHASE_AMOUNT", "PREV_MONTH_SPEND", "MIN_ITEMS", "PRODUCT_COMBINATION", "PAYMENT_METHOD", "PURCHASE_TYPE", "CHANNEL",
      "MEMBERSHIP", "NEW_CUSTOMER", "TARGET_GROUP", "APPLY_REQUIRED", "COUPON_DOWNLOAD", "ACTION_REQUIRED", "DEADLINE",
      "TRADE_IN", "SUBSCRIPTION_TERM", "LIMIT", "OTHER"],
  };
  const nul = (t) => ({ type: [t, "null"] });
  const strArr = (en) => ({ type: "array", items: en ? { type: "string", enum: en } : { type: "string" } });
  function obj(props) {
    return { type: "object", additionalProperties: false, required: Object.keys(props), properties: props };
  }

  function llmSchema() {
    const cardOffer = obj({
      issuer: { type: "string", enum: ENUMS.issuer },
      card_name: nul("string"),
      card_product_id: nul("string"),
      channel: { type: ["string", "null"], enum: ["LGE.COM", "BESTSHOP", "SUBSCRIPTION", null] },
      kind: { type: "string", enum: ENUMS.card_kind },
      rate: { ...nul("number"), description: "비율은 소수(7% = 0.07)" },
      flat_amount: nul("integer"),
      cap: nul("integer"),
      min_spend: nul("integer"),
      prev_month_spend: nul("integer"),
      commitment_spend: nul("integer"),
      commitment_months: nul("integer"),
      months: nul("integer"),
      new_customer_only: { type: "boolean" },
      dormant_months: nul("integer"),
      installment_months: { type: "array", items: { type: "integer" } },
      purchase_types: strArr(ENUMS.purchase_type),
      excludes: strArr(ENUMS.excludes),
      stack_group: nul("string"),
    });
    const benefit = obj({
      program_id: { type: "string", description: "기존 목록과 같은 혜택이면 그 program_id, 새 혜택이면 영문 소문자 slug 제안" },
      is_new_program: { type: "boolean" },
      title: { type: "string" },
      category: { type: "string", enum: ENUMS.category },
      sub_category: { type: "string" },
      acquisition_type: { type: "string", enum: ENUMS.acquisition_type },
      channels: strArr(ENUMS.channels),
      purchase_type: strArr(ENUMS.purchase_type),
      target_audience: strArr(ENUMS.target_audience),
      eligible_products: { ...strArr(ENUMS.product), description: "혜택을 받을 수 있는 가전 종류. 제품 제한이 없으면 ['ALL']" },
      eligible_products_note: { ...nul("string"), description: "대상 제품·모델·제외 제품을 원문 그대로 짧게 (예: '오브제컬렉션 냉장고 2도어 이상'). 없으면 null" },
      eligibility: obj({
        products: {
          type: "array",
          description: "적용 대상 제품을 가전 종류별로 한 항목씩. 제품 제한이 없으면 빈 배열",
          items: obj({
            product: { type: "string", enum: ENUMS.product },
            series: { ...strArr(), description: "시리즈·라인 원문 (예: 오브제컬렉션, 올레드 evo, 트롬 워시타워). 없으면 빈 배열" },
            models: { ...strArr(), description: "모델명·모델코드 원문. 없으면 빈 배열" },
            min_price: { ...nul("integer"), description: "그 제품 가격 조건(원)" },
            note: nul("string"),
          }),
        },
        excluded: { ...strArr(), description: "제외 제품·모델·조건 원문 (예: '리퍼브 제품 제외')" },
        conditions: {
          type: "array",
          description: "혜택을 받는 조건을 유형별로 하나씩. 페이지에 적힌 조건만",
          items: obj({
            type: { type: "string", enum: ENUMS.condition },
            value: { type: "string", description: "사람이 읽는 조건 한 줄 (예: '50만원 이상 결제', '구매 후 30일 이내 응모')" },
            amount: { ...nul("integer"), description: "금액(원)이나 개수 조건이면 그 숫자" },
            quote: { type: "string", description: "근거 원문 30자 이내 그대로" },
          }),
        },
      }),
      benefit_summary: { type: "string" },
      max_benefit_amount: nul("integer"),
      discount_rate_max: nul("number"),
      conditions: { type: "string" },
      required_verification: nul("string"),
      how_to_claim: strArr(),
      stackable_rules: { type: "string" },
      trap_warnings: strArr(),
      landing_url: { type: "string" },
      valid_from: { ...nul("string"), description: "YYYY-MM-DD, 페이지에 없으면 null" },
      valid_until: { ...nul("string"), description: "YYYY-MM-DD, 상시/미기재면 null" },
      coupon_validity_days: nul("integer"),
      card_offers: { type: "array", items: cardOffer },
      bundle_rules: {
        type: "array",
        description: "여러 제품을 함께 살 때의 할인(다품목·결합·패키지). 단계마다 한 항목. 해당 없으면 빈 배열",
        items: obj({
          min_items: { ...nul("integer"), description: "대상 제품 최소 개수 (예: 3품목 이상 → 3)" },
          min_total_spend: { ...nul("integer"), description: "대상 제품 합계 최소 금액(원)" },
          required_products: { ...strArr(ENUMS.product), description: "반드시 포함해야 하는 가전 종류. 대상 제품 아무거나면 빈 배열" },
          discount_rate: { ...nul("number"), description: "비율은 소수 (5% = 0.05)" },
          flat_amount: nul("integer"),
          per_item_amount: { ...nul("integer"), description: "제품 1개당 금액" },
          cap: nul("integer"),
          stack_group: nul("string"),
        }),
      },
      stack: obj({
        stack_group: nul("string"), exclusive_with: strArr(), stackable_with: strArr(),
        exclusive_types: { ...strArr(ENUMS.stack_type), description: "페이지에 '중복 불가'로 적힌 혜택 유형" },
        stackable_types: { ...strArr(ENUMS.stack_type), description: "페이지에 '중복 가능·함께 적용'으로 적힌 혜택 유형" },
        note: { ...nul("string"), description: "중복 적용 안내 원문 30자 이내" },
      }),
      evidence: {
        type: "array",
        items: obj({
          field: { type: "string", description: "예: max_benefit_amount, valid_until, card_offers[0].rate" },
          quote: { type: "string", description: "페이지 원문을 그대로 30자 이내로 복사" },
          source: { type: "string", enum: ["text", "image"] },
        }),
      },
    });
    // 출력은 필드 순서대로 생성된다: 먼저 페이지의 혜택 단위를 전부 나열하게 해서 긴 페이지에서 뒤쪽 혜택이 빠지는 것을 막는다
    return obj({
      page_status: { type: "string", enum: ["ACTIVE", "ENDED", "NOT_A_BENEFIT_PAGE"] },
      benefit_units_seen: {
        type: "array",
        items: { type: "string" },
        description: "benefits 를 쓰기 전에, 페이지(숨은 탭 포함)에서 조건이 적힌 혜택 단위를 위에서부터 모두 나열. 카드 상품은 '채널 · 카드명' 형식. benefits 는 이 목록의 항목마다 하나씩 만든다.",
      },
      benefits: { type: "array", items: benefit },
    });
  }

  const SYSTEM_PROMPT = [
    "너는 LG전자 가전 할인 혜택 페이지에서 사실만 뽑아내는 추출기다.",
    "규칙:",
    "1. 페이지(텍스트·이미지)에 적힌 것만 쓴다. 없는 값은 null 또는 빈 배열. 추정·계산·일반 상식으로 채우지 않는다.",
    "2. 숫자 필드(max_benefit_amount, discount_rate_max, valid_from, valid_until, card_offers의 rate/flat_amount/cap/min_spend/prev_month_spend/commitment_spend, bundle_rules의 discount_rate/flat_amount/per_item_amount/cap/min_total_spend)마다 evidence에 근거 원문을 글자 그대로 30자 이내로 넣는다. 이미지에서 읽었으면 source=image. 값을 채운 숫자 필드는 하나도 빠짐없이 evidence 가 있어야 하며, evidence 가 없는 값은 저장할 때 지워진다. 표에서 읽은 값은 그 행의 원문(예: '30만원 이상 | 13,000원')을 인용한다.",
    "3. 금액은 원 단위 정수(100만 원 = 1000000), 비율은 card_offers.rate 만 소수(7% = 0.07), discount_rate_max 는 퍼센트 숫자(7% = 7).",
    "4. 카드사·간편결제 혜택은 각각 card_offers 항목으로 분리한다. 신규 발급/직전 N개월 무실적 조건은 new_customer_only/dormant_months, 체크·법인카드 제외는 excludes, 서로 택1인 혜택은 같은 stack_group.",
    "4-0. 먼저 benefit_units_seen 에 페이지의 혜택 단위를 빠짐없이 나열하고, benefits 는 그 목록과 같은 개수·순서로 만든다.",
    "4-1. 한 페이지에 카드 상품(제휴카드)이 여러 개 있으면 하나도 빠뜨리지 말고 카드 상품마다 benefit 을 하나씩 만든다. title 은 '채널 + 카드명'(예: '구독 · LG전자 현대카드 M Edition3'). 그 카드의 결제일 할인·캐시백·선할인(플러스 서비스)·무이자·구독료 월 할인은 그 benefit 의 card_offers 로 나눈다.",
    "4-2. 카드사별 무이자 할부처럼 카드사 여러 곳이 표 하나에 나열된 혜택은 benefit 하나로 두고 카드사마다 card_offers 항목을 만든다.",
    "4-3. card_offers.channel 은 'LGE.COM', 'BESTSHOP', 'SUBSCRIPTION' 중 하나. '[숨은 탭: …]' 아래 글은 화면에서 탭을 눌러야 보이는 내용이며 그 탭 이름으로 채널을 정한다(구독 → SUBSCRIPTION, 베스트샵 → BESTSHOP, 그 밖 → LGE.COM). 같은 카드가 여러 채널에 있으면 채널별로 따로 쓴다.",
    "4-3-1. '500/800/1,200만원 이상 결제 시 18/32/54만원'처럼 금액대별 단계가 있으면 단계마다 card_offers 항목을 따로 만든다(각각 min_spend 와 flat_amount, 같은 stack_group).",
    "4-3-2. 다품목·결합·패키지 할인('2개 이상 5%, 3개 이상 10%', '가전 1개 + 가구 1개 결합 시 2~10%')은 단계마다 bundle_rules 항목으로 쓴다. 대상 가전은 eligible_products, 꼭 포함해야 하는 종류는 required_products. 비율 범위만 있으면(2~10%) 가장 낮은 단계와 가장 높은 단계를 조건과 함께 따로 쓴다.",
    "4-3-3. 카드사·간편결제의 금액대별 캐시백·할인은 bundle_rules 가 아니라 card_offers 에 쓴다. bundle_rules 는 제품을 여러 개 함께 살 때 판매처가 주는 할인만.",
    "4-4. 연회비는 conditions 에 원문대로 적는다. '[이미지 대체텍스트]' 의 카드 이름만으로는 혜택을 만들지 않는다(본문에 조건이 있을 때만).",
    "4-5. eligible_products 는 페이지에 적힌 대상 가전만 고른다(냉장고 → REFRIGERATOR, 김치냉장고 → KIMCHI_REFRIGERATOR, 세탁기·워시타워 → WASHER(+DRYER), 오븐·전자레인지·전기레인지·식기 관련 조리기기 → COOKING, 노트북·모니터 → PC_MONITOR, 안마의자 → MASSAGE, 틔운 → PLANT). 카드·결제 혜택처럼 제품 제한이 없으면 ['ALL'].",
    "4-6. eligibility 에 '어떤 제품이' '어떤 조건에서' 받는지 구조로 쓴다. products: 대상 가전 종류마다 한 항목(시리즈·모델명은 원문 그대로, 가격 조건은 min_price). excluded: 제외 제품·모델. conditions: 받는 조건을 유형별로 하나씩 — 이번 구매 금액 조건(MIN_PURCHASE_AMOUNT), 카드 전월 이용실적(PREV_MONTH_SPEND — 구매 금액과 다르다), 최소 수량(MIN_ITEMS), 함께 구매(PRODUCT_COMBINATION), 결제수단·카드(PAYMENT_METHOD), 일시불·할부·구독(PURCHASE_TYPE), 구매처(CHANNEL), 회원 가입·등급(MEMBERSHIP), 신규·첫 구매(NEW_CUSTOMER), 임직원·군인·신혼 등 자격(TARGET_GROUP), 응모·신청(APPLY_REQUIRED), 쿠폰 다운로드(COUPON_DOWNLOAD), 리뷰 작성 등 행동(ACTION_REQUIRED), 신청·지급 기한(DEADLINE), 보상판매·반납(TRADE_IN), 구독 기간(SUBSCRIPTION_TERM), 1인 1회 등 횟수 제한(LIMIT). 각 조건에 원문 quote 를 붙인다.",
    "4-7. 중복 적용 안내('카드 청구할인과 중복 불가', '다른 쿠폰과 중복 적용 가능' 등)가 있으면 stack.exclusive_types / stack.stackable_types 에 유형(CARD_DISCOUNT, COUPON, BUNDLE_DISCOUNT, POINT, CASHBACK_EVENT, GIFT, MEMBER_PRICE, OTHER_PROMOTION)으로, 원문은 stack.note 에. 안내가 없으면 둘 다 빈 배열(추측 금지).",
    "4-8. '최대 N원', '최대 N%', '~까지' 는 확정 값이 아니다. 결제 금액별 단계가 적혀 있으면 단계마다 card_offers 항목(min_spend + flat_amount/rate)을 만들고, 단계가 없으면 그 값은 card_offers.cap 에만 넣고 flat_amount·rate 는 null.",
    "4-9. '혜택 확인해보세요', '자세히 보기' 같은 홍보 문구만 있고 조건이 적혀 있지 않으면 조건을 지어내지 말고 conditions 에 '상세 조건은 별도 페이지' 라고 쓰고, landing_url 에 그 상세 페이지 링크(있으면)를 넣는다.",
    "4-10. 기간: 그 혜택 구간(제목 아래·그 혜택의 유의사항)에 적힌 행사·이벤트·프로모션 기간('행사 기간 내 (2026.11.1(일) ~ 11.30(월))', '11.1(일) ~ 11.30(월) 기간 내 구매')으로 valid_from/valid_until 을 채우고 그 문구를 evidence 로 인용한다. 기획전 제목 바로 아래 기간(예: '11.1 - 11.30')은 그 기획전에 실린 혜택의 기간이다. 연도가 없으면 같은 페이지에 적힌 연도를 쓴다. 기간이 아닌 것: 쿠폰 사용기한·발급일로부터 N일, 포인트·캐시백 지급일, 배송·설치 완료 기한, 카드 광고 심의필·인증서 유효기간, 페이지 아래 '최근 인기있는 혜택/이벤트' 목록의 다른 행사 기간. 기간이 정말 없으면 null(상시).",
    "4-11. 제목에 '[숨은 탭]'·'(숨은 탭)' 표기는 절대 복사하지 않는다. 기획전 공통 행사기간(valid_from/valid_until), 다품목 구간별 할인(bundle_rules: min_items, flat_amount/per_item_amount/discount_rate), 다품목 캐시백 필수 결제 카드사도 빠짐없이 뽑는다.",
    "5. 기존 혜택 목록에 같은 혜택이 있으면 그 program_id 를 그대로 쓰고 is_new_program=false.",
    "6. 페이지가 '종료된 기획전/이벤트'면 page_status=ENDED. 혜택 정보가 없는 페이지면 NOT_A_BENEFIT_PAGE.",
    "7. 함정(중복 불가, 포인트 전액 차감 시 카드할인 미적용, 실적 미달 시 청구 등)은 trap_warnings 에 사용자 관점 문장으로.",
    "8. landing_url 은 사용자가 혜택을 실제로 받는 페이지. 모르면 이 페이지 URL.",
  ].join("\n");

  // LLM 제공자: "openai"(Responses API) 또는 "anthropic"(Messages API). 모델은 비워 두면 제공자 기본값.
  const DEFAULT_MODELS = { openai: "gpt-5.4-nano", anthropic: "claude-opus-5-5" };
  function normalizeProvider(p) {
    return String(p || "").toLowerCase() === "anthropic" ? "anthropic" : "openai";
  }
  function resolveModel(provider, model) {
    const m = String(model || "").trim();
    // 제공자를 바꿨는데 .env 에 다른 제공자 모델명이 남아 있으면 기본값으로
    if (!m || (provider === "openai" && /^claude/i.test(m)) || (provider === "anthropic" && !/^claude/i.test(m))) {
      return DEFAULT_MODELS[provider];
    }
    return m;
  }

  function buildLlmRequest({ url, text, existing, shots, model, maxChars, cardProducts, provider, reasoning }) {
    const prov = normalizeProvider(provider);
    const limit = maxChars || 180000;
    const truncated = text.length > limit;
    const pageText = truncated ? text.slice(0, limit) : text;
    const existingList = (existing || []).map((e) => ({ program_id: e.program_id, title: e.title }));
    const userText = `오늘(Asia/Seoul): ${today()}\n페이지 URL: ${url}\n기존 혜택 목록: ${JSON.stringify(existingList)}\n` +
      `알려진 카드 상품(card_product_id 로 사용, 해당 없으면 null): ${JSON.stringify((cardProducts || []).map((c) => ({ id: c.id, issuer: c.issuer, name: c.name })))}\n\n` +
      `<page_text>\n${pageText}\n</page_text>` +
      // 이미지 페이지: 혜택 내용이 첨부 이미지에만 있다 (11/30 실제: 이 안내가 없으면 page_text 만 보고 NOT_A_BENEFIT_PAGE).
      // 추출 지시(SYSTEM_PROMPT)가 아니라 여기에 붙여 지시 버전(EXTRACT_VERSION)이 바뀌지 않게 한다
      ((shots || []).length ? "\n\n이 페이지의 혜택 내용은 글이 아니라 첨부 이미지에 있다. 첨부 이미지를 위에서 아래로 끝까지 읽고 혜택을 뽑아라. " +
        "이미지에서 읽은 값의 evidence 는 source=image, quote 는 이미지에 적힌 글자 그대로(30자 이내)." : "");
    const useModel = resolveModel(prov, model);

    if (prov === "openai") {
      // Responses API + strict JSON schema (text.format)
      const content = [];
      // 이미지 글자를 읽어야 하므로 고해상도 (low 는 512px 로 줄여 긴 배너 글자를 못 읽음 — 11/30)
      for (const s of shots || []) content.push({ type: "input_image", image_url: "data:image/jpeg;base64," + s, detail: "high" });
      content.push({ type: "input_text", text: userText });
      return {
        truncated,
        provider: prov,
        body: {
          model: useModel,
          instructions: SYSTEM_PROMPT,
          input: [{ role: "user", content }],
          text: { format: { type: "json_schema", name: "lg_benefits", strict: true, schema: llmSchema() } },
          ...(reasoning ? { reasoning: { effort: reasoning } } : {}),
          max_output_tokens: 16000,
        },
      };
    }

    const content = [];
    for (const s of shots || []) content.push({ type: "image", source: { type: "base64", media_type: "image/jpeg", data: s } });
    content.push({ type: "text", text: userText });
    return {
      truncated,
      provider: prov,
      body: {
        model: useModel,
        max_tokens: 32000,
        system: SYSTEM_PROMPT,
        fallbacks: "default",
        output_config: { effort: "low", format: { type: "json_schema", schema: llmSchema() } },
        messages: [{ role: "user", content }],
      },
    };
  }

  // OpenAI Responses API 응답: output[] 중 type=message 의 content[] 에서 output_text / refusal 을 찾는다.
  function parseOpenAiResponse(resp) {
    if (resp.status === "incomplete") {
      const reason = resp.incomplete_details && resp.incomplete_details.reason;
      return { ok: false, error: reason === "max_output_tokens" ? "max_output_tokens (페이지가 너무 큼)" : "incomplete: " + reason };
    }
    if (resp.status && resp.status !== "completed") return { ok: false, error: "status " + resp.status };
    const parts = (resp.output || []).filter((o) => o && o.type === "message").flatMap((o) => o.content || []);
    const refusal = parts.find((c) => c.type === "refusal");
    if (refusal) return { ok: false, error: "refusal: " + String(refusal.refusal || "").slice(0, 200) };
    const textPart = parts.find((c) => c.type === "output_text");
    if (!textPart) return { ok: false, error: "no output_text" };
    try {
      return { ok: true, data: JSON.parse(textPart.text), model: resp.model, usage: resp.usage };
    } catch (e) {
      return { ok: false, error: "invalid JSON: " + e.message };
    }
  }

  function parseLlmResponse(raw) {
    // n8n HTTP 노드(neverError)는 4xx/5xx 응답 본문을 { data: "<JSON 문자열>" } 로 넘긴다 → 풀어서 읽는다
    let resp = raw;
    if (raw && typeof raw.data === "string" && Object.keys(raw).length === 1) {
      try { resp = JSON.parse(raw.data); } catch (e) { return { ok: false, error: "HTTP 응답: " + raw.data.slice(0, 300) }; }
    }
    if (!resp || resp.error) return { ok: false, error: resp && resp.error ? JSON.stringify(resp.error).slice(0, 500) : "empty response" };
    if (Array.isArray(resp.output) || resp.object === "response") return parseOpenAiResponse(resp);
    if (resp.stop_reason === "refusal") return { ok: false, error: "refusal" };
    if (resp.stop_reason === "max_tokens") return { ok: false, error: "max_tokens (페이지가 너무 큼)" };
    const textBlock = (resp.content || []).find((b) => b.type === "text");
    if (!textBlock) return { ok: false, error: "no text block" };
    try {
      return { ok: true, data: JSON.parse(textBlock.text), model: resp.model, usage: resp.usage };
    } catch (e) {
      return { ok: false, error: "invalid JSON: " + e.message };
    }
  }

  // ---------------------------------------------------------------- 이미지 판독 (두 번째 읽기, 11/30)
  // 이미지 페이지는 추출과 따로 이미지 글자를 그대로 옮겨 적게 한다. 추출이 낸 이미지 근거 인용은 이 판독문에 있어야 통과한다.
  const OCR_PROMPT = "이미지 속 글자를 보이는 그대로 한 줄씩 옮겨 적어라. 숫자·기호·단위는 이미지 표기 그대로 쓴다. " +
    "요약·해석·번역·설명을 하지 말고, 읽을 수 없는 글자는 건너뛴다. 이미지에 없는 내용은 절대 쓰지 않는다.";
  function buildOcrRequest({ shots, model }) {
    const content = (shots || []).map((s) => ({ type: "input_image", image_url: "data:image/jpeg;base64," + s, detail: "high" }));
    return { model: resolveModel("openai", model), instructions: OCR_PROMPT, input: [{ role: "user", content }], max_output_tokens: 6000 };
  }
  function parseOcrResponse(raw) {
    let resp = raw;
    if (raw && typeof raw.data === "string" && Object.keys(raw).length === 1) {
      try { resp = JSON.parse(raw.data); } catch (e) { return { ok: false, error: "HTTP 응답: " + raw.data.slice(0, 300) }; }
    }
    if (!resp || resp.error) return { ok: false, error: resp && resp.error ? JSON.stringify(resp.error).slice(0, 300) : "empty response", usage: resp && resp.usage };
    const parts = (resp.output || []).filter((o) => o && o.type === "message").flatMap((o) => o.content || []);
    const textPart = parts.find((c) => c.type === "output_text");
    if (!textPart) return { ok: false, error: "no output_text", usage: resp.usage };
    return { ok: true, text: String(textPart.text || "").trim(), usage: resp.usage };
  }
  // 큰 본문 이미지 주소 목록 → 해시 (이미지가 바뀌면 다시 읽는다)
  const imagesHash = (images) => ((images || []).length ? contentHash([...images].sort().join("\n")) : null);

  // 받는 조건의 원문 인용이 페이지에 있는지 표시만 한다 (조건은 지우지 않는다: 조건이 빠지면 혜택이 과대평가되므로)
  function checkConditionQuotes(elig, pageText) {
    if (!elig) return { products: [], excluded: [], conditions: [] };
    const page = squash(pageText || "");
    const matchQuote = (q) => {
      if (!q) return false;
      if (page.includes(squash(q))) return true;
      if (!/…|\.{3,}/.test(q)) return false;
      const parts = String(q).split(/…|\.{3,}/).map((s) => squash(s)).filter((s) => s.length >= 4);
      return parts.length > 0 && parts.every((p) => page.includes(p));
    };
    return {
      products: elig.products || [],
      excluded: elig.excluded || [],
      conditions: (elig.conditions || []).map((c) => ({ ...c, quote_ok: matchQuote(c && c.quote) })),
    };
  }

  // 제목 앞부분('구독 · …', '베스트샵 · …', 'LGE.COM · …')으로 카드 혜택 채널을 정한다.
  // 프롬프트가 제목을 '채널 · 카드명' 으로 쓰게 하므로, 모델이 card_offers.channel 을 잘못 써도 제목 기준으로 맞춘다.
  function channelFromTitle(title) {
    const t = String(title || "").trim();
    if (/^구독\s*[·|\-:]/.test(t)) return "SUBSCRIPTION";
    if (/^베스트샵\s*[·|\-:]/.test(t)) return "BESTSHOP";
    if (/^LGE\.COM\s*[·|\-:]/i.test(t)) return "LGE.COM";
    return null;
  }

  // 추출 결과 1건 → 저장 항목
  function buildItem({ benefit: rawBenefit, idx, url, pageText, trust, existing, blacklist, nowIso, todayStr, autoApprove, pageProducts }) {
    const benefit = fixCategory(fixMaxOnlyOffers(normalizeEligibility(rawBenefit, pageProducts)));
    const existingIds = (existing || []).map((e) => e.program_id);
    const programId = resolveProgramId(benefit.program_id, existingIds, url, idx);
    const isNew = !existingIds.includes(programId);
    const prev = (existing || []).find((e) => e.program_id === programId);
    const verification = verifyEvidence(benefit, pageText);
    const b = verification.benefit;
    b.title = sanitizeBenefitTitle(b.title);
    const titleChannel = channelFromTitle(b.title);
    if (titleChannel && Array.isArray(b.card_offers)) b.card_offers = b.card_offers.map((o) => ({ ...o, channel: titleChannel }));
    const blacklistHit = checkBlacklist([b.title, b.benefit_summary, b.conditions].join("\n"), blacklist);
    const payload = {
      id: programId,
      category: b.category,
      sub_category: b.sub_category,
      title: b.title,
      acquisition_type: b.acquisition_type,
      crawlability: "AUTO_DYNAMIC_JS",
      channels: b.channels,
      purchase_type: b.purchase_type,
      target_audience: b.target_audience,
      eligible_products: b.eligible_products,
      eligible_products_note: b.eligible_products_note,
      eligibility: checkConditionQuotes(b.eligibility, pageText),
      normalize_fixes: benefit.normalize_fixes || [],
      benefit_summary: b.benefit_summary,
      max_benefit_amount: b.max_benefit_amount,
      discount_rate_max: b.discount_rate_max,
      conditions: b.conditions,
      required_verification: b.required_verification,
      how_to_claim: b.how_to_claim,
      stackable_rules: b.stackable_rules,
      trap_warnings: b.trap_warnings,
      landing_url: /^https?:\/\//.test(b.landing_url || "") ? b.landing_url : url,
      source_url: url,
      valid_from: b.valid_from,
      valid_until: b.valid_until,
      coupon_validity_days: b.coupon_validity_days,
      card_offers: b.card_offers,
      bundle_rules: b.bundle_rules || [],
      stack: b.stack,
      last_verified_at: nowIso,
    };
    // 값 일부를 이미지에서 읽어 판독문으로 확인함 → 받는 쪽에 '이미지 판독' 으로 알린다 (11/30)
    if (verification.imageOnly) payload.image_read = true;
    const warnings = lintBenefit(b);
    payload.lint_warnings = warnings;
    const conf = assessConfidence({ payload, evidence: verification.evidence, trust, warnings });
    payload.confidence = conf.level;
    payload.confidence_reasons = conf.reasons;
    const d = decide({ isNew, prevPayload: prev && prev.payload, next: payload, trust, verification, blacklistHit, todayStr, warnings, autoApprove });
    payload.status = { AUTO: "ACTIVE", REVIEW: "NEEDS_REVIEW", REJECTED: "REJECTED", EXPIRED: "EXPIRED", UNCHANGED: prev && prev.status }[d.decision] || "NEEDS_REVIEW";
    return {
      program_id: programId,
      decision: d.decision,
      reason: d.reason,
      diff: d.diff,
      title: b.title,
      category: b.category,
      acquisition_type: b.acquisition_type,
      valid_from: b.valid_from,
      valid_until: b.valid_until,
      payload,
      rules: { card_offers: b.card_offers || [], bundle_rules: b.bundle_rules || [], stack: b.stack || null },
      evidence: verification.evidence,
    };
  }

  // ---------------------------------------------------------------- 기획전 상품 목록 (LLM 없이 규칙으로)
  // LGE.COM 기획전이 불러오는 apiv2 .../model/retrieveMultipleModelInfo 응답: 모델마다 가격·쿠폰·다품목 할인·카드 할인·최대 혜택가
  const num = (v) => (v == null || v === "" || isNaN(Number(v)) ? null : Math.round(Number(v)));
  function productFromCategory(m) {
    for (const t of [m.subCategoryName, m.modelDisplayName, m.categoryName, m.superCategoryName]) {
      const p = normalizeProduct(t);
      if (p) return p;
    }
    return "OTHER";
  }
  function parseModelInfo(xhr) {
    const out = new Map();
    for (const x of xhr || []) {
      if (!x || !/retrieveMultipleModelInfo|model\/retrieve/i.test(String(x.url || ""))) continue;
      let j;
      try { j = typeof x.body === "string" ? JSON.parse(x.body) : x.body; } catch (e) { continue; }
      const list = Array.isArray(j && j.data) ? j.data : [];
      for (const m of list) {
        const code = m && (m.modelName || m.salesModelCode);
        if (!code) continue;
        const pi = m.priceInfo || {};
        const bi = m.benefitInfo || {};
        out.set(code, {
          model_code: code,
          display_name: m.modelDisplayName || null,
          category: m.categoryName || null,
          sub_category: m.subCategoryName || null,
          product: productFromCategory(m),
          model_status: m.modelStatusCode || null,
          original_price: num(pi.obsOriginalPrice),
          selling_price: num(pi.obsSellingPrice),
          coupon_amount: num(pi.couponPrice),
          bundle_discount_amount: num(pi.bundleDiscountAmount),
          card_name: bi.cardNm || null,
          card_rate: bi.dcRate != null ? Number(bi.dcRate) : null,
          card_discount_amount: num(bi.payDcAmt),
          last_benefit_price: num(pi.lastBenefitPrc),
          flags: { combo: m.cmbnDcFlag === "Y", coupon: m.couponFlag === "Y", gift: m.giftFlag === "Y", point: m.pointFlag === "Y",
            lgecom_only: m.lgecomOnlyFlag === "Y", high_efficiency: m.highEfficiencyFlag === "Y", url: m.modelUrlPath || null },
        });
      }
    }
    return [...out.values()];
  }

  // 화면 상품 카드(렌더 스크립트의 productCards) → 상품 행. 상품 목록 응답이 있으면 그쪽이 우선이고, 없는 모델만 보탠다.
  const CATEGORY_PATH = {
    refrigerators: "REFRIGERATOR", "convertible-refrigerators": "REFRIGERATOR", winecellar: "REFRIGERATOR",
    "kimchi-refrigerators": "KIMCHI_REFRIGERATOR", washers: "WASHER", "washing-machines": "WASHER", "washing_machines": "WASHER",
    "all-in-one-laundry": "WASHER", "wash-combo": "WASHER", dryers: "DRYER", stylers: "STYLER", "lg-styler": "STYLER",
    "shoe-care": "SHOE_CARE", dishwashers: "DISHWASHER", "water-purifiers": "WATER_PURIFIER",
    "air-conditioners": "AIR_CONDITIONER", "air-purifiers": "AIR_PURIFIER", "air-purifier": "AIR_PURIFIER",
    "humidifying-air-purifier": "AIR_PURIFIER", dehumidifiers: "DEHUMIDIFIER",
    vacuums: "VACUUM", "vacuum-cleaners": "VACUUM", tvs: "TV", "oled-tvs": "TV", "stan-by-me": "TV", soundbars: "AUDIO", "home-audio": "AUDIO",
    notebooks: "PC_MONITOR", notebook: "PC_MONITOR", monitors: "PC_MONITOR", projectors: "PROJECTOR", "beauty-devices": "BEAUTY", "massage-chairs": "MASSAGE",
    "plant-cultivators": "PLANT", "electric-ranges": "COOKING", "microwaves-and-ovens": "COOKING", ovens: "COOKING",
  };
  function parseProductCards(cards, known) {
    const have = new Set((known || []).map((x) => String(x.model_code).toUpperCase()));
    const out = [];
    for (const c of cards || []) {
      const code = String(c.model_code || "").toUpperCase();
      if (!code || have.has(code)) continue;
      have.add(code);
      let slug = String(c.category_path || "").toLowerCase();
      if ((!slug || slug === "care-solutions") && c.url) {
        const m = String(c.url).match(/\/care-solutions\/([^/?#]+)/i);
        if (m) slug = m[1].toLowerCase();
      }
      const product = CATEGORY_PATH[slug] || normalizeProduct(c.name) || "OTHER";
      out.push({ model_code: code, display_name: c.name || null, category: c.category_path || null, sub_category: null, product,
        model_status: null, original_price: null, selling_price: null, coupon_amount: null, bundle_discount_amount: null,
        card_name: null, card_rate: null, card_discount_amount: null, last_benefit_price: null, flags: { source: "card", url: c.url || null, ...(c.flags || {}) } });
    }
    return out;
  }
  // 상품 탭마다 따로 불러온 목록(렌더 스크립트의 tabProducts, 다품목 혜택관 12/03) → 상품 행. 분류 영문 이름은 밑줄 표기(vacuum_cleaners)
  function parseTabProducts(list, known) {
    const have = new Set((known || []).map((x) => String(x.model_code).toUpperCase()));
    const out = [];
    for (const m of list || []) {
      const code = String((m && m.model_code) || "").toUpperCase();
      if (!code || have.has(code)) continue;
      have.add(code);
      const slug = String(m.category_eng || "").toLowerCase().replace(/_/g, "-");
      const product = CATEGORY_PATH[slug] || productFromCategory({ subCategoryName: m.sub_category, modelDisplayName: m.name, categoryName: m.category });
      out.push({ model_code: code, display_name: m.name || null, category: m.category || null, sub_category: m.sub_category || null, product,
        model_status: m.status || null, original_price: num(String(m.original_price == null ? "" : m.original_price).replace(/,/g, "")),
        selling_price: num(m.selling_price), coupon_amount: null, bundle_discount_amount: null,
        card_name: null, card_rate: null, card_discount_amount: null, last_benefit_price: null, flags: { source: "tab", tab: m.tab || null, url: m.url || null } });
    }
    return out;
  }

  // ---- 엄격 검증 (검증된 것만 고객에게 노출)
  // 대상 제품 확정: 페이지 원문·상품 데이터에 근거가 있을 때만. 단어 추정·'제한 문구 없음' 은 확정이 아니다.
  const EXHIBITION_URL = /exhibitions\/(detail|multiple-products)|exhibition\/detail|\/event\/detail/i;
  // '전' 앞에 한글이 붙으면('가전제품'·'충전 모델') 전체 대상 문구가 아니다 (12/02)
  const ALL_PRODUCTS_WORDS = /(?<![가-힣])전\s*(제품|품목|상품|모델)|모든\s*(제품|품목|상품|모델)|전체\s*(제품|품목|상품|모델)|품목\s*제한\s*없/;
  function confirmTargets(payload, pageProducts, url, opts) {
    const p = payload || {};
    const list = (pageProducts || []).filter((x) => !url || !x.url || x.url === url);
    const onPage = new Set(list.map((x) => String(x.model_code).toUpperCase()));
    const titleProds = [...productsInText([p.title, p.benefit_summary].filter(Boolean).join(" ")).keys()].filter((c) => c && c !== "ALL" && c !== "OTHER");
    // ① 페이지 '대상 제품' 안내 칸
    if ((p.target_text || []).length) {
      const hit = matchTargetModels({ families: p.target_families || [], models: p.target_models || [], products: [] }, list);
      if (hit.length) return { status: "confirmed", basis: "안내 칸 + 상품 목록", models: hit.map((x) => x.model_code), products: [...new Set(hit.map((x) => x.product))] };
      if ((p.target_products || []).length) return { status: "confirmed", basis: "안내 칸 원문", models: p.target_models || [], products: p.target_products };
      // 안내 칸 첫 줄(제목 바로 아래 값)이 '구독 가능한 전 모델 대상' 처럼 전체 대상이면 그 문구가 근거 (뒷줄의 유의사항은 보지 않음)
      if (ALL_PRODUCTS_WORDS.test(String(p.target_text[0] || ""))) {
        if (titleProds.length) {
          const hitTitle = list.filter((x) => titleProds.includes(x.product));
          return { status: "confirmed", basis: "안내 칸 + 제목 명시 품목", models: hitTitle.map((x) => x.model_code), products: titleProds };
        }
        return { status: "confirmed", basis: "안내 칸 '전 모델' 문구", models: [], products: ["ALL"] };
      }
    }
    // ② 추출된 대상 모델이 페이지 상품 목록에 실제로 있음
    const extracted = ((p.eligibility && p.eligibility.products) || []).flatMap((x) => x.models || []).map((m) => String(m).toUpperCase());
    const found = extracted.filter((m) => onPage.has(m));
    if (found.length) return { status: "confirmed", basis: "추출 모델이 페이지 상품에 있음", models: found, products: [...new Set(list.filter((x) => found.includes(String(x.model_code).toUpperCase())).map((x) => x.product))] };
    // ③ 기획전에 실린 혜택은 그 기획전 상품. 비결제 혜택 제목/품목에 구체 가전명이 있으면 해당 가전으로 좁혀 유기적으로 연결한다.
    //    결제(카드·간편결제) 혜택 및 전 품목 공통 쿠폰은 그 기획전 상품 전체로 확정한다 (사이트 전체로 넓히지 않는다 = 추측 금지)
    const isPayment = p.category === "PAYMENT" || ((p.card_offers || []).length > 0);
    if (list.length && EXHIBITION_URL.test(String(url || ""))) {
      if (!isPayment) {
        const eligProds = ((p.eligibility && p.eligibility.products) || []).map((x) => x && x.product).filter(Boolean);
        const rawElig = (p.eligible_products || []).filter((x) => x && x !== "ALL" && x !== "OTHER");
        // LLM 이 넣은 품목은 이 혜택 자체 문구(제목·요약·확인된 인용)에 그 품목 단어가 있을 때만 좁히는 근거 (12/03 다품목 혜택관:
        //  상품 탭이 TV 부터 보여 쿠폰·캐시백 9건 모두 TV 로 좁혀짐 — 원문은 '모든 혜택은 본 기획전 페이지에 노출된 행사 모델에 한하여 적용')
        const ownText = [p.title, p.benefit_summary,
          ...((p.eligibility && p.eligibility.conditions) || []).filter((c) => c && c.quote_ok).map((c) => c.quote),
          ...((opts && opts.evidence) || []).filter((e) => e && e.ok === true).map((e) => e.quote)].filter(Boolean).join(" ");
        const ownProds = productsInText(ownText);
        const explicitCodes = [...new Set([...titleProds, ...[...eligProds, ...rawElig].filter((c) => ownProds.has(c))])].filter((c) => c && c !== "ALL" && c !== "OTHER");
        if (explicitCodes.length) {
          const narrowed = list.filter((x) => explicitCodes.includes(x.product));
          if (narrowed.length && narrowed.length < list.length) {
            return { status: "confirmed", basis: "기획전 해당 품목 상품 목록", models: narrowed.map((x) => x.model_code), products: [...new Set(narrowed.map((x) => x.product))] };
          }
        }
      }
      return { status: "confirmed", basis: isPayment ? "기획전 상품 목록(결제 혜택)" : "기획전 상품 목록", models: list.map((x) => x.model_code), products: [...new Set(list.map((x) => x.product))] };
    }
    // ④ 원문(확인된 인용)에 '전 제품' 문구. 제휴사 혜택(EXTERNAL_PARTNER)의 '전상품'은 제휴사 상품이라 LG 대상 근거가 아니다
    if (p.acquisition_type === "EXTERNAL_PARTNER") return { status: "unconfirmed", basis: null, models: [], products: [] };
    const quotes = ((p.eligibility && p.eligibility.conditions) || []).filter((c) => c && c.quote_ok).map((c) => c.quote + " " + c.value);
    if (quotes.some((q) => ALL_PRODUCTS_WORDS.test(q))) {
      return { status: "confirmed", basis: "원문 '전 제품' 문구", models: [], products: titleProds.length ? titleProds : ["ALL"] };
    }
    // ⑤ 상품 목록이 없는 페이지(베스트샵 이벤트·카드·구독 안내, 12/02 대상 미확인 36건): 이 혜택의 확인된 근거 문장 앞뒤 몇 줄 안에
    //    LLM 이 읽은 품목·시리즈 이름이 있으면 그 품목으로, '전 제품' 문구가 있으면 전체로 확정한다.
    //    본문에는 상단 메뉴 글자도 섞이므로 페이지 전체가 아니라 혜택 주변만 본다. 확인된 품목만 남긴다(나머지는 추측이라 버림)
    const near = opts && opts.pageText ? benefitNeighborhood(p, opts.evidence, opts.pageText) : null;
    if (near) {
      if (ALL_PRODUCTS_WORDS.test(near.below)) {
        return { status: "confirmed", basis: "혜택 주변 원문 '전 제품' 문구", models: [], products: titleProds.length ? titleProds : ["ALL"] };
      }
      const grounded = ((p.eligibility && p.eligibility.products) || []).filter((x) => x && x.product && x.product !== "ALL" && x.product !== "OTHER").filter((x) => {
        const names = [...(x.series || []), x.note].filter((w) => w && String(w).trim().length >= 2);
        return names.length ? names.some((w) => near.wide.includes(squash(w))) : productsInText(near.wideRaw).has(x.product);
      });
      if (grounded.length) return { status: "confirmed", basis: "혜택 주변 원문 품목 문구", models: [], products: [...new Set(grounded.map((x) => x.product))] };
      // 분류표에 없는 대상(바스에어, 케어 용품/소모품)은 원문 이름 그대로 (12/02)
      const names = ((p.eligibility && p.eligibility.products) || []).filter((x) => x && x.product === "OTHER")
        .flatMap((x) => [...(x.series || []), x.note]).filter((w) => w && String(w).trim().length >= 2 && near.wide.includes(squash(w))).map((w) => String(w).trim());
      for (const m of near.close.matchAll(ONLY_CATEGORY)) names.push(m[1].replace(/^.*?[은는이가을를]\s+/, "").trim());
      if (names.length) return { status: "confirmed", basis: "혜택 주변 원문 대상 이름", models: [], products: [], names: [...new Set(names)] };
      // 혜택의 최대 율이 붙은 품목이 주변에 하나뿐이면 그 품목 (12/03 EV11076007 '구독서비스 최대 15%' ← '스탠드정수기 / 15% 할인혜택 / ※ 해당제품 구독시').
      //  이미지 글은 품목과 율이 다른 줄로 나뉘어 원문에서 붙어 있는 두 줄씩 본다. 둘 다 짧은 줄(이름·값 표기)일 때만 — 긴 안내 문장 속 품목 단어는 아님
      //  (12/03 재구독 5% 가 '…정수기 신규 구독시 적용' 문장 옆 '재구독 할인 최대 5%' 로 정수기가 됨). 같은 율의 품목이 둘 이상이면 정하지 않는다
      if (p.discount_rate_max != null && !isPayment) {
        const rate = new RegExp("(?<![\\d.])" + String(p.discount_rate_max).replace(".", "\\.") + "\\s*%");
        const short = (l) => squash(l || "").length <= 20;
        const codes = new Set();
        for (const [a, b] of near.widePairs) { const win = a + " " + b; if (short(a) && short(b) && rate.test(win)) for (const c of productsInText(win).keys()) if (c !== "ALL" && c !== "OTHER") codes.add(c); }
        if (codes.size === 1) return { status: "confirmed", basis: "혜택 주변 원문 최대 율 품목 줄", models: [], products: [...codes] };
      }
      // ⑤-2 대상을 다품목 혜택가이드로 넘기는 혜택: '대상모델 2개 이상 … 자세한 내용은 다품목 혜택가이드를 참고' (12/03 구독 혜택 페이지 다품목 캐시백).
      //  링크된 가이드(PE00343001)는 종료됐고, LGE.COM 다품목 혜택관 고정 주소(/benefits/exhibitions/multiple-products)가 지금의 가이드다
      //  (같은 제목, '*다품목할인 대상 제품 한정'). 그 주소의 상품 목록(탭 전체, opts.guideProducts)을 대상으로. 금액은 이 페이지 원문 그대로
      const guide = (opts && opts.guideProducts) || [];
      if (guide.length && /대상\s*(?:모델|제품)/.test(near.close) && /다품목\s*혜택\s*가이드/.test(near.below)) {
        return { status: "confirmed", basis: "다품목 혜택가이드(다품목 혜택관) 상품 목록 — 금액은 이 페이지 원문 기준", models: guide.map((x) => x.model_code), products: [...new Set(guide.map((x) => x.product))] };
      }
    }
    // ⑥ 품목이 아니라 구매 방식으로 대상을 정한 혜택(구독요금 자동납부 카드, 재구독, 구독 2품목 이상 등): 원문 대상 범위 문구를 그대로 대상 이름으로.
    //  찾는 순서: ① 이 혜택의 확인된 인용 ② 근거 줄 아래 (기간 인용은 빼고 — '~ 2026.12.31' 은 페이지 곳곳의 다른 카드 기간 줄에도 닿는다, 12/03 LGE.COM 신한카드가
    //  아래 구독카드의 '구독요금 자동이체' 로 확정됨) ③ 이미지로만 된 이벤트 상세 페이지의 이미지 글 (그 이벤트 하나의 안내)
    const conds = (p.eligibility && p.eligibility.conditions) || [];
    const evs = (opts && opts.evidence) || [];
    const own = [...conds.filter((c) => c && c.quote_ok && c.quote).map((c) => c.quote), ...evs.filter((e) => e && e.ok === true && e.quote).map((e) => e.quote)];
    const DATED = /20\d{2}\s*[.\-/년]\s*\d{1,2}\s*[.\-/월]\s*\d{1,2}|^valid_/;
    const undated = opts && opts.pageText ? benefitNeighborhood({ ...p, eligibility: { ...(p.eligibility || {}), conditions: conds.filter((c) => !DATED.test(String((c && c.quote) || ""))) } },
      evs.filter((e) => e && !DATED.test(String(e.field || "")) && !DATED.test(String(e.quote || ""))), opts.pageText) : null;
    const img = opts && opts.pageText && /\/event\/detail\//i.test(String(url || "")) ? String(opts.pageText).split("[이미지 판독]")[1] : null;
    for (const lines of [own, undated ? undated.below.split("\n") : [], img ? normalizeText(img).split("\n") : []]) {
      for (const s of SCOPE_PHRASES) {
        if (s.when(p) && lines.some((l) => s.re.test(l) && !(s.not && s.not.test(l)))) return { status: "confirmed", basis: "원문 대상 범위 문구", models: [], products: [], names: [s.label] };
      }
    }
    return { status: "unconfirmed", basis: null, models: [], products: [] };
  }
  // 원문 대상 범위 문구 (12/03 대상 미확정 25건 조사 — 상품 목록 없는 카드·구독 안내 페이지)
  const hasCard = (p) => (p.card_offers || []).length > 0;
  const isSubscription = (p) => p.category === "SUBSCRIPTION" || /구독/.test(p.title || "") || hasCard(p) && (p.card_offers || []).some((o) => o && (o.channel === "SUBSCRIPTION" || (o.purchase_types || []).includes("SUBSCRIPTION")));
  const SCOPE_PHRASES = [
    // '※ LG전자 구독요금 자동납부 시 제공', 'LG전자 구독료 자동이체', 'LG전자 구독(렌탈)요금 자동이체', 'LG전자 구독 자동 납부 금액에 대해',
    //  특장점 'LG전자 구독 이용시, 월 최대 20,000원 청구할인 혜택' (전북·광주 베스트케어)
    { label: "LG전자 구독요금", when: hasCard, re: /LG\s*전자\s*구독\s*(?:\(\s*렌탈\s*\)\s*)?(?:요금|료)?[^\n]{0,12}?자동\s*(?:이체|납부)|LG\s*전자\s*구독\s*이용\s*시[^\n]{0,20}?청구\s*할인/ },
    // 'LGE.COM 플러스 서비스는 LGE.COM에서 제품 구매(결제) 금액이 50만원 이상인 경우에 신청 가능'
    { label: "LGE.COM 구매 제품", when: hasCard, re: /LGE\.COM\s*에서\s*(?:LG\s*전자\s*)?제품\s*(?:을\s*)?구매/ },
    // '2품목 이상 구독시', '두 개 이상의 제품군을 구독' ('서로 다른 제품군의 대상모델 2개 이상'은 정해진 모델이 따로 있어 아님)
    { label: "구독 2품목 이상", when: isSubscription, re: /(?:2|두)\s*(?:품목|개|대)\s*이상[^\n]{0,24}?구독/, not: /대상\s*(?:모델|제품)|다품목\s*할인/ },
    // '계약 만기 124일 전부터 만기 후 1년까지 재구독 할인 대상'
    { label: "재구독(기존 구독 만기 고객)", when: isSubscription, re: /만기[^\n]{0,20}?재구독/ },
    // 'LG전자 제품을 구독 계약하고 …설치 완료된 고객 대상', 'LG전자 제품을 여러 구매 또는 구독 계약한 고객도'
    { label: "LG전자 제품 구독 계약", when: isSubscription, re: /LG\s*전자\s*제품을?[^\n]{0,15}?구독\s*계약/ },
    // '케어 서비스를 60일 내 최소 1회 이상 경험'
    { label: "케어서비스 이용 제품", when: isSubscription, re: /케어\s*서비스를?\s*\d+\s*일\s*내/ },
  ];
  // '쿠폰은 케어 용품/소모품 카테고리에 등록된 상품 구매 시에만 적용' → 케어 용품/소모품
  const ONLY_CATEGORY = /([^\n]{2,30}?)\s*카테고리에?\s*등록된\s*(?:상품|제품)[^\n]{0,20}?에만\s*적용/g;
  // 혜택 근거 문장(확인된 숫자 인용·받는 조건 인용)이 있는 줄의 주변. close: 앞뒤 2줄, wide: 앞뒤 8줄
  function benefitNeighborhood(p, evidence, pageText) {
    const evAnchors = (evidence || []).filter((e) => e && e.ok === true && e.quote).map((e) => squash(e.quote)).filter((q) => q.length >= 4);
    const condAnchors = ((p.eligibility && p.eligibility.conditions) || []).filter((c) => c && c.quote_ok && c.quote).map((c) => squash(c.quote)).filter((q) => q.length >= 4);
    const anchors = [...evAnchors, ...condAnchors];
    if (!anchors.length) return null;
    const lines = normalizeText(pageText).split("\n");
    const sq = lines.map((l) => squash(l));
    const hitOf = (list) => { const out = []; sq.forEach((l, i) => { if (list.some((a) => l.includes(a) || (l.length >= 6 && a.includes(l)))) out.push(i); }); return out; };
    const hits = hitOf(anchors);
    if (!hits.length) return null;
    const around = (k) => [...new Set(hits.flatMap((i) => lines.slice(Math.max(0, i - k), i + k + 1)))].join("\n");
    const wideRaw = around(8);
    // below: 근거 줄과 그 아래 2줄 — '전 제품' 문구는 혜택 설명 아래에 붙는다 (바로 위 줄은 앞 혜택의 안내일 수 있음, 12/02)
    // 금액 근거가 있으면 그보다 위쪽의 조건 인용은 앞 혜택 안내에서 빌려 온 줄일 수 있어 쓰지 않는다
    //  (12/03 구독혜택 페이지: 다품목 캐시백이 멤버십 포인트 안내 줄을 조건으로 빌려 와 그 아래 '전 모델 대상' 으로 확정됨)
    // 법정 고지 '계약 체결 전 상품 설명서 및 약관' 의 '전 상품' 은 대상 문구가 아니다 (12/03 구독혜택 페이지 하나카드)
    const evHits = hitOf(evAnchors);
    const belowHits = evHits.length ? hits.filter((i) => i >= evHits[0]) : hits;
    const below = [...new Set(belowHits.flatMap((i) => lines.slice(i, i + 3)))].filter((l) => !/계약\s*체결|상품\s*설명서|약관/.test(l)).join("\n");
    // 원문에서 실제로 붙어 있는 두 줄 (wideRaw 는 중복 줄을 지우고 구간을 이어 붙여 떨어진 줄이 붙을 수 있다, 12/03)
    const widePairs = [...new Set(hits.flatMap((i) => Array.from({ length: 17 }, (_, k) => i - 8 + k)))].filter((j) => j >= 0 && j < lines.length).map((j) => [lines[j], lines[j + 1] || ""]);
    return { close: around(2), below, wide: squash(wideRaw), wideRaw, widePairs };
  }

  // 혜택 검증: 모든 항목을 통과해야 verified
  // 상시 혜택(원문에 종료일 없음): seenAt(그 혜택 문구가 실제 페이지에서 마지막으로 확인된 시각)이 24시간 안이면 기간 통과
  const ALWAYS_ON_FRESH_MS = 24 * 3600 * 1000;
  // pageText: 이번에 다시 읽은 페이지 원문. 주면 '원문 일치'(근거 인용이 지금 페이지에 모두 있음)를 함께 본다.
  //  → 페이지가 바뀌었는데 LLM 재추출이 밀린(예산·장애) 동안 옛 금액이 노출되지 않게 내린다
  // ---- 혜택 값·제목 근거 (11/26 표본 20건: 값이 제목에만 있고 칸이 비어 '숫자 근거'를 그냥 통과 9건, 원문에 없는 카드사 이름을 제목으로 게시 1건)
  const VALUE_FIELD = /^(max_benefit_amount|discount_rate_max|card_offers\[\d+\]\.(rate|flat_amount)|bundle_rules\[\d+\]\.(discount_rate|flat_amount|per_item_amount))$/;
  function hasBenefitValue(p) {
    if (requiredEvidenceFields(p).some((f) => VALUE_FIELD.test(f))) return true;
    return (p.card_offers || []).some((o) => o && (o.installment_months || []).length > 0);
  }
  const PAY_NAMES = /신한\s*카드|현대\s*카드|KB\s*국민|국민\s*카드|롯데\s*카드|하나\s*카드|우리\s*카드|삼성\s*카드|농협\s*카드|NH\s*농협|BC\s*카드|비씨\s*카드|씨티\s*카드|네이버\s*페이|카카오\s*페이|토스\s*페이|페이코|삼성\s*페이|SSG\s*페이|스마일\s*페이/gi;
  const TITLE_AMOUNT = /\d[\d,.]*\s*(?:만\s*(?:원|P|포인트)|원|P|포인트|만(?=\s|$|[^\d가-힣A-Za-z]))/g;
  const TITLE_PERCENT = /\d+(?:\.\d+)?\s*%/g;
  // 제목의 카드사·간편결제 이름과 금액·율 표기가 원문에 모두 있는가
  function titleGrounding(title, sourceText) {
    const page = squash(sourceText || "");
    const toks = [...(String(title || "").match(PAY_NAMES) || []), ...(String(title || "").match(TITLE_AMOUNT) || []), ...(String(title || "").match(TITLE_PERCENT) || [])];
    const missing = [...new Set(toks.filter((t) => !page.includes(squash(t))))];
    return { ok: !missing.length, missing };
  }
  // 제목에만 있는 값(금액·율)을 원문에서 같은 표기가 있는 줄로 확인되면 채운다. 값이 둘 이상이거나 원문에 없으면 채우지 않는다(추측 금지)
  function fillValueFromTitle(payload, evidence, sourceText) {
    const p = payload;
    const title = String(p.title || "");
    const lines = normalizeText(sourceText || "").split("\n").filter((l) => l.length <= 200);
    const fields = {}, added = [];
    const tryFill = (field, values, tokens) => {
      if (p[field] != null || values.length !== 1 || !tokens.length) return;
      const tok = squash(tokens[0].replace(/^최대\s*/, ""));
      const line = lines.find((l) => squash(l).includes(tok) && valueMatchesQuote(field, values[0], l));
      if (!line) return;
      fields[field] = values[0];
      added.push({ field, value: values[0], quote: line.trim(), ok: true, why: "ok", source: "title" });
    };
    // '50만원 이상 결제' 같은 조건 금액은 혜택 금액이 아니다
    const valueTitle = title.replace(/\d[\d,.]*\s*(?:만\s*)?원?\s*이상/g, " ");
    tryFill("max_benefit_amount", [...new Set(parseKrwAmounts(valueTitle))], valueTitle.match(TITLE_AMOUNT) || []);
    tryFill("discount_rate_max", [...new Set(parsePercents(title))], title.match(TITLE_PERCENT) || []);
    if (!added.length) return null;
    Object.assign(p, fields);
    if (Array.isArray(evidence)) for (const e of added) { const i = evidence.findIndex((x) => x && x.field === e.field); if (i >= 0) evidence.splice(i, 1); evidence.push(e); }
    return { fields, evidence: added };
  }

  function verifyBenefit({ payload, evidence, trust, pageProducts, url, today: todayStr, now, seenAt, pageText, sourceText, rules, guideProducts }) {
    const p = payload || {};
    // 카드·다품목 값은 규칙 검사와 같이 rules 쪽을 먼저 본다 (payload 의 card_offers 는 옛 값일 수 있음)
    const valued = { ...p, card_offers: (rules && rules.card_offers) || p.card_offers || [], bundle_rules: (rules && rules.bundle_rules) || p.bundle_rules || [] };
    const t = todayStr || today();
    const nowMs = now ? Date.parse(now) : Date.now();
    const seen = seenAt || (p.verification && p.verification.seen_at) || null;
    const freshAlwaysOn = !p.valid_until && !!seen && nowMs - Date.parse(seen) <= ALWAYS_ON_FRESH_MS;
    const target = confirmTargets(p, pageProducts, url, { pageText: pageText || sourceText, evidence, guideProducts });
    const conds = (p.eligibility && p.eligibility.conditions) || [];
    const badEv = (evidence || []).filter((e) => {
      if (!e || e.ok !== false) return false;
      const pm = String(e.field || "").match(/^card_offers\[(\d+)\]\.prev_month_spend$/);
      if (pm && e.why === "no_quote") {
        const sib = (evidence || []).find((x) => x && x.field === `card_offers[${pm[1]}].min_spend` && x.ok === true);
        if (sib && Number(sib.value) === Number(e.value)) return false;
      }
      return true;
    }).map((e) => e.field);
    const hardWarnings = (p.lint_warnings || []).filter((w) => !SOFT_WARNINGS.test(w));
    const checks = [
      { name: "공식 출처", ok: !trust || trust === "OFFICIAL", detail: trust || null },
      { name: "숫자 근거", ok: badEv.length === 0, detail: badEv.length ? "원문 확인 실패: " + badEv.join(", ") : null },
      // '대상 가전이 비어 있음' 은 아래 '대상 제품' 항목이 원문·상품 데이터로 따로 판정하므로 여기서는 빼고 본다
      { name: "규칙 검사", ok: !hardWarnings.length, detail: hardWarnings.join(" / ") || null },
      { name: "기간", ok: (!!p.valid_until && p.valid_until >= t) || freshAlwaysOn,
        detail: p.valid_until ? (p.valid_until < t ? "종료일 지남" : null)
          : freshAlwaysOn ? "상시 · " + new Date(Date.parse(seen) + 9 * 3600 * 1000).toISOString().slice(5, 16).replace("T", " ") + " 원문 확인"
          : "종료일 없음(상시) · 24시간 안에 원문 재확인 안 됨" },
      { name: "대상 제품", ok: target.status === "confirmed", detail: target.basis || "페이지 원문·상품 데이터에서 확인 안 됨" },
      { name: "받는 조건 원문", ok: conds.every((c) => c && c.quote_ok), detail: conds.filter((c) => !(c && c.quote_ok)).map((c) => c && c.value).join(" / ") || null },
      // 페이지가 조건을 다 적지 않은 경우(한도 없음, 카드사 홈페이지로 넘김, 유의사항 없음) → 추측하지 않고 대기
      { name: "세부 조건", ok: !(p.detail_missing || []).length, detail: (p.detail_missing || []).join(" / ") || null },
      // 값이 없으면 받는 쪽이 계산할 수 없고, 검사할 숫자가 없어 '숫자 근거'도 그냥 통과한다
      { name: "혜택 값", ok: hasBenefitValue(valued), detail: hasBenefitValue(valued) ? null : "금액·율·포인트·카드 할인 값이 원문으로 확인되지 않음" },
    ];
    if (sourceText != null) {
      const g = titleGrounding(p.title, sourceText);
      checks.push({ name: "제목 근거", ok: g.ok, detail: g.ok ? null : "제목의 '" + g.missing.join("', '") + "' 이(가) 원문에 없음" });
    }
    if (pageText != null) {
      const ok = evidenceStillPresent([{ evidence, payload: p }], pageText);
      checks.push({ name: "원문 일치", ok, detail: ok ? null : "근거 인용이 지금 페이지에 없음(내용 변경·종료 가능) — 다시 추출 전까지 내림" });
    }
    return { verified: checks.every((c) => c.ok), checks, target };
  }

  // 검증 결과를 대상 가전 칸에 반영한다. 추측으로 채운 값(eligible_products_source = rule)은 절대 남기지 않는다.
  //  · 검증 통과: 대상 가전 = 검증에서 확정된 대상(안내 칸·페이지 상품 목록·원문 '전 제품')
  //  · 검증 실패: 규칙 추정값은 지운다 (LLM 이 원문에서 뽑은 값은 남기되, 검증 전이라 고객에게 보이지 않는다)
  function applyVerifiedTargets(payload, verification) {
    const p = { ...(payload || {}) };
    const v = verification || {};
    const confirmed = (v.target_products || []).filter((x) => x && x !== "OTHER");
    if (v.verified && confirmed.length) {
      p.eligible_products = confirmed;
      p.eligible_products_source = "verified";
      p.eligible_products_note = "확정(" + (v.target_basis || "검증") + ")" + ((v.target_models || []).length ? " 모델 " + v.target_models.length + "개" : "");
    } else if (p.eligible_products_source === "rule") {
      delete p.eligible_products;
      delete p.eligible_products_note;
      delete p.eligible_products_source;
    }
    return p;
  }

  // 검증 마무리 (새 추출·규칙 카드·다시 읽기 공통): 지금 규칙으로 규칙 검사 → 검증 → 통과면 확정 대상으로 바꾼 뒤 규칙 검사를 한 번 더.
  //  (11/24: 경고를 대상 확정 전에 계산해 '대상 가전이 비어 있음' 이 남고, 정수기 혜택이 정수기 없는 상품 목록으로 확정돼 게시됨)
  //  payload 를 그 자리에서 고친다(lint_warnings·대상 가전·verification). 최종 판정을 돌려준다.
  //  sourceText: 혜택을 읽은 원문. 주면 제목에만 있는 값을 원문으로 확인해 채우고(filled 로 돌려줌) 제목 근거를 본다.
  // 저장된 날짜 근거 실패를 이번 원문으로 다시 본다 (LLM 없이). 확인되면 값을 되살리고, 원문에 없으면 값을 비우고 대기 사유에서 뺀다
  function recheckStoredDates(p, evidence, sourceText) {
    if (!Array.isArray(evidence)) return null;
    const fields = {}, added = [];
    for (const e of evidence) {
      if (!e || e.ok !== false || !/^valid_(from|until)$/.test(String(e.field || ""))) continue;
      const r = recheckDate(e.value, sourceText);
      if (!r) continue;
      fields[e.field] = r.ok ? e.value : null;
      added.push({ field: e.field, value: e.value, quote: r.quote, ok: r.ok, why: r.why, source: "recheck" });
    }
    if (!added.length) return null;
    Object.assign(p, fields);
    for (const a of added) { const i = evidence.findIndex((x) => x && x.field === a.field); if (i >= 0) evidence.splice(i, 1); evidence.push(a); }
    return { fields, evidence: added };
  }

  function verifyAndSettle({ payload, evidence, rules, trust, pageProducts, url, today: todayStr, now, seenAt, pageText, sourceText, guideProducts }) {
    const dates = sourceText != null ? recheckStoredDates(payload, evidence, sourceText) : null;
    const titleFill = sourceText != null ? fillValueFromTitle(payload, evidence, sourceText) : null;
    const filled = dates && titleFill ? { fields: { ...dates.fields, ...titleFill.fields }, evidence: [...dates.evidence, ...titleFill.evidence] } : dates || titleFill;
    const ctx = { evidence, trust, pageProducts, url, today: todayStr, now, seenAt, pageText, sourceText, rules, guideProducts };
    const record = (v) => ({ verified: v.verified, checks: v.checks, target_basis: v.target.basis, target_models: v.target.models.slice(0, 1000), target_products: v.target.products, target_names: v.target.names || null, seen_at: seenAt || null });
    const replace = (next) => { for (const k of Object.keys(payload)) if (!(k in next)) delete payload[k]; Object.assign(payload, next); };
    payload.lint_warnings = relintBenefit(payload, rules, evidence);
    let v = verifyBenefit({ ...ctx, payload });
    if (v.verified) {
      const settled = applyVerifiedTargets(payload, record(v));
      settled.lint_warnings = relintBenefit(settled, rules, evidence);
      v = verifyBenefit({ ...ctx, payload: settled });
      if (v.verified) replace(settled);
      else payload.lint_warnings = settled.lint_warnings; // 확정 대상으로 본 경고가 실패 이유
    }
    if (!v.verified) replace(applyVerifiedTargets(payload, { verified: false }));
    payload.verification = record(v);
    if (filled) v.filled = filled;
    return v;
  }

  // ---- 자체 2차 검증 (검증 대기 항목을 규칙만으로 자동 확정·만료·제외 결정 — 사람 검토 없음)
  const JUNK_LINT_RE = /(쿠폰팩 총액|혜택이 아닌 안내 문구|홍보 문구만 있고 조건이 없음|추출 중복 메모)/;
  const BROKEN_STRUCT_LINT_RE = /(결제 혜택인데 카드 혜택 항목 없음|카드 혜택 \d+: 할인 값 없음|다품목 규칙 \d+: 할인 값 없음|다품목 규칙 \d+: 개수·금액·필수 품목 조건 없음|대상 가전이 비어 있음)/;
  const PARTNER_NON_LG_RE = /LGE\.COM\s*\+\s*제휴|제휴\s*\([^)]+\)|렌터카|타이어|검진센터|면세점|워터피아|LF몰/i;
  const PARTNER_URL_RE = /\/story\/insight\/|\/benefits\/affiliate-channel/i;
  const PLACEHOLDER_TITLE_RE = /^(LGE\.COM|혜택\s*\d+|LGE\.COM만의\s*특별\s*혜택)$|미기재/i;
  const ACCESSORY_TITLE_RE = /정품\s*케이스|소모품|필터\s*겨울맞이|배터리\s*반납|흡입구\s*반납/i;
  const SOFT_CHECKS = new Set(["세부 조건", "대상 제품", "받는 조건 원문"]);
  const OFFICIAL_HOST_RE = /(^|\.)(lge\.co\.kr|go\.kr|kepco\.co\.kr)$/i;
  const CARD_DISCOUNT_URL_RE = /\/benefits\/card-discount/i;
  const LG_CARD_BRAND_RE = /신한카드|현대카드|롯데카드|KB국민|국민카드|우리카드|하나카드|NH|농협카드|비씨카드|BCcard|카카오페이|네이버페이/i;
  function selfVerify({ payload, rules, evidence, trust, url, pageProducts, lastFetchedAt, createdAt, now, today: todayStr }) {
    const p = payload || {};
    const title = String(p.title || "");
    const ev = Array.isArray(evidence) ? evidence : [];
    const t = todayStr || today();
    const seenAt = (p.verification && p.verification.seen_at) || null;
    const checks = (p.verification && Array.isArray(p.verification.checks) && p.verification.checks.length)
      ? p.verification.checks
      : verifyBenefit({ payload: p, evidence: ev, rules: rules || {}, trust, pageProducts, url, today: t, now, seenAt }).checks;
    const failed = checks.filter((c) => c && !c.ok);
    const failNames = new Set(failed.map((c) => c.name));
    // 페이지를 다시 읽었는데 24시간 넘게 원문에서 보이지 않은 항목: 이름·ID 가 바뀌어 새 항목으로 게시됐거나 내려간 혜택 (12/02 옛 카드 항목 3건)
    const lastFetchMs = lastFetchedAt ? Date.parse(lastFetchedAt) : NaN;
    const lastSeenMs = seenAt ? Date.parse(seenAt) : NaN;
    if (isFinite(lastFetchMs) && isFinite(lastSeenMs) && lastFetchMs > lastSeenMs + 24 * 3600 * 1000) {
      return { action: "EXPIRE", reason: "자체검증 만료: 최근 페이지 재수집에서 원문 소실 확인", self_verified: false, cautions: [] };
    }
    if (!failed.length) {
      return { action: "APPROVE", reason: "자체검증: 모든 검증 항목 통과", self_verified: false, cautions: [], target_products: null, target_basis: null };
    }

    // 1) 만료 판정 (기간 경과 또는 재수집에서 원문 소실·지속 불일치 확인)
    if (p.valid_until && p.valid_until < t) {
      return { action: "EXPIRE", reason: "자체검증 만료: 종료일 지남", self_verified: false, cautions: [] };
    }
    const fetchedMs = lastFetchedAt ? Date.parse(lastFetchedAt) : NaN;
    const seenMs = seenAt ? Date.parse(seenAt) : NaN;
    if (failNames.has("기간") && !p.valid_until && isFinite(fetchedMs) && isFinite(seenMs) && fetchedMs > seenMs + 24 * 3600 * 1000) {
      return { action: "EXPIRE", reason: "자체검증 만료: 최근 페이지 재수집에서 원문 소실 확인", self_verified: false, cautions: [] };
    }
    const createdMs = createdAt ? Date.parse(createdAt) : NaN;
    const nowMs = now ? Date.parse(now) : Date.now();
    const isPersistentHardFail = (isFinite(fetchedMs) && isFinite(createdMs) && fetchedMs > createdMs + 6 * 3600 * 1000)
      || (isFinite(createdMs) && isFinite(nowMs) && nowMs - createdMs > 24 * 3600 * 1000);
    if (failNames.has("원문 일치") && isFinite(fetchedMs) && isFinite(createdMs) && fetchedMs > createdMs + 6 * 3600 * 1000) {
      return { action: "EXPIRE", reason: "자체검증 만료: 원문 변경 후 지속 불일치", self_verified: false, cautions: [] };
    }

    // 2) 명백한 비혜택·환각·중복·외부 제휴사·불완전 추출 자동 제외
    if (failNames.has("중복")) return { action: "REJECT", reason: "자체검증 제외: 규칙 항목 중복 대체", self_verified: false, cautions: [] };
    if (failNames.has("제목 근거")) return { action: "REJECT", reason: "자체검증 제외: 제목의 카드·결제사 원문 미확인", self_verified: false, cautions: [] };
    if (failNames.has("혜택 값")) return { action: "REJECT", reason: "자체검증 제외: 확인 가능한 할인 수치 없음", self_verified: false, cautions: [] };
    const lintText = (p.lint_warnings || []).join(" ");
    if (JUNK_LINT_RE.test(lintText)) {
      return { action: "REJECT", reason: "자체검증 제외: 비혜택 안내·홍보·쿠폰팩 총액", self_verified: false, cautions: [] };
    }
    if (failNames.has("규칙 검사") && BROKEN_STRUCT_LINT_RE.test(lintText)) {
      return { action: "REJECT", reason: "자체검증 제외: 구조화 할인·조건 값 누락(불완전 추출)", self_verified: false, cautions: [] };
    }
    const isOfficialCardPage = CARD_DISCOUNT_URL_RE.test(String(url || "")) && LG_CARD_BRAND_RE.test(title);
    if (failNames.has("대상 제품") && !(pageProducts && pageProducts.length)) {
      if (!isOfficialCardPage && (p.acquisition_type === "EXTERNAL_PARTNER" || PARTNER_NON_LG_RE.test(title) || PARTNER_URL_RE.test(String(url || "")))) {
        return { action: "REJECT", reason: "자체검증 제외: 외부 제휴사·비가전 프로모션", self_verified: false, cautions: [] };
      }
      if (!OFFICIAL_HOST_RE.test(hostOf(url || "") || "")) {
        return { action: "REJECT", reason: "자체검증 제외: 공식 LG·정부 도메인 외 대상 미확인", self_verified: false, cautions: [] };
      }
      if (PLACEHOLDER_TITLE_RE.test(title.trim())) {
        return { action: "REJECT", reason: "자체검증 제외: 구체적 혜택명·조건 미기재", self_verified: false, cautions: [] };
      }
      if (ACCESSORY_TITLE_RE.test(title)) {
        return { action: "REJECT", reason: "자체검증 제외: 가전 본품 외 소모품·액세서리", self_verified: false, cautions: [] };
      }
    }

    // 3) 하드 게이트 미통과 시 보류 (재수집·경과 후에도 지속 실패면 자동 제외)
    if ((trust && trust !== "OFFICIAL") || failNames.has("공식 출처") || failNames.has("숫자 근거")
        || failNames.has("규칙 검사") || failNames.has("기간") || failNames.has("원문 일치")) {
      if (isPersistentHardFail) {
        return { action: "REJECT", reason: "자체검증 제외: 재수집·경과 후에도 미검증(" + [...failNames].join("·") + ")", self_verified: false, cautions: [] };
      }
      return { action: "KEEP_PENDING", reason: "자체검증 보류: " + [...failNames].join(" · "), self_verified: false, cautions: [] };
    }
    for (const name of failNames) {
      if (!SOFT_CHECKS.has(name)) {
        return { action: "KEEP_PENDING", reason: "자체검증 보류: " + [...failNames].join(" · "), self_verified: false, cautions: [] };
      }
    }

    // 4) 소프트 이슈만 남은 공식 혜택 → 조건부 자동 게시 (주의사항 병기, 허위 수치 차단)
    if (failNames.has("받는 조건 원문")) {
      const verifiedNums = new Set(ev.filter((e) => e && e.ok === true && e.value != null).map((e) => Number(e.value)));
      const unquoted = ((p.eligibility && p.eligibility.conditions) || []).filter((c) => c && !c.quote_ok);
      for (const c of unquoted) {
        const nums = [...parseKrwAmounts(c.value || ""), ...parsePercents(c.value || "")];
        if (nums.some((n) => !verifiedNums.has(Number(n)))) {
          if (isPersistentHardFail) {
            return { action: "REJECT", reason: "자체검증 제외: 재수집·경과 후에도 인용 미확인 수치 포함", self_verified: false, cautions: [] };
          }
          return { action: "KEEP_PENDING", reason: "자체검증 보류: 인용 미확인 조건에 미검증 수치 포함", self_verified: false, cautions: [] };
        }
      }
    }

    const targetProducts = null;
    const targetBasis = null;
    if (failNames.has("대상 제품")) {
      const host = hostOf(url || "") || "";
      if ((!isOfficialCardPage && p.acquisition_type === "EXTERNAL_PARTNER") || !OFFICIAL_HOST_RE.test(host)) {
        return { action: "KEEP_PENDING", reason: "자체검증 보류: 공식 LG·정부 도메인 외 대상 미확인", self_verified: false, cautions: [] };
      }
      // (12/02) 대상을 원문으로 확인 못 했으면 채우지 않는다. 예전에는 '전 제품'·LLM 품목으로 채워 바스에어 이벤트가 건조기 조회에 붙었다.
      //  혜택은 게시하되 대상은 비워 두고, 내보내기에서 '대상미확정'으로 표시한다
    }

    const cautions = [];
    if (failNames.has("세부 조건")) {
      const missing = Array.isArray(p.detail_missing) && p.detail_missing.length ? p.detail_missing : ["결제 전 카드사 약관·한도 확인 필요"];
      for (const m of missing) cautions.push("확인 필요: " + m);
    }
    if (failNames.has("대상 제품")) cautions.push("적용 대상 모델은 결제·상담 시 최종 확인 필요");
    if (failNames.has("받는 조건 원문")) cautions.push("일부 조건 문구 요약 — 결제 전 원문 유의사항 확인 필요");

    return {
      action: "APPROVE",
      self_verified: true,
      reason: "자체검증 통과(" + [...failNames].join("·") + " 안내 병기)",
      cautions: [...new Set(cautions)],
      target_products: targetProducts,
      target_basis: targetBasis,
    };
  }

  // ---- 신뢰도 (완전 자동 등록용)
  // high  : 공식 출처, 숫자 근거 모두 확인, 규칙 경고 없음, 종료일 명시, 대상 가전이 LLM·상품 정보로 정해짐
  // medium: 위와 같지만 대상 가전이 규칙 추정이거나 비어 있음, 또는 종료일 없는 상시 혜택
  // low   : 오수집 신호(할인 값 없음·홍보 문구만·단계 합침·최대 값 확정 등 그 밖의 규칙 경고), 근거 확인 실패, 비공식 출처
  // → 전부 자동 게시하되, 추천 계산에는 high·medium 만 쓰고 low 는 참고로만 보여 준다.
  const SOFT_WARNINGS = /^대상 가전이 비어 있음$/;
  function assessConfidence({ payload, evidence, trust, warnings }) {
    const p = payload || {};
    const reasons = [];
    let level = "high";
    const down = (to, why) => { reasons.push(why); if (to === "low" || (to === "medium" && level === "high")) level = to; };
    if (trust && trust !== "OFFICIAL") down("low", "비공식 출처");
    // 근거 실패: 결제 금액 조건 값이면 혜택이 커 보일 수 있으므로 low, 그 밖의 값(최대 혜택액·기간 등)은 그 값만 지워졌으므로 medium
    for (const e of evidence || []) {
      if (!e || e.ok !== false) continue;
      const cond = /^card_offers\[\d+\]\.(min_spend|prev_month_spend|commitment_spend|cap)$|^bundle_rules/.test(String(e.field || ""));
      down(cond ? "low" : "medium", cond ? "조건 값 근거 확인 실패" : "일부 값 근거 확인 실패");
    }
    for (const w of warnings || []) down(SOFT_WARNINGS.test(w) ? "medium" : "low", w);
    if (p.eligible_products_source === "rule") down("medium", "대상 가전 규칙 추정");
    if (!(p.eligible_products || []).length) down("medium", "대상 가전 미확인");
    if (!p.valid_until) down("medium", "종료일 없음(상시)");
    return { level, reasons: [...new Set(reasons)] };
  }

  // ---- 오수집 유형 (11/23 롯데카드 사례를 일반화)
  // 1) 홍보 카드만 보고 저장: "확인해보세요/자세히 보기" 같은 안내뿐이고 구조화된 조건(결제 금액·단계·받는 조건)이 하나도 없다
  const TEASER_WORDS = /확인해\s*보세요|확인하세요|만나\s*보세요|알아\s*보세요|자세히\s*보기|혜택\s*보기|지금\s*바로|놓치지\s*마세요/;
  function isTeaserOnly(b) {
    const own = [b.title, b.benefit_summary, b.conditions, ...(b.how_to_claim || [])].filter(Boolean).join(" ");
    if (!TEASER_WORDS.test(own)) return false;
    const hasOfferCondition = (b.card_offers || []).some((o) => o && (o.min_spend != null || o.prev_month_spend != null || o.commitment_spend != null || (o.installment_months || []).length));
    const hasBundleCondition = (b.bundle_rules || []).some((r) => r && (r.min_items || r.min_total_spend || (r.required_products || []).filter((p) => p !== "ALL").length));
    const hasConditions = ((b.eligibility && b.eligibility.conditions) || []).length > 0;
    return !hasOfferCondition && !hasBundleCondition && !hasConditions;
  }
  // 2) 단계가 한 값으로 합쳐짐: 근거가 "18/32/54만원" 처럼 여러 값인데 그 카드사 혜택이 하나뿐
  function collapsedTierWarnings(b) {
    const w = [];
    const ev = Array.isArray(b.evidence) ? b.evidence : [];
    (b.card_offers || []).forEach((o, i) => {
      const e = ev.find((x) => x && /^card_offers\[\d+\]\.(flat_amount|rate|min_spend)$/.test(String(x.field || "")) && x.field.startsWith(`card_offers[${i}]`));
      const multi = e && /\d[\d,.]*\s*\/\s*\d[\d,.]*/.test(String(e.quote || ""));
      const siblings = (b.card_offers || []).filter((x) => x && x.issuer === o.issuer && x.kind === o.kind).length;
      if (multi && siblings < 2) w.push(`카드 혜택 ${i + 1}: 근거 '${e.quote}' 에 단계가 여럿인데 한 값으로 저장됨`);
    });
    return w;
  }
  // 3) '최대' 비율·금액을 조건 없는 확정값으로 저장 (고정 금액은 fixMaxOnlyOffers 가 한도로 옮기고, 비율은 경고)
  function maxValueWarnings(b) {
    const w = [];
    const ev = Array.isArray(b.evidence) ? b.evidence : [];
    (b.card_offers || []).forEach((o, i) => {
      if (!o || o.min_spend != null || o.prev_month_spend != null) return;
      for (const k of ["rate", "flat_amount"]) {
        const e = ev.find((x) => x && x.field === `card_offers[${i}].${k}`);
        if (o[k] != null && e && /최대/.test(String(e.quote || ""))) w.push(`카드 혜택 ${i + 1}: '${e.quote}' 의 최대 값을 조건 없는 확정값으로 저장`);
      }
    });
    return w;
  }
  // 4) 홍보 카드의 상세 링크: LG 사이트 안이면 수집 대기열에 넣어 상세 조건까지 수집한다
  const DETAIL_HOSTS = /(^|\.)(lge\.co\.kr)$/;
  function detailLinksFor(benefits, pageUrl) {
    const out = new Set();
    for (const e of benefits || []) {
      const p = e.payload || e;
      if (!isTeaserOnly({ ...p, card_offers: p.card_offers || [], bundle_rules: p.bundle_rules || [] })) continue;
      const u = parseUrl(p.landing_url);
      if (!u) continue;
      const host = u.host.replace(/:\d+$/, "");
      if (!DETAIL_HOSTS.test(host)) continue;
      const clean = u.protocol + "://" + u.host + u.path;
      if (!robotsAllowed(clean)) continue;
      if (clean !== String(pageUrl || "").split("?")[0]) out.add(clean);
    }
    return [...out];
  }

  // 정부·공공(SPECIAL_GOV)은 정부·공공 근거 문구나 정부 도메인이 있을 때만. 없으면 제휴·회원·이벤트(PROMOTION)로 옮긴다.
  // (11/24: 꾸까·맘큐 제휴, 학생 할인, 앱 쿠폰, 리뷰 이벤트가 맞는 자리가 없어 정부·공공으로 게시되던 문제)
  const GOV_EVIDENCE = /정부|공공|지자체|시청|구청|도청|환급|으뜸\s*효율|고효율\s*가전|에너지\s*(효율|캐시백)|지원금|보조금|한국\s*전력|한전|복지로|사회\s*복지|국가|바우처|소상공인|기초\s*생활|차상위|장애인|유공자/;
  // 간편결제·무이자 할부·결제일 할인은 결제(PAYMENT). 구독 혜택의 제휴카드 할인은 구독 그대로 (11/26: 카카오페이 7% → 사용 보상, 무이자 12개월 → 구독)
  const PAYMENT_TITLE = /네이버\s*페이|카카오\s*페이|토스\s*페이|페이코|무이자\s*할부|결제일\s*할인/;
  const PRIZE_EVENT_TITLE = /QUIZ|퀴즈|응모|추첨|리뷰|후기|설문/i;
  function fixCategory(benefit) {
    const b = { ...benefit };
    const title = String(b.title || "");
    const isPayPrize = PRIZE_EVENT_TITLE.test(title) || (/포인트/.test(title) && !/결제/.test(title));
    if (b.category !== "PAYMENT" && b.category !== "SPECIAL_GOV" && PAYMENT_TITLE.test(title) && !/구독/.test(title) && !isPayPrize) {
      b.normalize_fixes = [...(b.normalize_fixes || []), "결제 수단 혜택 → 결제로 분류 (" + b.category + ")"];
      b.category = "PAYMENT";
      return b;
    }
    if (b.category !== "SPECIAL_GOV") return b;
    const text = [b.title, b.benefit_summary, b.conditions, b.sub_category].join(" ");
    const host = hostOf(b.landing_url || "") || "";
    if (GOV_EVIDENCE.test(text) || /(^|\.)go\.kr$|kepco\.co\.kr$/.test(host)) return b;
    b.category = "PROMOTION";
    b.normalize_fixes = [...(b.normalize_fixes || []), "정부·공공 근거 없음 → 제휴·회원·이벤트로 분류"];
    return b;
  }

  // '최대 N원' 은 한도이지 확정 금액이 아니다. 결제 금액 조건(min_spend)도 율(rate)도 없는 카드 혜택의 고정 금액 근거가
  // '최대' 문구면, 그 금액을 한도(cap)로 옮기고 고정 금액은 비운다 → 할인 값이 없으니 규칙 경고가 붙고 추천 계산에서 빠진다.
  // (11/23 롯데카드: 제휴 채널 홍보 문구 "Trip to 로카 최대 50만원" 을 조건 없는 50만원 캐시백으로 저장했던 사례)
  function fixMaxOnlyOffers(benefit) {
    const b = { ...benefit };
    const ev = Array.isArray(b.evidence) ? b.evidence : [];
    const fixes = [];
    b.card_offers = (b.card_offers || []).map((o, i) => {
      if (!o || o.flat_amount == null || o.min_spend != null || o.rate != null) return o;
      const e = ev.find((x) => x && x.field === `card_offers[${i}].flat_amount`);
      if (!e || !/최대/.test(String(e.quote || ""))) return o;
      fixes.push(`카드 혜택 ${i + 1}: '${e.quote}' 는 최대 금액이라 확정 캐시백이 아닌 한도로 저장 (결제 금액 조건 확인 필요)`);
      return { ...o, cap: o.cap ?? o.flat_amount, flat_amount: null };
    });
    if (fixes.length) {
      b.normalize_fixes = [...(b.normalize_fixes || []), ...fixes];
      // 근거도 값을 따라 옮긴다 (그대로 두면 근거 검사가 한도 값을 근거 없음으로 지운다)
      b.evidence = ev.map((x) => {
        const m = x && String(x.field || "").match(/^card_offers\[(\d+)\]\.flat_amount$/);
        return m && b.card_offers[Number(m[1])] && b.card_offers[Number(m[1])].flat_amount == null ? { ...x, field: `card_offers[${m[1]}].cap` } : x;
      });
    }
    return b;
  }

  // 상품 카드 행에 판매가가 없으면 페이지 글("모델명 ⏎ 코드 ⏎ 판매가 ⏎ 가격")의 가격으로 채운다
  function fillPricesFromText(rows, text) {
    const priced = new Map(parseModelsFromText(text, []).filter((x) => x.selling_price != null).map((x) => [x.model_code, x.selling_price]));
    return (rows || []).map((r) => (r.selling_price == null && priced.has(String(r.model_code).toUpperCase()) ? { ...r, selling_price: priced.get(String(r.model_code).toUpperCase()) } : r));
  }

  // 렌더 서비스(Browserless)·네트워크 장애: 페이지 문제가 아니므로 실패 횟수에 넣지 않고 다시 시도한다
  function isInfraError(err) {
    return /ECONNREFUSED|ECONNRESET|EAI_AGAIN|ENOTFOUND|ETIMEDOUT|EPIPE|socket hang up|Request has timed out|timeout of \d+ms exceeded|Navigation timeout|closed unexpectedly|Target closed|Session closed|Protocol error|Execution context was destroyed|Browser has disconnected|Too Many Requests|HTTP (undefined|0|502|503|504)\b|\b429\b|\b502\b|\b503\b|\b504\b/i.test(String(err || ""));
  }
  // LLM 계정 결제·크레딧 문제: 페이지 잘못이 아니므로 실패로 세지 않고 다음 날로 미룬다 (수집 상태 '확인 필요' → Slack)
  const LLM_BILLING = /credit_balance_exhausted|no credits remaining|insufficient_quota|exceeded your current quota|billing_hard_limit/i;
  function llmFailureAction(err) {
    if (LLM_BILLING.test(String(err || ""))) return "defer";
    return isInfraError(err) ? "retry" : "fail";
  }

  // 페이지 글의 상품 카드 형식 "제품명 ⏎ 모델명 ⏎ 코드 ⏎ 판매가 ⏎ 가격" 및 스포트라이트/숨은 탭 "제품 모델명 : 코드" 에서 모델을 읽는다
  function parseModelsFromText(text, known) {
    const have = new Set((known || []).map((x) => String(x.model_code).toUpperCase()));
    const lines = normalizeText(text || "").split("\n").map((l) => l.trim());
    const out = [];
    let currentTab = null;
    for (let i = 0; i < lines.length; i++) {
      const tabM = lines[i].match(/^\[숨은\s*탭:\s*([^\]]+)\]$/);
      if (tabM) { currentTab = tabM[1].trim(); continue; }
      if (/^\[이미지\s*대체텍스트\]$/.test(lines[i])) { currentTab = null; continue; }

      let code = null;
      let isInline = false;
      if (lines[i] === "모델명" && i + 1 < lines.length) {
        code = (lines[i + 1] || "").toUpperCase();
      } else {
        const inlineM = lines[i].match(/^제품\s*모델명\s*[:：]\s*([A-Z0-9][A-Z0-9.-]{4,24})$/i);
        if (inlineM) { code = inlineM[1].toUpperCase(); isInline = true; }
      }
      if (!code || !/^[A-Z0-9][A-Z0-9.-]{4,24}$/.test(code) || !/\d/.test(code) || have.has(code)) continue;
      have.add(code);

      // 제품명: '모델명' 위쪽에서 LG 제품명/가전명이 포함된 줄을 우선 찾고, 없으면 짧은 한글 제목을 쓴다 (해시태그·사진 묘사 제외)
      let name = null;
      const limit = isInline ? 6 : 4;
      const cands = [];
      for (let k = i - 1; k >= Math.max(0, i - limit); k--) {
        const lk = lines[k];
        if (/^\[숨은\s*탭:/.test(lk)) break;
        if (!lk || lk.startsWith("#") || /^(판매가|회원할인가|혜택가|원|BEST|NEW|닷컴\s*ONLY)$/i.test(lk)) continue;
        if (/^(?:구독\s*혜택가|최대\s*혜택가|월\s*구독료|카드\s*혜택가|판매가|회원가)\s*[:：]/.test(lk) || lk.toUpperCase() === code) continue;
        if (/(모습|사진)\.?$/.test(lk)) continue;
        if ((/[가-힣]/.test(lk) || /^LG\s+[A-Za-z0-9가-힣]/i.test(lk)) && lk.length >= 3) cands.push(lk);
      }
      if (isInline) {
        name = cands.find((c) => /^LG\b/i.test(c) || normalizeProduct(c)) || cands[cands.length - 1] || null;
      } else {
        name = cands[0] || null;
      }
      let price = null;
      if (!isInline && lines[i + 2] === "판매가" && /^[\d,]+$/.test(lines[i + 3] || "")) price = Number(lines[i + 3].replace(/,/g, ""));
      const product = normalizeProduct(name) || (isInline && currentTab ? normalizeProduct(currentTab) : null) || "OTHER";
      out.push({ model_code: code, display_name: name, category: null, sub_category: null, product,
        model_status: null, original_price: null, selling_price: price, coupon_amount: null, bundle_discount_amount: null,
        card_name: null, card_rate: null, card_discount_amount: null, last_benefit_price: null, flags: { source: "text" } });
    }
    return out;
  }

  // 혜택 기사·라이브 페이지는 혜택 단어가 없으면 LLM 에 보내지 않는다
  const ARTICLE_URL = /newsroom|livecommerce|liveshow|story\/insight/i;
  const BENEFIT_WORDS = /할인|캐시백|쿠폰|혜택|증정|적립|무이자|사은품|페스티벌|프로모션|특가|청구|리워드|환급/;

  // ---------------------------------------------------------------- 토큰 절약 (OpenAI 없이 하는 판단)
  // LLM 에 보낼 필요 없는 줄: 금융 법정 고지, 사이트 푸터·메뉴, 로고 대체텍스트
  const BOILERPLATE = [
    /연체\s*이자율|약정\s*(금리|이율)|법정\s*최고\s*금리|상사법정이율|가계자금대출금리|가중평균대출금리/,
    /금융소비자|금소법|설명\s*받을\s*권리|대리\s*[·ㆍ]?\s*중개|위탁\s*계약|계약\s*체결\s*권한|계약체결권|금융상품판매/,
    /여신금융협회\s*심의필|준법감시인\s*심의필|심의필\s*제/,
    /개인신용평점|신용카드\s*발급이\s*부적정|상환능력|변제할\s*의무|카드이용대금과\s*이에\s*수반/,
    /사업자등록번호|통신판매업신고|호스팅\s*서비스|Copyright|All Rights Reserved|대표이사\s*:/i,
    /고객센터.*1544|1544-\d{4}|대표번호\s*:|전화상담\s*시간|통화요금/,
    /개인정보처리방침|이용약관|이메일\s*무단수집|영상정보처리기기|정도경영|사이버\s*신문고|웹\s*접근성|공정거래위원회/,
    /^(본문 바로가기|회사소개|지속가능경영|사업자몰|B2B|제품\/소모품|가전구독|고객지원|베스트샵|홈스타일|검색어를 입력해 주세요\.?|로그인|비회원 주문조회|사이트맵|AI Chat|맨 위로 가기|패밀리사이트|한국\/한국어|유튜브|인스타그램|페이스북|블로그|카카오톡|LG전자 뉴스룸)$/,
    /로고$/,
  ];
  function trimForLlm(text, maxChars) {
    const lines = normalizeText(text).split("\n").map((l) => l.trim()).filter(Boolean);
    const kept = [];
    const seen = new Set();
    // 페이지 아래 '최근 인기있는 혜택/이벤트' 캐러셀: 다른 기획전 제목·기간이라 이 페이지 혜택 기간으로 오인될 수 있다
    let carousel = false, skipNext = false;
    for (const l of lines) {
      if (/^최근\s*인기\s*있는\s*혜택\s*\/\s*이벤트$/.test(l)) { carousel = true; continue; }
      if (carousel) {
        if (skipNext) { skipNext = false; continue; }
        if (/^이벤트\s*(제목|기간)$/.test(l)) { skipNext = true; continue; }
        if (/^\d+번\s*내용\s*보기$|^(다음|이전)$/.test(l)) continue;
        carousel = false;
      }
      if (BOILERPLATE.some((re) => re.test(l))) continue;
      if (seen.has(l) && l.length < 80) continue; // 짧은 중복 줄(탭 이름, 버튼) 한 번만
      seen.add(l);
      kept.push(l);
    }
    const out = kept.join("\n");
    const limit = maxChars || 40000;
    return { text: out.length > limit ? out.slice(0, limit) : out, truncated: out.length > limit, removed: lines.length - kept.length };
  }

  // 페이지의 '사실' 지문: 금액·할인율·날짜·카드사. 이것이 같으면 문구만 바뀐 것으로 본다.
  const ISSUER_WORDS = /신한|현대카드|KB국민|국민카드|롯데카드|하나카드|우리카드|농협|NH|삼성카드|BC카드|IBK|카카오페이|네이버페이|토스페이|페이코|광주은행|전북은행/g;
  function pageFacts(text) {
    const t = normalizeText(text);
    const facts = new Set();
    for (const a of parseKrwAmounts(t)) facts.add("₩" + a);
    for (const p of parsePercents(t)) facts.add(p + "%");
    for (const m of t.matchAll(/(20\d{2})\s*[.\-/년]\s*(\d{1,2})\s*[.\-/월]\s*(\d{1,2})/g)) facts.add(m[1] + "-" + m[2].padStart(2, "0") + "-" + m[3].padStart(2, "0"));
    for (const m of t.matchAll(/(\d{1,2})\s*[./월]\s*(\d{1,2})\s*일?\s*[~∼-]/g)) facts.add("md" + m[1].padStart(2, "0") + "-" + m[2].padStart(2, "0"));
    for (const m of t.match(ISSUER_WORDS) || []) facts.add("card:" + m);
    for (const m of t.match(/\b[A-Z]{1,4}\d{2,}[A-Z0-9]{2,}\b/g) || []) facts.add("model:" + m);
    for (const [re, code] of PRODUCT_WORDS) if (re.test(t)) facts.add("product:" + code);
    const list = [...facts].sort();
    return { list, count: list.length, hash: contentHash(list.join("|")) };
  }

  // 이전에 뽑은 혜택의 근거 인용이 새 페이지에도 모두 있으면 값이 그대로라고 본다
  function evidenceStillPresent(existing, pageText) {
    const page = squash(pageText);
    const quotes = (existing || []).flatMap((e) => (Array.isArray(e.evidence) ? e.evidence : []).filter((x) => x && x.ok && x.quote).map((x) => x.quote));
    if (!quotes.length) {
      // 인용할 숫자 칸이 없는 항목(무이자 할부 등, 12/02): 제목의 숫자 표기(금액·율·개월)가 모두 원문에 있으면 아직 있는 것으로 본다.
      //  숫자 표기가 없으면 확인할 수 없으므로 false (24시간 규칙을 따름)
      const toks = (existing || []).map((e) => {
        const t = String((e && e.payload && e.payload.title) || (e && e.title) || "");
        return [...(t.match(TITLE_AMOUNT) || []), ...(t.match(TITLE_PERCENT) || []), ...(t.match(/\d+\s*개월/g) || [])];
      });
      return toks.length > 0 && toks.every((ts) => ts.length > 0 && ts.every((s) => page.includes(squash(s))));
    }
    return quotes.every((q) => page.includes(squash(q)));
  }

  // 한국어가 섞인 입력의 대략적인 토큰 수 (보수적으로 1.3자 = 1토큰)
  // 이미지는 고해상도(detail high) 1장에 약 1.1천 토큰(1280×1800 → 타일 6개). 넉넉히 1.2천
  const estimateTokens = (chars, images) => Math.ceil(chars / 1.3) + (images || 0) * 1200 + 4000;

  // 추출 지시 버전: 지시문·응답 스키마의 해시. 지시를 고치면 저절로 바뀐다 (손으로 올리는 번호 없음)
  const EXTRACT_VERSION = contentHash(SYSTEM_PROMPT + "\n" + JSON.stringify(llmSchema()));

  // 렌더 결과를 보고 LLM 이 필요한지 정한다. 필요 없으면 이유(skip)를 돌려준다.
  // q: {prev_hash, prev_facts, existing}, page: {hash, text}
  // 기사·라이브·인사이트 글: 앞부분에 혜택 단어가 없으면 혜택 글이 아니다. 사이트 메뉴의 '이벤트/혜택' 글자는 세지 않는다
  // (11/25: 베스트샵 메뉴 글자 때문에 모든 인사이트가 통과, 지시 버전이 바뀐 기사는 이 판단 없이 LLM 으로 — 호출 39% 가 혜택 0건)
  function isNonBenefitArticle(url, text) {
    if (!ARTICLE_URL.test(url || "")) return false;
    const head = normalizeText(text).slice(0, 3000).replace(/(이벤트\s*\/\s*혜택|혜택\s*\/\s*이벤트)/g, " ");
    return !BENEFIT_WORDS.test(head);
  }

  function decideLlmNeed(q, page, opts) {
    const o = opts || {};
    const now = o.now ? Date.parse(o.now) : Date.now();
    // 이미지 페이지(o.images = 큰 본문 이미지 해시): 사실 지문에 이미지를 넣고(바뀌면 다시 읽음), 글에 금액이 없어도 건너뛰지 않는다 (11/30)
    const factsOf = (t) => { const f = pageFacts(t); if (!o.images) return f; const list = f.list.concat("img:" + o.images); return { list, count: list.length, hash: contentHash(list.join("|")) }; };
    const noNumbers = (f) => !o.images && f.list.filter((x) => x.startsWith("₩") || x.endsWith("%")).length === 0;
    if (isNonBenefitArticle(q.url, page.text)) return { skip: "not_benefit_article", facts: factsOf(page.text) };
    // 추출 지시·스키마가 바뀌었으면(버전 다름) 예전에 LLM 으로 추출한 페이지는 내용이 같아도 다시 추출 (예산 절반 안에서만 — prepare-page)
    if (o.extractVersion && q.last_extracted_at && q.extract_version !== o.extractVersion) {
      const facts = factsOf(page.text);
      if (noNumbers(facts)) return { skip: "no_benefit_numbers", facts };
      return { skip: null, facts, forced: "prompt_changed" };
    }
    // LLM 으로 한 번도 추출하지 못한 페이지(대기열이 last_extracted_at = null 로 줌): '내용 동일·숫자 동일·근거 그대로' 는
    // 예전에 추출했다는 전제라 쓰지 않는다 (11/24: 크레딧 소진으로 추출 못 한 기획전이 계속 건너뜀)
    if (o.extractVersion && "last_extracted_at" in q && !q.last_extracted_at) {
      const facts = factsOf(page.text);
      if (noNumbers(facts)) return { skip: "no_benefit_numbers", facts };
      return { skip: null, facts, forced: "never_extracted" };
    }
    if (q.prev_hash && q.prev_hash === page.hash) return { skip: "same_content" };
    const facts = factsOf(page.text);
    // 강제 재추출: 마지막 LLM 추출이 7일 넘음, 또는 기존 혜택에 대상 제품·조건(eligibility)이 아직 없음
    // 규칙으로 읽은 카드 혜택(parsed_by=rule)은 LLM 추출 결과가 아니므로 '근거 그대로'·'칸 비어 있음' 판단에 쓰지 않는다
    //  (11/24: LLM 추출을 한 번도 못 한 기획전이 카드 혜택 근거만 보고 건너뛰어 나머지 혜택이 수집되지 않음)
    const llmExisting = (q.existing || []).filter((e) => !(e.payload && e.payload.parsed_by === "rule"));
    const stale = q.last_extracted_at && now - Date.parse(q.last_extracted_at) > 7 * 86400000;
    // 칸이 빈 예전 혜택은 하루에 한 번만 강제 재추출 (LLM 이 다시 비워 두면 렌더마다 재추출하던 문제 — 11/26)
    const extractedToday = q.last_extracted_at && now - Date.parse(q.last_extracted_at) < 86400000;
    const missingFields = !extractedToday && llmExisting.some((e) => e.payload && !e.payload.eligibility);
    if (stale || missingFields) {
      if (noNumbers(facts)) return { skip: "no_benefit_numbers", facts };
      return { skip: null, facts, forced: stale ? "weekly" : "missing_fields" };
    }
    if (q.prev_facts && q.prev_facts === facts.hash) return { skip: "same_facts", facts };
    if ((!q.prev_facts || extractedToday) && llmExisting.length && evidenceStillPresent(llmExisting, page.text)) return { skip: "evidence_still_present", facts };
    if (noNumbers(facts)) return { skip: "no_benefit_numbers", facts };
    return { skip: null, facts };
  }

  // ---------------------------------------------------------------- 규칙 기반 분류 검사 (LLM 없이)
  // 혜택 문장에 나온 가전 단어와 구조 필드가 어긋나면 경고. 경고가 있으면 자동 승인하지 않는다.
  const PRODUCT_WORDS = [
    [/식기\s*세척기|식세기/, "DISHWASHER"], [/김치\s*냉장고/, "KIMCHI_REFRIGERATOR"], [/스타일러/, "STYLER"], [/건조기/, "DRYER"],
    [/정수기/, "WATER_PURIFIER"], [/에어컨/, "AIR_CONDITIONER"], [/공기\s*청정기/, "AIR_PURIFIER"], [/제습기/, "DEHUMIDIFIER"],
    [/청소기/, "VACUUM"], [/안마\s*의자/, "MASSAGE"], [/가구|소파|침대|매트리스|식탁/, "FURNITURE"], [/세탁기|워시타워|워시콤보/, "WASHER"],
    [/(?<!김치\s*)냉장고/, "REFRIGERATOR"], [/\bTV\b|티비|올레드|QNED/i, "TV"], [/노트북|그램|모니터/, "PC_MONITOR"],
  ];
  function lintBenefit(b) {
    const w = [];
    const own = [b.title, b.benefit_summary, b.conditions, b.eligible_products_note].filter(Boolean).join("\n");
    const elig = b.eligible_products || [];
    if (!elig.length) w.push("대상 가전이 비어 있음");
    if (elig.length && !elig.includes("ALL")) {
      for (const [re, code] of PRODUCT_WORDS) {
        const m = own.match(re);
        if (m && !elig.includes(code)) w.push(`'${m[0]}' 언급, 대상 가전에 ${LABELS.product[code]} 없음`);
      }
    }
    const rules = b.bundle_rules || [];
    for (const [i, r] of rules.entries()) {
      const req = (r.required_products || []).filter((p) => p !== "ALL");
      if (!r.min_items && !r.min_total_spend && req.length < 2) w.push(`다품목 규칙 ${i + 1}: 개수·금액·필수 품목 조건 없음`);
      if (r.discount_rate == null && r.flat_amount == null && r.per_item_amount == null) w.push(`다품목 규칙 ${i + 1}: 할인 값 없음`);
    }
    if (rules.length && /가구/.test(own) && !rules.some((r) => (r.required_products || []).includes("FURNITURE"))) w.push("가구 결합 문구가 있으나 다품목 규칙에 가구 조건 없음");
    if (b.category === "PAYMENT" && !(b.card_offers || []).length) w.push("결제 혜택인데 카드 혜택 항목 없음");
    for (const [i, o] of (b.card_offers || []).entries()) {
      if (o.rate == null && o.flat_amount == null && o.kind !== "INTEREST_FREE") w.push(`카드 혜택 ${i + 1}: 할인 값 없음`);
    }
    if (isTeaserOnly({ ...b, card_offers: b.card_offers || [], bundle_rules: rules })) w.push("홍보 문구만 있고 조건이 없음 (상세 조건 페이지 확인 필요, 금액 계산에서 제외)");
    // 유의 문구를 혜택으로 뽑은 경우 (11/26 '결합 할인/재구독 할인 등 중복 적용 불가 안내')
    if (/(중복\s*(적용\s*)?불가|적용\s*불가|유의\s*사항|안내)\s*$/.test(String(b.title || "").trim()) && b.max_benefit_amount == null && b.discount_rate_max == null
        && !(b.card_offers || []).some((o) => o && (o.rate != null || o.flat_amount != null)) && !rules.length) {
      w.push("혜택이 아닌 안내 문구 (할인 값 없음)");
    }
    // LLM 이 같은 혜택을 한 번 더 뽑으며 '(중복 점검)'·'이미 … 존재합니다' 같은 메모를 단 경우 (12/02 PE00923012 포토리뷰)
    if (/^[(\[]\s*중복/.test(String(b.title || "").trim()) || /이미\s*.{0,20}(동일|같은)\s*혜택이?\s*(존재|있)|이미\s*.{0,30}(으로|로)\s*추출됨/.test(String(b.benefit_summary || ""))) {
      w.push("추출 중복 메모가 섞인 항목 (같은 혜택이 따로 있음)");
    }
    w.push(...collapsedTierWarnings(b), ...maxValueWarnings(b));
    // 쿠폰팩 총액(여러 장의 액면 합계)은 한 번 구매에 받는 최대 혜택이 아니다 (11/24: '총 100만원 앱전용 6종 쿠폰팩')
    const maxQuote = String(((b.evidence || []).find((e) => e && e.field === "max_benefit_amount") || {}).quote || "");
    if (b.max_benefit_amount != null && /총\s*[\d,.]+\s*만?\s*원/.test(maxQuote) && /쿠폰\s*팩|쿠폰\s*\d+\s*종|\d+\s*종\s*쿠폰/.test(maxQuote + "\n" + own)) {
      w.push(`최대 혜택이 쿠폰팩 총액('${maxQuote}') — 한 번 구매에 받는 금액이 아님`);
    }
    return [...new Set(w)];
  }

  // 저장된 혜택을 지금 규칙으로 다시 검사한다 (페이지를 다시 읽을 때마다 → 규칙을 바꾸고 배포하면 저장 데이터에도 자동 반영)
  function relintBenefit(payload, rules, evidence) {
    const p = payload || {}, r = rules || {};
    return lintBenefit({ ...p, card_offers: r.card_offers || p.card_offers || [], bundle_rules: r.bundle_rules || p.bundle_rules || [], evidence: evidence || [] });
  }

  // ---------------------------------------------------------------- 대상 가전 규칙 추정 (LLM 없이)
  // 대상 제품 항목이 생기기 전에 추출된 혜택은 칸이 비어 있다. 페이지 글에서 그 혜택 제목 주변에 적힌 제품명
  // (브랜드명 포함)과 그 페이지의 상품 목록으로 대상 가전을 정한다.
  const BRAND_WORDS = [
    [/워시콤보|미니워시|워시타워|트롬/, "WASHER"], [/휘센/, "AIR_CONDITIONER"], [/코드제로/, "VACUUM"], [/퓨리케어\s*(에어로|공기)/, "AIR_PURIFIER"],
    [/퓨리케어\s*정수기/, "WATER_PURIFIER"], [/시네빔/, "PROJECTOR"], [/엑스붐|사운드바|스피커/, "AUDIO"], [/프라엘/, "BEAUTY"],
    [/힐링미/, "MASSAGE"], [/틔운/, "PLANT"], [/스탠바이미|올레드|QNED|나노셀/i, "TV"], [/슈케이스|슈케어/, "SHOE_CARE"],
    [/광파\s*오븐|전자레인지|인덕션|전기레인지|오븐/, "COOKING"],
    [/리바트|일룸|까사미아|한샘|에이스침대|시몬스|세사리빙|템퍼/, "FURNITURE"],
  ];
  function productsInText(text) {
    const found = new Map();
    for (const [re, code] of [...PRODUCT_WORDS, ...BRAND_WORDS]) {
      const m = String(text || "").match(re);
      if (m && !found.has(code)) found.set(code, m[0]);
    }
    return found; // code → 찾은 단어
  }
  // ---------------------------------------------------------------- 대상 제품·받는 조건 바로잡기 (LLM 없이)
  // LLM 결과를 그대로 믿지 않고 코드로 맞춘다.
  //  1) 받는 조건 유형: 문구의 단어로 다시 분류 (예: '전월 실적 30만원' 은 최소 구매금액이 아니라 전월 카드 실적)
  //  2) 대상 제품: 모델코드는 LGE.COM 상품 정보의 분류를 따르고, 시리즈 이름의 가전 단어로 분류를 고친다
  //  3) eligible_products 는 eligibility.products 와 같아야 한다 (목록이 있는데 '전 제품'이면 목록으로)
  //  4) '사은품/다품목/쿠폰 표시 상품' 처럼 상품마다 표시되는 혜택은 상품 정보의 표시(flag)로 대상 모델을 정한다
  const CONDITION_RULES = [
    [/전월|이용\s*실적|카드\s*실적/, "PREV_MONTH_SPEND"],
    [/자동\s*이체|결제\s*수단|카드로\s*결제|(신한|현대|KB|국민|롯데|하나|우리|농협|NH|삼성|BC)\s*카드|페이\s*결제/, "PAYMENT_METHOD"],
    [/응모|신청|등록\s*필수|접수/, "APPLY_REQUIRED"],
    [/쿠폰.*(다운|발급|받기)|다운로드/, "COUPON_DOWNLOAD"],
    [/리뷰|후기|채널\s*추가|친구\s*추가|앱\s*설치|로그인/, "ACTION_REQUIRED"],
    [/신규|첫\s*구매|첫\s*구독|처음/, "NEW_CUSTOMER"],
    [/임직원|군인|공무원|보훈|신혼|웨딩|이사|학생|사업자|복지/, "TARGET_GROUP"],
    [/1인\s*\d+회|ID\s*당|\d+\s*회\s*(한정|제한)|최대\s*\d+\s*회|선착순/, "LIMIT"],
    [/반납|보상\s*판매|중고\s*보상|폐가전|수거/, "TRADE_IN"],
    [/약정|의무\s*사용|구독\s*기간|\d+\s*년\s*(약정|계약)/, "SUBSCRIPTION_TERM"],
    [/일시불|할부|구독\s*(시|고객|결제)/, "PURCHASE_TYPE"],
    [/LGE\.COM|베스트샵|매장|온라인|앱\s*전용|앱에서/i, "CHANNEL"],
    [/함께\s*구매|동시\s*구매|결합|조합|세트|\+/, "PRODUCT_COMBINATION"],
    [/\d+\s*(개|대|품목)\s*이상/, "MIN_ITEMS"],
    [/까지|이내|기한|마감/, "DEADLINE"],
    [/(\d[\d,.]*\s*(만\s*)?원)\s*이상\s*(구매|결제)|구매\s*금액|결제\s*금액/, "MIN_PURCHASE_AMOUNT"],
  ];
  function retypeCondition(c) {
    const v = String((c && c.value) || "") + " " + String((c && c.quote) || "");
    // 금액 조건이 '전월 실적' 이면 실적, 그 밖에는 원래 유형이 규칙과 충돌할 때만 바꾼다
    for (const [re, type] of CONDITION_RULES) {
      if (re.test(v)) {
        if (type === c.type) return c;
        // 바꾸는 경우는 둘뿐: '전월·실적' 문구는 항상 전월 카드 실적으로, OTHER 는 규칙 유형으로.
        // (구매금액 조건 문구에 '신청' 같은 다른 단어가 섞여도 구매금액 조건은 그대로 둔다)
        if (type === "PREV_MONTH_SPEND" || c.type === "OTHER") return { ...c, type, retyped_from: c.type };
        return c;
      }
    }
    return c;
  }
  function amountOf(c) {
    if (c.amount != null) return c;
    const a = parseKrwAmounts(String(c.value || ""));
    return a.length && /MIN_PURCHASE_AMOUNT|PREV_MONTH_SPEND/.test(c.type) ? { ...c, amount: a[0] } : c;
  }

  const FLAG_BENEFIT = [[/사은품|증정품|기프트/, "gift"], [/다품목|결합|번들|함께\s*구매/, "combo"], [/쿠폰/, "coupon"]];
  function normalizeEligibility(benefit, pageProducts) {
    const b = { ...benefit };
    const e = b.eligibility ? { ...b.eligibility } : { products: [], excluded: [], conditions: [] };
    const fixes = [];
    // 1) 조건 유형
    e.conditions = (e.conditions || []).map(retypeCondition).map(amountOf);
    // 카드 혜택의 금액 조건이 카드 전월 실적 값과 같으면 전월 실적이다
    const prevSpends = (b.card_offers || []).map((o) => o.prev_month_spend).filter((x) => x != null);
    e.conditions = e.conditions.map((c) => (c.type === "MIN_PURCHASE_AMOUNT" && c.amount != null && prevSpends.includes(c.amount) ? { ...c, type: "PREV_MONTH_SPEND", retyped_from: c.type } : c));
    for (const c of e.conditions) if (c.retyped_from) fixes.push(`조건 유형 ${c.retyped_from}→${c.type}: ${c.value}`);
    // 2) 모델 분류
    const byModel = new Map((pageProducts || []).map((x) => [String(x.model_code).toUpperCase(), x]));
    const regrouped = new Map();
    for (const entry of e.products || []) {
      const fromSeries = productsInText((entry.series || []).join(" ") + " " + (entry.note || ""));
      for (const m of entry.models || []) {
        const known = byModel.get(String(m).toUpperCase());
        const code = known && known.product && known.product !== "OTHER" ? known.product : (fromSeries.size === 1 ? [...fromSeries.keys()][0] : entry.product);
        if (!regrouped.has(code)) regrouped.set(code, { product: code, series: [], models: [], min_price: entry.min_price ?? null, note: entry.note || null });
        regrouped.get(code).models.push(m);
        if (code !== entry.product) fixes.push(`모델 ${m}: ${entry.product}→${code}`);
      }
      if (!(entry.models || []).length) {
        const code = fromSeries.size === 1 ? [...fromSeries.keys()][0] : entry.product;
        if (!regrouped.has(code)) regrouped.set(code, { product: code, series: [], models: [], min_price: entry.min_price ?? null, note: entry.note || null });
        if (code !== entry.product) fixes.push(`시리즈 '${(entry.series || []).join(", ")}': ${entry.product}→${code}`);
      }
      // 시리즈는 그 시리즈 이름에 맞는 가전으로
      for (const s of entry.series || []) {
        const f = productsInText(s);
        const code = f.size === 1 ? [...f.keys()][0] : entry.product;
        const target = regrouped.get(code) || regrouped.get(entry.product);
        if (target && !target.series.includes(s)) target.series.push(s);
      }
    }
    // 4) 상품마다 표시되는 혜택: 상품 정보의 표시로 대상 모델을 정한다
    const ownText = [b.title, b.benefit_summary, b.conditions].join(" ");
    // '표시 상품/대상 상품' 이라고 적혀 있을 때만 상품 정보 표시로 정한다 (사이트 전체 쿠폰을 상품 쿠폰으로 오해하지 않게)
    const marked = (e.conditions || []).some((c) => /표시\s*(상품|제품)|대상\s*(상품|제품)|적용\s*(상품|제품)/.test(String(c.value || "") + " " + String(c.quote || "")))
      || /표시\s*(상품|제품)|대상\s*(상품|제품)/.test(ownText);
    const genericTarget = marked || (!regrouped.size && /^(사은품|다품목\s*할인|다품목\s*구매\s*혜택|결합\s*할인)$/.test(String(b.title || "").split("·").pop().trim()));
    if (genericTarget && (pageProducts || []).length) {
      for (const [re, flag] of FLAG_BENEFIT) {
        if (!re.test(ownText)) continue;
        if (flag === "coupon" && !marked) break;
        const hit = (pageProducts || []).filter((x) => (flag === "coupon" ? (x.coupon_amount || 0) > 0 : x.flags && x.flags[flag]));
        if (hit.length) {
          regrouped.clear();
          for (const x of hit) {
            const code = x.product || "OTHER";
            if (!regrouped.has(code)) regrouped.set(code, { product: code, series: [], models: [], min_price: null, note: "상품 정보 표시(" + flag + ")" });
            regrouped.get(code).models.push(x.model_code);
          }
          fixes.push(`대상 모델 ${hit.length}개를 상품 정보 표시(${flag})로 정함`);
        }
        break;
      }
    }
    e.products = [...regrouped.values()];
    // 3) eligible_products 를 대상 제품 목록과 맞춘다
    const listCodes = [...new Set(e.products.map((x) => x.product).filter((x) => x && x !== "OTHER" && x !== "ALL"))];
    if (listCodes.length) {
      const before = JSON.stringify(b.eligible_products || []);
      b.eligible_products = listCodes;
      if (before !== JSON.stringify(listCodes)) fixes.push(`대상 가전 ${before}→${JSON.stringify(listCodes)}`);
    }
    b.eligibility = e;
    if (fixes.length) b.normalize_fixes = fixes;
    return b;
  }

  // ---------------------------------------------------------------- 페이지의 '대상 제품' 안내 칸 (LLM 없이)
  // 기획전 페이지에는 보통 "대상 제품 / 구매 기간 / 참여 방법" 같은 안내 칸이 있다. 대상 제품 칸의 줄을 원문 그대로 가져오고
  // 괄호 안 모델 계열(90U/95U/95TP)과 모델코드를 뽑아 페이지 상품 목록의 실제 모델과 연결한다.
  // 제목 줄은 '대상 제품' 그 자체이거나 '대상 제품 : 내용', 또는 '이달의 가전/추천 모델' 섹션이어야 한다 ('대상 제품은 현재 일시 품절입니다' 같은 문장은 제외)
  const TARGET_HEAD = /^(대상\s*(제품|모델|상품|가전)|적용\s*(제품|모델|상품)|행사\s*(제품|모델|상품)|참여\s*(제품|모델)|해당\s*(제품|모델))\s*(?:[:：]\s*(.*))?$/;
  const SPOTLIGHT_HEAD = /(이달의\s*가전|MD\s*추천\s*(?:가전|제품|모델)|추천\s*(?:제품|모델|가전)|대표\s*(?:제품|모델|가전))\s*(?:[:：]\s*(.*))?$/;
  const NEXT_HEAD = /^(구매\s*기간|행사\s*기간|이벤트\s*기간|응모\s*기간|기간|참여\s*방법|응모\s*방법|신청\s*방법|구매\s*방법|참여\s*대상|대상\s*고객|이벤트\s*대상|유의\s*사항|이벤트\s*유의\s*사항.*|꼭\s*확인|구매\s*혜택|LGE\.COM\s*단독.*|혜택\s*(내용|안내|지급)?|참여\s*혜택|지급\s*(일정|방법|시기|기준|일자)|리뷰\s*작성\s*기간|당첨|발표|문의|경품|사은품\s*안내|혜택\s*더\s*보기|더\s*보기|구매하기)\s*[:：]?\s*$/;
  // 안내 칸 안에 섞이는 화면 문구 (상품 카드 버튼·가격·품절 표시 등)
  const TARGET_NOISE = /품절|장바구니|구매하기|찜하기|비교하기|알림\s*신청|쿠폰\s*받기|자세히\s*보기|더\s*보기|바로\s*가기|^\d[\d,]*\s*원$|^\d+(\.\d+)?\s*%$|리뷰\s*\(?\d|별점|^NEW$|^BEST$|^\d+$/;
  // 다음 혜택의 머리줄('선납 할인 최대 4%'): 짧고 금액·율과 혜택 낱말이 있고 대상 낱말은 없는 줄 → '전 모델' 칸이 여기서 끝난다 (12/02)
  //  ('LG 그램 AI 2026 구매 대상 5만P 증정' 같은 구간별 대상 줄은 대상 칸에 남긴다)
  const BENEFIT_HEADLINE = (l) => l.length <= 30 && /\d[\d,.]*\s*(%|만\s*P|만\s*원|원|P)/.test(l) && /할인|적립|증정|캐시백|혜택/.test(l) && !/대상|제품|모델/.test(l);
  function extractTargetSections(text) {
    const lines = normalizeText(text).split("\n").map((l) => l.trim());
    const out = [];
    let offset = 0;
    const offsets = lines.map((l) => { const o = offset; offset += l.length + 1; return o; });
    for (let i = 0; i < lines.length; i++) {
      const m = lines[i].match(TARGET_HEAD);
      const sm = !m && lines[i].match(SPOTLIGHT_HEAD);
      if ((!m && !sm) || lines[i].length > 60) continue;
      const body = [];
      const capM = m || sm;
      const rest = (capM[capM.length - 1] || "").trim();
      if (rest) body.push(rest);
      const maxSpan = sm ? 20 : 12;
      for (let j = i + 1; j < lines.length && j <= i + maxSpan; j++) {
        const l = lines[j];
        if (!l) continue;
        if (NEXT_HEAD.test(l) || TARGET_HEAD.test(l) || SPOTLIGHT_HEAD.test(l) || NOTICE_HEAD.test(l) || l.length > 200) break;
        if (body.length && ALL_PRODUCTS_WORDS.test(body[0]) && BENEFIT_HEADLINE(l)) break;
        if (TARGET_NOISE.test(l)) continue;
        body.push(l);
      }
      if (body.length) {
        const heading = sm ? sm[1].trim() : lines[i].replace(/[:：].*$/, "").trim();
        // '[첫 구독 최대 10만P 유의사항]' 안에 있는 대상 줄이면 그 머리줄 (그 혜택에만 붙인다, 12/02)
        let notice = null;
        for (let j = i - 1; j >= 0 && j >= i - 12; j--) {
          if (NOTICE_STOP.test(lines[j])) break;
          if (NOTICE_HEAD.test(lines[j])) { notice = lines[j]; break; }
        }
        out.push({ at: offsets[i], heading, spotlight: Boolean(sm), notice, lines: body.slice(0, 12) });
      }
    }
    return out;
  }
  // 대상 제품 줄 → 모델 계열·모델코드·가전 종류
  function parseTargetLines(lines) {
    const text = (lines || []).join("\n");
    const families = new Set();
    for (const m of text.matchAll(/\(([^)]{2,60})\)/g)) {
      for (const tok of m[1].split(/[\/,·\s]+/)) {
        const t = tok.trim().toUpperCase();
        if (/^[A-Z0-9-]{2,8}$/.test(t) && /\d/.test(t) && /[A-Z]/.test(t)) families.add(t);
      }
    }
    const models = new Set((text.match(/\b[A-Z]{1,4}\d{2,}[A-Z0-9-]{2,}\b/g) || []).map((x) => x.toUpperCase()));
    for (const m of text.matchAll(/제품\s*모델명\s*[:：]\s*([A-Z0-9][A-Z0-9.-]{4,24})/gi)) models.add(m[1].toUpperCase());
    for (const m of text.matchAll(/\b(?=[A-Z0-9-]*[A-Z])(?=[A-Z0-9-]*\d)[A-Z0-9][A-Z0-9-]{5,20}\b/g)) models.add(m[0].toUpperCase());
    for (const m of models) families.delete(m);
    return { families: [...families], models: [...models], products: [...productsInText(text).keys()] };
  }
  // 이 혜택에 해당하는 안내 칸: 하나면 그것, 여럿이면 혜택 제목이 나온 위치 뒤(또는 직전 스포트라이트)에서 가장 가까운 것
  // (카드·결제 혜택에는 스포트라이트/대상 칸을 붙이지 않아 기획전 전체 대상과 섞이지 않게)
  function titleProbe(payload, text) {
    const core = String((payload && payload.title) || "").split("·").pop().trim();
    for (const len of [16, 10, 6]) {
      const probe = core.slice(0, len);
      // 'LGE.CO' 같은 영문 조각은 페이지 곳곳에 있어 위치 근거가 못 된다 → 한글 두 글자 이상 (12/02)
      if (probe.length >= 4 && /[가-힣].*[가-힣]/.test(probe) && text.indexOf(probe) >= 0) return probe;
    }
    return null;
  }
  function targetSectionFor(payload, pageText, sections, onlyBenefit, others) {
    if (!sections || !sections.length) return null;
    const isPayment = Boolean(payload && (payload.category === "PAYMENT" || (payload.card_offers || []).length > 0));
    const pool = (isPayment ? sections.filter((s) => !s.spotlight) : sections).filter((s) => !s.notice || noticeFits(s.notice, payload));
    if (!pool.length) return null;
    if (pool.length === 1 && onlyBenefit && !isPayment) return pool[0];
    // '[X 유의사항]' 머리줄이 이 혜택을 가리키는 칸이 하나면 그것 (머리줄이 위치보다 강한 근거. 제목이 원문과 달라 위치를 못 찾을 때도, 12/02 PE00721001)
    const byNotice = pool.filter((s) => s.notice);
    if (byNotice.length === 1) return byNotice[0];
    const text = normalizeText(pageText || "");
    const ownProbe = titleProbe(payload, text);
    const at = ownProbe ? text.indexOf(ownProbe) : -1;
    if (at < 0) return null;
    const after = pool.filter((s) => s.at >= at).sort((a, b) => a.at - b.at)[0];
    // '전 모델' 칸은 바로 앞 혜택 것: 사이에 다른 혜택 제목이 있으면 그 혜택의 칸이다 (12/02 첫 구독 '전 모델' 이 선납·결합에 붙음)
    //  제목이 칸 바로 위(800자 안)에 다시 나와야 하고, 칸 아래에 나오는 혜택에는 붙이지 않는다 (맨 위 요약 줄은 근거가 아님)
    const isAll = (s) => ALL_PRODUCTS_WORDS.test(String(s.lines[0] || ""));
    //  ('[X 유의사항]' 안의 칸은 머리줄로 이미 X 혜택 것이라 확인했으므로 이 검사를 하지 않는다)
    if (after && isAll(after) && !after.notice) {
      const near = text.lastIndexOf(ownProbe, after.at);
      if (after.at - near > 800) return null;
      const between = text.slice(near, after.at).split("\n").slice(1).join("\n");
      const other = (others || []).map((o) => titleProbe(o, text)).filter(Boolean);
      if (other.some((pr) => between.includes(pr))) return null;
    }
    if (after && after.at - at < 1500) return after;
    if (!isPayment) {
      const before = pool.filter((s) => s.at <= at && !isAll(s)).sort((a, b) => b.at - a.at)[0];
      if (before && at - before.at < 800) return before;
    }
    return null;
  }
  // 유의사항 머리줄의 낱말(일반어 제외)이 혜택 제목·요약에 모두 있어야 그 혜택의 유의사항이다
  const NOTICE_GENERIC = new Set(["최대", "혜택", "할인", "이벤트", "쿠폰", "공통", "기타", "구매", "안내", "및", "관련", "행사", "프로모션"]);
  function noticeFits(head, payload) {
    const toks = String(head || "").replace(/[[\]]/g, " ").replace(/유의\s*사항/g, " ").split(/\s+/).map(squash).filter((t) => t && !NOTICE_GENERIC.has(t));
    if (!toks.length) return true;
    const own = squash([payload && payload.title, payload && payload.benefit_summary].filter(Boolean).join(" "));
    return toks.every((t) => own.includes(t));
  }
  // 다시 읽을 때 이번 원문의 대상 칸으로 바꿀 값 (없어졌으면 지움). 저장된 값과 같으면 null
  const TARGET_KEYS = ["target_text", "target_heading", "target_families", "target_models", "target_products"];
  function freshTargetFields(stored, t) {
    const s = stored || {};
    const next = {};
    for (const k of TARGET_KEYS) next[k] = t && t[k] != null ? t[k] : null;
    return TARGET_KEYS.some((k) => JSON.stringify(s[k] ?? null) !== JSON.stringify(next[k])) ? next : null;
  }
  // 페이지 상품 목록에서 대상 모델 고르기
  function matchTargetModels(target, pageProducts) {
    if (!target) return [];
    const list = pageProducts || [];
    const codes = new Set((target.models || []).map((x) => x.toUpperCase()));
    const fams = (target.families || []).map((x) => x.toUpperCase());
    let hit = list.filter((x) => codes.has(String(x.model_code).toUpperCase()) || fams.some((f) => String(x.model_code).toUpperCase().includes(f)));
    if (!hit.length && (target.products || []).length) hit = list.filter((x) => target.products.includes(x.product));
    return hit;
  }
  // 이 페이지의 혜택들에 대상 제품 안내 칸(원문)과 모델 계열을 붙인다 (기존 혜택·새 추출 모두)
  function annotateTargets(benefits, pageText) {
    const sections = extractTargetSections(pageText);
    if (!sections.length) return [];
    return (benefits || []).map((e) => {
      const others = (benefits || []).filter((o) => o !== e).map((o) => o.payload || o);
      const s = targetSectionFor(e.payload || e, pageText, sections, (benefits || []).length === 1, others);
      if (!s) return null;
      const parsed = parseTargetLines(s.lines);
      return { program_id: e.program_id, target_text: s.lines, target_heading: s.heading, target_families: parsed.families, target_models: parsed.models, target_products: parsed.products };
    }).filter(Boolean);
  }

  // ---------------------------------------------------------------- 카드·간편결제 혜택 규칙 파서 (LLM 없이)
  // 기획전의 결제 혜택 줄과 '유의사항'을 펼쳤을 때 나오는 줄에서 카드 혜택을 원문 그대로 읽는다.
  // 모든 숫자는 그 줄을 근거 인용(evidence)으로 갖고, 종료일이 원문에 없으면 null(상시)로 둔다 (추측 금지).
  const ISSUER_NAMES = [
    [/신한/, "SHINHAN"], [/현대/, "HYUNDAI"], [/KB\s*국민|국민|KB/, "KB"], [/롯데|로카/, "LOTTE"], [/우리/, "WOORI"], [/하나/, "HANA"],
    [/NH|농협/, "NH"], [/삼성/, "SAMSUNG"], [/비씨|BC/, "BC"], [/IBK|기업은행/, "IBK"],
    [/카카오\s*페이/, "KAKAOPAY"], [/네이버\s*페이/, "NAVERPAY"], [/토스\s*페이/, "TOSSPAY"], [/페이코/, "PAYCO"],
  ];
  const issuerOf = (s) => { for (const [re, code] of ISSUER_NAMES) if (re.test(s)) return code; return null; };
  const KIND_OF = (word, isPay) => /적립/.test(word) ? "POINT" : /캐시백/.test(word) ? "CASHBACK" : /청구/.test(word) ? "BILLING_DISCOUNT" : isPay ? "INSTANT_DISCOUNT" : "BILLING_DISCOUNT";
  const toWon = (num, unit) => Math.round(Number(String(num).replace(/,/g, "")) * (/만/.test(unit || "") ? 10000 : 1));
  const EXCLUDE_WORDS = [[/체크/, "CHECK_CARD"], [/법인|기업/, "CORPORATE"], [/기프트|선불|충전|바우처/, "GIFT_CARD"]];
  // 유의사항 구간 머리줄: "결제일 할인 유의사항", "[TV 2% 추가 할인 쿠폰 유의사항]" (버튼 문구 "유의사항 확인하기"는 아님)
  const NOTICE_HEAD = /^\[?\S.{0,39}?\s*유의\s*사항\]?$/;
  // 화면 표시용으로만 빼는 법정 고지(연체·신용평점·심의필 등). 혜택을 받는 조건이 아니다
  const LEGAL_NOISE = /연체|신용\s*평점|금융\s*소비자|심의필|상환|모집\s*업무|대리|중개|계약\s*체결|위탁\s*계약|약정\s*금리|금융\s*상품\s*설명서|^-\s/;
  // 세부 조건을 카드사 홈페이지·약관으로 넘기는 줄 → 페이지만으로는 조건을 다 알 수 없다
  const DEFERRED = /(적용\s*기준|이용\s*조건|자세한\s*내용).*홈페이지/;
  const PERIOD = /(프로모션|행사|이벤트|진행|혜택|기획전)\s*기간\s*[:：]?\s*\(?\s*(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})[^~∼\n]*[~∼\-]\s*(?:(\d{4})\.\s*)?(\d{1,2})\.\s*(\d{1,2})/;
  const CARD_LINE = /^(.+?)\s+(\d[\d,.]*)\s*(만\s*원?|원)\s*이상\s*결제\s*시\s*(\d[\d,.]*)\s*(만\s*원?|원|%)\s*(캐시백|청구\s*할인|할인|적립)/;
  const PAY_LINE = /^([가-힣A-Za-z]+\s*페이)\s*결제\s*시\s*(\d+(?:\.\d+)?)\s*%\s*(할인|적립|캐시백)/;
  const BILL_LINE = /^(?:카드\s*)?결제일\s*할인\s*(?:최대\s*)?(\d+(?:\.\d+)?)\s*%$/;
  const pad2 = (n) => String(n).padStart(2, "0");

  // 유의사항이 아닌 본문이 다시 시작되는 줄: 기획전 상품 목록·인기 이벤트 캐러셀·사이트 하단
  //  (11/24 PE00714002: 마지막 유의사항 뒤 '상품 135개' 상품 목록 전체가 네이버페이 조건으로 들어감)
  const NOTICE_STOP = /^상품\s*[\d,]+\s*개$|^최근\s*인기\s*있는\s*혜택\s*\/\s*이벤트$|^혜택\s*\/\s*이벤트\s*홈$|^(본문 바로가기|회사소개|사이트맵)$/;
  // 유의사항 머리줄부터 다음 머리줄 전까지를 한 구간으로
  function noticeSections(lines) {
    const out = [];
    let cur = null;
    for (const l of lines) {
      if (NOTICE_HEAD.test(l)) { cur = { head: l, lines: [] }; out.push(cur); continue; }
      if (NOTICE_STOP.test(l)) { cur = null; continue; }
      if (cur) cur.lines.push(l);
    }
    return out;
  }

  function parseCardBenefits(text, opts) {
    const o = opts || {};
    const channel = o.channel || "LGE.COM";
    const lines = normalizeText(text || "").split("\n").map((l) => l.trim()).filter(Boolean);
    const pagePeriod = extractPagePeriod(text);
    const secs = noticeSections(lines);
    const isHeadline = (l) => CARD_LINE.test(l) || PAY_LINE.test(l) || BILL_LINE.test(l);
    // 혜택 이름이 머리줄에 있거나, 구간 안의 줄이 그 이름으로 시작하는 구간, 또는 '카카오페이 X 비씨카드' 앞부분과 맞는 구간
    const secFor = (name) => {
      const n = squash(name);
      const hit = secs.find((s) => squash(s.head).includes(n))
        || secs.find((s) => s.lines.some((l) => squash(l).startsWith(n) && !isHeadline(l) && !/보기$/.test(l)));
      if (hit) return hit;
      const headPart = String(name || "").split(/\s*[xX×·/]\s*/)[0].trim();
      const hn = squash(headPart);
      if (hn.length >= 3 && hn !== n) {
        return secs.find((s) => squash(s.head).includes(hn)) || null;
      }
      return null;
    };
    // 페이지 전체에 걸리는 조건 (기획전 행사 모델 한정, 회원 한정)
    const pageWide = [...new Set(lines.filter((l) => /모든\s*혜택은.*(기획전|행사).*(모델|제품)에\s*한하여\s*적용/.test(l) || /모든\s*혜택은\s*LG\s*전자\s*회원에\s*한해/.test(l)))]
      .map((l) => ({ type: /회원에\s*한해/.test(l) ? "MEMBERSHIP" : "OTHER", value: l, amount: null, quote: l }));
    const out = [];
    const mk = (title, offers, conditions, extra) => ({
      title, category: "PAYMENT", sub_category: "카드·간편결제", acquisition_type: "DIRECT_ONLINE", channels: [channel],
      purchase_type: [], target_audience: ["ALL"], benefit_summary: title, max_benefit_amount: null, discount_rate_max: null,
      conditions: conditions.map((c) => c.value).join(" / "), required_verification: null, how_to_claim: [], stackable_rules: "",
      trap_warnings: [], landing_url: o.url || "", valid_from: null, valid_until: null, coupon_validity_days: null,
      card_offers: offers, bundle_rules: [], stack: { stack_group: null, exclusive_with: [], stackable_with: [], exclusive_types: [], stackable_types: [], note: null },
      eligibility: { products: [], excluded: [], conditions }, evidence: [], parsed_by: "rule", is_new_program: true, program_id: "", detail_missing: [],
      ...(extra || {}),
    });
    const ev = (b, field, quote) => b.evidence.push({ field, quote, source: "text" });
    // 구간의 나머지 줄은 지우지 않고 원문 그대로 조건으로 남긴다 (법정 고지만 뺌)
    const restOf = (sec, used) => (sec ? sec.lines : []).filter((l) => !used.includes(l) && !LEGAL_NOISE.test(l) && !NOTICE_HEAD.test(l))
      .map((l) => ({ type: "OTHER", value: l, amount: null, quote: l }));
    const missingOf = (sec, offers, noSecWhy) => {
      const why = [];
      if (!sec) why.push(noSecWhy);
      for (const l of (sec ? sec.lines : []).filter((x) => DEFERRED.test(x))) why.push("세부 조건이 외부 안내로 넘어감: " + l);
      if (offers.some((x) => x.rate != null && x.cap == null)) why.push("할인·적립 한도 안내 없음");
      return why;
    };
    const blankOffer = { card_product_id: null, flat_amount: null, cap: null, min_spend: null, prev_month_spend: null, commitment_spend: null,
      commitment_months: null, months: null, new_customer_only: false, dormant_months: null, installment_months: [], purchase_types: [], excludes: [], stack_group: null };

    for (const line of lines) {
      if (line.length > 120 || /최대|보기$|자세히|바로\s*가기/.test(line) || out.some((b) => b.title === line)) continue;
      // ① ○○카드 N만원 이상 결제 시 M만원/K% 캐시백·할인·적립 (특정 카드 상품의 혜택)
      let m = line.match(CARD_LINE);
      if (m) {
        const issuer = issuerOf(m[1]);
        if (!issuer) continue;
        const isRate = m[5] === "%";
        const cardName = m[1].replace(/\s*(플러스\s*서비스\s*)?이용\s*및$/, "").trim();
        const sec = secFor(cardName);
        const sl = sec ? sec.lines : [];
        const capL = sl.find((l) => /최대\s*\d[\d,]*\s*(만\s*원|원)/.test(l));
        const capM = capL && capL.match(/최대\s*(\d[\d,]*)\s*(만\s*원|원)/);
        const periodL = sl.find((l) => PERIOD.test(l));
        const noStackL = sl.find((l) => /신용\s*카드사별\s*혜택.*적용되지\s*않|결제일\s*할인.*중복\s*(지급|적용)\s*불가/.test(l));
        const offer = { ...blankOffer, issuer, card_name: cardName, channel, kind: KIND_OF(m[6], /페이/.test(m[1])),
          rate: isRate ? Number(m[4]) / 100 : null, flat_amount: isRate ? null : toWon(m[4], m[5]),
          min_spend: toWon(m[2], m[3]), cap: capM ? toWon(capM[1], capM[2]) : null };
        const extra = { detail_missing: missingOf(sec, [offer], "카드 유의사항 없음(세부 조건 미확인)") };
        const pm = periodL && periodL.match(PERIOD);
        if (pm) {
          const y1 = Number(pm[2]), mo1 = Number(pm[3]), mo2 = Number(pm[6]);
          const y2 = pm[5] ? Number(pm[5]) : (mo2 < mo1 ? y1 + 1 : y1);
          extra.valid_from = `${y1}-${pad2(mo1)}-${pad2(pm[4])}`;
          extra.valid_until = `${y2}-${pad2(mo2)}-${pad2(pm[7])}`;
        } else if (pagePeriod) {
          extra.valid_from = pagePeriod.from;
          extra.valid_until = pagePeriod.until;
        }
        if (noStackL) extra.stack = { stack_group: null, exclusive_with: [], stackable_with: [], exclusive_types: ["CARD_DISCOUNT"], stackable_types: [], note: noStackL.slice(0, 40) };
        const conds = [{ type: "MIN_PURCHASE_AMOUNT", value: `${m[2]}${m[3].replace(/\s/g, "")} 이상 결제`, amount: offer.min_spend, quote: line },
          { type: "PAYMENT_METHOD", value: cardName + " 결제", amount: null, quote: line }];
        if (/이용\s*및/.test(m[1])) conds.push({ type: "APPLY_REQUIRED", value: m[1].replace(/^.*?(\S+\s*서비스)\s*이용\s*및$/, "$1 이용"), amount: null, quote: line });
        const b = mk(line, [offer], [...conds, ...restOf(sec, []), ...pageWide], extra);
        ev(b, "card_offers[0].min_spend", line);
        ev(b, isRate ? "card_offers[0].rate" : "card_offers[0].flat_amount", line);
        if (capM) ev(b, "card_offers[0].cap", capL);
        if (pm) { ev(b, "valid_from", periodL); ev(b, "valid_until", periodL); }
        else if (pagePeriod) { ev(b, "valid_from", pagePeriod.quote); ev(b, "valid_until", pagePeriod.quote); }
        out.push(b);
        continue;
      }
      // ② ○○페이 결제 시 K% 할인/적립 (+ 그 페이의 유의사항: 최소 결제액·최대 금액·기간·중복)
      m = line.match(PAY_LINE);
      if (m) {
        const issuer = issuerOf(m[1]);
        if (!issuer) continue;
        const sec = secFor(m[1]);
        const sl = sec ? sec.lines : [];
        const MIN = /(\d[\d,]*)\s*(만\s*원|원)\s*이상\s*결제/;
        const minL = sl.find((l) => squash(l).startsWith(squash(m[1])) && MIN.test(l)) || sl.find((l) => MIN.test(l));
        const capL = sl.find((l) => /최대\s*\d[\d,]*\s*(만\s*원|원)/.test(l));
        const periodL = sl.find((l) => PERIOD.test(l));
        const noStackL = sl.find((l) => /신용\s*카드사별\s*혜택.*적용되지\s*않/.test(l));
        const minM = minL && minL.match(MIN);
        const capM = capL && capL.match(/최대\s*(\d[\d,]*)\s*(만\s*원|원)/);
        const offer = { ...blankOffer, issuer, card_name: m[1], channel, kind: KIND_OF(m[3], true), rate: Number(m[2]) / 100,
          min_spend: minM ? toWon(minM[1], minM[2]) : null, cap: capM ? toWon(capM[1], capM[2]) : null };
        const extra = { detail_missing: missingOf(sec, [offer], "유의사항 없음(조건 미확인)") };
        const pm = periodL && periodL.match(PERIOD);
        if (pm) {
          const y1 = Number(pm[2]), mo1 = Number(pm[3]), mo2 = Number(pm[6]);
          const y2 = pm[5] ? Number(pm[5]) : (mo2 < mo1 ? y1 + 1 : y1);
          extra.valid_from = `${y1}-${pad2(mo1)}-${pad2(pm[4])}`;
          extra.valid_until = `${y2}-${pad2(mo2)}-${pad2(pm[7])}`;
        } else if (pagePeriod) {
          extra.valid_from = pagePeriod.from;
          extra.valid_until = pagePeriod.until;
        }
        if (noStackL) extra.stack = { stack_group: null, exclusive_with: [], stackable_with: [], exclusive_types: ["CARD_DISCOUNT"], stackable_types: [], note: noStackL.slice(0, 40) };
        const conds = [{ type: "PAYMENT_METHOD", value: m[1] + " 결제", amount: null, quote: line }];
        if (minM) conds.push({ type: "MIN_PURCHASE_AMOUNT", value: `${minM[1]}${minM[2].replace(/\s/g, "")} 이상 결제`, amount: offer.min_spend, quote: minL });
        const b = mk(line, [offer], [...conds, ...restOf(sec, minM ? [minL] : []), ...pageWide], extra);
        ev(b, "card_offers[0].rate", line);
        if (minM) ev(b, "card_offers[0].min_spend", minL);
        if (capM) ev(b, "card_offers[0].cap", capL);
        if (pm) { ev(b, "valid_from", periodL); ev(b, "valid_until", periodL); }
        else if (pagePeriod) { ev(b, "valid_from", pagePeriod.quote); ev(b, "valid_until", pagePeriod.quote); }
        out.push(b);
        continue;
      }
      // ③ 카드 결제일 할인 K% (+ 결제일 할인 유의사항의 대상 카드·한도·제외·중복, 나머지 줄도 그대로)
      m = line.match(BILL_LINE);
      if (m) {
        const sec = secFor("결제일 할인");
        const sl = sec ? sec.lines : lines;
        const billTargets = sl.find((l) => /결제일\s*할인\s*대상\s*카드\s*[:：]/.test(l));
        if (!billTargets) continue;
        const billLimit = sl.find((l) => /결제일\s*할인.*월\s*\d[\d,]*\s*만\s*원\s*한도/.test(l));
        const billExclude = sl.find((l) => /결제일\s*할인\s*적용\s*제외\s*[:：]/.test(l));
        const billNoStack = sl.find((l) => /결제일\s*할인.*중복\s*(지급|적용)\s*불가/.test(l));
        const billPeriodL = sl.find((l) => PERIOD.test(l));
        const billPm = billPeriodL && billPeriodL.match(PERIOD);
        const names = billTargets.split(/[:：]/)[1].split(/[\/,·]/).map((s) => s.trim()).filter(Boolean);
        const issuers = [...new Set(names.map(issuerOf).filter(Boolean))];
        const capM = billLimit && billLimit.match(/월\s*(\d[\d,]*)\s*만\s*원\s*한도/);
        const excludes = billExclude ? EXCLUDE_WORDS.filter(([re]) => re.test(billExclude)).map(([, c]) => c) : [];
        const offers = issuers.map((issuer) => ({ ...blankOffer, issuer, card_name: null, channel, kind: "BILLING_DISCOUNT", rate: Number(m[1]) / 100,
          cap: capM ? toWon(capM[1], "만") : null, excludes, stack_group: "LGECOM_BILLING" }));
        const conds = [{ type: "PAYMENT_METHOD", value: "대상 카드: " + names.join("/"), amount: null, quote: billTargets }];
        if (billExclude) conds.push({ type: "OTHER", value: "제외: " + billExclude.split(/[:：]/)[1].trim(), amount: null, quote: billExclude });
        if (billNoStack) conds.push({ type: "LIMIT", value: "카드 서비스와 중복 지급 불가", amount: null, quote: billNoStack });
        const extra = { detail_missing: missingOf(sec, offers, "결제일 할인 유의사항 없음(조건 미확인)") };
        if (billPm) {
          const y1 = Number(billPm[2]), mo1 = Number(billPm[3]), mo2 = Number(billPm[6]);
          const y2 = billPm[5] ? Number(billPm[5]) : (mo2 < mo1 ? y1 + 1 : y1);
          extra.valid_from = `${y1}-${pad2(mo1)}-${pad2(billPm[4])}`;
          extra.valid_until = `${y2}-${pad2(mo2)}-${pad2(billPm[7])}`;
        } else if (pagePeriod) {
          extra.valid_from = pagePeriod.from;
          extra.valid_until = pagePeriod.until;
        }
        if (billNoStack) extra.stack = { stack_group: "LGECOM_BILLING", exclusive_with: [], stackable_with: [], exclusive_types: ["CARD_DISCOUNT"], stackable_types: [], note: billNoStack.slice(0, 30) };
        const used = [billTargets, billExclude, billNoStack].filter(Boolean);
        const b = mk(line, offers, [...conds, ...restOf(sec, used), ...pageWide], extra);
        offers.forEach((_, i) => { ev(b, `card_offers[${i}].rate`, line); if (capM) ev(b, `card_offers[${i}].cap`, billLimit); });
        if (billPm) { ev(b, "valid_from", billPeriodL); ev(b, "valid_until", billPeriodL); }
        else if (pagePeriod) { ev(b, "valid_from", pagePeriod.quote); ev(b, "valid_until", pagePeriod.quote); }
        out.push(b);
      }
    }
    return out;
  }

  // ---------------------------------------------------------------- 구독 제휴카드 전월 실적 단계표 (LLM 없음, 12/03)
  // 카드혜택 페이지 '구독 제휴카드' 탭('[하나] 카드명' 구간, '셀 | 셀' 표)과 구독혜택 페이지('카드명 / 기간 / 전월 실적' 구간, 탭으로 나뉜 표)의
  // '전월 실적 | 기본 서비스 | (프로모션 혜택 | 혜택 합계)' 표를 행 그대로 읽는다. 전월 실적은 prev_month_spend 다(결제 금액 min_spend 가 아님).
  // LLM 은 단계를 빠뜨리거나(하나 100만원) 카드를 통째로 빠뜨렸다(구독엔로카·우리 Platinum·광주).
  //  · 프로모션은 원문 숫자로 '기본 + 프로모션 = 합계' 가 맞는 행만 따로 한 건으로 (포인트·'-' 칸은 건너뜀, 합계가 범위면 안 읽음)
  //  · 상세 표가 없는 카드(요약 '월 최대' 만 있는 카드)는 만들지 않는다 — '월 최대' 는 기본 + 프로모션 합계라 기본 금액이 아니다
  //  · 기간은 그 카드 구간의 '기간' 줄(줄 전체가 날짜 범위)만. 심의필 유효기간은 기간이 아니다
  const SUB_TIER_ROW = /^(?:(\d[\d,]*)\s*만\s*원\s*이상(?:\s*(\d[\d,]*)\s*만\s*원\s*미만)?|무실적\s*기간\s*(?:\([^)]*\))?)\s*(?:\|\s*)?(.*)$/;
  const SUB_DATE_LINE = /^(?:프로모션\s*기간\s*[:：]\s*)?(20\d{2})\.\s*(\d{1,2})\.\s*(\d{1,2})\s*[~∼]\s*(?:(20\d{2})\.\s*)?(\d{1,2})\.\s*(\d{1,2})$/;
  const SUB_BRACKET = /^\[([^\]]{1,8})\]\s*(\S.*)$/;
  const SUB_HEAD = (l, next) => /^전월\s*실적/.test(l) && (/(기본|카드)\s*서비스/.test(l) || (/^전월\s*실적$/.test(l) && /(기본|카드)\s*서비스/.test(next || "")));
  const SUB_STOP = /^\[숨은\s*탭|선납|^한눈에\s*보는/;
  const SUB_EXAMPLE = /^\(?\s*(예\)|예\.|EX\.|\[예시\])/i;
  const SUB_CAPTION = /내용을\s*확인|상세\s*내용|자세히\s*보기|^유의\s*사항\s*>?$/;
  // 프로모션에만 붙는 줄 / 프로모션에도 붙는 줄('최초 카드발급 후 …' 는 기본 서비스에도 해당)
  const SUB_PROMO_ONLY = /프로모션|추가\s*(청구\s*)?할인|^대상\s*[:：]/;
  const SUB_PROMO = /프로모션|최초|추가\s*(청구\s*)?할인|^대상\s*[:：]/;
  const SUB_COND = /※|필수|필요|해야|신청|등록|중복|제외|한도|가족\s*카드|적용\s*불가|제공\s*안\s*됨|포함되지/;
  const SUB_DEFERRED = /(적용\s*기준|이용\s*조건|자세한\s*내용).*(홈페이지|상품\s*설명서|상품\s*안내장|상품\s*공시실)|실적\s*및\s*한도는/;
  const won3 = (n) => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ",") + "원";
  // 행의 금액 칸: '|' 로 나뉘면 칸대로, 아니면(탭이 공백이 된 표) 숫자 앞 공백으로. 빈 칸·'-'·'N포인트' 는 건너뛰고 첫 글 칸(비고)에서 멈춘다
  function subCells(rest) {
    const cells = /\|/.test(rest) ? rest.split("|") : rest.split(/(?<![~∼])\s+(?=\d)/);
    const amounts = [];
    let note = null;
    for (const raw of cells) {
      const c = raw.trim();
      if (!c || c === "-" || /^[\d,]+\s*포인트$/.test(c)) continue;
      const m = c.match(/^(\d[\d,]*)\s*원(?:\s*[~∼]\s*(\d[\d,]*)\s*원)?$/);
      if (!m) { note = c; break; }
      amounts.push(Number(m[1].replace(/,/g, "")));
      if (m[2]) amounts.push(Number(m[2].replace(/,/g, "")));
    }
    return { amounts, note };
  }
  function parseSubscriptionCards(text, opts) {
    const o = opts || {};
    const lines = normalizeText(text || "").split("\n").map((l) => l.trim()).filter(Boolean);
    // 구간 시작: '[발급사] …' 줄, 또는 '카드명 ⏎ 날짜 범위 ⏎ 전월 실적' (구독혜택 페이지). '[숨은 탭' 에서 끊는다
    const starts = [];
    lines.forEach((l, i) => {
      if (/^\[숨은\s*탭/.test(l)) { starts.push({ i, stop: true }); return; }
      const b = l.match(SUB_BRACKET);
      if (b && (issuerOf(b[1]) || /전북|광주|경남/.test(b[1]))) { starts.push({ i, bracket: b[1], head: b[2] }); return; }
      if (l.length <= 40 && (/카드|LG\s*전자/.test(l) || issuerOf(l)) && SUB_DATE_LINE.test(lines[i + 1] || "") && /^전월\s*실적$/.test(lines[i + 2] || "")) starts.push({ i, anchor: l });
    });
    const out = [];
    const spans = [];
    starts.forEach((s, k) => {
      if (s.stop) return;
      const end = k + 1 < starts.length ? starts[k + 1].i : lines.length;
      const sec = lines.slice(s.i, end);
      const h = sec.findIndex((l, j) => j > 0 && SUB_HEAD(l, sec[j + 1]));
      if (h < 0) return;
      // 머리줄 뒤 첫 행까지(최대 3줄)는 머리줄의 이어짐 ('(36개월) 혜택 합계 비고', '결제일 할인 | 포인트 적립')
      let r = h + 1;
      const headParts = [sec[h]];
      while (r < sec.length && r <= h + 3 && !SUB_TIER_ROW.test(sec[r])) headParts.push(sec[r++]);
      const header = headParts.join(" ");
      const rows = [];
      const notes = [];
      let pending = [];
      for (; r < sec.length; r++) {
        const l = sec[r];
        if (SUB_STOP.test(l)) break;
        const m = l.match(SUB_TIER_ROW);
        const cells = m ? subCells(m[3]) : null;
        if (!cells || !cells.amounts.length) {
          if (!rows.length) break;
          // 행 사이 비고 줄 (구독혜택 페이지 구독엔로카: 4줄). 선납금 표 등은 SUB_STOP 에서 끊는다
          pending.push(l);
          if (pending.length > 6) break;
          continue;
        }
        for (const p of pending) if (!LEGAL_NOISE.test(p) && !SUB_EXAMPLE.test(p)) notes.push({ value: p, quote: p });
        pending = [];
        // 근거 인용은 비고 글을 뺀 앞부분 (비고의 '최대 36개월' 이 금액을 '최대 금액' 으로 보이게 하지 않도록)
        const quote = cells.note ? l.slice(0, l.indexOf(cells.note)).replace(/[\s|]+$/, "") : l;
        if (cells.note) notes.push({ value: cells.note, quote: l });
        const spend = m[1] ? toWon(m[1], "만") : null;
        rows.push({ j: r, line: l, quote, spend, spendText: l.slice(0, l.length - m[3].length).replace(/[\s|]+$/, ""), amounts: cells.amounts });
      }
      if (!rows.length) return;
      const lastRow = rows[rows.length - 1].j;
      // 표 뒤 안내 줄: 다음 구간·다른 혜택이 시작되기 전까지 (최대 15줄)
      const after = [];
      for (let j = lastRow + 1; j < sec.length && j <= lastRow + 15; j++) {
        if (SUB_STOP.test(sec[j])) break;
        after.push(sec[j]);
      }
      const before = sec.slice(1, h);
      const usable = (l) => !LEGAL_NOISE.test(l) && !SUB_EXAMPLE.test(l) && !SUB_CAPTION.test(l) && !SUB_TIER_ROW.test(l) && !SUB_DATE_LINE.test(l);
      // 카드 이름: 구독혜택 페이지는 구간 첫 줄, 카드혜택 페이지는 '대상카드' 다음 줄 → 표 앞의 '…카드' 줄 → 대괄호 뒤 글
      let name = s.anchor || null;
      if (!name) {
        const t = before.findIndex((l) => /^대상\s*카드$/.test(l));
        const okName = (l) => l && l.length <= 40 && /카드/.test(l) && !SUB_BRACKET.test(l) && !/^(대상\s*카드|카드\s*(정보|신청))|자세히|보기|대표\s*번호|연회비|※|대상\s*카드로|제공$/.test(l) && !/^[-*]/.test(l);
        name = (t >= 0 && okName(before[t + 1]) ? before[t + 1] : null) || before.find(okName) || s.head;
      }
      if (!/카드/.test(name)) name += " 카드";
      const issuer = issuerOf(name) || issuerOf(s.bracket || "") || "OTHER";
      const dateL = sec.slice(0, lastRow).find((l) => SUB_DATE_LINE.test(l));
      const dm = dateL && dateL.match(SUB_DATE_LINE);
      let period = null;
      if (dm) {
        const y1 = Number(dm[1]), mo1 = Number(dm[2]), mo2 = Number(dm[5]);
        const y2 = dm[4] ? Number(dm[4]) : (mo2 < mo1 ? y1 + 1 : y1);
        period = { from: `${y1}-${pad2(mo1)}-${pad2(dm[3])}`, until: `${y2}-${pad2(mo2)}-${pad2(dm[6])}`, quote: dateL };
      }
      const hasPromo = /프로모션/.test(header) && /합계/.test(header);
      const monthsM = header.match(/프로모션\s*혜택\s*\(?\s*(?:최대\s*)?(\d+)\s*개월/);
      const promoOf = (row) => (hasPromo && row.amounts.length >= 3 && row.amounts[0] + row.amounts[1] === row.amounts[2] ? row.amounts[1] : null);
      // '전월 실적 제외항목 : …, 케어솔루션 요금 자동이체, …' 는 결제 수단 조건이 아니다
      const autoL = [...before, ...after].find((l) => /자동\s*(이체|납부)/.test(l) && !/제외/.test(l) && !SUB_PROMO.test(l) && usable(l) && l.length <= 160);
      // 자동이체 문구가 없는 카드(전북·광주 베스트케어)는 표 위 특장점 'LG전자 구독 이용시, 월 최대 20,000원 청구할인 혜택' 이 어디에 쓰는 할인인지 알려 준다
      const useL = autoL ? null : before.find((l) => /LG\s*전자\s*구독\s*이용\s*시/.test(l) && usable(l) && l.length <= 160);
      const stackL = after.find((l) => /중복/.test(l) && usable(l) && !SUB_PROMO_ONLY.test(l));
      const baseNotes = after.filter((l) => l.length >= 12 && SUB_COND.test(l) && usable(l) && !SUB_PROMO_ONLY.test(l) && !SUB_DEFERRED.test(l) && l !== autoL).slice(0, 8);
      const promoLines = [...before, ...after].filter((l) => l.length >= 12 && SUB_PROMO.test(l) && usable(l)).slice(0, 10);
      const detail_missing = sec.filter((l) => SUB_DEFERRED.test(l)).map((l) => "세부 조건이 외부 안내로 넘어감: " + l);
      const group = contentHash(name).slice(0, 6);
      const tierText = (list, amountOf) => list.map((x) => x.spendText + " " + won3(amountOf(x))).join(", ");
      const mkItem = (title, list, amountOf, extraConds, stack, months, stackGroup) => {
        const offers = list.map((x) => ({ issuer, card_name: name, card_product_id: null, channel: "SUBSCRIPTION", kind: "BILLING_DISCOUNT", rate: null,
          flat_amount: amountOf(x), cap: null, min_spend: null, prev_month_spend: x.spend, commitment_spend: null, commitment_months: null, months,
          new_customer_only: x.spend == null, dormant_months: null, installment_months: [], purchase_types: ["SUBSCRIPTION"], excludes: [], stack_group: stackGroup }));
        const top = list.reduce((a, x) => (amountOf(x) > amountOf(a) ? x : a), list[0]);
        const spends = list.map((x) => x.spend).filter((v) => v != null);
        const conds = [
          ...(autoL ? [{ type: "PAYMENT_METHOD", value: autoL, amount: null, quote: autoL }] : []),
          ...(useL ? [{ type: "PURCHASE_TYPE", value: useL, amount: null, quote: useL }] : []),
          { type: "PREV_MONTH_SPEND", value: "전월 실적별 월 할인: " + tierText(list, amountOf), amount: spends.length ? Math.min(...spends) : null, quote: header },
          ...notes.map((n) => ({ type: "OTHER", value: n.value, amount: null, quote: n.quote })),
          ...extraConds,
        ];
        const b = { title, category: "SUBSCRIPTION", sub_category: "구독 제휴카드", acquisition_type: "DIRECT_ONLINE", channels: ["LGE.COM"], purchase_type: ["SUBSCRIPTION"],
          target_audience: ["ALL"], benefit_summary: name + " 구독요금 자동이체 결제일 할인 — " + tierText(list, amountOf), max_benefit_amount: amountOf(top), discount_rate_max: null,
          conditions: conds.map((c) => c.value).join(" / "), required_verification: null, how_to_claim: [], stackable_rules: "", trap_warnings: [],
          landing_url: o.url || "", valid_from: period ? period.from : null, valid_until: period ? period.until : null, coupon_validity_days: null,
          card_offers: offers, bundle_rules: [], stack, eligibility: { products: [], excluded: [], conditions: conds },
          evidence: [], parsed_by: "rule", is_new_program: true, program_id: "", detail_missing,
          covered_lines: sec.slice(0, lastRow + 1) };
        list.forEach((x, i) => {
          b.evidence.push({ field: `card_offers[${i}].flat_amount`, quote: x.quote, source: "text" });
          if (x.spend != null) b.evidence.push({ field: `card_offers[${i}].prev_month_spend`, quote: x.quote, source: "text" });
        });
        b.evidence.push({ field: "max_benefit_amount", quote: top.quote, source: "text" });
        if (period) b.evidence.push({ field: "valid_from", quote: period.quote, source: "text" }, { field: "valid_until", quote: period.quote, source: "text" });
        return b;
      };
      const noStack = { stack_group: null, exclusive_with: [], stackable_with: [], exclusive_types: [], stackable_types: [], note: stackL || null };
      const baseConds = baseNotes.map((l) => ({ type: /중복/.test(l) ? "LIMIT" : "OTHER", value: l, amount: null, quote: l }));
      out.push(mkItem("구독 · " + name, rows, (x) => x.amounts[0], baseConds, noStack, null, "SUB_" + group));
      spans.push([s.i, s.i + lastRow]);
      const promoRows = rows.filter((x) => promoOf(x) != null);
      if (promoRows.length) {
        const promoConds = promoLines.map((l) => ({ type: "OTHER", value: l, amount: null, quote: l }));
        const promoStack = { stack_group: null, exclusive_with: [], stackable_with: [], exclusive_types: [], stackable_types: [], note: "기본 서비스 할인에 더해 제공 (원문 혜택 합계 = 기본 + 프로모션)" };
        out.push(mkItem("구독 · " + name + " 프로모션 추가 할인", promoRows, promoOf, promoConds, promoStack, monthsM ? Number(monthsM[1]) : null, "SUBP_" + group));
      }
    });
    // LLM 입력에서 뺄 줄: 읽은 구간의 줄 중 다른 곳(표 없는 카드·다른 탭)에는 없는 줄만 (같은 날짜 줄을 다른 카드에서 지우지 않게)
    const inSpan = (i) => spans.some(([a, z]) => i >= a && i <= z);
    const outside = new Set(lines.filter((_, i) => !inSpan(i)).map(squash));
    const seen = new Set();
    return out.filter((b) => !seen.has(b.title) && seen.add(b.title)).map((b) => ({ ...b, covered_lines: b.covered_lines.filter((l) => !outside.has(squash(l))) }));
  }

  // 상품 상세의 '지금 같이 구매하면, 추가 번들할인 받는 제품' 구간 → 짝 제품 목록 (LLM 없음).
  // 첫 제품이 본품, 나머지가 짝 제품. 본품·짝 제품 각각의 "N원번들할인 적용됨" 줄을 근거로 둔다.
  const BUNDLE_APPLIED = /^([\d,]+)\s*원\s*번들\s*할인\s*적용됨$/;
  function parseBundleSection(text, url) {
    const lines = normalizeText(text || "").split("\n").map((l) => l.trim()).filter(Boolean);
    const start = lines.findIndex((l) => /지금\s*같이\s*구매하면.*번들\s*할인/.test(l));
    if (start < 0) return [];
    const end = lines.findIndex((l, i) => i > start && /^(번들\s*상품\s*목록|정확한\s*계산\s*금액|수량\s*선택)/.test(l));
    const sec = lines.slice(start, end < 0 ? start + 400 : end);
    const items = [];
    for (let i = 0; i < sec.length; i++) {
      if (sec[i] !== "모델명") continue;
      const code = String(sec[i + 1] || "").toUpperCase();
      if (!/\d/.test(code)) continue;
      let price = null, discount = null, quote = null;
      for (let j = i + 2; j < sec.length && sec[j] !== "모델명"; j++) {
        if (price == null && /^[\d,]+$/.test(sec[j])) price = Number(sec[j].replace(/,/g, ""));
        const m = sec[j].match(BUNDLE_APPLIED);
        if (m) { discount = Number(m[1].replace(/,/g, "")); quote = sec[j]; break; }
      }
      // 짝 제품 이름 앞의 '+ ' 는 화면의 연결 기호 (12/03 '+ LG 스탠바이미 스피커68cm')
      if (discount != null) items.push({ model: code, name: String(sec[i - 1] || "").replace(/^\+\s*/, "") || null, price, discount, quote });
    }
    if (items.length < 2) return [];
    const [main, ...partners] = items;
    return partners.map((p) => ({ main_model: main.model, main_name: main.name, main_price: main.price, main_discount: main.discount, main_quote: main.quote,
      partner_model: p.model, partner_name: p.name, partner_price: p.price, partner_discount: p.discount, partner_quote: p.quote, url }));
  }

  // 상품 상세의 '구매 혜택 안내' 구조 데이터(렌더가 페이지 HTML 에서 꺼냄) → 모델별 결제 혜택 줄 (LLM 없음, 12/02)
  // 결제일 할인·제휴카드·무이자·간편결제는 모델마다 다르다(저가 모델엔 결제일 할인 없음). 글은 원문 그대로 두고,
  // 숫자(율·한도·최소 결제액·개월)는 같은 줄 원문에 적힌 것만 읽는다. 이벤트·결합할인은 결제 혜택이 아니라 뺀다.
  function parsePurchaseBenefits(raw) {
    if (!raw || typeof raw !== "object" || raw.title !== "구매 혜택 안내") return null;
    const has = (x) => x && typeof x === "object";
    const plain = (s) => String(s == null ? "" : s).replace(/<br\s*\/?>/gi, " ").replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim();
    const unparen = (s) => plain(s).replace(/^\((.*)\)$/, "$1").trim() || null;
    const won = (n, unit) => Math.round(Number(String(n).replace(/,/g, "")) * (/만/.test(unit) ? 10000 : 1));
    const row = (kind, card, benefit, condition) => {
      const b = plain(benefit);
      const c = condition ? unparen(condition) : null;
      const rate = b.match(/(\d+(?:\.\d+)?)\s*%/);
      const cap = b.match(/최대\s*([\d,]+)\s*(만\s*원|만원|원)/);
      const min = (c || "").match(/([\d,]+)\s*(만\s*원|만원|원)\s*이상/);
      const months = b.match(/(\d+(?:~\d+)?)\s*개월/);
      return { kind, card: card ? plain(card) : null, benefit: b, condition: c,
        rate: rate ? Number(rate[1]) : null, cap: cap ? won(cap[1], cap[2]) : null, min_spend: min ? won(min[1], min[2]) : null, months: months ? months[1] : null };
    };
    const out = [];
    const pd = raw.paymentDiscount;
    if (has(pd)) {
      for (const c of (has(pd.layer) && Array.isArray(pd.layer.cards) ? pd.layer.cards : [])) if (c && c.benefitText) out.push(row("결제일 할인", c.cardName, c.benefitText, c.conditionText));
      // 특별 캐시백 문구는 '최대 30만원 + 30만 M포인트'처럼 여러 값이 섞여 있어 숫자를 나눠 읽지 않는다
      const sp = plain(pd.specialText).replace(/^※\s*특별\s*캐시백\s*[:：]\s*/, "");
      if (sp) out.push({ kind: "특별 캐시백", card: null, benefit: sp, condition: null, rate: null, cap: null, min_spend: null, months: null });
    }
    const pl = raw.plcc;
    if (has(pl) && has(pl.layer) && pl.layer.cashback) {
      const h2 = String(pl.layer.titleAndDesc || "").match(/<h2[^>]*>([^<]*?)\s*혜택\s*안내\s*<\/h2>/);
      out.push(row("제휴카드", h2 ? h2[1] : null, [pl.layer.subTitle, pl.layer.cashback].filter(Boolean).join(" "), pl.layer.condition));
    }
    const fi = raw.freeInterest;
    if (has(fi) && has(fi.layer) && Array.isArray(fi.layer.cards)) {
      for (const c of fi.layer.cards) for (const p of (c && Array.isArray(c.periods) ? c.periods : [])) if (p && p.periodText) out.push(row("무이자 할부", c.cardName, p.periodText, p.conditionText));
    }
    const ep = raw.easyPay;
    if (has(ep) && has(ep.layer) && Array.isArray(ep.layer.items)) {
      for (const it of ep.layer.items) if (it && it.title) out.push(row("간편결제", it.iconAltText || null, it.title, null));
    }
    for (const [key, kind] of [["cashback", "캐시백"], ["point", "포인트"]]) {
      const x = raw[key];
      if (has(x) && (x.title || x.text)) out.push(row(kind, null, [x.title, Array.isArray(x.text) ? x.text.join(" ") : x.text].filter(Boolean).join(" "), null));
    }
    return out;
  }

  // 규칙으로 읽은 카드 혜택 → 저장용 항목 (LLM 없음). 방금 원문에서 읽었으므로 seen_at = 지금 (상시 혜택 24시간 규칙)
  // program_id 는 페이지 번호 + 원문 줄의 해시라서 같은 줄이면 렌더마다 같은 혜택으로 이어진다.
  function ruleCardItems({ text, url, trust, existing, blacklist, nowIso, todayStr, pageProducts }) {
    const channel = /(^|\.)bestshop\./.test(hostOf(url) || "") ? "BESTSHOP" : "LGE.COM";
    const tail = (String(url).match(/(PE\d+|LE\d+|IN\d+|\d{6,})/) || [])[1] || contentHash(String(url)).slice(0, 6);
    const pageText = normalizeText(text || "");
    return parseCardBenefits(pageText, { channel, url }).concat(parseSubscriptionCards(pageText, { url })).map((benefit, idx) => {
      benefit.program_id = "card_" + slug(tail) + "_" + contentHash(benefit.title).slice(0, 8);
      const item = finishRuleItem(benefit, idx, { url, pageText, trust, existing, blacklist, nowIso, todayStr, pageProducts });
      // 구독 카드 단계표: 읽은 구간의 줄을 LLM 입력에서 뺀다 (stripRuleCovered)
      if (benefit.covered_lines) item.covered_lines = benefit.covered_lines;
      return item;
    });
  }

  // 규칙 항목 마무리 (카드·이벤트 안내 공통): 근거 확인 → 검증·대상 확정·규칙 검사 → 게시/대기 결정
  function finishRuleItem(benefit, idx, { url, pageText, trust, existing, blacklist, nowIso, todayStr, pageProducts }) {
    const item = buildItem({ benefit, idx, url, pageText, trust, existing, blacklist, nowIso, todayStr, autoApprove: false, pageProducts });
    item.payload.detail_missing = benefit.detail_missing || [];
    for (const k of ["target_text", "target_models", "target_products", "rule_source"]) if (benefit[k] != null) item.payload[k] = benefit[k];
    const v = verifyAndSettle({ payload: item.payload, evidence: item.evidence, rules: item.rules, trust, pageProducts, url, today: todayStr, now: nowIso, seenAt: nowIso, sourceText: pageText });
    item.payload.parsed_by = "rule";
    const prev = (existing || []).find((e) => e.program_id === item.program_id);
    if (item.decision === "REJECTED" || item.decision === "EXPIRED") return item;
    if (prev && prev.payload && !diffBenefit(prev.payload, item.payload).length) {
      item.decision = "UNCHANGED"; item.reason = null;
    } else {
      item.decision = v.verified ? "AUTO" : "REVIEW";
      item.reason = v.verified ? "검증 통과: 자동 게시(규칙 추출)" : "검증 대기: " + v.checks.filter((c) => !c.ok).map((c) => c.name + (c.detail ? "(" + c.detail + ")" : "")).join(" · ");
    }
    item.payload.status = item.decision === "AUTO" ? "ACTIVE" : item.decision === "REVIEW" ? "NEEDS_REVIEW" : item.payload.status;
    return item;
  }

  // ---------------------------------------------------------------- 이벤트 안내 블록 (LLM 없음)
  // LGE.COM 기획전 '혜택 더보기' 의 혜택 이미지(대체텍스트 없음) 옆에 화면에 안 보이는 글(div.blind)이
  // '제목 + 라벨(strong)·값' 구조로 같은 내용을 담는다 (11/24 확인: PE01015002, PE00958003). render.js 가 eventBlocks 로 넘긴다.
  //  · 금액이 제목이나 '…혜택' 행에 있는 블록만 혜택으로 만든다 (금액이 이미지에만 있으면 LLM 에 맡김)
  //  · 기간 연도는 같은 블록 안에서 그 월·일이 연도와 함께 적힌 곳에서만 (다른 날짜의 연도를 쓰지 않음). 못 찾으면 대기
  //  · '대상 제품' 행은 페이지 상품의 모델코드(* 자리 포함)·제품명과 맞을 때만 확정. 못 맞추면 대기
  const RANGE = /(?:(20\d{2})\s*\.\s*)?(\d{1,2})\s*\.\s*(\d{1,2})\s*(?:\([^)]*\))?\s*[~∼-]\s*(?:(20\d{2})\s*\.\s*)?(\d{1,2})\s*\.\s*(\d{1,2})/;
  const blockStrings = (b) => [b.title, ...(b.pairs || []).flatMap((p) => [p.value, ...(p.items || [])]), ...(b.notes || [])].filter(Boolean);
  const pairText = (p) => p.value || (p.items || []).join(" / ");
  function blockAmountSource(b) {
    if (new Set(parseKrwAmounts(b.title || "")).size === 1) return { field: "max_benefit_amount", quote: b.title, value: parseKrwAmounts(b.title)[0] };
    for (const p of b.pairs || []) {
      if (!/혜택$/.test(p.label || "")) continue;
      const a = [...new Set(parseKrwAmounts(pairText(p)))];
      if (a.length === 1) return { field: "max_benefit_amount", quote: p.value || p.items[0], value: a[0] };
    }
    const pc = [...new Set(parsePercents(b.title || ""))];
    if (pc.length === 1) return { field: "discount_rate_max", quote: b.title, value: pc[0] };
    return null;
  }
  // 연도: 같은 블록에서 그 월·일이 연도와 함께 적힌 곳 → 없으면 같은 페이지에서 그 월·일이 연도와 함께 적힌 곳 (다른 날짜의 연도는 쓰지 않음)
  function blockPeriod(b, pageText) {
    const cands = [
      ...(b.pairs || []).filter((p) => /기간/.test(p.label)).map(pairText),
      ...(b.pairs || []).filter((p) => /대상\s*(고객|자)/.test(p.label)).map(pairText),
      ...(b.notes || []).filter((n) => /(행사|이벤트|프로모션)\s*기간/.test(n)),
    ];
    for (const s of cands) {
      const m = String(s).match(RANGE);
      if (!m) continue;
      const [m1, d1, m2, d2] = [+m[2], +m[3], +m[5], +m[6]];
      let y1 = m[1], y2 = m[4] || m[1];
      if (!y1) {
        for (const t of [...blockStrings(b), pageText || ""]) {
          for (const x of String(t).matchAll(/(20\d{2})\s*\.\s*(\d{1,2})\s*\.\s*(\d{1,2})/g)) {
            if ((+x[2] === m1 && +x[3] === d1) || (+x[2] === m2 && +x[3] === d2)) { y1 = x[1]; break; }
          }
          if (y1) break;
        }
        y2 = y1;
      }
      if (!y1 || (!m[4] && m2 < m1)) return { quote: s, missing: "기간 연도 확인 안 됨: '" + String(s).slice(0, 40) + "'" };
      const iso = (y, mo, d) => y + "-" + String(mo).padStart(2, "0") + "-" + String(d).padStart(2, "0");
      return { quote: s, from: iso(y1, m1, d1), until: iso(y2, m2, d2) };
    }
    return null;
  }
  function blockTargets(value, pageProducts) {
    const list = pageProducts || [];
    const up = String(value).toUpperCase();
    // 모델코드: 숫자가 섞인 6자 이상, 또는 괄호 안의 5자 이상 영문·숫자 (11/26 도어락 'HMWTZCD')
    const codes = [...new Set([...(up.match(/[A-Z0-9*]{6,}/g) || []).filter((t) => /\d/.test(t) && /[A-Z]/.test(t)),
      ...[...up.matchAll(/\(([A-Z0-9*]{5,})\)/g)].map((m) => m[1]).filter((t) => /[A-Z]/.test(t))])];
    if (codes.length) {
      const res = codes.map((c) => new RegExp("^" + c.replace(/\*/g, ".") + "$"));
      return list.filter((x) => res.some((re) => re.test(String(x.model_code).toUpperCase())));
    }
    const words = String(value).toLowerCase().split(/[\s,()/+&·]+/).filter((w) => w.length >= 2 && !/^(출시|제품|모델|대상|및|등|전)$/.test(w));
    if (!words.length) return [];
    return list.filter((x) => { const n = squash(x.display_name || ""); return words.every((w) => n.includes(squash(w))); });
  }
  const EVENT_CONDITION = [
    [/대상\s*(고객|자)/, "TARGET_GROUP"], [/참여\s*방법|포토\s*리뷰|리뷰\s*작성/, "ACTION_REQUIRED"], [/신청\s*방법|응모/, "APPLY_REQUIRED"],
    [/구매처|채널/, "CHANNEL"],
  ];
  function eventBlockItems({ blocks, text, url, trust, existing, blacklist, nowIso, todayStr, pageProducts }) {
    const tail = (String(url).match(/(PE\d+|LE\d+|IN\d+|\d{6,})/) || [])[1] || contentHash(String(url)).slice(0, 6);
    const pageText = normalizeText(text || "");
    const channel = /(^|\.)bestshop\./.test(hostOf(url) || "") ? "BESTSHOP" : "LGE.COM";
    const out = [];
    for (const b of blocks || []) {
      const amount = blockAmountSource(b);
      if (!amount) continue;
      const pairs = b.pairs || [];
      const all = [b.title, ...pairs.map((p) => p.label + " " + pairText(p))].join("\n");
      const detail_missing = [];
      const evidence = [{ field: amount.field, quote: amount.quote, source: "text" }];
      const period = blockPeriod(b, pageText) || extractPagePeriod(pageText);
      if (period && period.missing) detail_missing.push(period.missing);
      if (period && period.until) evidence.push({ field: "valid_from", quote: period.quote, source: "text" }, { field: "valid_until", quote: period.quote, source: "text" });
      const targetPair = pairs.find((p) => /대상\s*(제품|모델)/.test(p.label));
      // 값이 '기획전 대상 모델' 처럼 일반 문구면 아래 목록(items)의 모델코드로 정한다
      const hits = targetPair ? blockTargets([targetPair.value, ...(targetPair.items || [])].filter(Boolean).join(" "), pageProducts) : [];
      if (targetPair && !hits.length) detail_missing.push("대상 제품 '" + pairText(targetPair).slice(0, 40) + "' 이 페이지 상품에서 확인 안 됨");
      const products = [...new Set(hits.map((x) => x.product).filter((x) => x && x !== "OTHER"))];
      const conds = [];
      const claim = [];
      const summary = [];
      for (const p of pairs) {
        const v = pairText(p);
        if (!v || p === targetPair || /기간/.test(p.label)) continue;
        if (/혜택$/.test(p.label)) { summary.push(p.label + ": " + v); continue; }
        if (/지급|발표/.test(p.label)) { claim.push(p.label + ": " + v); continue; }
        const type = /조건/.test(p.label) ? (/첫/.test(v) ? "NEW_CUSTOMER" : "OTHER") : ((EVENT_CONDITION.find(([re]) => re.test(p.label)) || [])[1] || "OTHER");
        conds.push({ type, value: p.label + ": " + v, quote: p.value || p.items[0], amount: null });
      }
      const limit = (b.notes || []).find((n) => /1인\s*1회/.test(n));
      if (limit) conds.push({ type: "LIMIT", value: limit, quote: limit, amount: null });
      const category = /리뷰|응모|사연|교체\s*보상|후기/.test(all) ? "USAGE_REWARD" : (/구독/.test(all) && !/구매/.test(all)) ? "SUBSCRIPTION" : "PROMOTION";
      const benefit = {
        program_id: "evt_" + slug(tail) + "_" + contentHash(b.title + "|" + amount.quote + "|" + (targetPair ? pairText(targetPair) : "")).slice(0, 8),
        title: b.title, category, acquisition_type: /지급|응모|신청|작성/.test(all) ? "POST_PURCHASE_CLAIM" : "DIRECT_ONLINE",
        channels: [channel], benefit_summary: summary.length ? summary.join(" / ") : b.title,
        max_benefit_amount: amount.field === "max_benefit_amount" ? amount.value : null,
        discount_rate_max: amount.field === "discount_rate_max" ? amount.value : null,
        valid_from: period && period.from || null, valid_until: period && period.until || null,
        conditions: [...conds.map((c) => c.value), ...(b.notes || [])].join(" / "),
        how_to_claim: claim.join(" / ") || null,
        eligible_products: products, eligibility: {
          products: hits.length ? [{ product: products[0] || "OTHER", series: [pairText(targetPair)], models: hits.map((x) => x.model_code), min_price: null, note: null }] : [],
          excluded: [], conditions: conds },
        card_offers: [], bundle_rules: [], stack: { exclusive_types: [], stackable_types: [], note: null },
        evidence, detail_missing, rule_source: "event_block",
        target_text: targetPair ? [pairText(targetPair)] : undefined,
        target_models: hits.length ? hits.map((x) => x.model_code) : undefined,
        target_products: hits.length ? products : undefined,
      };
      out.push(finishRuleItem(benefit, out.length, { url, pageText, trust, existing, blacklist, nowIso, todayStr, pageProducts }));
    }
    return out;
  }

  // LLM 은 규칙 항목의 ID(evt_·card_)를 쓰지 못한다 (11/25 도어락: LLM 이 evt_ ID 를 재사용해 기간·금액 없는 버전이 규칙 버전을 덮어씀)
  //  · 이번 규칙 항목이나 규칙으로 만든 기존 혜택의 ID → 같은 혜택이므로 LLM 항목을 뺀다 (규칙 쪽은 숫자마다 원문 인용이 있다)
  //  · 처음 보는 evt_·card_ ID → lgb_ 를 붙여 LLM 항목으로 구분. 예전에 LLM 이 쓰던 같은 ID 는 그대로 (이력 유지)
  function keepRuleIds(items, ruleItems, existing) {
    const ruleIds = new Set([...(ruleItems || []).map((r) => r.program_id),
      ...(existing || []).filter((e) => e && e.payload && e.payload.parsed_by === "rule").map((e) => e.program_id)]);
    const known = new Set((existing || []).map((e) => e && e.program_id));
    const out = [];
    for (const it of items || []) {
      if (ruleIds.has(it.program_id)) continue;
      if (/^(evt|card)_/.test(it.program_id) && !known.has(it.program_id)) {
        it.program_id = "lgb_" + it.program_id;
        if (it.payload) it.payload.id = it.program_id;
      }
      out.push(it);
    }
    return out;
  }

  // 예전에 LLM 이 뽑은 혜택의 근거 인용이 모두 규칙으로 읽은 이벤트 블록 안에 있으면 같은 혜택 → 규칙 항목으로 대체
  function coveredByBlocks(item, blocks) {
    const quotes = ((item && item.evidence) || []).filter((e) => e && e.ok && e.quote).map((e) => squash(e.quote));
    if (!quotes.length || !(blocks || []).length) return false;
    const all = squash((blocks || []).map((b) => [...blockStrings(b), ...(b.pairs || []).map((p) => p.label)].join("\n")).join("\n"));
    return quotes.every((q) => all.includes(q));
  }

  // 규칙으로 이미 읽은 줄(이벤트 안내 블록·규칙 카드 혜택)과 기획전 상품 목록(상품 정보는 규칙으로 따로 읽음)을 LLM 입력에서 뺀다
  function stripRuleCovered(text, { blocks, ruleItems } = {}) {
    const covered = new Set();
    const add = (s) => { const k = squash(s); if (k.length >= 4) covered.add(k); };
    for (const b of blocks || []) {
      add(b.title);
      for (const p of b.pairs || []) { add(p.label + " " + p.value); add(p.value); for (const i of p.items || []) add(i); }
      for (const n of b.notes || []) add(n);
    }
    for (const r of ruleItems || []) {
      add(r.title || (r.payload && r.payload.title));
      for (const seg of String((r.payload && r.payload.conditions) || "").split(" / ")) add(seg);
      for (const l of r.covered_lines || []) add(l);
    }
    const out = [];
    let inProducts = false;
    for (const l of normalizeText(text || "").split("\n")) {
      if (/^상품\s*[\d,]+\s*개$/.test(l.trim())) { inProducts = true; continue; }
      if (inProducts && /유의\s*사항|^\[|혜택\s*\/\s*이벤트\s*홈/.test(l.trim())) inProducts = false;
      if (inProducts || covered.has(squash(l))) continue;
      out.push(l);
    }
    return out.join("\n");
  }

  // LLM 이 같은 카드 혜택을 또 뽑았으면 뺀다 (규칙 항목은 숫자마다 원문 인용이 있으므로 규칙 쪽을 쓴다)
  // 결제 수단 이름 + 금액·율이 같으면 같은 혜택 (문구만 다름: '카카오페이 결제 7% 할인' ↔ '카카오페이 결제 시 7% 할인')
  const paySig = (title) => {
    const t = String(title || "");
    const names = [...new Set((t.match(PAY_NAMES) || []).map(squash))].sort();
    const vals = [...new Set([...parsePercents(t), ...parseKrwAmounts(t)])].sort();
    return names.length && vals.length ? names.join(",") + "|" + vals.join(",") : null;
  };
  const billSig = (title) => {
    const t = String(title || "");
    if (!/결제일\s*할인/.test(t) || /무이자/.test(t)) return null;
    const vals = [...new Set(parsePercents(t))].sort();
    return vals.length ? "BILL|" + vals.join(",") : null;
  };
  function dropRuleCovered(items, ruleItems) {
    const sig = (o) => [o.issuer, o.kind, o.rate ?? "", o.flat_amount ?? "", o.min_spend ?? ""].join(":");
    const ruled = new Set((ruleItems || []).flatMap((r) => ((r.rules && r.rules.card_offers) || []).map(sig)));
    const ruleTitles = (ruleItems || []).map((r) => squash(r.title || (r.payload && r.payload.title)));
    const rulePay = new Set((ruleItems || []).map((r) => paySig(r.title || (r.payload && r.payload.title))).filter(Boolean));
    const ruleBill = new Set((ruleItems || []).map((r) => billSig(r.title || (r.payload && r.payload.title))).filter(Boolean));
    return (items || []).filter((it) => {
      const titleStr = it.title || (it.payload && it.payload.title);
      const ps = paySig(titleStr);
      if (ps && rulePay.has(ps)) return false;
      const bs = billSig(titleStr);
      if (bs && ruleBill.has(bs)) return false;
      const offers = (it.rules && it.rules.card_offers) || (it.payload && it.payload.card_offers) || [];
      if (!offers.length) return true;
      if (offers.every((o) => ruled.has(sig(o)))) return false;
      // 같은 혜택을 LLM 이 다른 숫자·카드사(OTHER 등)로 읽은 경우: 제목이 겹치면 같은 혜택으로 본다
      const t = squash(titleStr);
      return !(t.length >= 4 && ruleTitles.some((r) => r.includes(t) || t.includes(r)));
    });
  }

  // ---------------------------------------------------------------- 사람이 읽는 요약 (현황 페이지·서비스 안내용)
  const LABELS = {
    kind: { BILLING_DISCOUNT: "결제일 할인", INSTANT_DISCOUNT: "즉시 할인", CASHBACK: "캐시백", PREPAID_DISCOUNT: "선할인(약정)",
      POINT: "포인트 적립", INTEREST_FREE: "무이자 할부", INSTALLMENT_DISCOUNT: "할부 할인", SUBSCRIPTION_MONTHLY: "구독료 월 할인" },
    issuer: { SHINHAN: "신한", HYUNDAI: "현대", KB: "KB국민", LOTTE: "롯데", HANA: "하나", WOORI: "우리", NH: "NH농협", SAMSUNG: "삼성",
      BC: "BC", IBK: "IBK", KAKAOPAY: "카카오페이", NAVERPAY: "네이버페이", TOSSPAY: "토스페이", PAYCO: "페이코", OTHER: "기타" },
    channel: { "LGE.COM": "LGE.COM", BESTSHOP: "베스트샵", SUBSCRIPTION: "구독", DEPARTMENT_STORE: "백화점", ECOMMERCE: "외부몰", WELFARE_MALL: "복지몰", ALL: "전체" },
    category: { BUNDLE: "다품목·패키지", SINGLE: "단품", SUBSCRIPTION: "구독", PAYMENT: "카드·결제", SPECIAL_GOV: "정부·공공", USAGE_REWARD: "사용 보상", PROMOTION: "제휴·회원·이벤트" },
    product: { ALL: "전 제품", REFRIGERATOR: "냉장고", KIMCHI_REFRIGERATOR: "김치냉장고", WASHER: "세탁기", DRYER: "건조기", STYLER: "스타일러",
      SHOE_CARE: "슈케어", DISHWASHER: "식기세척기", COOKING: "조리가전", WATER_PURIFIER: "정수기", AIR_CONDITIONER: "에어컨",
      AIR_PURIFIER: "공기청정기", DEHUMIDIFIER: "제습기", VACUUM: "청소기", TV: "TV", AUDIO: "오디오", PC_MONITOR: "PC·모니터",
      PROJECTOR: "프로젝터", BEAUTY: "뷰티", MASSAGE: "안마의자", PLANT: "식물재배기", FURNITURE: "가구", OTHER: "기타" },
    purchase: { LUMP_SUM: "일시불", INSTALLMENT: "할부", SUBSCRIPTION: "구독" },
    condition: { MIN_PURCHASE_AMOUNT: "최소 구매금액", PREV_MONTH_SPEND: "전월 카드 실적", MIN_ITEMS: "최소 수량", PRODUCT_COMBINATION: "함께 구매", PAYMENT_METHOD: "결제수단",
      PURCHASE_TYPE: "구매 방식", CHANNEL: "구매처", MEMBERSHIP: "회원", NEW_CUSTOMER: "신규·첫 구매", TARGET_GROUP: "대상 자격",
      APPLY_REQUIRED: "응모·신청", COUPON_DOWNLOAD: "쿠폰 다운로드", ACTION_REQUIRED: "필요 행동", DEADLINE: "기한",
      TRADE_IN: "보상판매·반납", SUBSCRIPTION_TERM: "구독 기간", LIMIT: "횟수 제한", OTHER: "기타" },
  };

  // 원 금액을 읽기 쉽게: 1000000 → "100만원", 15000 → "1만 5천원", 9000 → "9천원"
  function won(n) {
    if (n == null || !isFinite(n)) return null;
    n = Math.round(Number(n));
    if (n >= 10000) {
      const man = Math.floor(n / 10000), rest = n % 10000;
      const manTxt = man.toLocaleString("ko-KR") + "만";
      if (!rest) return manTxt + "원";
      return rest % 1000 === 0 ? manTxt + " " + rest / 1000 + "천원" : manTxt + " " + rest.toLocaleString("ko-KR") + "원";
    }
    return n % 1000 === 0 && n ? n / 1000 + "천원" : n.toLocaleString("ko-KR") + "원";
  }
  const pct = (r) => (r == null ? null : +(Number(r) * 100).toFixed(2) + "%");

  // 카드 혜택 1건 → "KB국민 · 결제일 할인 7% (최대 100만원) · 50만원 이상 결제 · 전월 30만원 이상"
  function describeOffer(o) {
    if (!o) return "";
    // 카드사가 OTHER(지방은행 등)면 "기타" 대신 카드 이름만
    const head = [o.issuer === "OTHER" && o.card_name ? null : LABELS.issuer[o.issuer] || o.issuer, o.card_name].filter(Boolean).join(" ");
    let what = LABELS.kind[o.kind] || o.kind || "";
    if (o.kind === "INTEREST_FREE" && Array.isArray(o.installment_months) && o.installment_months.length) {
      const ms = o.installment_months.slice().sort((a, b) => a - b);
      what += " " + (ms.length > 1 ? ms[0] + "~" + ms[ms.length - 1] : ms[0]) + "개월";
    }
    const amount = o.rate != null ? pct(o.rate) : o.flat_amount != null ? won(o.flat_amount) : null;
    if (amount) what += " " + amount;
    if (o.kind === "SUBSCRIPTION_MONTHLY" && o.months) what += " × " + o.months + "개월";
    if (o.cap != null) what += " (최대 " + won(o.cap) + ")";
    const cond = [];
    if (o.min_spend != null) cond.push(won(o.min_spend) + " 이상 결제");
    if (o.prev_month_spend != null) cond.push("전월 실적 " + won(o.prev_month_spend) + " 이상");
    if (o.commitment_spend != null) cond.push((o.commitment_months ? o.commitment_months + "개월간 " : "") + won(o.commitment_spend) + " 사용 약정");
    if (o.new_customer_only) cond.push(o.dormant_months ? "신규·" + o.dormant_months + "개월 무실적" : "신규 발급");
    if (Array.isArray(o.excludes) && o.excludes.includes("CHECK_CARD")) cond.push("체크카드 제외");
    return [head, what.trim(), ...cond].filter(Boolean).join(" · ");
  }

  // 저장된 버전(payload, rules, evidence) → 현황 페이지/서비스에서 바로 쓰는 표시용 객체
  function benefitView(payload, rules, evidence) {
    const p = payload || {};
    const offers = (rules && rules.card_offers) || p.card_offers || [];
    const ev = Array.isArray(evidence) ? evidence : [];
    const channels = [...new Set([...offers.map((o) => o && o.channel), ...(p.channels || [])].filter(Boolean))];
    // '전 제품(ALL)'은 검증에서 원문으로 확인된 경우만 보인다 (LLM 이 넣은 ALL 은 추측, 12/03)
    const allOk = Boolean(p.verification && p.verification.verified && (p.verification.target_products || []).includes("ALL"));
    const products = (p.eligible_products || []).filter((x) => x !== "ALL" || allOk).map((x) => LABELS.product[x] || x);
    // 검증에서 원문으로 확정한 대상(품목·이름)도 보인다 — 없으면 확정된 혜택이 '미분류' 로 보임 (12/03)
    const vt = (p.verification && p.verification.verified && p.verification) || {};
    if (!products.length) products.push(...(vt.target_products || []).map((x) => LABELS.product[x] || x));
    for (const n of vt.target_names || []) if (!products.includes(n)) products.push(n);
    const method = offers.length ? offers.map(describeOffer) : [
      [p.discount_rate_max != null ? p.discount_rate_max + "% 할인" : null, p.max_benefit_amount != null ? "최대 " + won(p.max_benefit_amount) : null]
        .filter(Boolean).join(" · ") || p.benefit_summary || "",
    ].filter(Boolean);
    const maxBenefit = p.max_benefit_amount != null ? won(p.max_benefit_amount)
      : p.discount_rate_max != null ? p.discount_rate_max + "%" : null;
    return {
      title: sanitizeBenefitTitle(p.title || ""),
      summary: p.benefit_summary || "",
      category: LABELS.category[p.category] || p.category || "",
      channels: channels.map((c) => LABELS.channel[c] || c),
      channel_codes: channels,
      products: products.length ? products : ["미분류"],
      product_codes: p.eligible_products || [],
      products_note: p.eligible_products_note || null,
      products_estimated: p.eligible_products_source === "rule",
      confidence: p.confidence || null,
      verification: p.verification || null,
      self_verified: Boolean(p.verification && p.verification.self_verified),
      confidence_reasons: p.confidence_reasons || [],
      target_text: p.target_text || [],
      target_heading: p.target_heading || null,
      target_families: p.target_families || [],
      target_model_codes: p.target_models || [],
      target_product_codes: p.target_products || [],
      target_products: ((p.eligibility && p.eligibility.products) || []).map((x) => ({
        product: LABELS.product[x.product] || x.product, series: x.series || [], models: x.models || [],
        min_price: x.min_price != null ? won(x.min_price) : null, note: x.note || null })),
      excluded: (p.eligibility && p.eligibility.excluded) || [],
      requirements: ((p.eligibility && p.eligibility.conditions) || []).map((c) => ({
        type: LABELS.condition[c.type] || c.type, code: c.type, value: c.value, amount: c.amount ?? null, quote: c.quote, quote_ok: !!c.quote_ok })),
      purchase: (p.purchase_type || []).map((x) => LABELS.purchase[x] || x),
      method,
      max_benefit: maxBenefit,
      conditions: p.conditions || "",
      how_to_claim: p.how_to_claim || [],
      traps: p.trap_warnings || [],
      stackable: p.stackable_rules || "",
      valid_from: p.valid_from || null,
      valid_until: p.valid_until || null,
      landing_url: p.landing_url || p.source_url || null,
      source_url: p.source_url || null,
      // 저장된 경고가 없으면(규칙 검사 도입 전 데이터) 지금 다시 검사한다
      warnings: [...new Set([...(p.lint_warnings || []), ...lintBenefit({ ...p, card_offers: offers, bundle_rules: (rules && rules.bundle_rules) || p.bundle_rules || [] })])],
      offers: offers.map((o) => ({ text: describeOffer(o), issuer: LABELS.issuer[o.issuer] || o.issuer, kind: LABELS.kind[o.kind] || o.kind, channel: LABELS.channel[o.channel] || o.channel || "" })),
      evidence_ok: ev.filter((e) => e && e.ok).length,
      evidence_all: ev.length,
      evidence: ev.map((e) => ({ field: e.field, value: e.value, quote: e.quote, ok: !!e.ok, why: e.why })),
    };
  }

  // ---------------------------------------------------------------- 중복 혜택 (같은 혜택이 여러 페이지에서 따로 수집된 경우)
  // 제목 핵심(앞의 '채널 ·', '쿠폰 혜택 ·' 같은 머리말 제외) + 금액·율·종료일 + 카드 조건이 같으면 같은 혜택으로 본다.
  function benefitKey(payload, rules) {
    const p = payload || {};
    const rawTitle = sanitizeBenefitTitle(p.title || "");
    let core = rawTitle.split("·").pop().replace(/[\s[\]()<>.,:;!~'"“”‘’\-_/]/g, "").toLowerCase();
    const pcts = parsePercents(rawTitle);
    const monthsM = rawTitle.match(/(\d+)\s*개월/);
    if (/결제일할인/.test(core) && pcts.length === 1 && !/무이자/.test(core)) {
      core = "결제일할인" + pcts[0] + "%";
    } else if (/무이자/.test(core) && monthsM) {
      core = "무이자할부" + monthsM[1] + "개월";
    } else if (/카카오톡/.test(core) && /웰컴|채널추가/.test(core) && /쿠폰/.test(core)) {
      core = "카카오톡웰컴할인쿠폰";
    }
    const cardList = (rules && rules.card_offers) || p.card_offers || [];
    const offers = cardList
      .map((o) => [o.issuer, o.kind, o.rate, o.flat_amount, o.cap, o.min_spend, o.channel].join(":")).sort().join("|");
    const offerRates = cardList.map((o) => (o && o.rate != null ? +(o.rate * 100).toFixed(2) : null)).filter((x) => x != null);
    const rateKey = p.discount_rate_max != null ? p.discount_rate_max : (offerRates.length && new Set(offerRates).size === 1 ? offerRates[0] : "");
    const bundles = ((rules && rules.bundle_rules) || p.bundle_rules || [])
      .map((r) => [r.min_items, r.min_total_spend, r.discount_rate, r.flat_amount, r.per_item_amount, r.cap].join(":")).sort().join("|");
    return [core, p.max_benefit_amount ?? "", rateKey, p.valid_until ?? "", offers, bundles].join("#");
  }

  // ---------------------------------------------------------------- 수집 데이터 API 간결형 (schema_version 2, 11/30)
  // 다른 AI 서비스가 읽는 기본 응답. 같은 혜택은 한 건(출처마다 대상 가전·모델 수), 카드사는 조건이 같으면 묶고,
  // 내부 검증·정규화 기록·원문 인용·null 칸은 뺀다. 예전 형태는 ?format=full (11/30: 937KB → 약 90KB)
  function dropEmpty(o) {
    if (Array.isArray(o)) { const a = o.map(dropEmpty).filter((x) => x != null); return a.length ? a : null; }
    if (o && typeof o === "object") {
      const r = {};
      for (const [k, v] of Object.entries(o)) { const d = dropEmpty(v); if (d != null && d !== false) r[k] = d; }
      return Object.keys(r).length ? r : null;
    }
    return o === "" ? null : o;
  }
  const ko = (table, v) => (v == null ? v : (LABELS[table] && LABELS[table][v]) || v);
  function compactCards(offers) {
    const groups = new Map();
    for (const o of offers || []) {
      // 카드사·내부 묶음 키를 뺀 나머지가 같으면 같은 조건
      const { issuer, card_product_id, stack_group, rate, kind, ...rest } = o;
      const key = JSON.stringify([kind, rate, rest]);
      if (!groups.has(key)) groups.set(key, { issuers: [], kind: ko("kind", kind), rate_pct: rate != null ? +(rate * 100).toFixed(2) : null, ...rest });
      groups.get(key).issuers.push(ko("issuer", issuer));
    }
    return [...groups.values()];
  }
  // 페이지 제목 'LG 모니터 통합 기획전 | 혜택/이벤트 | LG전자' → 'LG 모니터 통합 기획전'
  function pageTitleOf(raw) {
    const t = String(raw || "").split("|")[0].trim();
    return t || null;
  }
  // 제목만 다른 같은 혜택 (12/02 '포토리뷰 작성 · 최대 3만P' 와 '포토리뷰 이벤트(회원 ID별 1회) · 최대 3만P'):
  //  같은 출처 페이지·같은 금액·같은 할인율·같은 종료일이고 혜택 종류 단어가 똑같을 때만 같은 혜택으로 본다.
  //  카드·결제 혜택(카드사마다 다름)이나 종류 단어가 없는 혜택은 합치지 않는다 (모르면 따로 둠)
  const KIND_WORDS = [/포토\s*리뷰|리뷰\s*작성/, /베스트\s*리뷰|추첨/, /첫\s*구독/, /재\s*구독/, /다품목/, /결합/, /기존/, /신규/, /선납/, /이사/, /웨딩/, /캐시백/, /쿠폰/, /선착순/, /연계/];
  function sameKindKey(g) {
    const b = g[0];
    const p = b.payload || {};
    if ((b.rules && (b.rules.card_offers || []).length) || (p.card_offers || []).length || p.category === "PAYMENT") return null;
    const kinds = KIND_WORDS.map((re, i) => (re.test(p.title || b.title || "") ? i : -1)).filter((i) => i >= 0);
    if (!kinds.length) return null;
    const urls = [...new Set(g.map((x) => x.source_url))].sort();
    return JSON.stringify([kinds, p.max_benefit_amount ?? null, p.discount_rate_max ?? null, p.valid_until || b.valid_until || null, urls]);
  }
  // 같은 카드 혜택 (12/03 하나·현대 카드가 카드혜택·구독혜택 두 페이지에, NH 올원이 재추출 때 ID 가 바뀌어 한 페이지에 두 건):
  //  제목이 글자 그대로 같고 단계마다 카드사·종류·율·금액·한도가 같으며, 실적 조건·제공 개월·기간·최대 금액은
  //  같거나 한쪽이 비어 있을 때(못 읽음)만 같은 혜택. 하나라도 서로 다르면 따로 둔다 (모르면 합치지 않음)
  const offersOf = (x) => ((x.rules && x.rules.card_offers) || []).length ? x.rules.card_offers : (x.payload && x.payload.card_offers) || [];
  const tierOf = (o) => [o.issuer, o.kind, o.rate ?? "", o.flat_amount ?? "", o.cap ?? ""].join(":");
  const spendOf = (o) => o.min_spend ?? o.prev_month_spend ?? null;
  const spendCount = (x) => offersOf(x).filter((o) => spendOf(o) != null).length;
  // 묶는 열쇠는 단계 모양만. 이름은 sameCardName 으로 따로 비교한다
  function sameCardKey(x) {
    const offers = offersOf(x);
    if (!offers.length) return null;
    return JSON.stringify(offers.map(tierOf).sort());
  }
  // 카드 이름 표기만 다른 같은 카드 (12/03 '전북은행 베스트케어 카드'↔'베스트케어 전북카드', 'NH 올원 LG전자 BEST 카드'↔'올원 LG전자 NH카드'):
  //  'LG전자'를 빼고 낱말 끝 '은행·카드'를 떼어 낱말 묶음으로 비교. 한쪽 묶음이 다른 쪽에 모두 들어 있고, 짧은 쪽에 카드사 이름 말고
  //  상품 이름 낱말이 하나는 있어야 같은 카드 ('LG전자 롯데카드'와 'LG구독엔로카 롯데카드'는 따로). '프로모션 추가 할인' 같은 혜택 종류 낱말은 똑같아야
  const CARD_KIND_TOKEN = /^(프로모션|추가|할인|적립|캐시백|이벤트|신규|최초|기본|청구)$/;
  const ISSUER_TOKEN = /^(신한|현대|kb|국민|kb국민|롯데|우리|하나|nh|농협|삼성|비씨|bc|ibk|기업)$/;
  function cardNameParts(x) {
    const t = sanitizeBenefitTitle((x.payload || {}).title || x.title || "").replace(/^구독\s*·\s*/, "");
    const words = t.split(/\s+/).filter((w) => w && !/^LG전자$/i.test(w)).map((w) => w.replace(/(은행)?카드$|은행$/, "").toLowerCase()).filter((w) => /[0-9a-z가-힣]/.test(w));
    return { name: words.filter((w) => !CARD_KIND_TOKEN.test(w)), kind: words.filter((w) => CARD_KIND_TOKEN.test(w)).sort().join(" ") };
  }
  function sameCardName(x, y) {
    const sq = (z) => sanitizeBenefitTitle((z.payload || {}).title || z.title || "").replace(/\s+/g, "");
    if (sq(x) === sq(y)) return true;
    const a = cardNameParts(x), b = cardNameParts(y);
    if (a.kind !== b.kind) return false;
    const [small, big] = a.name.length <= b.name.length ? [a.name, b.name] : [b.name, a.name];
    return small.some((w) => !ISSUER_TOKEN.test(w)) && small.every((w) => big.includes(w));
  }
  function cardCompatible(x, y) {
    const agree = (a, b) => a == null || b == null || String(a) === String(b);
    const px = x.payload || {}, py = y.payload || {};
    if (!agree(px.max_benefit_amount, py.max_benefit_amount)) return false;
    if (!agree(px.valid_from || x.valid_from, py.valid_from || y.valid_from) || !agree(px.valid_until || x.valid_until, py.valid_until || y.valid_until)) return false;
    // 단계별 실적 조건: 단계(금액) 묶음마다 한쪽이 모두 비었거나 둘이 같아야
    const spends = (z) => { const m = new Map(); for (const o of offersOf(z)) { const k = tierOf(o); if (!m.has(k)) m.set(k, []); m.get(k).push(spendOf(o)); } return m; };
    const sx = spends(x), sy = spends(y);
    for (const [k, a] of sx) {
      const b = sy.get(k) || [];
      const norm = (l) => JSON.stringify(l.map((v) => (v == null ? -1 : Number(v))).sort((p, q) => p - q));
      if (!a.every((v) => v == null) && !b.every((v) => v == null) && norm(a) !== norm(b)) return false;
    }
    const months = (z) => [...new Set(offersOf(z).map((o) => o.months).filter((v) => v != null))].sort().join(",");
    return agree(months(x) || null, months(y) || null);
  }
  // 같은 혜택 묶음(benefitKey)들을 sameKindKey·같은 카드 기준으로 한 번 더 합친다. 내보내기·현황 페이지 공용 (같은 건수가 나오게, 12/02)
  //  item: 묶음 원소를 { payload, rules, source_url, valid_until, title } 모양으로 꺼내는 함수 (없으면 원소 그대로)
  function mergeSameKind(groups, item) {
    const out = [];
    const byKind = new Map();
    const byCard = new Map();
    for (const g of groups) {
      const rows = item ? g.map(item) : g;
      const k = sameKindKey(rows);
      if (k && byKind.has(k)) { byKind.get(k).also.push(...g); continue; }
      const ck = sameCardKey(rows[0]);
      const twin = ck && (byCard.get(ck) || []).find((t) => sameCardName(t.first, rows[0]) && cardCompatible(t.first, rows[0]));
      if (twin) {
        // 실적 조건을 더 많이 읽은 묶음이 대표
        if (spendCount(rows[0]) > spendCount(twin.first)) { twin.entry.also.push(...twin.entry.g); twin.entry.g = g; twin.first = rows[0]; }
        else twin.entry.also.push(...g);
        continue;
      }
      const entry = { g, also: [] };
      if (k) byKind.set(k, entry);
      if (ck) { if (!byCard.has(ck)) byCard.set(ck, []); byCard.get(ck).push({ entry, first: rows[0] }); }
      out.push(entry);
    }
    return out;
  }
  function compactExport(data, opts) {
    const o = opts || {};
    const d = data || {};
    const byKey = new Map();
    for (const b of d.benefits || []) {
      const k = benefitKey(b.payload, b.rules);
      if (!byKey.has(k)) byKey.set(k, []);
      byKey.get(k).push(b);
    }
    // 같은 혜택 묶음끼리 한 번 더 합친다 (대표 = 앞 묶음, 받는 조건은 모두 남김)
    const groups = mergeSameKind([...byKey.values()]);
    const periodOf = (x) => {
      const xp = (x && x.payload) || {};
      const from = xp.valid_from || (x && x.valid_from) || null;
      const until = xp.valid_until || (x && x.valid_until) || null;
      return from || until ? { from, until } : null;
    };
    const benefits = groups.map(({ g, also }) => {
      const allRows = g.concat(also);
      const rep = [...g].sort((a, b) => String(b.seen_at || "").localeCompare(String(a.seen_at || "")))[0];
      const p = rep.payload || {};
      const r = rep.rules || {};
      const el = p.eligibility || {};
      const hasFullPeriod = (x) => { const pr = periodOf(x); return !!(pr && pr.from && pr.until); };
      const hasUntilPeriod = (x) => { const pr = periodOf(x); return !!(pr && pr.until); };
      const bestPeriodRow = hasFullPeriod(rep)
        ? rep
        : [...allRows].sort((a, b) => String(b.seen_at || "").localeCompare(String(a.seen_at || ""))).find(hasFullPeriod)
          || (hasUntilPeriod(rep) ? rep : allRows.find(hasUntilPeriod) || allRows.find((x) => periodOf(x)));
      return dropEmpty({
        id: rep.program_id, title: sanitizeBenefitTitle(p.title || rep.title), category: ko("category", p.category || rep.category),
        channels: (p.channels || []).map((c) => ko("channel", c)),
        period: bestPeriodRow ? periodOf(bestPeriodRow) : { from: p.valid_from || rep.valid_from, until: p.valid_until || rep.valid_until },
        max_amount: p.max_benefit_amount, max_rate_pct: p.discount_rate_max, summary: p.benefit_summary,
        cards: compactCards(r.card_offers || p.card_offers),
        // 다품목 규칙의 '전 제품(ALL)'은 어느 출처에서든 원문으로 확인된 경우만 (12/03 대상 미확정인데 ALL 이 함께 나감)
        bundle_rules: (() => {
          const br = r.bundle_rules || p.bundle_rules;
          const allOk = allRows.some((x) => { const v = (x.payload && x.payload.verification) || {}; return v.verified && (v.target_products || []).includes("ALL"); });
          return Array.isArray(br) && !allOk ? br.map((b) => (b && Array.isArray(b.required_products) ? { ...b, required_products: b.required_products.filter((c) => c !== "ALL") } : b)) : br;
        })(),
        conditions: [...new Set([rep, ...also].flatMap((x) => ((x.payload && x.payload.eligibility && x.payload.eligibility.conditions) || []).map((c) => c && c.value)))],
        excluded: el.excluded, how_to_claim: p.how_to_claim, cautions: p.trap_warnings,
        stacking: (r.stack && r.stack.note) || (p.stack && p.stack.note),
        image_read: p.image_read === true,
        self_verified: (p.verification && p.verification.self_verified) ? true : null,
        // 기획전마다 '그 페이지 행사 모델에 한함' 이라 대상은 출처마다 다르다
        sources: allRows.filter((x, i, all) => all.findIndex((y) => y.source_url === x.source_url) === i).map((x) => {
          const v = (x.payload && x.payload.verification) || {};
          // 대상 제품 검사를 통과하지 못한 출처(자체검증으로 게시)는 대상을 비우고 표시만 한다 (12/02 추측 금지)
          if ((v.checks || []).some((c) => c && c.name === "대상 제품" && c.ok === false)) {
            return { url: x.source_url, page: x.page_title || null, products: [], target_unconfirmed: true, model_count: null, models: null };
          }
          const models = v.target_models || [];
          return { url: x.source_url, page: x.page_title || null, products: [...(v.target_products || []).map((c) => ko("product", c)), ...(v.target_names || [])], model_count: models.length || null, models: o.includeModels ? models : null };
        }),
        checked_at: allRows.map((x) => x.seen_at).filter(Boolean).sort().pop(),
      });
    });
    const h = d.health || {};
    return dropEmpty({
      schema_version: 2, generated_at: d.generated_at,
      health: { status: h.status, checked_at: h.checked_at, last_success_at: h.last_success_at, discover_problem: h.discover_problem, llm_billing: h.llm_billing },
      benefits,
      bundle_pairs: (d.bundle_pairs || []).map((x) => ({ url: x.url, main_model: x.main_model, main_name: x.main_name, main_price: x.main_price, main_discount: x.main_discount,
        partner_model: x.partner_model, partner_name: x.partner_name, partner_price: x.partner_price, partner_discount: x.partner_discount })),
      card_products: d.card_products, products: d.products,
    });
  }

  // 한 페이지 추출 결과에서 같은 혜택(제목 핵심·금액·기간·규칙 동일)이 두 번 나오면 앞의 것만 남긴다 (받는 쪽 합산 방지)
  function dropSameBenefit(items) {
    const seen = new Set();
    return (items || []).filter((x) => {
      const k = benefitKey(x.payload, x.rules);
      if (seen.has(k)) return false;
      seen.add(k);
      return true;
    });
  }

  // ---------------------------------------------------------------- 가전별 혜택 안내 ("이 가전을 사려면")
  const PRODUCT_ALIASES = {
    냉장고: "REFRIGERATOR", 컨버터블: "REFRIGERATOR", 냉동전용고: "REFRIGERATOR", 냉장전용고: "REFRIGERATOR", 와인셀러: "REFRIGERATOR",
    김치냉장고: "KIMCHI_REFRIGERATOR", 김치: "KIMCHI_REFRIGERATOR", 세탁기: "WASHER", 워시타워: "WASHER",
    워시콤보: "WASHER", 트롬: "WASHER", 미니워시: "WASHER", 건조기: "DRYER", 스타일러: "STYLER", 슈케어: "SHOE_CARE", 슈케이스: "SHOE_CARE", 식기세척기: "DISHWASHER", 식세기: "DISHWASHER",
    오븐: "COOKING", 전자레인지: "COOKING", 광파오븐: "COOKING", 전기레인지: "COOKING", 인덕션: "COOKING", 조리가전: "COOKING",
    정수기: "WATER_PURIFIER", 스탠드정수기: "WATER_PURIFIER", 에어컨: "AIR_CONDITIONER", 휘센: "AIR_CONDITIONER", 공기청정기: "AIR_PURIFIER", 에어로: "AIR_PURIFIER", 하이드로타워: "AIR_PURIFIER",
    제습기: "DEHUMIDIFIER", 청소기: "VACUUM", 코드제로: "VACUUM", "hom-bot": "VACUUM", 홈봇: "VACUUM", 로보킹: "VACUUM", 로니: "VACUUM",
    tv: "TV", 티비: "TV", 텔레비전: "TV", 올레드: "TV", qned: "TV", 스탠바이미: "TV", minirgb: "TV", 나노셀: "TV",
    오디오: "AUDIO", 사운드바: "AUDIO", 엑스붐: "AUDIO", 스피커: "AUDIO", 노트북: "PC_MONITOR", 그램: "PC_MONITOR",
    모니터: "PC_MONITOR", 프로젝터: "PROJECTOR", 시네빔: "PROJECTOR", 뷰티: "BEAUTY", 프라엘: "BEAUTY", 안마의자: "MASSAGE", 힐링미: "MASSAGE",
    틔운: "PLANT", 식물재배기: "PLANT", 가구: "FURNITURE",
  };
  function normalizeProduct(p) {
    const raw = String(p || "").trim();
    if (!raw) return null;
    const up = raw.toUpperCase();
    if (ENUMS.product.includes(up)) return up;
    const key = raw.replace(/\s+/g, "").toLowerCase();
    if (PRODUCT_ALIASES[key]) return PRODUCT_ALIASES[key];
    const byLabel = Object.entries(LABELS.product).find(([, label]) => label.replace(/\s+/g, "") === key);
    if (byLabel) return byLabel[0];
    const partial = Object.keys(PRODUCT_ALIASES).find((k) => key.includes(k));
    return partial ? PRODUCT_ALIASES[partial] : null;
  }

  // ---------------------------------------------------------------- Google Sheets 정규화 테이블 & 변경 감지 해시
  const SHEET_ORDER = [
    "AI_안내",
    "요약_현황",
    "혜택_마스터",
    "카드_결제조건",
    "혜택_대상모델",
    "상품_카탈로그",
    "번들_짝제품",
    "모델_결제혜택",
  ];
  function cleanSheetCell(v) {
    if (v === null || v === undefined) return "";
    if (typeof v === "boolean") return v ? "Y" : "";
    if (typeof v === "number") return Number.isFinite(v) ? v : "";
    return String(v);
  }
  function normSheetModel(code) {
    return String(code || "").split(".")[0].trim().toUpperCase();
  }
  function koSheetProduct(codeOrLabel) {
    const s = String(codeOrLabel || "").trim();
    if (!s) return "";
    return (LABELS && LABELS.product && LABELS.product[s.toUpperCase()]) || s;
  }
  function sheetArrJoin(val, sep) {
    if (!Array.isArray(val)) return cleanSheetCell(val);
    return val.map((x) => String(x || "").trim()).filter(Boolean).join(sep);
  }
  function formatSheetKst(iso) {
    if (!iso) return "";
    const ms = Date.parse(iso);
    if (!Number.isFinite(ms)) return String(iso);
    return new Date(ms + 9 * 3600 * 1000).toISOString().replace("T", " ").slice(0, 19) + " KST";
  }
  function resolveSheetCardUrl(p) {
    const raw = (p && p.flags && p.flags.url) || (p && p.url) || "";
    if (!raw) return "";
    if (/^https?:\/\//i.test(raw)) return raw;
    return "https://www.lge.co.kr" + (raw.startsWith("/") ? raw : "/" + raw);
  }
  // 다른 AI 서비스가 이 시트만 보고 바로 쓸 수 있게 하는 안내 탭 (고정 내용, 변경 감지 해시에서 제외)
  const SHEET_GUIDE = [
    ["구분", "이름", "설명"],
    ["개요", "이 시트", "LG전자 공식 페이지(LGE.COM·베스트샵·구독·정부 지원)에서 수집하고 원문 근거로 검증을 통과한 가전 할인 혜택만 담는다. 검증 대기·추측 값은 없다. 수집 시스템이 자동으로 다시 쓰므로 직접 고치지 말 것"],
    ["개요", "신선도", "요약_현황의 기준시각(KST)이 마지막 갱신 시각. 수집상태가 ok 가 아니면 '혜택 정보 확인 중'으로 안내하고 금액을 단정하지 말 것"],
    ["사용 순서", "모델 하나의 혜택 찾기", "① 혜택_대상모델에서 모델코드 = 그 모델(매칭범위 MODEL) 행 + 대상_가전 = 그 모델의 가전 종류(CATEGORY) 행 + 매칭범위 ALL 행의 benefit_id 를 모은다 → ② benefit_id 로 혜택_마스터(기간·조건·주의사항)와 카드_결제조건(카드사별 조건)을 붙인다 → ③ 모델코드로 상품_카탈로그(판매가·쿠폰·LG 표시 최대혜택가)와 번들_짝제품을 붙인다 → ④ 모델코드로 모델_결제혜택(그 모델 상세 페이지에 표시된 결제일 할인·제휴카드·무이자·간편결제)을 붙인다. 확정 할인은 MODEL 행을 우선하고 CATEGORY·ALL 은 '조건 확인 필요'로 구분해 안내"],
    ["사용 순서", "카드사로 찾기", "카드_결제조건에서 카드사 = 그 카드사 행 → benefit_id 로 혜택_마스터를 붙인다. 최소결제·전월실적·최대한도·제외조건을 함께 안내"],
    ["사용 순서", "종류·기간으로 찾기", "혜택_마스터의 분류·채널·시작일·종료일로 거른다. 종료일이 '상시'인 혜택은 종료일이 정해지지 않은 혜택"],
    ["값 규칙", "상시", "원문에 기간이 없는 혜택. 24시간 안에 원문에서 다시 확인된 것만 들어 있다. 시작일만 있고 종료일이 '상시'면 그 날부터 계속"],
    ["값 규칙", "빈칸", "원문에 없거나 확인되지 않은 값. 0 이나 '없음'으로 해석하지 말고 '안내 없음'으로 다룬다"],
    ["값 규칙", "합산", "여러 혜택 금액을 더하는 것은 중복_규칙이 허용할 때만. 중복_규칙이 빈칸이면 중복 가능 여부를 모르는 것이므로 합산하지 말고 가장 큰 혜택 하나만 안내"],
    ["값 규칙", "단위", "금액은 원(숫자), 할인율은 %(7 = 7%), 날짜는 YYYY-MM-DD, 시각은 KST. 목록 칸은 ' / '(조건) 또는 ', '(채널·가전·카드사)로 구분"],
    ["값 규칙", "결제 시점 우선", "안내할 때 '최종 혜택은 결제 시점의 LGE.COM·카드사 안내가 우선'이라는 문구를 함께 보여 줄 것"],
    ["탭", "요약_현황", "갱신 시각·수집 상태·탭별 행 수·실시간 API 주소"],
    ["탭", "혜택_마스터", "혜택 1건 = 1행 (제목만 다른 같은 혜택은 한 행으로 합침). 다른 탭과 benefit_id 로 연결"],
    ["탭", "카드_결제조건", "카드·간편결제 혜택을 카드사·조건마다 1행으로 펼친 표"],
    ["탭", "혜택_대상모델", "혜택 ↔ 대상 모델/가전 연결표. 매칭범위 MODEL(모델코드 확정) / CATEGORY(가전 종류만 확정) / ALL(전 제품)"],
    ["탭", "상품_카탈로그", "LGE.COM 상품 정보(모델별 최신). 판매가·쿠폰·LG가 표시한 카드 할인·최대혜택가"],
    ["탭", "번들_짝제품", "상품 상세의 '같이 구매하면 번들 할인' 짝. 번들_합계가 두 제품을 함께 살 때 결제 기준 금액"],
    ["탭", "모델_결제혜택", "상품 상세의 '구매 혜택 안내'에 표시된 모델별 결제 혜택(결제일 할인·특별 캐시백·제휴카드·무이자 할부·간편결제), 카드·구간마다 1행. 모델마다 다르다(저가 모델엔 결제일 할인 없음). 모델 행이 없으면 상세 페이지를 아직 못 읽은 것이지 '혜택 없음'이 아님. 8일 안에 다시 확인된 것만"],
    ["혜택_마스터 열", "benefit_id", "혜택 고유 ID. 카드_결제조건·혜택_대상모델과 연결하는 키"],
    ["혜택_마스터 열", "제목", "혜택 이름(원문 표현 기준)"],
    ["혜택_마스터 열", "분류", "다품목·패키지 / 단품 / 구독 / 카드·결제 / 정부·공공 / 사용 보상(리뷰·포인트) / 제휴·회원·이벤트"],
    ["혜택_마스터 열", "채널", "받을 수 있는 구매처 (LGE.COM·베스트샵·구독 등)"],
    ["혜택_마스터 열", "대상_범위", "확정모델(혜택_대상모델에 모델코드 목록) / 품목공통(가전 종류만 확인) / 전제품공통(원문에 '전 제품' 문구) / 대상미확정(원문에서 대상 제품을 확인하지 못함 — 혜택_대상모델에 행이 없어 모델 조회에 붙지 않는다. 쓰려면 대표_URL 원문으로 대상을 직접 확인)"],
    ["혜택_마스터 열", "대상_가전", "출처 페이지들에서 확인된 대상 가전 종류"],
    ["혜택_마스터 열", "대상_모델수", "확정된 대상 모델 수"],
    ["혜택_마스터 열", "최대_금액", "받을 수 있는 최대 금액(원). 카드 정액 혜택은 카드_결제조건의 정액할인 최대값"],
    ["혜택_마스터 열", "최대_할인율(%)", "최대 할인율. 카드 혜택은 카드_결제조건의 할인율 최대값"],
    ["혜택_마스터 열", "시작일", "혜택 시작일 (상시 = 원문에 기간 없음)"],
    ["혜택_마스터 열", "종료일", "혜택 종료일 (상시 = 원문에 종료일 없음)"],
    ["혜택_마스터 열", "중복_규칙", "중복 적용에 대한 원문 문구. 빈칸이면 모름 → 합산 금지"],
    ["혜택_마스터 열", "요약", "한 줄 요약"],
    ["혜택_마스터 열", "받는_조건", "원문에서 확인한 받는 조건 (' / ' 구분)"],
    ["혜택_마스터 열", "주의사항", "확인이 더 필요한 점·원문 유의사항 (' / ' 구분)"],
    ["혜택_마스터 열", "자체검증", "Y = 세부 조건·대상 제품 등 일부를 원문에서 다 확인하지 못했지만 자동 2차 검증으로 넣은 혜택. 주의사항을 꼭 함께 안내. 빈칸 = 모든 검증 항목 통과"],
    ["혜택_마스터 열", "출처_수", "이 혜택이 실린 페이지 수"],
    ["혜택_마스터 열", "출처_페이지", "대표 출처 페이지의 이름(기획전·이벤트 제목)"],
    ["혜택_마스터 열", "대표_URL", "대표 출처 페이지 주소 (고객 안내 링크로 사용)"],
    ["혜택_마스터 열", "최종_확인시각", "원문에서 마지막으로 다시 확인한 시각(KST)"],
    ["카드_결제조건 열", "카드사·할인방식", "카드사(전체/기타 = 카드사 지정 없음), 할인방식(결제일 할인·캐시백·포인트 적립·즉시 할인·무이자 할부 등)"],
    ["카드_결제조건 열", "할인율(%)·정액할인", "율 또는 정액(원) 중 원문에 있는 값"],
    ["카드_결제조건 열", "최소결제·최대한도·전월실적", "한 번 결제 최소 금액, 할인·적립 최대 금액, 카드 전월 이용 실적 조건(모두 원)"],
    ["카드_결제조건 열", "무이자개월·채널·제외조건", "무이자 할부 개월, 적용 구매처, 제외 카드(체크·법인·기프트 등)"],
    ["혜택_대상모델 열", "매칭범위", "MODEL = 모델코드 확정 / CATEGORY = 대상_가전 종류 전체 / ALL = 전 제품"],
    ["혜택_대상모델 열", "판매가·최대혜택가", "상품_카탈로그의 같은 모델 값 (최대혜택가 = LG가 표시한 혜택 적용가)"],
    ["상품_카탈로그 열", "카드할인율(%)·카드할인액", "LGE.COM 상품 정보에 표시된 카드 할인. 0 이면 그 모델은 카드 할인 표시 없음"],
    ["상품_카탈로그 열", "쿠폰할인", "상품 정보의 쿠폰 금액. 번들 구매 시에는 쿠폰이 번들가 기준으로 다시 계산되므로 번들_합계에 더하지 말 것"],
    ["모델_결제혜택 열", "혜택·조건", "원문 문구 그대로. 할인율(%)·최대한도·최소결제·무이자개월은 같은 줄 원문에 적힌 숫자만(빈칸 = 원문에 없음). 결제일 할인과 제휴카드(LGE.COM 신한카드 플러스)는 원문상 중복 적용 안 됨 — 합산하지 말 것"],
    ["번들_짝제품 열", "번들_합계·총_번들할인", "두 제품을 함께 담을 때의 결제 기준 금액과 번들 할인 합계. 같은 두 제품도 어느 상세 페이지에서 담느냐에 따라 다를 수 있음(싼 쪽 안내)"],
  ];
  function buildNormalizedTables(snapshot, opts = {}) {
    const d = snapshot || {};
    const apiEndpoint = opts.apiEndpoint || "GET http://127.0.0.1:5678/webhook/lgb-benefits?include=products,models (Header: X-LGB-Key)";

    // 1) 상품_카탈로그 (모델코드 정규화 기준 1행씩)
    const productByCode = new Map();
    for (const p of d.products || []) {
      if (!p || !p.model_code) continue;
      const code = normSheetModel(p.model_code);
      if (!code) continue;
      const prev = productByCode.get(code);
      if (!prev || String(p.seen_at || "") > String(prev.seen_at || "")) {
        productByCode.set(code, { ...p, _code: code });
      }
    }
    const productRowsRaw = [...productByCode.values()].sort((a, b) => {
      const ca = koSheetProduct(a.product || a.category);
      const cb = koSheetProduct(b.product || b.category);
      return ca.localeCompare(cb, "ko") || a._code.localeCompare(b._code);
    });
    const catalogHeader = [
      "모델코드", "제품명", "가전분류", "세부분류", "판매가", "쿠폰할인",
      "카드사", "카드할인율(%)", "카드할인액", "번들할인", "최대혜택가", "상태", "출처_URL",
    ];
    const catalogRows = [
      catalogHeader,
      ...productRowsRaw.map((p) => [
        p._code,
        cleanSheetCell(p.display_name),
        koSheetProduct(p.product || p.category),
        cleanSheetCell(p.sub_category),
        cleanSheetCell(p.selling_price),
        cleanSheetCell(p.coupon_amount),
        cleanSheetCell(p.card_name),
        cleanSheetCell(p.card_rate),
        cleanSheetCell(p.card_discount_amount),
        cleanSheetCell(p.bundle_discount_amount),
        cleanSheetCell(p.last_benefit_price),
        cleanSheetCell(p.model_status),
        resolveSheetCardUrl(p),
      ]),
    ];

    // 2) 혜택_마스터, 카드_결제조건, 혜택_대상모델
    const masterHeader = [
      "benefit_id", "제목", "분류", "채널", "대상_범위", "대상_가전", "대상_모델수",
      "최대_금액", "최대_할인율(%)", "시작일", "종료일", "중복_규칙", "요약",
      "받는_조건", "주의사항", "자체검증", "출처_수", "출처_페이지", "대표_URL", "최종_확인시각",
    ];
    const cardHeader = [
      "benefit_id", "혜택명", "카드사", "할인방식", "할인율(%)", "정액할인",
      "최소결제", "최대한도", "전월실적", "무이자개월", "채널", "제외조건", "시작일", "종료일",
    ];
    const targetHeader = [
      "benefit_id", "혜택명", "분류", "매칭범위", "대상_가전",
      "모델코드", "제품명", "판매가", "최대혜택가", "출처_URL",
    ];

    const masterRows = [masterHeader];
    const cardRows = [cardHeader];
    const targetRows = [targetHeader];
    const seenBenefits = new Set();
    const seenCardKeys = new Set();

    for (const b of d.benefits || []) {
      if (!b || !b.id || seenBenefits.has(b.id)) continue;
      seenBenefits.add(b.id);

      const sources = Array.isArray(b.sources) ? b.sources : [];
      const modelUrlMap = new Map();
      const allProductLabels = new Set();
      let maxModelCountFallback = 0;

      for (const s of sources) {
        if (!s) continue;
        for (const prod of s.products || []) {
          if (prod) allProductLabels.add(koSheetProduct(prod));
        }
        const models = Array.isArray(s.models) ? s.models : [];
        if (models.length) {
          for (const m of models) {
            const code = normSheetModel(m);
            if (code && !modelUrlMap.has(code)) modelUrlMap.set(code, cleanSheetCell(s.url));
          }
        } else if (typeof s.model_count === "number" && s.model_count > maxModelCountFallback) {
          maxModelCountFallback = s.model_count;
        }
      }

      const hasExplicitModels = modelUrlMap.size > 0;
      const isAllProducts = !hasExplicitModels && (allProductLabels.has("전 제품") || allProductLabels.has("ALL"));
      const scopeLabel = hasExplicitModels ? "확정모델" : (isAllProducts ? "전제품공통" : (allProductLabels.size ? "품목공통" : "대상미확정"));
      const concreteLabels = hasExplicitModels ? [...allProductLabels].filter((x) => x !== "전 제품" && x !== "ALL") : [...allProductLabels];
      const productListLabel = (concreteLabels.length ? concreteLabels : [...allProductLabels]).sort((a, c) => a.localeCompare(c, "ko")).join(", ");
      // 원문에 종료일이 없으면 상시 (수집 쪽에서 24시간마다 원문을 다시 확인한 것만 내보냄). 시작일도 없으면 둘 다 상시
      const periodUntil = cleanSheetCell(b.period && b.period.until) || "상시";
      const periodFrom = cleanSheetCell(b.period && b.period.from) || (periodUntil === "상시" ? "상시" : "");
      const repUrl = cleanSheetCell((sources[0] && sources[0].url) || "");
      // 혜택 칸에 값이 없으면 카드 조건(정액·율)의 최대값 — 카드 캐시백 혜택이 '금액 없음'으로 보이지 않게
      const cardMax = (k) => { const v = (b.cards || []).map((c) => c && c[k]).filter((x) => typeof x === "number"); return v.length ? Math.max(...v) : null; };

      masterRows.push([
        cleanSheetCell(b.id),
        cleanSheetCell(b.title),
        cleanSheetCell(b.category),
        sheetArrJoin(b.channels, ", "),
        scopeLabel,
        productListLabel,
        hasExplicitModels ? modelUrlMap.size : maxModelCountFallback,
        cleanSheetCell(b.max_amount ?? cardMax("flat_amount")),
        cleanSheetCell(b.max_rate_pct ?? cardMax("rate_pct")),
        periodFrom,
        periodUntil,
        cleanSheetCell(b.stacking),
        cleanSheetCell(b.summary),
        sheetArrJoin(b.conditions, " / "),
        sheetArrJoin(b.cautions, " / "),
        b.self_verified ? "Y" : "",
        sources.length,
        cleanSheetCell(sources[0] && sources[0].page),
        repUrl,
        formatSheetKst(b.checked_at),
      ]);

      for (const c of b.cards || []) {
        if (!c) continue;
        const issuers = Array.isArray(c.issuers) && c.issuers.length ? c.issuers : ["전체/기타"];
        const monthsVal = Array.isArray(c.installment_months) && c.installment_months.length
          ? c.installment_months.join(",")
          : cleanSheetCell(c.months);
        const exclVal = sheetArrJoin(c.excludes, ", ");
        for (const iss of issuers) {
          const cardKey = [
            b.id, iss, cleanSheetCell(c.kind), cleanSheetCell(c.rate_pct), cleanSheetCell(c.flat_amount),
            cleanSheetCell(c.min_spend), cleanSheetCell(c.cap), cleanSheetCell(c.prev_month_spend), monthsVal, cleanSheetCell(c.channel),
          ].join("|");
          if (seenCardKeys.has(cardKey)) continue;
          seenCardKeys.add(cardKey);
          cardRows.push([
            cleanSheetCell(b.id),
            cleanSheetCell(b.title),
            cleanSheetCell(iss),
            cleanSheetCell(c.kind),
            cleanSheetCell(c.rate_pct),
            cleanSheetCell(c.flat_amount),
            cleanSheetCell(c.min_spend),
            cleanSheetCell(c.cap),
            cleanSheetCell(c.prev_month_spend),
            monthsVal,
            cleanSheetCell(c.channel),
            exclVal,
            periodFrom,
            periodUntil,
          ]);
        }
      }

      if (hasExplicitModels) {
        for (const [code, srcUrl] of modelUrlMap.entries()) {
          const prod = productByCode.get(code);
          targetRows.push([
            cleanSheetCell(b.id),
            cleanSheetCell(b.title),
            cleanSheetCell(b.category),
            "MODEL",
            prod ? koSheetProduct(prod.product || prod.category) : productListLabel,
            code,
            prod ? cleanSheetCell(prod.display_name) : "",
            prod ? cleanSheetCell(prod.selling_price) : "",
            prod ? cleanSheetCell(prod.last_benefit_price) : "",
            srcUrl || repUrl,
          ]);
        }
      } else {
        // 확인된 대상이 없으면 행을 만들지 않는다 (예전엔 '전 제품'으로 채워 모든 모델 조회에 붙었다, 12/02)
        const knownLabels = new Set(Object.values((LABELS && LABELS.product) || {}));
        for (const lbl of allProductLabels) {
          // 분류표에 없는 원문 이름(바스에어 등)은 상품명에 그 이름이 있는 모델만 붙인다
          const named = !knownLabels.has(lbl) && lbl !== "ALL" ? [...productByCode.values()].filter((x) => squash(x.display_name).includes(squash(lbl))) : [];
          for (const prod of named) {
            targetRows.push([cleanSheetCell(b.id), cleanSheetCell(b.title), cleanSheetCell(b.category), "MODEL", lbl, prod._code,
              cleanSheetCell(prod.display_name), cleanSheetCell(prod.selling_price), cleanSheetCell(prod.last_benefit_price), repUrl]);
          }
          if (named.length) continue;
          const matchScope = (lbl === "전 제품" || lbl === "ALL") ? "ALL" : "CATEGORY";
          targetRows.push([
            cleanSheetCell(b.id),
            cleanSheetCell(b.title),
            cleanSheetCell(b.category),
            matchScope,
            lbl,
            "",
            "",
            "",
            "",
            repUrl,
          ]);
        }
      }
    }

    // 3) 번들_짝제품
    const bundleHeader = [
      "본품_모델코드", "본품_제품명", "본품_번들가", "본품_할인",
      "짝_모델코드", "짝_제품명", "짝_번들가", "짝_할인",
      "번들_합계", "총_번들할인", "출처_URL",
    ];
    const bundleRows = [bundleHeader];
    const seenPairs = new Set();
    for (const bp of d.bundle_pairs || []) {
      if (!bp) continue;
      const mc = normSheetModel(bp.main_model);
      const pc = normSheetModel(bp.partner_model);
      if (!mc || !pc) continue;
      const pk = `${mc}|${pc}`;
      if (seenPairs.has(pk)) continue;
      seenPairs.add(pk);
      const mp = typeof bp.main_price === "number" ? bp.main_price : null;
      const pp = typeof bp.partner_price === "number" ? bp.partner_price : null;
      const md = typeof bp.main_discount === "number" ? bp.main_discount : null;
      const pd = typeof bp.partner_discount === "number" ? bp.partner_discount : null;
      bundleRows.push([
        mc,
        cleanSheetCell(bp.main_name),
        cleanSheetCell(mp),
        cleanSheetCell(md),
        pc,
        cleanSheetCell(bp.partner_name),
        cleanSheetCell(pp),
        cleanSheetCell(pd),
        mp != null && pp != null ? mp + pp : "",
        md != null || pd != null ? (md || 0) + (pd || 0) : "",
        cleanSheetCell(bp.url),
      ]);
    }

    // 4) 모델_결제혜택: 상품 상세 '구매 혜택 안내'에서 읽은 모델별 결제 혜택 (상세를 아직 못 읽은 모델은 행 없음)
    const payHeader = ["모델코드", "제품명", "종류", "카드·결제수단", "혜택", "조건", "할인율(%)", "최대한도", "최소결제", "무이자개월", "확인시각", "출처_URL"];
    const payRows = [payHeader];
    for (const p of [...productByCode.values()].sort((a, b) => a._code.localeCompare(b._code))) {
      const pb = p.payment_benefits;
      if (!pb || !Array.isArray(pb.rows)) continue;
      for (const r of pb.rows) {
        payRows.push([p._code, cleanSheetCell(p.display_name), cleanSheetCell(r.kind), cleanSheetCell(r.card), cleanSheetCell(r.benefit), cleanSheetCell(r.condition),
          cleanSheetCell(r.rate), cleanSheetCell(r.cap), cleanSheetCell(r.min_spend), cleanSheetCell(r.months), formatSheetKst(pb.seen_at), cleanSheetCell(pb.url)]);
      }
    }

    // 5) 요약_현황
    const h = d.health || {};
    const summaryRows = [
      ["항목", "값", "설명 / 활용 방법"],
      ["기준시각(KST)", formatSheetKst(d.generated_at), "n8n 스냅샷 생성 시각"],
      ["수집상태", cleanSheetCell(h.status || "unknown"), h.status === "ok" ? "정상 운영 중" : "수집 상태 확인 필요"],
      ["검증통과_혜택수", masterRows.length - 1, "중복 통합된 검증 통과 혜택(혜택_마스터 행 수)"],
      ["카드결제조건_행수", cardRows.length - 1, "카드사·조건별 정규화 행 수(카드_결제조건)"],
      ["혜택_대상모델_행수", targetRows.length - 1, "혜택↔모델/카테고리 매핑 행 수(혜택_대상모델)"],
      ["상품_카탈로그_행수", catalogRows.length - 1, "LGE.COM 수집 고유 모델 수(상품_카탈로그)"],
      ["번들_짝제품_행수", bundleRows.length - 1, "동시 구매 번들 짝 모델 수(번들_짝제품)"],
      ["모델_결제혜택_행수", payRows.length - 1, "모델별 결제 혜택 행 수(모델_결제혜택)"],
      ["실시간_API_엔드포인트", apiEndpoint, "다른 서비스에서 실시간 JSON 연동 시 사용"],
      [
        "외부서비스_연동규칙",
        "benefit_id / 모델코드 기준 조인",
        "1) 특정 모델(SKU) 혜택 조회: 혜택_대상모델에서 모델코드=SKU(매칭범위=MODEL) + 해당 제품군(CATEGORY) + 전제품(ALL) 필터 → 2) benefit_id로 혜택_마스터·카드_결제조건 조인 → 3) 모델코드로 상품_카탈로그·번들_짝제품 조인",
      ],
    ];

    return {
      AI_안내: SHEET_GUIDE,
      요약_현황: summaryRows,
      혜택_마스터: masterRows,
      카드_결제조건: cardRows,
      혜택_대상모델: targetRows,
      상품_카탈로그: catalogRows,
      번들_짝제품: bundleRows,
      모델_결제혜택: payRows,
    };
  }
  function sheetsContentHash(tables) {
    const t = tables || {};
    const statusRow = (t.요약_현황 || []).find((r) => Array.isArray(r) && r[0] === "수집상태");
    const healthStatus = statusRow ? statusRow[1] : "";
    const master = (t.혜택_마스터 || []).slice(1).map((r) => r.slice(0, -1)); // 마지막 열(최종_확인시각) 제외
    const cards = (t.카드_결제조건 || []).slice(1);
    const targets = (t.혜택_대상모델 || []).slice(1);
    const catalog = (t.상품_카탈로그 || []).slice(1);
    const bundles = (t.번들_짝제품 || []).slice(1);
    // 모델_결제혜택: 확인시각 열은 빼고 (12/03 이 탭이 빠져 결제 혜택만 바뀌면 시트가 갱신되지 않았음)
    const payHead = (t.모델_결제혜택 || [[]])[0] || [];
    const paySeen = payHead.indexOf("확인시각");
    const payments = (t.모델_결제혜택 || []).slice(1).map((r) => r.filter((_, i) => i !== paySeen));
    return contentHash(JSON.stringify({ healthStatus, master, cards, targets, catalog, bundles, payments }));
  }

  // Google Sheets 는 '=' 로 시작하는 문자열을 수식으로 실행하고 '+'·'-'·'@' 도 수식으로 읽으려 한다.
  //  원문·상품명에서 온 글자가 글자로만 남게 앞에 ' 를 붙인다 (시트 화면에는 ' 가 보이지 않음, 숫자는 그대로)
  function sheetSafeTables(tables) {
    const out = {};
    for (const [k, rows] of Object.entries(tables || {})) {
      out[k] = (rows || []).map((r) => (Array.isArray(r) ? r.map((v) => (typeof v === "string" && /^[=+\-@]/.test(v) ? "'" + v : v)) : r));
    }
    return out;
  }

  return {
    SHEET_ORDER, buildNormalizedTables, sheetsContentHash, sheetSafeTables,
    sanitizeBenefitTitle, extractPagePeriod,
    parseBundleSection, parsePurchaseBenefits,
    fixCategory,
    issuerOf,
    robotsAllowed,
    parseCardBenefits,
    parseSubscriptionCards,
    ruleCardItems,
    dropRuleCovered, keepRuleIds, hasBenefitValue, titleGrounding, fillValueFromTitle,
    applyVerifiedTargets, confirmTargets, verifyBenefit,
    fillPricesFromText, assessConfidence,
    isTeaserOnly, collapsedTierWarnings, maxValueWarnings, detailLinksFor,
    fixMaxOnlyOffers, isInfraError,
    parseProductCards, parseTabProducts, parseModelsFromText,
    extractTargetSections, parseTargetLines, targetSectionFor, matchTargetModels, annotateTargets, freshTargetFields, mergeSameKind,
    retypeCondition, normalizeEligibility,
    productsInText,
    benefitKey, dropSameBenefit, relintBenefit, verifyAndSettle, selfVerify, EXTRACT_VERSION, llmFailureAction, eventBlockItems, blockAmountSource, stripRuleCovered, coveredByBlocks,
    parseModelInfo, productFromCategory,
    lintBenefit,
    trimForLlm, pageFacts, evidenceStillPresent, estimateTokens, decideLlmNeed,
    checkConditionQuotes,
    normalizeProduct,
    LABELS, won, describeOffer, benefitView, compactExport, pageTitleOf,
    channelFromTitle, llmSchema, buildLlmRequest, parseLlmResponse, buildItem, SYSTEM_PROMPT, normalizeProvider, resolveModel, DEFAULT_MODELS,
    normalizeText, squash, contentHash, stableTextForHash, normalizeUrl, extractLinks, domainTrust,
    buildOcrRequest, parseOcrResponse, imagesHash,
    unwrapRender, prepareXhr, canonicalLine, detectEnded, isHomeUrl, classifyHealth, checkBlacklist, needsVision,
    parseKrwAmounts, parsePercents, dateAppearsIn, verifyEvidence, diffBenefit, decide,
    resolveProgramId, today,
  };
})();

if (typeof module !== "undefined" && module.exports) module.exports = LGB;
