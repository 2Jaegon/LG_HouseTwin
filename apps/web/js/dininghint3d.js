// 식사 자리는 가구가 아닌 예약 안내다. 모든 선·라벨은 선택 대상과 렌더에서 제외한다.
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const polygon=p=>Array.isArray(p)&&p.length>=3&&p.every(v=>Array.isArray(v)&&Number.isFinite(v[0])&&Number.isFinite(v[1]))?p.map(v=>v.slice(0,2)):null;
export function diningReservation(value) {
  if(!value||!['separate','island'].includes(value.mode))return null;
  const table=value.mode==='separate'?polygon(value.table_polygon_m):null;
  const clear=(Array.isArray(value.clearance_polygons_m)?value.clearance_polygons_m:[]).map(polygon).filter(Boolean);
  if(!table&&!clear.length)return null;
  return {mode:value.mode,table,clear,label:value.label || (value.mode==='island'?'좌석 사용 공간 예약':'별도 식사 자리 예약')};
}
export function makeDiningHintLayer(THREE,{label:makeLabel}={}) {
  const group=new THREE.Group();group.name='dining-reservation-hint';group.visible=false;group.userData={overlay:true};
  const tableMat=new THREE.LineDashedMaterial({color:'#356f85',dashSize:.12,gapSize:.07,transparent:true,opacity:.9,depthTest:false,depthWrite:false});
  const clearMat=new THREE.LineDashedMaterial({color:'#356f85',dashSize:.06,gapSize:.1,transparent:true,opacity:.45,depthTest:false,depthWrite:false});
  let key=null;
  const set=value=>{
    const r=diningReservation(value),next=JSON.stringify(r);if(next===key)return false;key=next;
    group.children.forEach(c=>{c.geometry?.dispose();if(c.isSprite)c.material?.dispose();});group.clear();group.visible=!!r;group.userData.label=r?.label || null;
    if(!r)return true;
    const add=(poly,name,material)=>{const line=new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(poly.map(([x,z])=>new THREE.Vector3(x,.04,z))),material);line.name=name;line.renderOrder=45;line.raycast=()=>{};line.computeLineDistances();group.add(line);};
    if(r.table)add(r.table,'dining-table-outline',tableMat);r.clear.forEach(p=>add(p,'dining-clearance-outline',clearMat));
    const points=r.table||r.clear[0];
    if(makeLabel){const sprite=makeLabel(r.label,{h:.14});sprite.name='dining-reservation-label';sprite.position.set(points.reduce((s,p)=>s+p[0],0)/points.length,.09,points.reduce((s,p)=>s+p[1],0)/points.length);sprite.raycast=()=>{};group.add(sprite);}
    return true;
  };
  return {group,set,dispose(){set(null);group.removeFromParent();tableMat.dispose();clearMat.dispose();}};
}
export function diningHintSvg(value) {
  const r=diningReservation(value);if(!r)return '';
  const outlines=[...(r.table?[r.table]:[]),...r.clear],p=r.table||r.clear[0];
  const x=p.reduce((s,a)=>s+a[0],0)/p.length,y=p.reduce((s,a)=>s+a[1],0)/p.length;
  return `<g class="dining-hint" pointer-events="none" aria-label="식사 자리 예약">${outlines.map(poly=>`<polygon points="${poly.map(v=>v.join(',')).join(' ')}" fill="none" stroke="#356f85" stroke-width=".018" stroke-dasharray=".12 .08"/>`).join('')}<text transform="scale(.001)" x="${x*1000}" y="${y*1000}" text-anchor="middle" style="font-size:140px;fill:#356f85">${esc(r.label)}</text></g>`;
}
