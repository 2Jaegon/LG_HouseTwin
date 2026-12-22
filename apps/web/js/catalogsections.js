// 보기만 분류한다. 상품·설계 선택·실제 배치 데이터는 이곳에서 바꾸지 않는다.
export const LIBRARY_TABS=[['cart','담은 것'],['mine','내 짐'],['all','전체'],['lg','LG 가전'],['furniture','가구'],['builtin','빌트인'],['decor','소품'],['finish','벽지·바닥']];
export const BUILTIN_GROUPS=[['cabinets','가전 맞춤장'],['furniture','빌트인 가구'],['appliances','빌트인 가전']];
export const FURNITURE_GROUPS=[['all','전체 가구'],['furniture','일반 가구'],['storage','수납·선반']];
// '담은 것'·'내 짐'은 탭 줄이 아니라 하우니 입구 옆 단추 (일곱 개는 PC 왼쪽 판 한 줄에 안 들어간다)
export const libraryTabsHtml=()=>LIBRARY_TABS.filter(([id])=>!['cart','mine'].includes(id)).map(([id,label])=>`<button role="tab" data-tab="${id}">${label}</button>`).join('');

// 카테고리와 가전 선택 수량에 관계없이 같은 하우니 초안으로 들어간다.
export const catalogDesignEntryHtml=()=>`<button type="button" class="run-cta" data-hd-open disabled><svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 20h18M4 20V11h7v9M13 20V4h7v16M4 15h7M16 9v2M7 13v1"/></svg><span><b>하우니와 설계하기</b></span></button><button type="button" class="cart-cta" data-tab="cart" aria-selected="false">담은 것</button><button type="button" class="cart-cta" data-tab="mine" aria-selected="false" title="내 짐: 스캔에서 찾은 가구·가전, 보유 가전, 치수로 만든 모의 가전을 모아 다른 집에도 놓아요">내 짐</button>`;

// 같은 노드를 옮겨 카드의 이벤트·선택을 보존한다. 로딩 순서는 표시 순서가 아니다.
export function arrangeCatalogSections(tab,{body,side,products,decor,lighting,curtain},ready=true){
  if(!body||!side||!products||!decor||!lighting||!curtain)return;
  side.hidden=products.hidden=tab==='all'&&!ready;
  if(tab==='all'){
    body.insertBefore(products,side);
    side.insertBefore(decor,lighting);
  }else{
    body.append(products);
    side.insertBefore(lighting,decor);
    side.insertBefore(curtain,decor);
  }
}

export function libraryLocation(saved={}){
  const legacy=saved.libTab;
  return {tab:legacy==='storage'?'furniture':legacy==='kitchen'?'builtin':LIBRARY_TABS.some(([id])=>id===legacy)?legacy:'lg',
    furnitureGroup:legacy==='storage'?'storage':FURNITURE_GROUPS.some(([id])=>id===saved.furnitureGroup)?saved.furnitureGroup:'all',
    builtinGroup:BUILTIN_GROUPS.some(([id])=>id===saved.builtinGroup)?saved.builtinGroup:'cabinets'};
}

// 등록된 설치 방식만 분류하며 실제 설치 판정은 기존 서버가 별도로 한다.
export function isVerifiedBuiltin(p){
  if(!p?.sku||p.demo_only||p.install_type!=='built_in'||!p.source_checked_at||!p.source_url)return false;
  try{const url=new URL(p.source_url),h=url.hostname;return ['https:','http:'].includes(url.protocol)&&(h==='lge.co.kr'||h.endsWith('.lge.co.kr')||h==='lge.com'||h.endsWith('.lge.com'));}
  catch{return false;}
}
export function cabinetSection(k){
  if(['fridge','dishwasher','oven_tall','cooktop_base','hood_cab','appliance_tall'].includes(k.kind))return 'cabinets';
  return (Array.isArray(k.host)?k.host.length>0:!!k.host)&&k.kind!=='tvwall'?'cabinets':'furniture';
}
export function decorLibraryGroup(d){
  return ['decor:sink','decor:basecab','decor:island','decor:hood','decor:islandhood'].includes(d.sku)?'builtin':d.group;
}

// 반복 SKU는 사용자가 정한 수량이다. 상품 참조를 재사용하며 미확인 가격은 합계를 확정하지 않는다.
export function selectionSummary(skus=[],productOf=()=>null){
  const counts=new Map();for(const sku of skus)counts.set(sku,(counts.get(sku)||0)+1);
  const rows=[...counts].map(([sku,quantity])=>{const product=productOf(sku),price=product?.price_krw;return {sku,quantity,product,unitKrw:Number.isFinite(price)&&price>=0?price:null};});
  return {quantity:skus.length,rows,totalKrw:rows.some(r=>r.unitKrw===null)?null:rows.reduce((sum,r)=>sum+r.quantity*r.unitKrw,0)};
}
