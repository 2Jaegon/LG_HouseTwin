// 우리 집 추천 조합 카드 (apps/web/js/homecombos.js). 실행: node --test tests/web/*.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { combosHtml, mountHomeCombos } from "../../apps/web/js/homecombos.js";

const card = (over = {}) => ({
  id: "cand_1", type_ko: "균형형", layout_ko: "일자형", spec: {}, island: null, checks: ["천장 높이 확인"],
  apps: { fridges: [{ sku: "F1", recommended: true }], dishwasher: { sku: "D1" }, cooktop: null },
  walls: [{ wall_id: "w1", roles: ["tall", "sink", "dishwasher"] }],
  score: { total: 80, parts: { flow: 30, counter: 20, storage: 10, keep: null, design: 9 }, why: { keep: "설비 모름" } }, ...over,
});

test("가격은 카탈로그 값만 더하고 모르면 지어내지 않는다", () => {
  const all = combosHtml({ list: [card()] }, { priceOf: (s) => ({ F1: 1000000, D1: 500000 })[s] });
  assert.match(all, /1,500,000원/);
  const part = combosHtml({ list: [card()] }, { priceOf: (s) => ({ F1: 1000000 })[s] ?? null });
  assert.match(part, /가격 정보 없는 1개/);
  const none = combosHtml({ list: [card()] }, { priceOf: () => null });
  assert.match(none, /가격 정보 없음/);
  assert.doesNotMatch(none, /\d원/);
});

test("할인 시트 쿠폰이 있으면 쿠폰 적용 합계와 카드 최대 할인을 붙이고, 없으면 할인 정보 없음", () => {
  const B = { F1: { status: "적용", coupon_krw: 100000, price_after_coupon_krw: 900000, card_krw: 63000, max_benefit_price_krw: 837000 } };
  const meta = { checked_at: "2026-12-02 15:28:06 KST", notice: "결제 시점 안내가 우선", card: { monthly_cap_krw: 1000000, issuers: ["신한"], rate: 7 } };
  const h = combosHtml({ list: [card()] }, { priceOf: (s) => ({ F1: 1000000, D1: 500000 })[s], benefitOf: (s) => B[s] ?? null, benefitMeta: meta });
  assert.match(h, /1,500,000원/);
  assert.match(h, /쿠폰 적용 합계/);
  assert.match(h, /1,400,000원/);
  assert.match(h, /최대 63,000원 더/);
  assert.doesNotMatch(h, /할인은 확인 필요/);
  const plain = combosHtml({ list: [card()] }, { priceOf: (s) => ({ F1: 1000000, D1: 500000 })[s], benefitOf: () => null, benefitMeta: meta });
  assert.match(plain, /할인 정보 없음/);
});

test("계산 안 한 점수는 점수로 보이지 않는다 · 추천 제품 표시", () => {
  const h = combosHtml({ list: [card()] });
  assert.match(h, /구조 유지<\/b> 계산 안 함/);
  assert.match(h, /추천 제품/);
});

test("미리보기 중인 카드만 적용 버튼, 나머지는 미리보기 잠금", () => {
  const h = combosHtml({ list: [card(), card({ id: "cand_2" })], previewId: "cand_1" });
  assert.equal((h.match(/data-hc-apply/g) || []).length, 1);
  assert.match(h, /data-hc-preview disabled/);
});

test("빈 결과·처음 상태 안내", () => {
  assert.match(combosHtml({ list: [] }), /자동으로 만들 수 있는 조합이 없었어요/);
  assert.match(combosHtml({}), /추천 받기/);
});

test("뺀 것·더한 것과 이 집에서 뺀 레이아웃의 까닭을 보여 준다", () => {
  const h = combosHtml({ list: [card({ notes: ["벽이 짧아 식기세척기 자리는 뺐어요"] })], excluded: [{ layout_ko: "아일랜드", why: "통로가 모자라요" }] });
  assert.match(h, /식기세척기 자리는 뺐어요/);
  assert.match(h, /이 집에서 뺀 레이아웃 1개/);
  assert.match(h, /아일랜드<\/b> 통로가 모자라요/);
  assert.match(combosHtml({ list: [], excluded: [{ layout_ko: "반도형", why: "x" }] }), /반도형/);
});
test("레퍼런스 미리보기: 반영·바꾼 것·뺀 것과 출처(사진 확인 전)를 보여 준다", async () => {
  const { refsHtml } = await import("../../apps/web/js/homecombos.js");
  const h = refsHtml({ refs: [{ id: "ref_3", title: "코너 + 아일랜드" }], refPreview: { id: "ref_3", layout_ko: "일자형", fit: 0.3,
    report: { applied: ["색·재질: 도어 그레이"], changed: ["레이아웃: 아일랜드형 → 일자형"], excluded: ["아일랜드: 통로가 모자라요"] }, source: "요청서 설명", photo_checked: false } });
  assert.match(h, /반영한 것/); assert.match(h, /바꾼 것/); assert.match(h, /뺀 것/);
  assert.match(h, /아일랜드: 통로가 모자라요/);
  assert.match(h, /사진 확인 전/);
  assert.equal(refsHtml({ refs: [] }), "");
});

