// 앞 단계에서 확정한 SKU 배열이 설계의 원본이다. 반복 SKU는 수량이며 자동 정리하지 않는다.
const validList=skus=>Array.isArray(skus)&&skus.length>0&&skus.length<=12&&skus.every(s=>typeof s==='string'&&s.trim().length>0&&s.length<=40);
const sameModels=(a,b)=>JSON.stringify([...a].sort())===JSON.stringify([...b].sort());

export const hasConfirmedAppliances=selection=>selection?.confirmed===true&&validList(selection.skus);

/** 종류만 고른 온보딩과 모델까지 확정한 선택을 구분한다. 옛 설계는 외부 선택의 초안이다. */
export function applianceSelection(profile={},assembly={}) {
  const planned=Array.isArray(profile?.planned)?profile.planned:[];
  const skus=planned.filter(p=>typeof p?.sku==='string'&&p.sku.trim()).map(p=>p.sku);
  const cat=(planned.find(p=>!p?.sku)||planned[0])?.category||null;
  if(skus.length)return {skus,cat,confirmed:skus.length===planned.length&&validList(skus),source:'profile'};
  const stored=assembly?.plan_options?.skus;
  return {skus:Array.isArray(stored)&&stored.every(s=>typeof s==='string')?[...stored]:[],cat,confirmed:false,source:'draft'};
}

/** 기존 선택을 중복 추가하지 않고 진입 제품·기존 세트에 필요한 수량을 채운다. */
export function mergeApplianceSeeds(skus=[],seeds=[]) {
  const result=[...skus],required=new Map();
  for(const sku of seeds)if(typeof sku==='string'&&sku.trim())required.set(sku,(required.get(sku)||0)+1);
  for(const [sku,count] of required)for(let n=result.filter(s=>s===sku).length;n<count;n++)result.push(sku);
  return result;
}

export function applianceSeeds(start={}) {
  const rows=start.rows||start.run?.rows||{};
  return Object.values(rows).flat().map(row=>typeof row?.app==='string'?row.app:row?.app?.sku).filter(s=>typeof s==='string'&&s.trim());
}

/** PUT 기본값으로 가족·공간을 지우지 않는다. owned를 생략해 기존 보유 가전 위치를 유지한다. */
export function plannedApplianceProfile(profile={},skus,productOf) {
  if(!validList(skus))throw new Error('설계에 사용할 가전을 1~12대 선택해 주세요');
  const planned=skus.map(sku=>{
    const product=productOf(sku);
    if(!product||typeof product.category!=='string'||!product.category)throw new Error('선택한 모델 정보를 확인해 주세요');
    return {category:product.category,sku};
  });
  return {people:profile.people||'unknown',remodel:profile.remodel||'unknown',spaces:structuredClone(profile.spaces||{}),planned,
    ...(Object.hasOwn(profile,'area_m2')?{area_m2:profile.area_m2}:{})};
}

export function confirmedApplianceSelection(home,skus) {
  const saved=applianceSelection(home?.profile);
  if(!validList(skus)||!hasConfirmedAppliances(saved)||!sameModels(saved.skus,skus))throw new Error('저장된 가전 모델과 수량이 달라요. 선택을 다시 확인해 주세요');
  return {...saved,skus:[...skus],confirmed:true,source:'confirmed'};
}

export function planningEntryStart(start={}) {
  if(!start.run&&start.rows&&Object.values(start.rows).flat().length>1)return {...(start.room?{room:start.room}:{}),note:'선택한 가전 전체를 배치안에서 먼저 확인해 주세요'};
  return start;
}

/** 모든 맞춤가구 진입의 공통 문. 선택 취소/실패 동안 기존 편집기를 유지한다. */
export function createApplianceEntry({getSelection,choose,enter,prepare=null,onError=()=>{}}) {
  let pending=null;
  return (start={})=>{
    if(pending)return pending;
    let finish;
    const task=new Promise(resolve=>{finish=resolve;});pending=task;
    (async()=>{
      if(prepare&&await prepare()===false)return false;
      const current=getSelection(),seeded=mergeApplianceSeeds(current.skus,applianceSeeds(start));
      if(!hasConfirmedAppliances(current)||JSON.stringify(seeded)!==JSON.stringify(current.skus)){
        const selected=await choose({...current,skus:seeded});
        if(!validList(selected))return false;
        const latest=getSelection();
        if(!hasConfirmedAppliances(latest)||!sameModels(latest.skus,selected))return false;
        const required=applianceSeeds(start);
        if(JSON.stringify(mergeApplianceSeeds(selected,required))!==JSON.stringify(selected)){
          onError(new Error('이 제품으로 장을 만들려면 해당 제품을 선택 목록에 유지해 주세요'));
          return false;
        }
      }
      await enter(start);return true;
    })().then(result=>{pending=null;finish(result);},error=>{pending=null;onError(error);finish(false);});
    return task;
  };
}
