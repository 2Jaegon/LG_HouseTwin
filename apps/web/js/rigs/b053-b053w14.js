// B053W14.AKOR 전달본(LG-fridges-all-handoff-20261202) integration/b053-controller.mjs 그대로. 고치지 않는다
// Runtime contract for the B053W14 single ordinary hinge.160deg is provisional.
const bound=new WeakSet();
export function createB053Controller(root,spec){
 if(spec.sku!=='B053W14.AKOR')throw Error('Exact B053W14 metadata required');if(bound.has(root))throw Error('Root already bound');
 const door=root.getObjectByName('door_main');if(!door)throw Error('Missing door_main');bound.add(root);
 let current=0,target=0,disposed=false;const owned=[],originals=new Map(),max=spec.door.max_deg;
 root.traverse(o=>{if(o.material){const original=o.material;originals.set(o,original);const clone=m=>{const n=m.clone();owned.push(n);return n;};o.material=Array.isArray(original)?original.map(clone):clone(original);}});
 const ensure=()=>{if(disposed)throw Error('Controller disposed');};
 const apply=()=>{door.rotation.set(0,current*Math.PI/180,0);door.updateMatrix();};
 function setDoor(value,{animate=false}={}){ensure();const v=Number(value);if(!Number.isFinite(v))throw Error('Finite door angle required');target=Math.max(0,Math.min(max,v));if(!animate){current=target;apply();}return target;}
 function update(dt){ensure();if(!Number.isFinite(dt)||dt<0)throw Error('Finite nonnegative delta required');const step=Math.min(dt,1)*220;current+=Math.sign(target-current)*Math.min(Math.abs(target-current),step);apply();}
 function dispose(){if(disposed)return;for(const[o,original]of originals)o.material=original;originals.clear();owned.forEach(m=>m.dispose());bound.delete(root);disposed=true;}
 apply();return{setDoor,update,openAll:({toLimits=false,animate=false}={})=>setDoor(toLimits?max:spec.door.photo_pose_deg,{animate}),closeAll:({animate=false}={})=>setDoor(0,{animate}),reset:()=>setDoor(0),snapshot:()=>({door_deg:current,target_deg:target,official_max_deg:null,software_cap_deg:max}),dispose};
}