test("레퍼런스 미리보기의 최신 조건과 선택 영역을 실제 적용 요청까지 보존한다",async()=>{
  const {box,st,calls,applied}=homeHarness();
  await box.fire('[data-ref="ref_3"]');
  assert.equal(st.refPreview.conditions_revision,'latest-stamp');assert.equal(st.refPreview.zone_id,'selected-zone');
  await box.fire('[data-ref-apply]');
  assert.deepEqual(calls.find(c=>c.path.endsWith('/assembly/reference')).body,{reference_id:'ref_3',conditions_revision:'latest-stamp',zone_id:'selected-zone'});
  assert.equal(applied.length,1);assert.equal(st.refPreview,null);
});

test("레퍼런스 stale 적용과 일반 후보의 ok:false는 저장 성공 처리하지 않는다",async()=>{
  for(const ref of [true,false])for(const issue of [{code:'planning_stale',label:'조건이 바뀌었어요'},'설치 조건 재확인']){
    const {box,st,applied,toasts,restores}=homeHarness({applyIssue:issue});
    if(ref)await box.fire('[data-ref="ref_3"]');else await box.fire('[data-hc-preview]');
    await box.fire(ref?'[data-ref-apply]':'[data-hc-apply]');
    assert.equal(applied.length,0,'거절 응답은 applied 콜백에 전달하지 않는다');
    assert.deepEqual(toasts.at(-1),[typeof issue==='string'?issue:issue.label,true]);
    assert.equal(st.refPreview,null);assert.equal(st.previewId,null);assert.equal(restores.length,1);
    assert.equal(box.root.querySelector(ref?'[data-ref-apply]':'[data-hc-apply]'),null);
  }
});

test("레퍼런스와 일반 후보의 실패 미리보기는 객체 label과 문자열 문제를 모두 안내한다",async()=>{
  for(const ref of [true,false])for(const issue of [{code:'blocked',label:'후드를 설치할 수 없어요'},'현장 확인 필요']){
    const {box,st,applied,toasts,previews}=homeHarness({previewIssue:issue});
    await box.fire(ref?'[data-ref="ref_3"]':'[data-hc-preview]');
    assert.equal(applied.length,0);assert.equal(previews.length,0);assert.equal(st.refPreview,null);assert.equal(st.previewId,null);
    assert.deepEqual(toasts.at(-1),[typeof issue==='string'?issue:issue.label,true]);
  }
});

test("통합 후에도 추천 조합 생성은 선택한 모델과 중복 수량을 그대로 보낸다", async()=>{
  const skus=['F1','F1','D1'];
  const {box,calls,st}=homeHarness({skus});
  await box.fire('[data-hc-run]');
  assert.deepEqual(calls.find(c=>c.path.endsWith('/assembly/candidates')).body,{skus});
  assert.deepEqual(st.forSkus,skus);
});

test("가전 선택을 바꾼 뒤 늦게 도착한 일반 조합 미리보기는 표시하지 않는다",async()=>{
  const skus=['F1'];
  const {box,ctx,previews}=homeHarness({skus});
  let finish;
  ctx.api=()=>new Promise(resolve=>{finish=resolve;});
  const pending=box.fire('[data-hc-preview]');
  skus.push('D1');
  finish({ok:true,scene_state:{placements:[]}});
  await pending;
  assert.equal(previews.length,0);
});

