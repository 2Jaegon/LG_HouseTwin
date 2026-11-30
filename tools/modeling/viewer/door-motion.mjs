// Blender Z-up -> GLB Y-up preserves the rotation sign around the up axis.
// Shared by the viewer and actual-GLB regression checks.
export function boundedDoorDegrees(hinge, requested) {
  const value = Number(requested);
  const degrees = Number.isFinite(value) ? value : 0;
  return Math.min(hinge.max_deg, Math.max(hinge.min_deg, degrees));
}

export function applyDoorDegrees(node, hinge, requested) {
  const degrees = boundedDoorDegrees(hinge, requested);
  // Absolute assignment: repeated input cannot accumulate turns.
  node.rotation.set(0, hinge.sign * degrees * Math.PI / 180, 0);
  node.updateMatrixWorld(true);
  return degrees;
}
