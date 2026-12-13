// 서버가 만든 영역/벽 마감 부재를 재배치하지 않고 그대로 표시한다.
import * as THREE from '../vendor/three/three.module.min.js';

export function buildReferenceInterior(design) {
  const group=new THREE.Group();
  group.name='reference_interior';
  for (const p of design?.parts || []) {
    const surface=p.extras?.reference_surface;
    let geometry;
    if (surface) {
      const vertices=surface.polygon_m.map(([x,z])=>[x,surface.height_m,z]);
      geometry=new THREE.BufferGeometry();
      geometry.setAttribute('position',new THREE.Float32BufferAttribute(vertices.flat(),3));
      geometry.setIndex(surface.triangles.flatMap(([a,b,c])=>[a,c,b]));
      geometry.computeVertexNormals();
    } else geometry=new THREE.BoxGeometry(...p.size);
    const material=new THREE.MeshStandardMaterial({color:p.color,roughness:p.material?.roughness ?? .7,
      metalness:p.material?.metallic ?? 0,side:THREE.DoubleSide,
      ...(p.material?.emissive ? {emissive:p.material.emissive,emissiveIntensity:.65} : {})});
    const mesh=new THREE.Mesh(geometry,material);
    mesh.name=p.name;
    mesh.receiveShadow=true;
    mesh.castShadow=!surface;
    mesh.userData={referencePart:true,kind:p.kind,proposal:!!p.extras?.proposal};
    if (!surface) {mesh.position.set(...p.center);mesh.rotation.y=-p.yaw;}
    group.add(mesh);
  }
  return group;
}
