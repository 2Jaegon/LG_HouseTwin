// D646GBB041.CKOR 전달본(LG-fridges-all-handoff-20261202) integration/d646-controller.mjs 그대로. 고치지 않는다
// D646 only. Official upper maximum110; all translations/interlocks are visualization estimates.
const bound=new WeakSet();
export function doorPose(h,angle){
 const deg=Math.max(0,Math.min(h.max_deg,angle)),t=deg/h.max_deg;
 const p=[...h.closed_position_glb_m],v=h.visualization_motion;
 p[0]-=h.sign*v.inward_mm/1000*Math.sin(Math.PI*t/2);
 p[2]+=v.forward_mm/1000*Math.sin(Math.PI*t);
 return {position:p,radians:h.sign*deg*Math.PI/180};
}
export function createFridgeController(root,spec){
 if(spec.sku!=='D646GBB041.CKOR')throw Error('Exact D646 SKU required');
 if(bound.has(root))throw Error('Root already bound');
 const node=id=>{const n=root.getObjectByName(id);if(!n)throw Error('Missing '+id);return n;};
 for(const id of [...Object.keys(spec.hinges),...Object.keys(spec.drawers),'mullion_fold','fold_shelf'])node(id);
 bound.add(root);let dead=false,shelf=0;const current=new Map(),targets=new Map(),drawers=new Map(),drawerTargets=new Map(),owned=[],originals=new Map();
 root.traverse(n=>{if(n.material){originals.set(n,n.material);const copy=m=>{const c=m.clone();if(c.transparent||c.transmission)c.depthWrite=false;owned.push(c);return c;};n.material=Array.isArray(n.material)?n.material.map(copy):copy(n.material);}});
 const alive=()=>{if(dead)throw Error('Controller disposed');};
 const finite=v=>{const n=Number(v);if(!Number.isFinite(n))throw Error('Finite number required');return n;};
 const clamp=(v,a,b)=>Math.max(a,Math.min(b,finite(v)));
 function applyDoor(id,v){const p=doorPose(spec.hinges[id],v);node(id).position.set(...p.position);node(id).rotation.set(0,p.radians,0);current.set(id,v);if(id==='door_upper_left')node('mullion_fold').rotation.y=Math.min(v/25,1)*spec.mullion.fold_deg*Math.PI/180;}
 function applyDrawer(id,v){node(id).position.z=v*spec.drawers[id].travel_mm/1000;drawers.set(id,v);}
 function setDrawer(id,value,{animate=false}={}){
  alive();const d=spec.drawers[id];if(!d)throw Error('Unknown drawer');const v=clamp(value,0,1);
  if(v>0&&d.parent_door&&(current.get(d.parent_door)||0)<d.minimum_door_open_deg)throw Error('Open '+d.parent_door+' first');
  if(v>0&&d.parent&&(drawers.get(d.parent)||0)<d.minimum_parent_fraction)throw Error('Pull '+d.parent+' first');
  for(const[child,c]of Object.entries(spec.drawers))if(c.parent===id&&v<c.minimum_parent_fraction)setDrawer(child,0);
  drawerTargets.set(id,v);if(!animate)applyDrawer(id,v);return v;
 }
 function setShelf(value){alive();const v=clamp(value,0,1);if(v>0&&(current.get('door_upper_right')||0)<90)throw Error('Open door_upper_right first');shelf=v;node('fold_shelf').position.z=-v*spec.folding_shelf.slide_mm/1000;return v;}
 function setDoor(id,value,{animate=false}={}){
  alive();const h=spec.hinges[id];if(!h)throw Error('Unknown door');const v=clamp(value,0,h.max_deg);
  for(const[id2,d]of Object.entries(spec.drawers))if(d.parent_door===id&&v<d.minimum_door_open_deg)setDrawer(id2,0);
  if(id==='door_upper_right'&&v<90&&shelf)setShelf(0);targets.set(id,v);if(!animate)applyDoor(id,v);return v;
 }
 function update(dt){alive();const delta=clamp(dt,0,1);for(const[id,end]of targets){const v=current.get(id)||0;applyDoor(id,v+Math.sign(end-v)*Math.min(Math.abs(end-v),220*delta));}for(const[id,end]of drawerTargets){const v=drawers.get(id)||0;applyDrawer(id,v+Math.sign(end-v)*Math.min(Math.abs(end-v),2.5*delta));}root.updateMatrixWorld(true);}
 function closeAll(options={}){for(const id of Object.keys(spec.drawers))setDrawer(id,0,options);setShelf(0);for(const id of Object.keys(spec.hinges))setDoor(id,0,options);}
 function reset(){alive();closeAll();}
 function openAll({toLimits=false,animate=false}={}){for(const[id,h]of Object.entries(spec.hinges))setDoor(id,h.max_deg,{animate});for(const id of ['drawer_middle','drawer_lower'])setDrawer(id,toLimits?1:spec.drawers[id].pose_fraction,{animate});}
 function dispose(){if(dead)return;for(const[n,m]of originals)n.material=m;owned.forEach(m=>m.dispose());originals.clear();bound.delete(root);dead=true;}
 reset();return {setDoor,setDrawer,setShelf,update,closeAll,openAll,reset,dispose,snapshot:()=>({doors:Object.fromEntries(current),drawers:Object.fromEntries(drawers),shelf,
  official_limits:Object.fromEntries(Object.entries(spec.hinges).map(([id,h])=>[id,h.official_max_deg])),
  official_drawer_travel_mm:Object.fromEntries(Object.keys(spec.drawers).map(id=>[id,null])),motion_purpose:'visualization_only_not_installation'})};
}
