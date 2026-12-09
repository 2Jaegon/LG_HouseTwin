import * as T from '../viewer/node_modules/three/build/three.module.js';
// Current rendered pose only. Triangle-versus-board volume handles containment
// and coplanar faces, unlike surface-edge crossings alone. It is not hinge evidence.
export function assessCabinetContact(rig,furniture){
 const base={scope:'current_rendered_pose',continuous_full_sweep_verified:false,physical_installation:'needs_verification',real_door_path:'needs_verification',contacts:[]};
 if(!rig||!furniture.children.length)return {...base,status:'not_checked_no_verified_placement'};
 rig.root.updateMatrixWorld(true);furniture.updateMatrixWorld(true);const ids=new Set(rig.controls.map(c=>c.id)),moving=[];
 rig.root.traverse(mesh=>{if(!mesh.isMesh)return;let p=mesh.parent;while(p&&p!==rig.root&&!ids.has(p.name))p=p.parent;if(p&&ids.has(p.name))moving.push({mesh,control:p.name});});
 const v=[new T.Vector3(),new T.Vector3(),new T.Vector3()],tri=new T.Triangle(...v);
 for(const panel of furniture.children){if(!panel.isMesh)continue;panel.geometry.computeBoundingBox();const box=panel.geometry.boundingBox.clone().expandByScalar(-.0001),world=box.clone().applyMatrix4(panel.matrixWorld),inv=panel.matrixWorld.clone().invert();
  for(const{mesh,control}of moving){const bounds=new T.Box3().setFromObject(mesh,true);if(!bounds.intersectsBox(world))continue;const pos=mesh.geometry.getAttribute('position'),index=mesh.geometry.index,matrix=inv.clone().multiply(mesh.matrixWorld);let hit=false;
   for(let i=0;i<(index?index.count:pos.count);i+=3){for(let j=0;j<3;j++)v[j].fromBufferAttribute(pos,index?index.getX(i+j):i+j).applyMatrix4(matrix);if(box.intersectsTriangle(tri)){hit=true;break;}}
   if(hit)base.contacts.push({control,moving_mesh:mesh.name,cabinet_panel:panel.name||'cabinet_board'});
  }
 }
 return {...base,status:base.contacts.length?'rendered_overlap':'no_overlap_in_current_rendered_pose_only'};
}
