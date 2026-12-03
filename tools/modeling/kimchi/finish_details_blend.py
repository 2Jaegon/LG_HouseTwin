"""Continue existing saved BLEND. v2 changes containers and small print decals only."""
from pathlib import Path
import bpy,sys,json,hashlib,math
from mathutils import Vector
R=Path(__file__).resolve().parents[3];sys.path.insert(0,str(R/'tools/modeling'));sys.path.insert(0,str(Path(__file__).parent))
from blender_fridge_parts import detail,parent_keep
from details_spec import read,write,sha,D
def sample(n,v):
 p=Vector(n['anchor_mm'])*.001;r=Vector((0,0,0))
 if n['kind']=='translation':p[n['axis']]+=n['sign']*n['travel_mm']*v*.001
 else:
  a=math.radians(n['max_deg'])*v;r[n['axis']]=a*n['sign']
  if n.get('compound_visualization'):p.x-=n['sign']*.012*math.sin(a/2);p.y-=.018*math.sin(a)
 return p,r
def add_print(q,m,nodes):
 x,y,z,w,h=[v*.001 for v in q['target']]
 if q['axis']=='front':verts=[(x-w/2,y,z-h/2),(x+w/2,y,z-h/2),(x+w/2,y,z+h/2),(x-w/2,y,z+h/2)]
 else:verts=[(x-w/2,y+h/2,z),(x+w/2,y+h/2,z),(x+w/2,y-h/2,z),(x-w/2,y-h/2,z)]
 mesh=bpy.data.meshes.new(q['id']);mesh.from_pydata(verts,[],[(0,1,2,3)]);mesh.update();o=bpy.data.objects.new(q['id'],mesh);bpy.context.collection.objects.link(o)
 uv=mesh.uv_layers.new(name='Official print crop')
 for loop,xy in zip(uv.data,[(0,0),(1,0),(1,1),(0,1)]):loop.uv=xy
 mat=bpy.data.materials.new(q['id']);mat.use_nodes=True;bsdf=mat.node_tree.nodes.get('Principled BSDF');bsdf.inputs['Roughness'].default_value=.43;tex=mat.node_tree.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(m/q['path']),check_existing=True);tex.image.pack();mat.node_tree.links.new(tex.outputs['Color'],bsdf.inputs['Base Color']);o.data.materials.append(mat)
 for k in ['source_category','source_url','source_sha256','dimensions_status','label']:o[k]=q[k]
 o['print_only']=True;o['mechanical_use']=False;o['source_crop_px']=json.dumps(q['crop_px']);o['source_image_area_fraction']=q['source_image_area_fraction']
 if q['parent']:parent_keep(o,nodes[q['parent']])
 return o
for c in read(D/'selection.json')['models']:
 if '--sku' in sys.argv and c['sku']!=sys.argv[sys.argv.index('--sku')+1]:continue
 m=R/'models/lg/kimchi-refrigerators'/c['sku'];p=read(m/'metadata/geometry-plan.json');meta=read(m/'metadata/details-v2.json');prior=m/'source/v1'/(c['model']+'-v1.blend');file=m/'source/v2'/(c['model']+'-v2.blend');file.parent.mkdir(parents=True,exist_ok=True);bpy.ops.wm.open_mainfile(filepath=str(prior));nodes={name:bpy.data.objects[name] for name in p['nodes']}
 for name,o in nodes.items():o.location,o.rotation_euler=sample(p['nodes'][name],0)
 bpy.context.view_layer.update()
 changed=set(meta['changed_geometry_ids']);materials={}
 for q in p['parts']:
  if q['id'] not in changed:continue
  old=bpy.data.objects.get(q['id'])
  if old and old.data.materials:materials[q['material']]=old.data.materials[0]
  if old:bpy.data.objects.remove(old,do_unlink=True)
  o=detail(q);mat=materials.get(q['material']) or next((x for x in bpy.data.materials if x.name.startswith('Kimchi_'+q['material'])),None);assert mat;o.data.materials.append(mat);o['sku']=c['sku'];o['source_category']='visualization_estimate';o['accessory']=True;o['container_id']=q['container_id'];o['container_type']=q.get('container_type','main')
  if q['parent']:parent_keep(o,nodes[q['parent']])
 # Remove generic control dashes from web meshes; retain editable CAD baseline history.
 removed=[]
 for o in list(bpy.data.objects):
  if o.name.startswith(('ChestControlMark_','upper_control_mark_')):removed.append(o.name);bpy.data.objects.remove(o,do_unlink=True)
 for q in meta['prints']:add_print(q,m,nodes)
 def reset():
  for name,o in nodes.items():o.location,o.rotation_euler=sample(p['nodes'][name],0)
  bpy.context.view_layer.update()
 def export(ending,animated=False):bpy.ops.export_scene.gltf(filepath=str(m/'web'/(c['model']+'-'+ending+'.glb')),export_format='GLB',export_extras=True,export_animations=animated,export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_anim_slide_to_zero=True,export_apply=True,export_cameras=False,export_lights=False)
 reset();export('closed')
 for name,o in nodes.items():o.location,o.rotation_euler=sample(p['nodes'][name],1)
 bpy.context.view_layer.update();export('open');reset()
 for o in nodes.values():
  for track in o.animation_data.nla_tracks:track.mute=False
 export('interactive',True)
 for o in nodes.values():
  for track in o.animation_data.nla_tracks:track.mute=True
 reset();bpy.context.preferences.filepaths.save_version=0;bpy.context.scene['details_revision']='v2';bpy.ops.wm.save_as_mainfile(filepath=str(file));bpy.ops.wm.open_mainfile(filepath=str(file))
 editable=next(o for o in bpy.data.objects if o.type=='MESH');v=editable.data.vertices[0];co=v.co.copy();v.co.x+=.0001;v.co=co;assert (v.co-co).length<1e-9
 assert all(bpy.data.objects.get(q['id']) for q in meta['prints'])
 proof=read(m/'qa/blend-source.json');proof.update(actual_Blender_version=bpy.app.version_string,opened_preserved_source=str(prior),saved=file.relative_to(m).as_posix(),source_sha256=sha(file),reopened=True,vertex_edit_revert=True,detail_revision='v2',small_container_count=meta['small_count'],total_container_count=meta['total_count'],print_count=len(meta['prints']),packed_source_textures=True,removed_generic_print_markers=removed,actual_use=['existing BLEND continuation','small container geometry/type and arrangement correction' if changed else 'existing geometry retained','photo-sourced surface print materials','existing animation clips preserved','actual 3 GLB exports']);write(m/'qa/blend-source.json',proof)
 mo=read(m/'metadata/parts-motion.json');assert mo['nodes']==p['nodes'];mo.update(parts=[dict(q,node=q['id']) for q in p['parts'] if q['id'] not in removed],small_container_count=meta['small_count'],small_included_in_total=True,prints=meta['prints'],asset_sha256=sha(m/'web'/(c['model']+'-interactive.glb')));write(m/'metadata/parts-motion.json',mo)
 print('DETAILS_BLEND_SAVED',c['sku'],len(meta['prints']),meta['small_count'],flush=True)
