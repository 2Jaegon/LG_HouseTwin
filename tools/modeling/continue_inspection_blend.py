"""Actually open each latest BLEND, add explicit reconstruction datums and save v3.
Finished meshes, materials and animations are retained; GLB BIN is preserved separately.
"""
from pathlib import Path
import sys,json,hashlib,bpy
R=Path(__file__).resolve().parents[2]
def read(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
items=read(R/'docs/modeling/inspection-models.json')['models']
requested=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
for item in items:
 if requested and item['sku'] not in requested:continue
 m=R/'models/lg/refrigerators'/item['sku'];c=read(m/'metadata/inspection-contract.json');before=read(m/'qa/inspection-v1/before.json');src=m/next(x['path'] for x in before['source_files'] if x['path'].endswith('.blend'));digest=sha(src)
 bpy.ops.wm.open_mainfile(filepath=str(src));bpy.context.scene.frame_set(bpy.context.scene.frame_current);bpy.context.view_layer.update();original_meshes={o.name:([tuple(v.co) for v in o.data.vertices],tuple(x for row in o.matrix_world for x in row)) for o in bpy.data.objects if o.type=='MESH'};actions=len(bpy.data.actions);materials=len(bpy.data.materials)
 for id,z in c['datums'].items():
  if isinstance(z,(int,float)):
   o=bpy.data.objects.new('inspection_'+id,None);bpy.context.collection.objects.link(o);o.location=(0,-z,0);o.empty_display_type='ARROWS';o.empty_display_size=.06;o['category']='reconstructed_model_datum_not_physical_measurement'

 if item['sku']=='T876MEE1H1.CKOR':
  rear=bpy.data.objects['fold_rear']
  if rear.animation_data:rear.animation_data_clear()
  action=bpy.data.actions.get('shelf_rear_fold')
  if action:bpy.data.actions.remove(action)
  rear.rotation_mode='XYZ';rear.rotation_euler=(0,0,0)
  actions-=1
 bpy.context.scene['inspection_revision']='inspection-v1';bpy.context.scene['canonical_sku']=item['sku'];bpy.context.scene['inspection_contract']='metadata/inspection-contract.json'
 dst=m/c['editable_sources']['BLEND'];dst.parent.mkdir(parents=True,exist_ok=True);bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(dst));bpy.ops.wm.open_mainfile(filepath=str(dst))
 bpy.context.scene.frame_set(bpy.context.scene.frame_current);bpy.context.view_layer.update();assert len(bpy.data.actions)==actions and len(bpy.data.materials)==materials
 for name,(vs,matrix) in original_meshes.items():
  o=bpy.data.objects[name];assert [tuple(v.co) for v in o.data.vertices]==vs;assert max(abs(a-b) for a,b in zip((x for row in o.matrix_world for x in row),matrix))<1e-7,name
 v=bpy.data.objects[next(iter(original_meshes))].data.vertices[0];p=v.co.copy();v.co.x+=.001;assert abs(v.co.x-p.x-.001)<1e-6;v.co=p
 assert sha(src)==digest
 q=dict(sku=item['sku'],passed=True,actually_opened_saved_reopened=True,source_v2_sha256=digest,source_v3_sha256=sha(dst),mesh_count=len(original_meshes),all_original_vertices_transforms_material_count_and_action_count_preserved=item['sku']!='T876MEE1H1.CKOR',original_vertices_transforms_and_material_count_preserved=True,action_change='16 to15: remove unsupported rear-fold action' if item['sku']=='T876MEE1H1.CKOR' else None,actions=actions,materials=materials,datum_nodes_added=sum(isinstance(z,(int,float)) for z in c['datums'].values()),vertex_edit_revert=True,GLB_export_method='Existing geometry/material/door and drawer content and BIN preserved; inspection nodes/extras appended. T876 one-stage shelf correction removes unsupported rear-fold action/GLB clip; other finished content retained.',source_v2_unchanged=True)
 (m/'qa/inspection-v1/blend-source.json').write_text(json.dumps(q,indent=2)+'\n','utf8');print('INSPECTION_BLEND_SAVED',item['sku'],flush=True)
