// 주방 설계 범위를 평면 m 좌표 그대로 표시한다. 장면·설치 판정에는 들어가지 않는다.
export function makeKitchenAreaLayer(THREE) {
  const group = new THREE.Group();
  group.name = "kitchen-area-selection"; group.visible = false;
  const fillMat = new THREE.MeshBasicMaterial({ color: "#a50034", transparent: true, opacity: 0.2, depthWrite: false, side: THREE.DoubleSide });
  const edgeMat = new THREE.MeshBasicMaterial({ color: "#a50034", transparent: true, opacity: 0.95, depthTest: false, depthWrite: false });
  const dotMat = new THREE.MeshBasicMaterial({ color: "#ffffff", transparent: true, depthTest: false, depthWrite: false });
  let key = null;
  const add = (name, geometry, material, position, order) => {
    const mesh = new THREE.Mesh(geometry, material);
    mesh.name = name; mesh.renderOrder = order; mesh.raycast = () => {};
    if (position) mesh.position.set(...position);
    group.add(mesh); return mesh;
  };
  const set = value => {
    const poly = Array.isArray(value) && value.length >= 3 && value.every(p => Array.isArray(p) && Number.isFinite(p[0]) && Number.isFinite(p[1]))
      ? value.map(([x,z]) => [x,z]) : null;
    const next = poly ? JSON.stringify(poly) : null;
    if (next === key) return false;
    key = next;
    group.children.forEach(c => c.geometry.dispose()); group.clear();
    group.userData.polygon_m = poly; group.visible = !!poly;
    if (!poly) return true;
    const shape = new THREE.Shape(poly.map(([x,z]) => new THREE.Vector2(x,-z)));
    const geometry = new THREE.ShapeGeometry(shape).rotateX(-Math.PI / 2).translate(0,0.018,0);
    add("kitchen-area-fill", geometry, fillMat, null, 42);
    poly.forEach(([x,z], i) => {
      const [nx,nz] = poly[(i+1) % poly.length], length = Math.hypot(nx-x,nz-z);
      if (length > 1e-8) {
        const edge = add("kitchen-area-edge", new THREE.BoxGeometry(length,0.012,0.035), edgeMat, [(x+nx)/2,0.026,(z+nz)/2], 50);
        edge.rotation.y = -Math.atan2(nz-z,nx-x);
      }
      add("kitchen-area-corner", new THREE.CylinderGeometry(0.065,0.065,0.014,20), edgeMat, [x,0.032,z], 51);
      add("kitchen-area-corner-center", new THREE.CylinderGeometry(0.04,0.04,0.016,20), dotMat, [x,0.033,z], 52);
    });
    return true;
  };
  return { group, set, dispose() { set(null); group.removeFromParent(); [fillMat,edgeMat,dotMat].forEach(m => m.dispose()); } };
}
