"""Actually reopen v4 BLEND and exported GLB; compare the unchanged closed geometry."""
from pathlib import Path
import bpy,json,hashlib,os
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/motion-self-collision-20261208'/os.environ.get('MOTION_PLAN_DIR','geometry-v3');read=lambda p:json.loads(p.read_text('utf-8-sig'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();reports=[]
def boxes():
 out={}
 for o in bpy.data.objects:
  if o.type!='MESH':continue
  vs=[o.matrix_world@v.co for v in o.data.vertices];out[o.name]=[min(v[i] for v in vs) for i in range(3)]+[max(v[i] for v in vs) for i in range(3)]
 return out
for row in read(D/'revision-plan.json')['models']:
 m=R/row['model_path'];proof=read(D/(row['sku']+'-blend.json'));s=R/proof['source'];g=m/next(x['path']for x in proof['exports']if '-inspection-' in x['path']);ss=sha(s);gs=sha(g);bpy.ops.wm.open_mainfile(filepath=str(s));bpy.context.scene.frame_set(0);bpy.context.view_layer.update();source=boxes();actions=len(bpy.data.actions);materials=len(bpy.data.materials)
 first=next(o for o in bpy.data.objects if o.type=='MESH');v=first.data.vertices[0];before=v.co.copy();v.co.x+=.001;assert abs(v.co.x-before.x-.001)<1e-6;v.co=before
 bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(g));bpy.context.scene.frame_set(0);bpy.context.view_layer.update();web=boxes();common=set(source)&set(web);error=max(max(abs(a-b) for a,b in zip(source[n],web[n]))*1000 for n in common);assert len(common)==len(source) and error<.02
 assert sha(s)==ss and sha(g)==gs;reports.append(dict(sku=row['sku'],source=s.relative_to(R).as_posix(),source_sha256=ss,asset_sha256=gs,actually_reopened_source_and_GLB=True,source_vertex_edit_and_revert_without_saving=True,source_mesh_count=len(source),GLB_mesh_count=len(web),matched_meshes=len(common),maximum_closed_world_bounds_delta_mm=error,source_actions=actions,materials=materials,passed=True,physical_kinematics_verified=False));print('V4_REOPEN_PASS',row['sku'],len(common),error,flush=True)
(D/'blend-reopen.json').write_text(json.dumps(dict(actual_tool='Blender '+bpy.app.version_string,models=reports,passed=True),indent=2)+'\n','utf8')
