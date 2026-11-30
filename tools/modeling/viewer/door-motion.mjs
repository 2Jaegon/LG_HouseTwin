// Blender Z-up -> GLB Y-up preserves the rotation sign around the up axis.
// Shared by the viewer and actual-GLB regression checks.
import {doorPose} from '../../../models/lg/refrigerators/G646GBB341.AKOR/integration/g646-kinematics.mjs';
export function boundedDoorDegrees(hinge, requested) {
  const value = Number(requested);
  const degrees = Number.isFinite(value) ? value : 0;
  return Math.min(hinge.max_deg, Math.max(hinge.min_deg, degrees));
}

export function applyDoorDegrees(node, hinge, requested) {
  const degrees = boundedDoorDegrees(hinge, requested);
  // Absolute assignment: repeated input cannot accumulate turns.
  const pose=doorPose(hinge,degrees);
  node.rotation.set(0,pose.yaw,0);node.position.set(...pose.position);
  node.updateMatrixWorld(true);
  return degrees;
}
