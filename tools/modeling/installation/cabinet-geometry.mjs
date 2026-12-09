import * as T from '../viewer/node_modules/three/build/three.module.js';
export function cabinetBoardSpecs(layout,nominal){
 if(!layout?.placement||!layout.cabinet)return[];const [w,h,d]=layout.cabinet.inner_whd_mm.map(x=>x==null?null:x/1000),t=layout.cabinet.board_thickness_mm/1000,b=layout.cabinet.backboard_thickness_mm/1000,W=w??nominal[0]/1000,H=h??nominal[1]/1000;if(d==null)return[];
 const rows=[['back',[W+2*t,H+2*t,b],[0,H/2,-b/2]],['left',[t,H,d],[-W/2-t/2,H/2,d/2]],['right',[t,H,d],[W/2+t/2,H/2,d/2]],['bottom',[W+2*t,t,d],[0,-t/2,d/2]]];if(h!=null)rows.push(['top',[W+2*t,t,d],[0,H+t/2,d/2]]);return rows.filter(x=>x[1].every(v=>Number.isFinite(v)&&v>0)).map(([id,size,position])=>({id,size,position}));
}
export function makeCabinetVolume(layout,nominal){const group=new T.Group();for(const p of cabinetBoardSpecs(layout,nominal)){const mesh=new T.Mesh(new T.BoxGeometry(...p.size));mesh.position.set(...p.position);mesh.name=p.id;group.add(mesh);}return group;}
