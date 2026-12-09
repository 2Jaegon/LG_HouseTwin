"""Actually reopen all three editable v5 sources and their exported animated GLBs."""
from pathlib import Path
import bpy,json,hashlib
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/motion-self-collision-20261208/junction-v5-20261209';read=lambda p:json.loads(p.read_text('utf-8-sig'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();reports=[]
def boxes():
 out={}
 for o in bpy.data.objects:
  if o.type!='MESH':continue
  ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());vs=[ev.matrix_world@v.co for v in ev.data.vertices];out[o.name]=[min(v[i]for v in vs)for i in range(3)]+[max(v[i]for v in vs)for i in range(3)]
 return out
for row in read(D/'revision-plan.json')['models']:
 c=row['registry'];p=read(D/(c['sku']+'-blend.json'));s=R/p['source'];g=R/c['model_path']/next(x['path']for x in p['exports']if '-inspection-'in x['path']);ss=sha(s);gs=sha(g)
 bpy.ops.wm.open_mainfile(filepath=str(s));bpy.context.scene.frame_set(0);bpy.context.view_layer.update();source=boxes();actions=len(bpy.data.actions);o=next(o for o in bpy.data.objects if o.type=='MESH');v=o.data.vertices[0];before=v.co.copy();v.co.x+=.001;assert abs(v.co.x-before.x-.001)<1e-6;v.co=before
 bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(g));bpy.context.scene.frame_set(0);bpy.context.view_layer.update();web=boxes();common=set(source)&set(web);error=max(max(abs(a-b)for a,b in zip(source[n],web[n]))*1000 for n in common);assert len(common)==len(source) and error<.02,(c['sku'],error);assert sha(s)==ss and sha(g)==gs
 reports.append(dict(sku=c['sku'],source=p['source'],source_sha256=ss,asset_sha256=gs,actually_reopened_source_and_GLB=True,vertex_edit_and_revert_without_saving=True,matched_source_meshes=len(common),maximum_closed_world_bounds_delta_mm=error,source_actions=actions,passed=True,physical_installation='needs_verification'));print('JUNCTION_SOURCE_REOPEN_PASS',c['sku'],len(common),error,flush=True)
(D/'blend-reopen.json').write_text(json.dumps(dict(actual_tool='Blender '+bpy.app.version_string,models=reports,passed=True),indent=2)+'\n',encoding='utf8',newline='\n')
