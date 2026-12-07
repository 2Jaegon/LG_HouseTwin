import * as THREE from 'three';
export function updateWaterUtilities(layer,site={},visible=false){
 while(layer.children.length){const child=layer.children[0];child.traverse(o=>{o.geometry?.dispose();o.material?.dispose();});layer.remove(child);}
 layer.visible=visible;
 for(const [key,color] of [['obstacles_mm',0xc34242],['installed_components_mm',0x537eb3],['service_volumes_mm',0x34b789]]){
  for(const box of site[key]||[]){
   if(!['min','max'].every(k=>Array.isArray(box[k])&&box[k].length===3&&box[k].every(Number.isFinite))||box.min.some((v,i)=>v>=box.max[i]))continue;
   const size=box.max.map((v,i)=>(v-box.min[i])/1000);
   const mesh=new THREE.Mesh(new THREE.BoxGeometry(...size),new THREE.MeshBasicMaterial({color,transparent:true,opacity:key==='service_volumes_mm'?.12:.25,depthWrite:false,wireframe:!box.verified}));
   mesh.position.fromArray(box.max.map((v,i)=>(v+box.min[i])/2000));mesh.name=key+':'+box.id;mesh.userData.fieldMeasurement=true;layer.add(mesh);
  }
 }
 for(const [key,color] of [['water_pin',0x168bdb],['drain_pin',0x8652bc],['power_pin',0xe5a315]]){
  const pin=site[key];if(pin?.status!=='confirmed'||!Array.isArray(pin.location_mm)||pin.location_mm.length!==3||!pin.location_mm.every(Number.isFinite))continue;
  const marker=new THREE.Mesh(new THREE.SphereGeometry(.018,12,8),new THREE.MeshBasicMaterial({color}));marker.position.fromArray(pin.location_mm.map(v=>v/1000));marker.name=key;layer.add(marker);
 }
 for(const [id,route] of Object.entries(site.routes||{})){
  const points=route.points_mm;if(!Array.isArray(points)||points.length<2||points.some(p=>p.length!==3||!p.every(Number.isFinite)))continue;
  const geometry=new THREE.BufferGeometry().setFromPoints(points.map(p=>new THREE.Vector3(...p.map(v=>v/1000))));
  const line=new THREE.Line(geometry,new THREE.LineBasicMaterial({color:route.confirmed?0x168bdb:0x999999}));line.name='route:'+id;layer.add(line);
 }
}
