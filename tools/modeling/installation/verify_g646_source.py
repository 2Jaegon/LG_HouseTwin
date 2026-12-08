"""Actually open the retained BLEND and GLB; compare closed mesh world bounds."""
from pathlib import Path
import bpy,json,hashlib
from mathutils import Vector
R=Path(__file__).resolve().parents[3];M=R/'models/lg/refrigerators/G646MEE021.AKOR';D=R/'docs/modeling/motion-self-collision-20261208/geometry-v2'
source=M/'source/v3/G646MEE021-v3.blend';asset=M/'web/G646MEE021-inspection.glb';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();before=sha(source);asset_sha=sha(asset)
def boxes():
 result={}
 for o in bpy.data.objects:
  if o.type!='MESH':continue
  vs=[o.matrix_world@v.co for v in o.data.vertices]
  result[o.name]=[min(v[i] for v in vs) for i in range(3)]+[max(v[i] for v in vs) for i in range(3)]
 return result
bpy.ops.wm.open_mainfile(filepath=str(source));bpy.context.scene.frame_set(0);bpy.context.view_layer.update();source_boxes=boxes();actions=len(bpy.data.actions);materials=len(bpy.data.materials)
bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(asset));bpy.context.scene.frame_set(0);bpy.context.view_layer.update();web_boxes=boxes()
common=set(source_boxes)&set(web_boxes);deltas={n:max(abs(a-b) for a,b in zip(source_boxes[n],web_boxes[n]))*1000 for n in common};mismatches={n:d for n,d in deltas.items() if d>.02}
assert sha(source)==before and sha(asset)==asset_sha
report=dict(sku='G646MEE021.AKOR',actual_tool='Blender '+bpy.app.version_string,purpose='Source/GLB inspection only; no geometry/material editing, source save or GLB export',comparison_frame=0,comparison_pose_note='Normalize first imported glTF animation to its time-zero closed pose; frame 1 would already be one playback frame into the clip.',source=source.relative_to(R).as_posix(),source_sha256=before,asset=asset.relative_to(R).as_posix(),asset_sha256=asset_sha,source_meshes=len(source_boxes),GLB_meshes=len(web_boxes),matched_names=len(common),source_only=sorted(set(source_boxes)-set(web_boxes)),GLB_only=sorted(set(web_boxes)-set(source_boxes)),world_bounds_max_delta_mm=max(deltas.values(),default=None),bounds_mismatches_over_0_02mm=mismatches,source_actions=actions,source_materials=materials,passed=not mismatches and len(common)==len(source_boxes),source_and_GLB_unchanged=True,physical_hinge_or_full_travel_verified=False)
(D/'blender-source-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8');print('ACTUAL_BLEND_GLB_SOURCE_CHECK',json.dumps(report,ensure_ascii=True),flush=True)
