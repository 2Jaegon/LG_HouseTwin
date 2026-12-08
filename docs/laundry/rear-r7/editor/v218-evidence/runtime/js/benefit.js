// 할인 표시. 제품별 쿠폰은 서버가 계산해 /api/catalog 각 제품의 benefit으로 주고 (services/recommender/recommender/discounts.py),
// 여러 제품을 같이 살 때(단짝 번들가·결제 수단별 할인·조건부 혜택)는 /api/catalog/benefits의 시트 값으로 여기서 계산한다.
// - 합계에는 확정 할인(쿠폰, 두 제품을 같이 놓았을 때 쿠폰가보다 싼 단짝 번들가)만 넣는다.
// - 카드·간편결제 할인은 결제 수단·최소 결제·한도가 있어 합계에 넣지 않고 '○○로 결제 시 최대 ○○원 더'로 따로 보여 준다.
//   금액 = 결제 금액 × 할인율, 100원 미만 버림 (시트 카드할인액과 같은 식).
// - 다품목 캐시백·회원·이벤트처럼 금액을 정할 수 없는 혜택은 목록으로만 보여 준다.
// core.js는 문서(document)를 바로 읽어 node 테스트에서 못 불러온다: 같은 규칙의 esc를 여기 둔다
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const won = (v) => `${Math.round(v).toLocaleString("ko-KR")}원`;
const ORDER = ["신한", "현대", "KB국민", "롯데", "우리", "카카오페이", "토스페이"]; // 고르기 목록 순서
const AFFILIATE = "제휴카드";

/** 판매가가 바뀌어 할인을 넣지 못한 제품 (이유는 b.reason) */
export const needsCheck = (b) => b?.status === "확인 필요";

/** 결제 수단 고르기 상태 (신청 창에서 바꾸면 오른쪽 합계·추천 조합 카드도 같은 기준) */
export const payPref = { method: "auto", affiliate: false };

/** 제품 가격 한 줄. b: 서버 benefit (없으면 null) */
export function priceTagHtml(price, b) {
  if (typeof price !== "number") return "";
  if (b?.status === "적용" && b.coupon_krw > 0) {
    return `<span class="bn-was"><s>${won(price)}</s></span> <span class="bn-now">${won(b.price_after_coupon_krw)}</span> <small class="bn-tag">쿠폰 -${won(b.coupon_krw)}</small>`
      + (b.card_krw > 0 ? `<small class="bn-card">카드 결제 시 최대 ${won(b.max_benefit_price_krw)}</small>` : "");
  }
  if (b?.status === "적용" && b.card_krw > 0) return `<span class="bn-now">${won(price)}</span> <small class="bn-card">카드 결제 시 최대 ${won(b.max_benefit_price_krw)}</small>`;
  if (b?.status === "확인 필요") return `<span class="bn-now">${won(price)}</span> <small class="bn-check" title="${esc(b.reason)}">할인 확인 필요</small>`;
  return `<span class="bn-now">${won(price)}</span>`;
}

const issuer = (n) => (String(n || "").endsWith("카드") ? String(n).slice(0, -2) : String(n || ""));

/** 한 제품의 결제 수단별 할인 행. 시트에 결제혜택 표가 없으면 카드 결제일 할인 규칙(대상 카드사·할인율·월 한도)으로 */
function payRows(meta, line) {
  const rows = meta?.payments?.[line.sku];
  if (rows?.length) return rows;
  const card = meta?.card;
  if (!(line.b?.status === "적용" && line.b.card_krw > 0) || !card?.rate) return [];
  return (card.issuers || []).map((i) => ({ method: issuer(i), kind: "결제일 할인", rate: card.rate, cap_krw: card.monthly_cap_krw ?? null, min_krw: null }));
}

/** 같이 놓은 제품에서 단짝 번들 짝 찾기: 시트 판매가가 지금 판매가와 같고 쿠폰가보다 쌀 때만, 아끼는 금액이 큰 짝부터 */
function pickBundles(lines, due, meta) {
  const free = new Set(lines.map((_, i) => i));
  const cands = [];
  for (const x of meta?.bundles || []) {
    for (const i of free) for (const j of free) {
      if (i === j || lines[i].sku !== x.a || lines[j].sku !== x.b) continue;
      if (x.a_bundle_krw + x.a_discount_krw !== lines[i].price || x.b_bundle_krw + x.b_discount_krw !== lines[j].price) continue;
      const save = due[i] + due[j] - x.a_bundle_krw - x.b_bundle_krw;
      if (save > 0) cands.push({ i, j, save, x });
    }
  }
  const pairs = [];
  for (const c of cands.sort((p, q) => q.save - p.save)) {
    if (!free.has(c.i) || !free.has(c.j)) continue;
    free.delete(c.i); free.delete(c.j);
    due[c.i] = c.x.a_bundle_krw; due[c.j] = c.x.b_bundle_krw;
    pairs.push({ a: c.x.a, b: c.x.b, save: c.save, source_url: c.x.source_url, i: c.i, j: c.j });
  }
  return pairs;
}

