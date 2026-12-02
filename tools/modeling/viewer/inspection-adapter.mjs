// Preserve each SKU's existing controller; the inspector never substitutes a path.
export function attachInspectionRig(root,spec,module,factory){
 const native=module[factory](root,spec),single=!spec.hinges,doors=spec.hinges||{[spec.door.node]:spec.door};
 const setDoor=(id,deg)=>single?native.setDoor(deg):native.setDoor(id,deg);
 const setDrawer=(id,f)=>native.setDrawer(id,f);
 function reset(){native.reset();root.updateMatrixWorld(true);}
 function all(f=1,outer=false){for(const[id,h]of Object.entries(doors))setDoor(id,h.parent&&!outer?0:h.max_deg*f);root.updateMatrixWorld(true);}
 function pull(f=1){all();for(const id of Object.keys(spec.drawers||{}))setDrawer(id,f);if(native.setTray)native.setTray(f);if(native.setShelf)native.setShelf(f);if(native.setFoldedShelf)native.setFoldedShelf(f);root.updateMatrixWorld(true);}
 reset();return{root,spec,native,doors,drawers:spec.drawers||{},setDoor,setDrawer,reset,all,pull,update:dt=>native.update(dt),dispose:()=>native.dispose(),snapshot:()=>native.snapshot()};
}
