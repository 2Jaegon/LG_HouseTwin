import * as T from '../viewer/node_modules/three/build/three.module.js';
// Matches the saved Blender tracks. Illustrated angles and reconstructed paths
// remain distinct: this controller never grants physical installation approval.
export function createIntegratedController(root,spec){
 const nodes=spec.nodes,objects=Object.fromEntries(Object.keys(nodes).map(id=>[id,root.getObjectByName(id)])),values={};
 for(const[id,o]of Object.entries(objects))if(!o)throw Error('Missing integrated node '+id);
 function apply(id,f){const n=nodes[id],o=objects[id];f=T.MathUtils.clamp(f,0,1);const [x,y,z]=n.anchor_mm;o.position.set(x/1000,z/1000,-y/1000);o.rotation.set(0,0,0);
  if(n.kind==='translation'){const axis=[0,2,1][n.axis],sign=n.sign*(n.axis===1?-1:1);o.position.setComponent(axis,o.position.getComponent(axis)+sign*n.travel_mm/1000*f);}
  else{const axis=[0,2,1][n.axis],sign=n.sign*(n.axis===1?-1:1);o.rotation[['x','y','z'][axis]]=sign*T.MathUtils.degToRad(n.max_deg)*f;}
  values[id]=f;root.updateMatrixWorld(true);return f;
 }
 function retract(){for(const[id,n]of Object.entries(nodes))if(n.kind==='translation')apply(id,0);}
 function set(id,f){if(!Number.isFinite(f))throw Error('Finite fraction required');if(!nodes[id])throw Error('Unknown integrated control '+id);const n=nodes[id];
  if(n.kind==='rotation'&&Math.abs((values[id]||0)-f)>1e-9)retract();
  if(f>0&&n.requires_door)apply(n.requires_door,1);if(f>0&&n.requires_cover)apply(n.requires_cover,1);return apply(id,f);
 }
 const api={set,setDoor:(id,deg)=>set(id,deg/nodes[id].max_deg)*nodes[id].max_deg,setDrawer:(id,f)=>set(id,f),reset:()=>{for(const id of Object.keys(nodes))apply(id,0);},accessories:v=>root.traverse(o=>{if(o.isMesh&&o.name.startsWith('kimchi_container_'))o.visible=!!v;}),update:()=>{},dispose:()=>{},snapshot:()=>({values:{...values},physical_kinematics:'needs_verification'})};api.reset();return api;
}
export function createKimchiController(root,clips,spec){return createIntegratedController(root,spec);}
