export const CATEGORY = {
  refrigerator: "냉장고", freezer: "냉동고", kimchi_refrigerator: "김치냉장고", wine_cellar: "와인셀러", dishwasher: "식기세척기",
  oven: "광파오븐", microwave: "전자레인지", cooktop: "인덕션", water_purifier: "정수기",
  washer: "세탁기", dryer: "건조기", wash_tower: "워시타워", washer_dryer: "워시콤보", styler: "스타일러", shoe_care: "슈케어",
  tv: "TV", portable_tv: "스탠바이미", air_conditioner: "에어컨", air_purifier: "공기청정기", humidifier: "가습기",
  dehumidifier: "제습기", vacuum: "청소기", massage_chair: "안마의자", plant_grower: "식물재배기",
};
const COOKTOP_LABELS = {induction:'인덕션',electric_range:'전기레인지',radiant:'하이라이트',cooktop:'쿡탑'};
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const cloneValue=v=>v==null?v:JSON.parse(JSON.stringify(v));
export function cloneNeeds(needs){
 if(!needs||typeof needs!=='object')return null;
 return {wanted:[],owned:[],budget_krw:null,budget_scope:null,sort:null,prefs:{},caps:{},...cloneValue(needs)};
}
export const normalizeQuery=s=>String(s??'').normalize('NFKC').toLocaleLowerCase().replace(/[^\p{L}\p{N}]/gu,'');
export function catalogCategories(products=[],metadata=[]){
 const byId=new Map(metadata.filter(m=>m?.id).map(m=>[m.id,{...m}]));
 for(const p of products)if(p?.category&&!byId.has(p.category))byId.set(p.category,{id:p.category,label:p.category_label||p.options?.category_label||CATEGORY[p.category]||p.category,aliases:p.category_aliases||[]});
 return [...byId.values()];
}
export function categoryLabel(id,fs={},h={}){
 const cookingLabel = id === 'cooktop' && COOKTOP_LABELS[fs.needs?.prefs?.cooktop_kind];
 if (cookingLabel) return cookingLabel;
 const meta=fs.category_metadata?.find(m=>m.id===id);
 return meta?.label||h.categoryLabel?.(id)||catalogCategories(h.allProducts?.()||[]).find(m=>m.id===id)?.label||CATEGORY[id]||id;
}
export function catalogMatches(products,query='',category=''){
 const q=normalizeQuery(query);
 if(!q)return products.filter(p=>!category||p.category===category);
 const values=p=>[p.sku,p.options?.sales_code,p.options?.model_code,...String(p.options?.aliases||p.options?.search_aliases||'').split(/[,|]/)];
 return products.map((p,i)=>({p,i,exact:normalizeQuery(p.sku)===q?0:values(p).some(v=>v&&normalizeQuery(v)===q)?1:2}))
 .filter(({p,exact})=>exact<2||[...values(p),p.name,p.category_label,...(p.category_aliases||[]),p.options?.category_aliases,CATEGORY[p.category],p.color,...(p.cmf_options||[]).map(c=>c.color)].some(v=>normalizeQuery(v).includes(q)))
 .sort((a,b)=>a.exact-b.exact||a.i-b.i).map(x=>x.p);
}
export const productDimensions=p=>p?.product_dims_mm&&['w','h','d'].some(k=>Number.isFinite(p.product_dims_mm[k])&&p.product_dims_mm[k]>0)?['w','h','d'].map(k=>Number.isFinite(p.product_dims_mm[k])&&p.product_dims_mm[k]>0?Math.round(p.product_dims_mm[k]).toLocaleString('ko-KR'):'?').join(' × ')+' mm':'치수 확인 필요';
export const productColor=p=>p?.color||(p?.cmf_options||[]).map(c=>c.color).filter(Boolean).join(' / ');
// 공식 사진과 3D 썸네일은 같은 SKU에서만 가져온다.
export const productPhoto=(p,h={})=>p.photo_url||h.photo?.(p.sku)||null;
export function productImageHtml(p,h={}){
 const photo=productPhoto(p,h);
 const modeled=p.model_3d||p.capabilities?.model_3d;
 const thumb=p.thumb||h.thumb?.(p.sku)||(modeled&&/^[A-Za-z0-9_.-]+$/.test(p.sku)?`img/products/${p.sku}.webp`:null);
 const render=thumb?.split(/[?#]/,1)[0].split('/').at(-1)===`${p.sku}.webp`?thumb:null;
 const file=photo||render, fallback=photo&&render&&render!==photo?render:null;
 if(!file)return '<span>이미지 준비 중</span>';
 const alt=`${p.name||p.sku} ${productColor(p)}`.trim();
 return `<span>이미지 준비 중</span><img src="${esc(file)}" alt="${esc(alt)}${photo?'':' · 3D 모델'}" loading="lazy" decoding="async" data-hd-product-image${fallback?` data-hd-image-fallback="${esc(fallback)}"`:''}>`;
}
export function bindProductImages(root){
 root.querySelectorAll('[data-hd-product-image]').forEach(img=>{
  const recover=()=>{
   const fallback=img.dataset.hdImageFallback;
   if(fallback){
    delete img.dataset.hdImageFallback;
    img.alt+=' · 3D 모델';
    img.src=fallback;
   }else img.hidden=true;
  };
  img.addEventListener('error',recover);
  if(img.complete&&!img.naturalWidth)recover();
 });
}
export function productSpecs(p){
 const o=p.options||{},install={built_in:'빌트인',built_in_look:'빌트인 핏',freestanding:'프리스탠딩'}[p.install_type];
 const capacity=o.capacity_l?`${o.capacity_l} L`:o.capacity;
 if(['refrigerator','kimchi_refrigerator','freezer','wine_cellar'].includes(p.category))return [capacity,o.doors].filter(Boolean).join(' · ');
 if(p.category==='cooktop'){
  const burners=o.burners?`${o.burners}구`:p.name?.match(/\b\d+\s*구\b/)?.[0]||p.name?.match(/\d+\s*구/)?.[0];
  return [install,burners].filter(Boolean).join(' · ');
 }
 return [install,capacity].filter(Boolean).join(' · ');
}
const won=n=>Number.isFinite(n)&&n>0?`${Math.round(n).toLocaleString('ko-KR')}원`:'가격 확인 필요';
export function productCard(p,fs,h={},reason='',label=''){
 const sku=p.sku,specs=productSpecs(p),price=p.price_krw??h.price?.(sku),unavailable=p.purchase_eligible===false||p.listed===false||['discontinued','DISCONTINUED'].includes(p.sale_status);
 return `<li class="hd-product-card" data-hd-product="${esc(sku)}"><button type="button" class="hd-product-photo" data-hd-detail="${esc(sku)}" aria-label="${esc(p.name||sku)} 사진과 상세">${productImageHtml(p,h)}</button><div class="hd-product-info">${label?`<em class="hd-cat">${esc(label)}</em>`:''}<button type="button" class="hd-product-name" data-hd-detail="${esc(sku)}">${esc(p.name||sku)}</button>${specs?`<small class="hd-product-specs">${esc(specs)}</small>`:""}<small>${esc(sku)}${productColor(p)?` · ${esc(productColor(p))}`:''}</small><small>${productDimensions(p)}</small><b class="hd-product-price">${won(price)}</b>${p.quantity>1?`<small>${p.quantity}대 · 합계 ${Number.isFinite(p.line_total_krw)?won(p.line_total_krw):"가격 확인 필요"}</small>`:""}${p.price_kind&&!["regular","public"].includes(p.price_kind)?`<small>${esc({coupon:"쿠폰 적용가",card:"카드 조건가",unknown:"가격 확인 필요"}[p.price_kind]||"조건부 가격")}${p.price_condition?` · ${esc(p.price_condition)}`:""}</small>`:""}${p.install||p.body_fit!=null?`<small>${(p.body_fit===true||p.body_fit==="pass")&&[...(fs.needs?.dimensions?.[p.category]||[]),...(fs.needs?.dimensions?.["*"]||[])].some(r=>r.kind==="body")?"요청한 본체 치수 충족 · ":""}설치 확인 필요</small>`:""}${reason?`<small>${esc(reason)}</small>`:''}${unavailable?'<small>제품 정보 조회 · 구매 가능 여부 확인 필요</small>':''}${p.capabilities?.auto_layout===false?'<small>현재 공간 자동 배치 미지원 · 수동 배치 확인</small>':''}<button type="button" class="primary small" data-pf-add="${esc(sku)}"${fs.skus.length>=12||unavailable?' disabled':''}>설계에 추가</button></div></li>`;
}
export function catalogView(fs){
 const c=fs.catalogComparison;if(!c)return fs;
 return {...fs,needs:c.needs,wanted:c.needs?.wanted||[],pickMode:'recommend',recommendations:c.result.recommendations||[],recommendation_groups:c.result.groups||[],planning_context:c.result.planning_context,category_metadata:c.result.category_metadata,combination:c.result.combination,recommendationsLoading:false,recommendationError:null};
}
export function needsSummary(needs,label=id=>categoryLabel(id,{needs})){
 if(!needs)return '';
 const parts=[];if(needs.wanted?.length)parts.push(needs.wanted.map(label).join(' · '));
 if(needs.budget_krw)parts.push(`${needs.budget_scope==='total'?'합산':'품목별'} 예산 ${won(needs.budget_krw)}`);
 for(const [cat,n] of Object.entries(needs.caps||{}))parts.push(`${label(cat)} ${won(n)} 이하`);
 for(const [cat,n] of Object.entries(needs.unit_caps||{}))parts.push(`${label(cat)} 한 대당 ${won(n)} 이하`);
 for(const [cat,n] of Object.entries(needs.quantities||{}))parts.push(`${label(cat)} ${n}대`);
 for(const [cat,rules] of Object.entries(needs.dimensions||{}))for(const rule of rules)parts.push(`${label(cat)} ${{body:'본체',space:'설치 공간',cutout:'타공'}[rule.kind]||''} ${{w:'폭',h:'높이',d:'깊이'}[rule.axis]||''} ${rule.max_mm} mm 이하`);
 if(needs.query)parts.push(needs.query);if(needs.prefs?.color)parts.push(needs.prefs.color);
 if(needs.owned?.length)parts.push(`${needs.owned.map(label).join(' · ')} 유지`);
 if(needs.excluded?.length)parts.push(`${needs.excluded.map(label).join(' · ')} 제외`);
 return parts.join(' / ');
}