function homeHarness({applyIssue,previewIssue,skus}={}){
  const box=new ComboBox(),calls=[],applied=[],toasts=[],restores=[],previews=[];
  const st={list:[card()],refs:[{id:'ref_3',title:'기본 주방'}],previewId:null,refPreview:null};
  if(skus)st.forSkus=[...skus];
  const ctx={pid:'p',preview:ss=>previews.push(ss),restore:()=>restores.push(true),applied:r=>applied.push(r),toast:(...args)=>toasts.push(args),api:async(path,opts)=>{
    calls.push({path,body:JSON.parse(opts.body)});
    if(path.endsWith('/assembly/candidates'))return {candidates:[card()],not_placed:[]};
    if(path.endsWith('/preview'))return previewIssue?{ok:false,issues:[previewIssue]}:{ok:true,conditions_revision:'latest-stamp',zone_id:'selected-zone',layout_ko:'일자형',fit:1,report:{applied:[],changed:[],excluded:[]},scene_state:{placements:[]}};
    return applyIssue?{ok:false,issues:[applyIssue]}:{ok:true,scene_state:{placements:[]}};
  }};
  if(skus)ctx.skus=()=>skus;
  mountHomeCombos(box,ctx,st);return{box,ctx,st,calls,applied,toasts,restores,previews};
}

class ComboBox {
  isConnected=true;root=null;
  querySelector(selector){return selector==='.hc'?this.root:null;}
  insertAdjacentHTML(_,html){this.setHtml(html);}
  setHtml(html){this.root=new ComboSurface(this,html);}
  async fire(selector){let el=this.root.querySelector(selector);if(!el?.handlers?.click)el=this.root.querySelectorAll('[data-hc]').map(card=>card.querySelector(selector)).find(el=>el?.handlers?.click)||el;assert.ok(el,selector);return el.handlers.click?.({target:el});}
}
class ComboSurface {
  constructor(box,html,dataset={}){this.box=box;this.html=html;this.dataset=dataset;this.cache=new Map();}
  set outerHTML(html){this.box.setHtml(html);}
  querySelector(selector){return this.querySelectorAll(selector)[0]||null;}
  querySelectorAll(selector){
    const attr=selector.slice(1,-1).split('=')[0],wanted=selector.match(/="([^"]+)"/)?.[1];
    const tags=selector==='[data-hc]'?[...this.html.matchAll(/<article\b[^>]*data-hc="[^"]*"[^>]*>[\s\S]*?<\/article>/g)]:[...this.html.matchAll(/<button\b[^>]*>/g)];
    return tags.filter(m=>new RegExp('(?:^|\\s)'+attr+'(?:="([^"]*)")?(?=\\s|>)').test(m[0])).map(m=>{
      const value=m[0].match(new RegExp(attr+'="([^"]*)"'))?.[1];if(wanted!==undefined&&value!==wanted)return null;
      const key=m.index;if(!this.cache.has(key)){
        const dataset={};for(const a of m[0].matchAll(/data-([\w-]+)="([^"]*)"/g))dataset[a[1].replace(/-([a-z])/g,(_,c)=>c.toUpperCase())]=a[2];
        const el=selector==='[data-hc]'?new ComboSurface(this.box,m[0],dataset):{dataset,handlers:{},addEventListener(type,fn){this.handlers[type]=fn;}};
        this.cache.set(key,el);
      }return this.cache.get(key);
    }).filter(Boolean);
  }
}
test("고른 가전으로 만든 조합인지, 추천 제품으로 채운 조합인지 알려 주고 못 넣은 가전은 까닭과 같이", async () => {
  const chosen = combosHtml({ list: [card({ apps: { fridges: [{ sku: "F1", recommended: false }], dishwasher: null, cooktop: { sku: "C9", recommended: false } } })],
    forSkus: ["F1", "C9", "X1"], notPlaced: [{ sku: "X1", why: "빌트인 배치안에서 아직 다루지 않는 종류예요" }] }, { nameOf: (s) => ({ X1: "세탁기 X1" })[s] || s });
  assert.match(chosen, /고른 가전으로 만든 조합/);
  assert.doesNotMatch(chosen, /추천 제품/);
  assert.match(chosen, /세탁기 X1<\/b> 빌트인 배치안에서 아직 다루지 않는 종류예요/);
  const dflt = combosHtml({ list: [card()], forSkus: [] });
  assert.match(dflt, /고른 가전이 없어 추천 제품으로 채웠어요/);
});

test("요청 본문: 고른 가전이 있으면 skus, 미리보기·적용은 카드에 쓴 가전 그대로", async () => {
  const { candsBody, pickBody, sameSkus } = await import("../../apps/web/js/homecombos.js");
  assert.deepEqual(JSON.parse(candsBody(["F1", "C9"])), { skus: ["F1", "C9"] });
  assert.deepEqual(JSON.parse(candsBody([])), {});
  const c = card();
  assert.deepEqual(JSON.parse(pickBody(c)), { spec: c.spec, apps: c.apps });
  assert.ok(sameSkus(["A", "B"], ["A", "B"]));
  assert.ok(!sameSkus(["A", "B"], ["A"]));
  assert.ok(!sameSkus(undefined, ["A"]));
});
