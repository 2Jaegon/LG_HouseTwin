// 패널을 다시 그려도 입력 중인 곳과 읽고 있던 위치를 유지한다. 배치 데이터는 바꾸지 않는다.
const nodes = (root,selector) => [...(root.querySelectorAll?.(selector) || [])];
const quoted = value => String(value).replace(/\\/g,'\\\\').replace(/"/g,'\\"').replace(/\n/g,'\\a ');
function locator(root,el) {
  if (!el) return null;
  let selector = el.id ? `#${el.id}` : null;
  if (!selector) {
    const attrs=[...(el.attributes || [])];
    if(!attrs.length)for(const [key,value] of Object.entries(el.dataset||{}))attrs.push({name:`data-${key.replace(/[A-Z]/g,c=>`-${c.toLowerCase()}`)}`,value});
    const attr = attrs.find(a=>a.name.startsWith('data-'));
    if (attr) selector = attr.value === '' ? `[${attr.name}]` : `[${attr.name}="${quoted(attr.value)}"]`;
    else if (el.getAttribute?.('name')) selector = `[name="${quoted(el.getAttribute('name'))}"]`;
  }
  if (!selector) return null;
  return {selector,index:Math.max(0,nodes(root,selector).indexOf(el))};
}
const find = (root,key) => key ? nodes(root,key.selector)[key.index] || root.querySelector?.(key.selector) : null;
function details(root) {
  const counts = new Map();
  const result=nodes(root,'details').map(d=>{
    const owner=d.closest?.('[data-pf-card],[data-panel-section]');
    const scope=owner?.dataset?.pfCard || owner?.dataset?.panelSection || 'panel';
    const title=(d.querySelector?.('summary')?.textContent || d.id || '').replace(/\d[\d,.]*/g,'#').replace(/\s+/g,' ').trim();
    const base=`${scope}:${title}`,n=counts.get(base)||0;counts.set(base,n+1);
    return {key:`${base}:${n}`,element:d};
  });
  for(const card of nodes(root,'[data-pf-card]'))nodes(card,'details').forEach((d,i)=>{if(!result.some(x=>x.element===d))result.push({key:`${card.dataset.pfCard}:detail:${i}`,element:d});});
  return result;
}
export function capturePanelState(root,memory={}) {
  // 만드는 중 화면(makeflow.js)에 가려진 편집기는 사람이 만질 수 없다. 여기서 위치를 재면 그때마다 레이아웃을 새로 계산해 그 화면이 멈춘다
  if (root?.closest?.('[inert]')) return null;
  memory.details ||= new Map();
  details(root).forEach(({key,element})=>memory.details.set(key,element.open));
  const active=(root.ownerDocument || globalThis.document)?.activeElement;
  const focused=active && root.contains?.(active) ? active : null;
  const focus=focused ? {key:locator(root,focused),value:focused.value,start:focused.selectionStart,end:focused.selectionEnd} : null;
  const flows=nodes(root,'.pfl');const one=root.querySelector?.('.pfl');if(one&&!flows.includes(one))flows.push(one);
  const containers=[{element:root,key:null},...nodes(root,'[data-panel-scroll]').map(element=>({element,key:locator(root,element)})),...flows.filter(element=>!element.hasAttribute?.('data-panel-scroll')).map(element=>({element,key:{selector:'.pfl',index:0}}))];
  const scroll=containers.filter(({element})=>Number.isFinite(element.scrollTop)).map(({element,key})=>{
    // 화면 밖이라 그리지 않는 카드(content-visibility) 속은 재지 않는다. 재면 그 카드를 하나하나 다시 계산해 몇 초씩 멈춘다
    const rects=new Map(),box=el=>{if(!rects.has(el))rects.set(el,el.getBoundingClientRect());return rects.get(el);};
    const rect=element.getBoundingClientRect?.(),visible=el=>{if(!el?.getBoundingClientRect||el.checkVisibility?.({contentVisibilityAuto:true})===false)return false;const r=box(el);return r&&rect&&r.bottom>rect.top&&r.top<rect.bottom;};
    const choices=[...nodes(element,'input, select, button, summary'),...nodes(element,'[data-pf-card]')].filter(visible).sort((a,b)=>box(a).top-box(b).top);
    const anchor=visible(focused)?focused:choices.find(el=>box(el).top>=rect.top)||choices[0];
    return {key,top:element.scrollTop,left:element.scrollLeft || 0,anchor:locator(root,anchor),offset:anchor&&rect?anchor.getBoundingClientRect().top-rect.top:null};
  });
  return {scroll,focus,details:new Map(memory.details)};
}
export function restorePanelState(root,state) {
  if (!state) return;
  details(root).forEach(({key,element})=>{if(state.details.has(key))element.open=state.details.get(key);});
  const focus=find(root,state.focus?.key);
  if (focus && !focus.disabled) {
    if (typeof state.focus.value === 'string' && 'value' in focus) focus.value=state.focus.value;
    focus.focus?.({preventScroll:true});
    if (Number.isInteger(state.focus.start) && Number.isInteger(state.focus.end)) {
      try {focus.setSelectionRange?.(state.focus.start,state.focus.end);} catch { /* number 입력에는 커서를 지정할 수 없다. */ }
    }
  }
  for(const saved of state.scroll) {
    const element=saved.key?find(root,saved.key):root;
    if(!element)continue;
    element.scrollTop=saved.top;element.scrollLeft=saved.left;
    const anchor=find(root,saved.anchor),rect=element.getBoundingClientRect?.();
    const scrollable=element.clientHeight===undefined || element.scrollHeight>element.clientHeight+1;
    if(anchor&&rect&&saved.offset!==null&&scrollable)element.scrollTop+=anchor.getBoundingClientRect().top-rect.top-saved.offset;
  }
}
