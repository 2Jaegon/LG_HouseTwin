// P606GBB092.CKOR 전달본(LG-fridges-all-handoff-20261202) integration/p606-controller.mjs 그대로. 고치지 않는다
// No Three.js import: uses Object3D/material duck types. One binding per clone.
const bound=new WeakSet();
const clamp=(v,a,b)=>Math.min(b,Math.max(a,v));
const number=v=>{v=Number(v);if(!Number.isFinite(v))throw Error('Finite numeric input required');return v;};
export function createP606Controller(root,spec){
 if(bound.has(root))throw Error('P606 instance already bound');
 const node=id=>{const o=root.getObjectByName(id);if(!o)throw Error('Missing P606 node: '+id);return o;};
 const doors=Object.fromEntries(Object.keys(spec.hinges).map(id=>[id,node(id)]));
 const drawers=Object.fromEntries(Object.keys(spec.drawers).map(id=>[id,node(id)]));
 const tray=node(spec.tray.node),fold=node(spec.folding_shelf.node),mullion=node(spec.mullion.node);
 const originals=new Map(),clones=new Map();root.traverse(o=>{if(!o.material)return;originals.set(o,o.material);const copy=m=>{if(!clones.has(m)){const c=m.clone();if(c.transparent)c.depthWrite=false;clones.set(m,c);}return clones.get(m);};o.material=Array.isArray(o.material)?o.material.map(copy):copy(o.material);});
 const values={doors:Object.fromEntries(Object.keys(doors).map(x=>[x,0])),drawers:Object.fromEntries(Object.keys(drawers).map(x=>[x,0])),tray:0,foldedShelf:0};
 const targets={doors:{...values.doors},drawers:{...values.drawers}};let disposed=false;
 const alive=()=>{if(disposed)throw Error('Disposed P606 controller');};
 function applyTray(){const f=values.drawers.drawer_freezer;tray.position.set(0,0,(-spec.tray.parent_compensation_mm*f+spec.tray.additional_travel_mm*values.tray)/1000);}
 function applyDrawer(id,f){
  const d=spec.drawers[id];if(d.parent_door&&values.doors[d.parent_door]<d.minimum_door_open_deg){f=0;targets.drawers[id]=0;}
  values.drawers[id]=f;drawers[id].position.set(0,0,d.travel_mm*f/1000);
  if(id==='drawer_freezer'){if(f<.8)values.tray=0;applyTray();}
 }
 function applyDoor(id,deg){
  const d=spec.hinges[id],f=deg/d.max_deg,s=Math.sin(Math.PI*f),p=d.closed_position_glb_m;
  if(deg<90)for(const[key,desc]of Object.entries(spec.drawers))if(desc.parent_door===id){targets.drawers[key]=0;applyDrawer(key,0);}
  values.doors[id]=deg;doors[id].rotation.set(0,d.sign*deg*Math.PI/180,0);doors[id].position.set(p[0]-d.sign*(d.inboard_peak_mm*s+d.inboard_endpoint_mm*f)/1000,p[1],p[2]+d.forward_peak_mm*s/1000);
  if(id==='door_upper_left')mullion.rotation.set(0,Math.min(deg/spec.mullion.trigger_deg,1)*spec.mullion.fold_deg*Math.PI/180,0);
 }
 function setDoor(id,deg,{animate=false}={}){alive();if(!doors[id])throw Error('Unknown door '+id);deg=clamp(number(deg),0,spec.hinges[id].max_deg);targets.doors[id]=deg;if(!animate)applyDoor(id,deg);return deg;}
 function setDrawer(id,f,{animate=false}={}){alive();if(!drawers[id])throw Error('Unknown drawer '+id);const d=spec.drawers[id];f=clamp(number(f),0,1);if(f&&d.parent_door&&values.doors[d.parent_door]<d.minimum_door_open_deg)throw Error('Open associated upper door to temporary clearance threshold first');targets.drawers[id]=f;if(!animate)applyDrawer(id,f);return f;}
 function setTray(f){alive();f=clamp(number(f),0,1);if(f&&values.drawers.drawer_freezer<.8)throw Error('Open freezer drawer first');values.tray=f;applyTray();return f;}
 function setFoldedShelf(f){alive();f=clamp(number(f),0,1);values.foldedShelf=f;fold.position.set(0,spec.folding_shelf.lift_mm*f/1000,-spec.folding_shelf.slide_mm*f/1000);return f;}
 function openAll({toLimits=false,...opts}={}){for(const id of Object.keys(doors))setDoor(id,110,opts);for(const id of ['drawer_convertible','drawer_freezer'])setDrawer(id,toLimits?1:spec.drawers[id].pose_fraction,opts);}
 function closeAll(opts={}){for(const id of Object.keys(drawers))setDrawer(id,0,opts);setTray(0);for(const id of Object.keys(doors))setDoor(id,0,opts);}
 function reset(){alive();closeAll();setFoldedShelf(0);}
 const approach=(a,b,s)=>a<b?Math.min(b,a+s):Math.max(b,a-s);
 function update(dt){alive();dt=clamp(number(dt),0,.05);for(const id of Object.keys(doors))applyDoor(id,approach(values.doors[id],targets.doors[id],200*dt));for(const id of Object.keys(drawers))applyDrawer(id,approach(values.drawers[id],targets.drawers[id],1.5*dt));}
 function snapshot(){return {doors:{...values.doors},drawers:{...values.drawers},tray:values.tray,foldedShelf:values.foldedShelf};}
 function dispose(){if(disposed)return;for(const[o,mat]of originals)o.material=mat;for(const m of clones.values())m.dispose();bound.delete(root);disposed=true;}
 bound.add(root);reset();return {setDoor,setDrawer,setTray,setFoldedShelf,openAll,closeAll,reset,update,snapshot,dispose};
}
