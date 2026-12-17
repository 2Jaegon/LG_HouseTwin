// 서버에서 계산한 동일 부재를 웹에서도 사용한다. 원점은 장의 바닥 가운데, 전면은 +Z.
import * as THREE from 'three';

export function builtinFurniture(parts) {
  const group = new THREE.Group();
  for (const part of parts) {
    const material = new THREE.MeshStandardMaterial({color:part.material === 'niche' ? '#ded9cd' : '#eeeae2',roughness:.65});
    material.name = part.material;
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(1,1,1), material);
    mesh.scale.fromArray(part.size);
    mesh.position.fromArray(part.center);
    mesh.castShadow = mesh.receiveShadow = true;
    mesh.userData.shared = true;
    mesh.userData.builtinPart = part.key;
    group.add(mesh);
  }
  return group;
}
