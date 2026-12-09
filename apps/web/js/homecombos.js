// 우리 집 추천 조합 (docs/builtin-layout/PLAN.md Phase 4): 주방 탭 맨 위. 하우니·AI 없이 서버 규칙 엔진이 만든 조합 카드.
// 카드 → 미리보기(저장 안 함, 지금 설계는 그대로) → 적용(그 조합이 쓰는 벽 세트만 바꾸고 독립 설계안으로 저장).
// 가격은 카탈로그에 있는 값만 더한다. 없으면 금액을 지어내지 않고 '가격 정보 없음'. 할인은 서버가 준 할인 시트 값만 (benefit.js).
import { cartHtml, cartOf, payPref } from "./benefit.js";
import { referenceGalleryHtml, referenceResultHtml, referenceSelection, wireReferenceGallery } from "./referencegallery.js";
import { capturePanelState, restorePanelState } from "./panelstate.js";
// core.js는 문서(document)를 바로 읽어 node 테스트에서 못 불러온다: 같은 규칙의 esc를 여기 둔다
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const ROLE_KO = { tall: "냉장고장", sink: "싱크", dishwasher: "식기세척기", cooktop: "인덕션" };
const PART_KO = { flow: "동선", counter: "작업대", storage: "수납", keep: "구조 유지", design: "일체감" };
const won = (v) => `${Math.round(v).toLocaleString("ko-KR")}원`;
const issueMessage = (r, fallback) => {
  const issue = (r?.issues || [])[0];
  return typeof issue === "string" ? issue : issue?.label || fallback;
};

/** 조합 요청 본문: 고객이 고른 가전이 있으면 그 모델로 (서버가 종류를 나누고 못 넣는 것은 not_placed로) */
export const candsBody = (skus) => JSON.stringify(skus && skus.length ? { skus: [...skus] } : {});
/** 미리보기·적용 본문: 카드에 보여 준 가전 그대로 (안 보내면 서버가 기본 추천 모델로 채운다) */
export const pickBody = (c) => JSON.stringify({ spec: c.spec, apps: c.apps });
export const sameSkus = (a, b) => JSON.stringify(a || []) === JSON.stringify(b || []);

