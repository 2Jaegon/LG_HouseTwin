// A202S.AKOR 전달본(LG-fridges-all-handoff-20261202) integration/a202-controller.mjs 그대로. 고치지 않는다
// Dependency-free Object3D interface; one controller per cloned model instance.
const bound=new WeakSet();
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const finite=x=>{x=Number(x);if(!Number.isFinite(x))throw Error('Finite number required');return x;};
export function createA202Controller(root,spec){
 if(bound.has(root))throw Error('A202 instance already bound');
 const find=id=>{const n=root.getObjectByName(id);if(!n)throw Error('Missing A202 node '+id);return n;};
 const door=find(spec.door.node),drawers=Object.fromEntries(Object.keys(spec.drawers).map(id=>[id,find(id)]));
 const originals=new Map(),copies=new Map();
 root.traverse(o=>{if(!o.material)return;originals.set(o,o.material);const copy=m=>{if(!copies.has(m)){const c=m.clone();if(c.transparent)c.depthWrite=false;copies.set(m,c);}return copies.get(m);};o.material=Array.isArray(o.material)?o.material.map(copy):copy(o.material);});
 const values={door_deg:0,drawers:Object.fromEntries(Object.keys(drawers).map(id=>[id,0]))};const targets={door_deg:0,drawers:{...values.drawers}};let disposed=false;
 const alive=()=>{if(disposed)throw Error('Disposed A202 controller');};
 function applyDrawer(id,f){if(values.door_deg<spec.drawers[id].minimum_door_open_deg)f=0;values.drawers[id]=f;drawers[id].position.set(0,0,spec.drawers[id].travel_mm*f/1000);}
 function applyDoor(deg){values.door_deg=deg;door.position.set(...spec.door.closed_position_glb_m);door.rotation.set(0,spec.door.sign*deg*Math.PI/180,0);}
 function setDoor(deg,{animate=false}={}){
  alive();deg=clamp(finite(deg),0,spec.door.max_deg);targets.door_deg=deg;
  for(const[id,d]of Object.entries(spec.drawers))if(deg<d.minimum_door_open_deg){targets.drawers[id]=0;if(!animate)applyDrawer(id,0);}
  if(!animate)applyDoor(deg);return deg;
 }
 function setDrawer(id,f,{animate=false}={}){
  alive();if(!drawers[id])throw Error('Unknown A202 drawer '+id);f=clamp(finite(f),0,1);if(f&&values.door_deg<spec.drawers[id].minimum_door_open_deg)throw Error('Open main door beyond temporary clearance threshold first');targets.drawers[id]=f;if(!animate)applyDrawer(id,f);return f;
 }
 function openAll({pullDrawers=false,toLimits=false,animate=false}={}){
  setDoor(toLimits?spec.door.max_deg:spec.door.photo_pose_deg,{animate});
  for(const id of Object.keys(drawers)){targets.drawers[id]=pullDrawers?1:0;if(!animate)applyDrawer(id,targets.drawers[id]);}
 }
 function closeAll({animate=false}={}){for(const id of Object.keys(drawers))setDrawer(id,0,{animate});setDoor(0,{animate});}
 function reset(){alive();closeAll();}
 const approach=(a,b,step)=>a<b?Math.min(b,a+step):Math.max(b,a-step);
 function update(dt){
  alive();dt=clamp(finite(dt),0,.05);
  for(const[id,d]of Object.entries(spec.drawers)){if(targets.door_deg<d.minimum_door_open_deg)targets.drawers[id]=0;applyDrawer(id,approach(values.drawers[id],targets.drawers[id],1.6*dt));}
  let goal=targets.door_deg;
  for(const[id,d]of Object.entries(spec.drawers))if(values.drawers[id]>1e-8&&goal<d.minimum_door_open_deg)goal=Math.max(goal,d.minimum_door_open_deg);
  applyDoor(approach(values.door_deg,goal,200*dt));
 }
 function snapshot(){return {door_deg:values.door_deg,drawers:{...values.drawers}};}
 function dispose(){if(disposed)return;for(const[o,m]of originals)o.material=m;for(const m of copies.values())m.dispose();bound.delete(root);disposed=true;}
 bound.add(root);reset();return {setDoor,setDrawer,openAll,closeAll,reset,update,snapshot,dispose};
}
