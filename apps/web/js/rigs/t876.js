// T876MEE1H1.CKOR 전달본(LG-fridges-all-handoff-20261202) integration/t876-controller.mjs 그대로. 고치지 않는다
// T876MEE1H1: fixed reconstructed pivots; only upper135 is manufacturer-confirmed.
const bound=new WeakSet();
export function createFridgeController(root,spec){
 if(spec.sku!=='T876MEE1H1.CKOR')throw Error('Exact T876MEE1H1 metadata required');
 if(bound.has(root))throw Error('Root already bound');
 const node=id=>{const n=root.getObjectByName(id);if(!n)throw Error('Missing '+id);return n;};
 for(const id of [...Object.keys(spec.hinges),...Object.keys(spec.drawers)])node(id);
 bound.add(root);let dead=false,shelf=0;const current=new Map(),targets=new Map(),drawers=new Map(),owned=[],originals=new Map();
 root.traverse(n=>{if(n.material){originals.set(n,n.material);const clone=m=>{const c=m.clone();if(c.transparent||c.transmission)c.depthWrite=false;owned.push(c);return c;};n.material=Array.isArray(n.material)?n.material.map(clone):clone(n.material);}});
 const foldFrontClosed=spec.folding_shelf?node(spec.folding_shelf.front).position.clone():null;
 const alive=()=>{if(dead)throw Error('Controller disposed');};
 const finite=v=>{const n=Number(v);if(!Number.isFinite(n))throw Error('Finite number required');return n;};
 const clamp=(v,a,b)=>Math.max(a,Math.min(b,finite(v)));
 function apply(id,v){const h=spec.hinges[id];node(id).rotation.set(0,h.sign*v*Math.PI/180,0);current.set(id,v);if(id==='door_upper_left'&&spec.mullion)node(spec.mullion.node).rotation.y=Math.min(v/25,1)*spec.mullion.fold_deg*Math.PI/180;root.updateMatrixWorld(true);}
 function setDrawer(id,value){alive();const d=spec.drawers[id];if(!d)throw Error('Unknown drawer');const v=clamp(value,0,1);if(v>0&&(current.get(d.parent_door)||0)<d.minimum_door_open_deg)throw Error('Open '+d.parent_door+' first');node(id).position.z=v*d.travel_mm/1000;drawers.set(id,v);return v;}
 function setShelf(value){alive();const v=clamp(value,0,1);if(v>0&&(current.get('door_upper_right')||0)<90)throw Error('Open door_upper_right first');shelf=v;const f=spec.folding_shelf;node(f.front).position.copy(foldFrontClosed);node(f.front).position.z-=Math.min(v*2,1)*f.slide_mm/1000;node(f.rear).rotation.x=-Math.max((v-.5)*2,0)*f.rear_deg*Math.PI/180;return v;}
 function setDoor(id,value,{animate=false}={}){alive();const h=spec.hinges[id];if(!h)throw Error('Unknown door');const v=clamp(value,0,h.max_deg);for(const[id2,d]of Object.entries(spec.drawers))if(d.parent_door===id&&v<d.minimum_door_open_deg)setDrawer(id2,0);if(id==='door_upper_right'&&v<90&&shelf)setShelf(0);targets.set(id,v);if(!animate)apply(id,v);return v;}
 function update(dt){alive();const step=220*clamp(dt,0,1);for(const[id,end]of targets){const v=current.get(id)||0;apply(id,v+Math.sign(end-v)*Math.min(Math.abs(end-v),step));}}
 function closeAll(options){for(const id of Object.keys(spec.hinges))setDoor(id,0,options);}
 function reset(){alive();closeAll();for(const id of Object.keys(spec.drawers))setDrawer(id,0);if(spec.folding_shelf)setShelf(0);}
 function openAll({toLimits=false,animate=false}={}){for(const[id,h]of Object.entries(spec.hinges))setDoor(id,id.startsWith('door_magic')?0:toLimits?h.max_deg:h.pose_deg,{animate});}
 function openMagic(side='right',options){const id='door_magic_'+side;if(!spec.hinges[id])throw Error('No MagicSpace on '+side);setDoor('door_upper_'+side,0);setDoor(id,spec.hinges[id].pose_deg,options);}
 function dispose(){if(dead)return;for(const[n,m]of originals)n.material=m;originals.clear();owned.forEach(m=>m.dispose());bound.delete(root);dead=true;}
 reset();return{setDoor,setDrawer,setShelf,openAll,openMagic,closeAll,reset,update,snapshot:()=>({doors:Object.fromEntries(current),drawers:Object.fromEntries(drawers),shelf,official_limits:Object.fromEntries(Object.entries(spec.hinges).map(([id,h])=>[id,h.official_max_deg]))}),dispose};
}
