// M876GBB582.AKOR 전달본(LG-fridges-all-handoff-20261202) integration/m876-controller.mjs 그대로. 고치지 않는다
// M876 freestanding, fixed reconstructed pivots. No G646 Fit&Max path reuse.
const clamp=(v,a,b)=>Math.max(a,Math.min(b,Number.isFinite(Number(v))?Number(v):0));
const bound=new WeakSet();
export function createM876Controller(root,spec,{light=null}={}){
 if(bound.has(root))throw new Error('M876 controller already bound');bound.add(root);
 const node=id=>{const n=root.getObjectByName(id);if(!n)throw new Error('Missing '+id);return n;};
 const doors=new Map(),targets=new Map(),drawers=new Map(),materials=new Map();let dead=false,knock=false,timer;
 const alive=()=>{if(dead)throw new Error('Disposed M876 controller');};
 for(const id of [...Object.keys(spec.hinges),...Object.keys(spec.drawers)])node(id);
 root.traverse(o=>{if(!o.isMesh)return;const copy=m=>{if(!m.transparent&&!m.transmission&&o.name!==spec.knockon.light_mesh)return m;if(!materials.has(m)){const v=m.clone();if(v.transparent||v.transmission)v.depthWrite=false;materials.set(m,v);}return materials.get(m);};o.material=Array.isArray(o.material)?o.material.map(copy):copy(o.material);if((Array.isArray(o.material)?o.material:[o.material]).some(m=>m.transparent||m.transmission))o.castShadow=false;});
 function apply(id,degrees){const d=spec.hinges[id];node(id).rotation.set(0,d.sign*degrees*Math.PI/180,0);doors.set(id,degrees);if(id==='door_upper_left')node('mullion_fold').rotation.y=Math.min(degrees/25,1)*spec.mullion.fold_deg*Math.PI/180;root.updateMatrixWorld(true);}
 function setDrawer(id,value){alive();const d=spec.drawers[id];if(!d)throw new Error('Unknown drawer');value=clamp(value,0,1);if(value>0&&(doors.get(d.parent_door)||0)<d.minimum_door_open_deg)throw new Error('Open '+d.parent_door+' first');node(id).position.z=value*d.travel_mm/1000;drawers.set(id,value);return value;}
 function setDoor(id,value,{animate=false}={}){alive();const d=spec.hinges[id];if(!d)throw new Error('Unknown door');value=clamp(value,0,d.max_deg);for(const[id2,dr]of Object.entries(spec.drawers))if(dr.parent_door===id&&value<dr.minimum_door_open_deg)setDrawer(id2,0);targets.set(id,value);if(!animate)apply(id,value);return value;}
 function setKnockOn(value){alive();clearTimeout(timer);knock=Boolean(value);node(spec.knockon.light_mesh).material.emissiveIntensity=knock?4:0;if(light)light.intensity=knock?1.8:0;if(knock)timer=setTimeout(()=>{if(!dead)setKnockOn(false);},spec.knockon.auto_off_seconds*1000);}
 function update(dt){alive();const step=200*clamp(dt,0,.05);for(const[id,end]of targets){const v=doors.get(id)||0;apply(id,v<end?Math.min(end,v+step):Math.max(end,v-step));}}
 function closeAll(options){for(const id of Object.keys(spec.hinges))setDoor(id,0,options);}
 function reset(){alive();closeAll();for(const id of Object.keys(spec.drawers))setDrawer(id,0);setKnockOn(false);}
 const api={setDoor,setDrawer,setKnockOn,update,reset,closeAll,openAll(options){for(const[id,d]of Object.entries(spec.hinges))setDoor(id,id.startsWith('door_magic')?0:d.pose_deg,options);},openMagic(side,options){if(!['left','right'].includes(side))throw new Error('Unknown side');setDoor('door_upper_'+side,0);setDoor('door_magic_'+side,spec.hinges['door_magic_'+side].pose_deg,options);},snapshot(){return{doors:Object.fromEntries(doors),drawers:Object.fromEntries(drawers),knockOn:knock,upperOfficialMaxDeg:135,lowerOfficialMaxDeg:null,magicOfficialMaxDeg:null};},dispose(){if(dead)return;clearTimeout(timer);for(const m of materials.values())m.dispose();if(light)light.intensity=0;dead=true;bound.delete(root);}};
 reset();return api;
}
