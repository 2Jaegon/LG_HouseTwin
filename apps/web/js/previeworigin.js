// A preview starts on a floor that the current camera can see. This deliberately
// has no room bounds / infinite-plane fallback. Furniture is not an occluder:
// its collision verdict belongs to pose-check, while opaque walls block a ray.
export function createVisibleFloorOrigin(THREE) {
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
  const MAX_RAYS = 4096, PRIMARY_RAYS = 2048, GRID = 24;
  const clipPlanes = [[1,0,0,1],[-1,0,0,1],[0,1,0,1],[0,-1,0,1],[0,0,1,1],[0,0,-1,1]];
  const squared = (a, b) => (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2;
  const segmentPoint = (p, a, b) => {
    const dx = b[0] - a[0], dy = b[1] - a[1], d = dx * dx + dy * dy;
    const t = d ? Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / d)) : 0;
    return [a[0] + t * dx, a[1] + t * dy];
  };
  const inside = (p, poly) => {
    let positive = false, negative = false;
    for (let i = 0; i < poly.length; i++) {
      const a = poly[i], b = poly[(i + 1) % poly.length];
      const z = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]);
      positive ||= z > 1e-7; negative ||= z < -1e-7;
    }
    return !(positive && negative);
  };
  const nearest = (p, poly) => {
    if (inside(p, poly)) return [...p];
    return poly.map((a, i) => segmentPoint(p, a, poly[(i + 1) % poly.length]))
      .sort((a, b) => squared(a, p) - squared(b, p))[0];
  };
  const clip = (vertices, searchPlanes) => {
    for (const plane of [...clipPlanes, ...searchPlanes]) {
      const out = [], distance = p => plane[0] * p.x + plane[1] * p.y + plane[2] * p.z + plane[3] * p.w;
      for (let i = 0; i < vertices.length; i++) {
        const a = vertices[i], b = vertices[(i + 1) % vertices.length], da = distance(a), db = distance(b);
        if (da >= 0) out.push(a);
        if ((da < 0) !== (db < 0)) out.push(a.clone().lerp(b, da / (da - db)));
      }
      vertices = out;
      if (!vertices.length) break;
    }
    return vertices;
  };

  /** rect is the renderer's actual client rectangle (the camera projection).
   * visibleRect is its unobscured part when a catalog overlays the renderer.
   * Returns {xz, point, screen, distancePx}, or null if no visible floor exists.
   * Closest projected triangle edges seed a bounded subpixel screen search.
   * exclusions accepts nodes (including parents), node IDs or UUIDs.
   */
  return function visibleFloorOrigin(camera, rect, floorMeshes, occluders = [], exclusions = [], visibleRect = rect) {
    if (!camera || !rect || ![rect.left, rect.top, rect.width, rect.height].every(Number.isFinite)
        || rect.width <= 0 || rect.height <= 0 || !visibleRect
        || ![visibleRect.left, visibleRect.top, visibleRect.width, visibleRect.height].every(Number.isFinite)) return null;
    const left = Math.max(rect.left, visibleRect.left), top = Math.max(rect.top, visibleRect.top);
    const right = Math.min(rect.left + rect.width, visibleRect.left + visibleRect.width);
    const bottom = Math.min(rect.top + rect.height, visibleRect.top + visibleRect.height);
    if (right <= left || bottom <= top) return null;
    const search = {left, top, width: right - left, height: bottom - top};
    const searchPlanes = [
      [1,0,0,1 - 2 * (left - rect.left) / rect.width],
      [-1,0,0,2 * (right - rect.left) / rect.width - 1],
      [0,1,0,2 * (bottom - rect.top) / rect.height - 1],
      [0,-1,0,1 - 2 * (top - rect.top) / rect.height],
    ];
    const excluded = new Set(exclusions);
    const screenExcluded = exclusions.filter(b=>b && [b.left,b.top,b.width,b.height].every(Number.isFinite));
    const shown = node => {
      for (let p = node; p; p = p.parent) if (!p.visible || excluded.has(p) || excluded.has(p.id) || excluded.has(p.uuid)) return false;
      return true;
    };
    const materialAt = hit => Array.isArray(hit.object.material) ? hit.object.material[hit.face?.materialIndex || 0] : hit.object.material;
    const visibleMaterial = m => !!m && m.visible !== false && (m.opacity ?? 1) > 0;
    const opaque = m => visibleMaterial(m) && (!m.transparent || (m.opacity ?? 1) >= .5);
    const meshes = (roots, wall = false) => {
      const found = new Set();
      for (const root of roots || []) root?.traverse?.(node => {
        if (node.isMesh && shown(node) && node.layers.test(camera.layers)
            && [].concat(node.material).some(wall ? opaque : visibleMaterial)) {
          node.updateWorldMatrix(true, false); found.add(node);
        }
      });
      return [...found];
    };
    camera.updateWorldMatrix(true, false);
    ray.layers.mask = camera.layers.mask;
    const floors = meshes(floorMeshes), walls = meshes(occluders, true);
    if (!floors.length) return null;
    const center = [left + search.width / 2, top + search.height / 2];
    const inCamera = hit => {
      const p = hit.point.clone().project(camera);
      return p.z >= -1 - 1e-7 && p.z <= 1 + 1e-7;
    };
    let calls = 0, best = null;
    const seen = new Set();
    const query = screen => {
      if(screenExcluded.some(b=>screen[0]>=b.left && screen[0]<=b.left+b.width && screen[1]>=b.top && screen[1]<=b.top+b.height))return null;
      if (calls >= MAX_RAYS || screen[0] < left || screen[0] > right
          || screen[1] < top || screen[1] > bottom) return null;
      if (best && squared(screen, center) >= best.distancePx ** 2) return null;
      const key = screen.map(v => v.toFixed(3)).join(',');
      if (seen.has(key)) return null;
      seen.add(key); calls++;
      ndc.set((screen[0] - rect.left) / rect.width * 2 - 1, 1 - (screen[1] - rect.top) / rect.height * 2);
      ray.setFromCamera(ndc, camera);
      const hit = ray.intersectObjects(floors, false).find(h => inCamera(h) && visibleMaterial(materialAt(h)));
      if (!hit || ray.intersectObjects(walls, false).some(h => h.distance < hit.distance - 1e-6 && inCamera(h) && opaque(materialAt(h)))) return null;
      best = {xz: [hit.point.x, hit.point.z], point: hit.point.toArray(), screen: [...screen], distancePx: Math.sqrt(squared(screen, center))};
      return best;
    };
    if (query(center)) return best;

    const projection = new THREE.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    const polygons = nodes => {
      const out = [];
      for (const node of nodes) {
        const geometry = node.geometry, positions = geometry?.getAttribute('position');
        if (!positions) continue;
        const transform = new THREE.Matrix4().multiplyMatrices(projection, node.matrixWorld), index = geometry.index;
        const end = Math.min(index?.count ?? positions.count, geometry.drawRange.start + geometry.drawRange.count);
        for (let i = geometry.drawRange.start; i + 2 < end; i += 3) {
          const vertices = [0,1,2].map(j => {
            const k = index ? index.getX(i + j) : i + j;
            return new THREE.Vector4(positions.getX(k), positions.getY(k), positions.getZ(k), 1).applyMatrix4(transform);
          });
          const poly = clip(vertices, searchPlanes).filter(p => p.w > 1e-9).map(p => [rect.left + (p.x / p.w + 1) * rect.width / 2,
            rect.top + (1 - p.y / p.w) * rect.height / 2]);
          if (poly.length >= 3) out.push(poly);
        }
      }
      return out;
    };
    const floorPolys = polygons(floors);
    if (!floorPolys.length) return null;
    const candidates = [];
    let lowerBound = Infinity;
    const add = p => candidates.push(p);
    for (const poly of floorPolys) {
      const c = poly.reduce((a, p) => [a[0] + p[0] / poly.length, a[1] + p[1] / poly.length], [0,0]);
      const n = nearest(center, poly);
      lowerBound = Math.min(lowerBound, Math.sqrt(squared(n, center)));
      const inward = p => {
        const distance = Math.sqrt(squared(p, c)), t = distance ? Math.min(.2, .25 / distance) : 0;
        return [p[0] + (c[0] - p[0]) * t, p[1] + (c[1] - p[1]) * t];
      };
      add(inward(n)); add(c);
      for (let i = 0; i < poly.length; i++) {
        add(inward(poly[i]));
        add(inward(segmentPoint(center, poly[i], poly[(i + 1) % poly.length])));
      }
    }
    // A wall silhouette can be the nearest visible boundary even when the floor
    // itself covers the center. Check both sides and verify every candidate ray.
    for (const poly of polygons(walls)) for (let i = 0; i < poly.length; i++) {
      for (const p of [poly[i], segmentPoint(center, poly[i], poly[(i + 1) % poly.length])])
        for (const [dx,dy] of [[-.3,0],[.3,0],[0,-.3],[0,.3],[-.3,-.3],[-.3,.3],[.3,-.3],[.3,.3]]) add([p[0] + dx, p[1] + dy]);
    }
    candidates.sort((a, b) => squared(a, center) - squared(b, center) || a[0] - b[0] || a[1] - b[1]);
    for (const candidate of candidates) {
      if (calls >= PRIMARY_RAYS || best && Math.sqrt(squared(candidate, center)) >= best.distancePx) break;
      query(candidate);
    }
    if (best && best.distancePx <= lowerBound + .3) return best;

    // Bounded sampling catches visible patches around partial occluders. It is
    // independent of device pixels and never projects onto a hidden plane.
    const grid = [];
    for (let y = 0; y < GRID; y++) for (let x = 0; x < GRID; x++) grid.push([
      left + (x + .5) * search.width / GRID, top + (y + .5) * search.height / GRID]);
    grid.sort((a, b) => squared(a, center) - squared(b, center) || a[0] - b[0] || a[1] - b[1]);
    for (const p of grid) query(p);
    if (!best) return null;
    for (let step = Math.max(search.width, search.height) / GRID; step >= .125; step /= 2) {
      const at = best.screen;
      for (const [x,y] of [[-1,0],[1,0],[0,-1],[0,1],[-1,-1],[-1,1],[1,-1],[1,1]]) query([at[0] + x * step, at[1] + y * step]);
    }
    return best;
  };
}
