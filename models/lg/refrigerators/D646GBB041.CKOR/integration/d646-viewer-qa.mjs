// Invoked by the QA viewer's button. Every step yields actual rendered frames.
export async function exerciseViewer({root,control,spec,hash,show}){
 const trace=[],wait=()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>setTimeout(r,450))));
 const check=(ok,message)=>{if(!ok)throw Error(message);};
 async function step(name,action,verify){action();await wait();verify?.();trace.push({step:name,state:control.snapshot(),root_yaw:root.rotation.y});show({running:true,asset_sha256:hash,trace});}
 const originalPosition=root.position.clone(),originalYaw=root.rotation.y;
 await step('reset',()=>control.reset(),()=>check(Object.values(control.snapshot().doors).every(v=>v===0),'Reset'));
 for(const[id,h]of Object.entries(spec.hinges)){
  await step(id+' intermediate',()=>control.setDoor(id,h.max_deg/2),()=>check(control.snapshot().doors[id]===h.max_deg/2,'Intermediate '+id));
  await step(id+' bounded maximum',()=>{for(let i=0;i<5;i++)control.setDoor(id,720);},()=>check(control.snapshot().doors[id]===h.max_deg,'Cap '+id));
  await step(id+' close',()=>control.setDoor(id,0),()=>check(control.snapshot().doors[id]===0,'Close '+id));
 }
 for(const id of ['drawer_middle','drawer_lower']){await step(id+' independent open',()=>control.setDrawer(id,1),()=>check(control.snapshot().drawers[id]===1,'Main drawer'));await step(id+' independent close',()=>control.setDrawer(id,0),()=>check(control.snapshot().drawers[id]===0,'Main drawer close'));}
 await step('upper110 and two main drawers',()=>{control.reset();control.openAll();});
 for(const id of Object.keys(spec.drawers))await step(id+' pull',()=>{control.setDrawer(id,1);},()=>check(control.snapshot().drawers[id]===1,'Drawer '+id));
 await step('one-stage shelf slide',()=>control.setShelf(1),()=>check(control.snapshot().shelf===1,'Shelf'));
 for(const deg of[0,90,180,270,360])await step('root yaw '+deg,()=>{root.rotation.y=deg*Math.PI/180;},()=>check(Object.values(control.snapshot().doors).some(v=>v>0),'Lost open state'));
 await step('close at rotated placement',()=>control.closeAll(),()=>{check(Object.values(control.snapshot().doors).every(v=>v===0),'Close all');check(Object.values(control.snapshot().drawers).every(v=>v===0),'Automatic drawer retraction');check(control.snapshot().shelf===0,'Automatic shelf stow');check(root.position.equals(originalPosition),'Root position');check(root.rotation.y===2*Math.PI,'Root yaw');});
 await step('final reset',()=>{control.reset();root.rotation.y=originalYaw;});
 const result={passed:true,three_revision:160,asset_sha256:hash,actual_rendered_viewer_sequence:true,steps:trace.length,door_count:Object.keys(spec.hinges).length,main_drawer_count:2,drawer_count:Object.keys(spec.drawers).length,trace};show(result);return result;
}