/** 서버 결과 → 카드 HTML (순수 함수, 테스트용). st: {list, busy, previewId, note, error} */
export function combosHtml(st, { nameOf = (s) => s, priceOf = () => null, benefitOf = () => null, benefitMeta = null } = {}) {
  const head = `<div class="hc-head"><h3>우리 집 추천 조합</h3><button class="ghost small" data-hc-run ${st.busy ? "disabled" : ""}>${st.list ? "다시 만들기" : "추천 받기"}</button></div>`;
  const ex = (st.excluded || []).length ? `<details class="hc-ex"><summary>이 집에서 뺀 레이아웃 ${st.excluded.length}개</summary><ul>${st.excluded.map((x) => `<li><b>${esc(x.layout_ko)}</b> ${esc(x.why)}</li>`).join("")}</ul></details>` : "";
  if (st.busy) return `<section class="dsec hc">${head}<p class="hint-sm">이 집 벽·창·문에 맞는 조합을 만들고 있어요…</p>${refsHtml(st)}</section>`;
  if (st.error) return `<section class="dsec hc">${head}<p class="hint-sm">${esc(st.error)}</p>${refsHtml(st)}</section>`;
  if (!st.list) return `<section class="dsec hc">${head}<p class="hint-sm">빈 공간에서 하나씩 놓지 않아도 돼요. 이 집 구조에 맞춘 빌트인 조합을 바로 보여 드려요.</p>${refsHtml(st)}</section>`;
  if (!st.list.length) return `<section class="dsec hc">${head}<p class="hint-sm">${esc(st.note || "이 집에서는 자동으로 만들 수 있는 조합이 없었어요. 벽 길이를 실측하거나 벽면 맞춤가구로 직접 만들어 주세요.")}</p>${ex}${refsHtml(st)}</section>`;
  const left = (st.notPlaced || []).length ? `<div class="hc-left"><b>조합에 넣지 못한 가전</b><ul>${st.notPlaced.map((x) => `<li><b>${esc(nameOf(x.sku))}</b> ${esc(x.why)}</li>`).join("")}</ul></div>` : "";
  const basis = `<p class="hint-sm">${(st.forSkus || []).length ? `고른 가전으로 만든 조합이에요` : "고른 가전이 없어 추천 제품으로 채웠어요. 벽면 맞춤가구에서 가전을 고르면 그 모델로 다시 만들어요"}</p>${left}`;
  const cards = st.list.map((c) => {
    const apps = [...(c.apps.fridges || []), c.apps.dishwasher, c.apps.cooktop].filter((a) => a && a.sku);
    const prices = apps.map((a) => priceOf(a.sku));
    const known = prices.filter((v) => v != null);
    const price = !apps.length ? "" : known.length === apps.length ? won(known.reduce((s, v) => s + v, 0)) : known.length ? `${won(known.reduce((s, v) => s + v, 0))} + 가격 정보 없는 ${apps.length - known.length}개` : "가격 정보 없음";
    const walls = c.walls.map((w, i) => `벽 ${i + 1}: ${w.roles.map((r) => ROLE_KO[r]).join("·") || "수납"}`).join(" / ") + (c.island ? " / 아일랜드" : "");
    const why = Object.entries(c.score.parts).map(([k, v]) => `<li><b>${PART_KO[k]}</b> ${v == null ? "계산 안 함" : `${v}점`} <small>${esc(c.score.why[k] || "")}</small></li>`).join("");
    const on = st.previewId === c.id;
    return `<article class="hc-card${on ? " on" : ""}" data-hc="${esc(c.id)}">
      <header><span class="hc-type">${esc(c.type_ko)}</span><b>${esc(c.layout_ko)}</b><span class="hc-score">${c.score.total == null ? "" : `${c.score.total}점`}</span></header>
      <p class="hc-row">${esc(walls)}</p>
      ${(c.notes || []).map((n) => `<p class="hc-row hc-note">${esc(n)}</p>`).join("")}
      <ul class="hc-apps">${apps.map((a) => `<li>${esc(nameOf(a.sku))}${a.recommended ? ` <span class="re-badge">추천 제품</span>` : ""}</li>`).join("")}</ul>
      <p class="hc-row">예상 가전 금액: ${esc(price)}${known.length ? ` <small>(판매가 기준)</small>` : ""}</p>
      ${known.length ? cartHtml(cartOf(apps.map((a) => ({ sku: a.sku, price: priceOf(a.sku), b: benefitOf(a.sku) })), benefitMeta, payPref), benefitMeta) || `<p class="hint-sm">이 조합 가전은 할인 정보 없음</p>` : ""}
      <details><summary>추천 이유 · 확인할 것 ${c.checks.length}개</summary><ul class="hc-why">${why}</ul>
        ${c.checks.length ? `<ul class="hc-checks">${c.checks.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}</details>
      <div class="re-acts">${on ? `<button class="primary small" data-hc-apply>이 조합 적용</button><button class="ghost small" data-hc-cancel>미리보기 끄기</button>`
        : `<button class="ghost small" data-hc-preview ${st.previewId || st.refPreview ? "disabled" : ""}>3D로 미리보기</button>`}</div></article>`;
  }).join("");
  return `<section class="dsec hc">${head}${basis}${st.note ? `<p class="hint-sm">${esc(st.note)}</p>` : ""}<div class="hc-list">${cards}</div>${ex}${refsHtml(st)}</section>`;
}

/** 레퍼런스로 만들기: 기본 레퍼런스(미리 분석한 JSON)를 이 집 구조에 맞게 바꾼 결과 + 반영·변경·제외와 까닭 */
export function refsHtml(st) {
  if (Array.isArray(st.refs) && !st.refs.length && !st.referenceError && !st.referencesLoading) return "";
  const gallery = referenceGalleryHtml({...st,references:st.refs,reference_id:st.reference_id || st.refPreview?.id},{context:"home"});
  const p = st.refPreview;
  const report = !p ? "" : `<div class="hc-card on"><header><span class="hc-type">사진 스타일</span><b>${esc(p.layout_ko || "공간에 맞춘 배치안")}</b></header>${referenceResultHtml(p.reference_result || p.report)}${p.source ? `<p class="hint-sm">분석 출처: ${esc(p.source)}${p.photo_checked ? "" : " (사진 확인 전)"}</p>` : ""}<div class="re-acts"><button class="primary small" data-ref-apply${st.referenceApplying ? " disabled" : ""}>이 레퍼런스로 적용</button><button class="ghost small" data-ref-cancel${st.referenceApplying ? " disabled" : ""}>미리보기 끄기</button></div></div>`;
  return `<div class="hc-refs">${gallery}${st.refBusy ? '<p class="hint-sm">사진 스타일을 이 집에 맞추는 중…</p><button class="ghost small" data-ref-cancel>사진 미리보기 취소</button>' : ""}${report}</div>`;
}

/** 주방 탭에 붙인다. referenceContext()는 현재 고른 가전·영역·유지 조건을 제공한다. */
export function mountHomeCombos(box, ctx, st) {
  const panelMemory={};
  const currentContext = () => ({...(ctx.referenceContext?.() || {}), ...(ctx.skus ? {skus:[...(ctx.skus() || [])]} : {})});
  const fingerprint = () => JSON.stringify(currentContext());
  const advance = () => st.choiceSeq = (st.choiceSeq || 0) + 1;
  const restore = () => { if (st.previewId || st.refPreview) ctx.restore(); st.previewId=null; st.refPreview=null; };
  const draw = () => {
    const panelState=capturePanelState(box,panelMemory),old=box.querySelector(".hc");
    const html=combosHtml(st,ctx);
    if(old)old.outerHTML=html;else box.insertAdjacentHTML("afterbegin",html);
    wire();
    restorePanelState(box,panelState);
  };
  const loadReferences = async(force=false) => {
    if(st.referencesLoading || !force && Array.isArray(st.refs))return;
    st.referencesLoading=true;st.referenceError=null;
    try{const r=await ctx.api("/api/references");st.refs=Array.isArray(r.references)?r.references:[];}
    catch(e){st.referenceError=e.message || "사진 목록을 읽지 못했어요";}
    finally{st.referencesLoading=false;if(box.isConnected)draw();}
  };
  const run = async() => {
    const seq=advance(),skus=[...(currentContext().skus || [])],context=fingerprint();st.busy=true;st.error=null;draw();
    try{const r=await ctx.api(`/api/projects/${ctx.pid}/assembly/candidates`,{method:"POST",body:candsBody(skus)});if(st.choiceSeq!==seq||context!==fingerprint())return;st.list=r.candidates;st.note=r.note;st.excluded=r.excluded||[];st.forSkus=skus;st.notPlaced=r.not_placed||[];}
    catch(e){if(st.choiceSeq===seq)st.error=e.message || "조합을 만들지 못했어요";}
    finally{if(st.choiceSeq===seq){st.busy=false;draw();}}
  };
  const selectReference = async id => {
    if(st.referenceApplying)return;
    const seq=advance();restore();st.reference_id=id;st.refBusy=!!id;st.busy=false;st.error=null;
    if(!id){draw();return;}
    const selection=referenceSelection(currentContext()), context=fingerprint();
    const request={reference_id:id,...selection};draw();
    try{
      const r=await ctx.api(`/api/projects/${ctx.pid}/assembly/reference/preview`,{method:"POST",body:JSON.stringify(request)});
      if(st.choiceSeq!==seq || context!==fingerprint())return;
      if(!r.ok){ctx.toast(issueMessage(r,"이 사진 스타일은 이 집에 적용할 수 없어요"),true);return;}
      const ref=(st.refs||[]).find(x=>(x.id||x.reference_id)===id)||{};
      st.refPreview={id,request,context,conditions_revision:r.conditions_revision,reference_revision:r.reference_revision,zone_id:r.zone_id,spec:r.spec,apps:r.apps,reference_result:r.reference_result,report:r.report,layout_ko:r.layout_ko,source:ref.source,photo_checked:ref.photo_checked};
      ctx.preview(r.scene_state);
    }catch(e){if(st.choiceSeq===seq)ctx.toast(e.message,true);}
    finally{if(st.choiceSeq===seq){st.refBusy=false;draw();}}
  };
  const cancel = () => { if(st.referenceApplying)return;advance();restore();st.reference_id=null;st.refBusy=false;draw(); };
  const wire = () => {
    const el=box.querySelector(".hc");if(!el)return;
    wireReferenceGallery(el,{select:selectReference,imageFailed:id=>{st.referenceImageFailures||=[];if(!st.referenceImageFailures.includes(id))st.referenceImageFailures.push(id);},retry:()=>loadReferences(true)});
    el.querySelectorAll("[data-ref-cancel]").forEach(b=>b.addEventListener("click",cancel));
    el.querySelector("[data-ref-apply]")?.addEventListener("click",async()=>{
      const p=st.refPreview;if(!p||st.referenceApplying)return;
      if(p.context!==fingerprint()){cancel();ctx.toast("가전이나 영역이 바뀌었어요. 사진 스타일을 다시 미리 봐 주세요",true);return;}
      st.referenceApplying=true;draw();
      try{
        const r=await ctx.api(`/api/projects/${ctx.pid}/assembly/reference`,{method:"POST",body:JSON.stringify({...p.request,conditions_revision:p.conditions_revision,reference_revision:p.reference_revision,...(p.zone_id?{zone_id:p.zone_id}:{})})});
        if(r.ok===false){restore();ctx.toast(issueMessage(r,"조건이 바뀌었어요. 레퍼런스를 다시 미리 봐 주세요"),true);return;}
        st.refPreview=null;await ctx.applied(r);ctx.toast("사진 스타일을 이 집에 맞춰 적용했어요. 반영·변경·생략 내용은 설계안에서 확인할 수 있어요");
      }catch(e){ctx.toast(e.message,true);}
      finally{st.referenceApplying=false;if(box.isConnected)draw();}
    });
    el.querySelector("[data-hc-run]")?.addEventListener("click",()=>{restore();st.reference_id=null;run();});
    el.querySelectorAll("[data-hc]").forEach(card=>{
      const c=st.list.find(x=>x.id===card.dataset.hc);
      card.querySelector("[data-hc-preview]")?.addEventListener("click",async()=>{
        const seq=advance(),context=fingerprint();
        try{
          const r=await ctx.api(`/api/projects/${ctx.pid}/assembly/candidates/preview`,{method:"POST",body:JSON.stringify({spec:c.spec,apps:c.apps})});
          if(seq!==st.choiceSeq||context!==fingerprint())return;
          if(!r.ok){ctx.toast(issueMessage(r,"이 조합은 지금 미리 볼 수 없어요"),true);return;}
          st.previewId=c.id;ctx.preview(r.scene_state);draw();
        }catch(e){if(seq===st.choiceSeq)ctx.toast(e.message,true);}
      });
      card.querySelector("[data-hc-cancel]")?.addEventListener("click",cancel);
      card.querySelector("[data-hc-apply]")?.addEventListener("click",async()=>{
        if(st.referenceApplying)return;st.referenceApplying=true;draw();
        try{
          const r=await ctx.api(`/api/projects/${ctx.pid}/assembly/candidates/apply`,{method:"POST",body:JSON.stringify({spec:c.spec,apps:c.apps})});
          if(r.ok===false){restore();ctx.toast(issueMessage(r,"조건이 바뀌었어요. 조합을 다시 미리 봐 주세요"),true);return;}
          st.previewId=null;await ctx.applied(r);ctx.toast(`${c.type_ko} ${c.layout_ko} 조합을 적용했어요. 벽면 맞춤가구에서 장·가전을 고칠 수 있어요`);
        }catch(e){ctx.toast(e.message,true);}
        finally{st.referenceApplying=false;if(box.isConnected)draw();}
      });
    });
  };
  if(ctx.skus&&(st.list||st.error)&&!sameSkus(ctx.skus()||[],st.forSkus)){
    if(st.previewId)restore();
    st.list=null;st.error=null;st.previewId=null;st.notPlaced=[];
  }
  draw();loadReferences();
  if(!st.list&&!st.busy&&!st.error&&st.auto)run();
}