/** 결제 수단 하나로 낼 때 할인 (합계와 별도) */
function payWith(method, lines, due, rowsOf) {
  let base = 0, amount = 0, min = 0, cap = null, missing = 0, kind = null;
  lines.forEach((l, i) => {
    if (typeof l.price !== "number") return;
    const r = rowsOf[i].find((q) => q.method === method);
    if (!r) { missing += 1; return; }
    kind = r.kind;
    base += due[i];
    amount += Math.floor((due[i] * r.rate) / 100 / 100) * 100;
    min = Math.max(min, r.min_krw || 0);
    if (typeof r.cap_krw === "number") cap = cap == null ? r.cap_krw : Math.min(cap, r.cap_krw);
  });
  if (base && base < min) return { method, kind, amount: 0, short: min - base, capped: false, missing };
  const capped = cap != null && amount > cap;
  return { method, kind, amount: capped ? cap : amount, short: 0, capped, missing };
}

/**
 * 여러 제품 합계. lines: [{sku, price, b, cat}], meta: /api/catalog/benefits, pref: {method: "auto"|수단 이름, affiliate}
 * 돌려주는 값: list(판매가 합) · coupon · bundle · after(확정 할인 뒤 합계) · pairs · check · unknown
 *            · pay(고른 결제 수단 할인) · methods(고를 수 있는 수단) · multi(다품목 혜택) · others(확인 필요 혜택)
 */
export function cartOf(lines, meta, pref = {}) {
  const affiliate = !!pref.affiliate;
  const t = { list: 0, coupon: 0, bundle: 0, check: 0, unknown: 0 };
  const due = lines.map((l) => {
    if (typeof l.price !== "number") { t.unknown += 1; return 0; }
    t.list += l.price;
    if (needsCheck(l.b)) t.check += 1;
    return l.b?.status === "적용" ? l.price - (l.b.coupon_krw || 0) : l.price;
  });
  const pairs = pickBundles(lines, due, meta);
  const paired = new Set(pairs.flatMap((p) => [p.i, p.j]));
  lines.forEach((l, i) => {
    if (typeof l.price !== "number") return;
    if (paired.has(i)) t.bundle += l.price - due[i];
    else if (l.b?.status === "적용") t.coupon += l.b.coupon_krw || 0;
  });
  t.after = t.list - t.coupon - t.bundle;
  t.pairs = pairs.map(({ a, b, save, source_url }) => ({ a, b, save, source_url }));

  const rowsOf = lines.map((l) => (typeof l.price === "number" ? payRows(meta, l) : []))
    .map((rs) => rs.filter((r) => affiliate || r.kind !== AFFILIATE));
  const seen = [...new Set(rowsOf.flat().map((r) => r.method))];
  t.methods = [...ORDER.filter((m) => seen.includes(m)), ...seen.filter((m) => !ORDER.includes(m))];
  const want = t.methods.includes(pref.method) ? pref.method : "auto"; // 고른 수단을 이 제품들로 못 쓰면(제휴카드를 껐을 때 등) 자동
  if (want !== "auto") t.pay = { ...payWith(want, lines, due, rowsOf), auto: false };
  else {
    const all = t.methods.map((m) => payWith(m, lines, due, rowsOf));
    const best = all.reduce((a, b) => (b.amount > a.amount ? b : a), all[0] || { method: null, amount: 0, short: 0, capped: false, missing: 0 });
    t.pay = { ...best, auto: true };
  }

  const cats = new Set(lines.filter((l) => typeof l.price === "number").map((l) => l.cat).filter(Boolean));
  const hits = (o) => !o.cats?.length || o.cats.some((c) => cats.has(c));
  t.multi = cats.size >= 2 ? (meta?.offers || []).filter((o) => o.kind === "다품목" && hits(o)).sort((a, b) => (b.max_krw || 0) - (a.max_krw || 0)) : [];
  t.others = lines.length ? (meta?.offers || []).filter((o) => o.kind !== "다품목" && hits(o)) : [];
  return t;
}

const when = (s) => { const m = /^\d{4}-(\d{2})-(\d{2}) (\d{2}:\d{2})/.exec(s || ""); return m ? `${+m[1]}/${+m[2]} ${m[3]} 기준` : ""; };
const link = (u) => (/^https:\/\//.test(u || "") ? ` <a href="${esc(u)}" target="_blank" rel="noopener noreferrer">출처</a>` : "");
// 조건은 첫 줄만 짧게 (전체는 마우스를 올리면). 길게 늘어놓으면 신청 창이 글자로 덮인다
const short = (c) => { const f = String(c || "").split(" / ")[0].trim(); return f.length > 42 ? `${f.slice(0, 41)}…` : f; };
const offerLi = (o) => `<li title="${esc(o.condition)}"><b>${esc(o.title)}</b>${link(o.source_url)}<small class="bn-cond">${[o.max_krw ? `최대 ${won(o.max_krw)}` : "", o.end && o.end !== "상시" ? `~${esc(o.end.slice(5).replace("-", "/"))}` : "", esc(short(o.condition))].filter(Boolean).join(" · ")}</small></li>`;

// '신한으로', '카카오페이로': 받침이 있으면(ㄹ 받침 빼고) '으로'
const ro = (w) => { const c = w.charCodeAt(w.length - 1) - 0xac00; return c >= 0 && c < 11172 && c % 28 && c % 28 !== 8 ? "으로" : "로"; };

function payLine(p) {
  if (!p?.method) return "";
  const who = `${esc(p.method)}${ro(p.method)} 결제 시`;
  if (p.short) return `<span class="bn-row bn-card"><span>${who}</span><small>${won(p.short)} 더 결제하면 ${esc(p.kind || "할인")} 받을 수 있어요</small></span>`;
  if (!p.amount) return `<span class="bn-row bn-card"><span>${who}</span><small>이 결제 수단 할인 정보가 없어요</small></span>`;
  const notes = [p.auto ? "할인이 가장 큰 결제 수단" : "", p.capped ? "한도까지" : "", p.missing ? `${p.missing}개는 이 수단 할인 정보 없음` : ""].filter(Boolean).join(" · ");
  return `<span class="bn-row bn-card"><span>${who}</span><b>최대 ${won(p.amount)} 더</b>${notes ? ` <small>${notes}</small>` : ""}</span>`;
}

/** 합계 아래 붙는 할인 줄. full이면 신청 창용(결제 수단 고르기·제휴카드·다품목 안내·확인 필요 목록). 보여 줄 게 없으면 빈 문자열 */
export function cartHtml(t, meta, { full = false } = {}) {
  const any = t.coupon || t.bundle || t.check || t.pay?.method || (full && (t.multi.length || t.others.length));
  if (!any) return "";
  const rows = [];
  if (t.coupon || t.bundle) {
    const parts = [t.coupon ? `쿠폰 -${won(t.coupon)}` : "", t.bundle ? `단짝 번들 -${won(t.bundle)}` : ""].filter(Boolean).join(" · ");
    rows.push(`<span class="bn-row"><span>${t.bundle ? "쿠폰·번들 적용 합계" : "쿠폰 적용 합계"}</span><b>${won(t.after)}</b> <small>${parts}</small></span>`);
  }
  if (full && t.methods.length) {
    const opts = [`<option value="auto"${t.pay.auto ? " selected" : ""}>할인 큰 수단 자동</option>`,
      ...t.methods.map((m) => `<option value="${esc(m)}"${!t.pay.auto && t.pay.method === m ? " selected" : ""}>${esc(m)}</option>`)].join("");
    rows.push(`<span class="bn-pay"><label>결제 수단 <select data-bn-method>${opts}</select></label>
      <label class="bn-aff"><input type="checkbox" data-bn-aff${payPref.affiliate ? " checked" : ""}> 제휴카드 특가 포함</label></span>`);
  }
  rows.push(payLine(t.pay));
  if (t.check) rows.push(`<span class="bn-row bn-check"><small>${t.check}개는 판매가가 바뀌어 할인 확인 필요</small></span>`);
  if (full && t.pairs.length) rows.push(`<span class="bn-note">단짝 번들가는 두 제품을 한 번에 살 때 LGE.COM이 보여 주는 값이에요. 쿠폰 대신 적용돼요.${link(t.pairs[0].source_url)}</span>`);
  // 다품목은 큰 것 3개만 위에, 나머지는 확인 필요 목록으로
  const top = t.multi.slice(0, 3), rest = [...t.multi.slice(3), ...t.others];
  if (full && top.length) rows.push(`<span class="bn-multi"><b>여러 제품을 같이 사면 받을 수 있는 혜택</b><small>조건에 따라 금액이 달라 합계에는 넣지 않았어요</small>${t.pay?.kind === "간편결제" && top.some((o) => /간편\s?결제/.test(o.condition || "")) ? `<small class="bn-warn">간편결제로 내면 다품목 캐시백은 빠질 수 있어요</small>` : ""}<ul>${top.map(offerLi).join("")}</ul></span>`);
  if (full && rest.length) rows.push(`<details class="bn-others"><summary>확인 필요 혜택 ${rest.length}개</summary><ul>${rest.map(offerLi).join("")}</ul></details>`);
  rows.push(`<span class="bn-note">${esc(when(meta?.checked_at))}${meta?.notice ? ` · ${esc(meta.notice)}` : ""}</span>`);
  return `<span class="bn-total">${rows.join("")}</span>`; // <p> 안에도 들어가도록 span (details는 신청 창에서만)
}
