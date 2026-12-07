from pathlib import Path
import bpy,json,math,hashlib
from mathutils import Vector
R=Path(__file__).resolve().parents[2];M=R/'models/lg/ovens'
def dump(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),'utf8')
def aim(o,p):o.rotation_euler=(Vector(p)-o.location).to_track_quat('-Z','Y').to_euler()
def box(objects):
 bpy.context.view_layer.update();vs=[o.matrix_world@Vector(v) for o in objects if o.type=='MESH' for v in o.bound_box];lo=[min(v[i] for v in vs) for i in range(3)];hi=[max(v[i] for v in vs) for i in range(3)];return {'min':lo,'max':hi,'size':[b-a for a,b in zip(lo,hi)]}
for f in sorted(p for p in M.iterdir() if (p/'metadata/contract.json').exists()):
 sku=f.name;m=json.loads((f/'metadata/contract.json').read_text('utf8'));r=json.loads((M/'groups'/m['geometry_group']/'recipe.json').read_text('utf8'));source=f/'source'/(sku+'.blend');bpy.ops.wm.open_mainfile(filepath=str(source));scene=bpy.context.scene;door=bpy.data.objects['OvenDoorHinge'];body=bpy.data.objects['Body'];scene.frame_set(1)
 if body.get('front_datum_repaired') and json.loads((f/'qa/finalize.json').read_text('utf8')).get('front_datum_repaired'):continue
 shift=0 if body.get('front_datum_repaired') else r['datum_repair_mm']*.001;door.location.y+=shift
 if m['installation']['type']=='builtin':
  for o in body.children:
   if o.name in ['Fixed_Control','SKU_Fixed_Control_Markings','Control_Dial'] or o.name.startswith('Front_Trim'):o.location.y+=shift
 body['front_datum_repaired']=True;mesh=[o for o in scene.objects if o.type=='MESH'];actual=box(mesh);nominal=box([o for o in mesh if not o.name.startswith(('Handle_','SKU_')) and o.name!='Control_Dial']) if m['installation']['type']=='builtin' else actual
 expected=[m['outer_mm'][k]['value']*.001 for k in ['w','d','h']];error=max(abs(a-b) for a,b in zip(nominal['size'],expected));assert error<.00005,(sku,error,nominal['size'],expected)
 bpy.ops.wm.save_as_mainfile(filepath=str(source),check_existing=False);bpy.ops.wm.open_mainfile(filepath=str(source));assert bpy.data.objects['Body']['front_datum_repaired'];scene=bpy.context.scene;door=bpy.data.objects['OvenDoorHinge'];scene.frame_set(1)
 # Render source after the datum correction. Web screenshots also verify final GLB.
 scene.render.engine='CYCLES';scene.cycles.samples=4;scene.cycles.use_denoising=True;scene.render.resolution_x=600;scene.render.resolution_y=480;scene.render.resolution_percentage=100;scene.render.threads_mode='FIXED';scene.render.threads=4
 lights=[]
 for loc,power in [((1,-2,2),180),((-1,-1,1),90),((0,2,2),120)]:
  data=bpy.data.lights.new('Review','AREA');data.energy=power;data.size=2;o=bpy.data.objects.new('Review',data);scene.collection.objects.link(o);o.location=loc;aim(o,(0,0,.2));lights.append(o)
 camera=bpy.data.cameras.new('ReviewCamera');cam=bpy.data.objects.new('ReviewCamera',camera);scene.collection.objects.link(cam);h=expected[2];cam.location=(1,-1.8,h*.5+.45);aim(cam,(0,-.05,h*.5));scene.camera=cam;camera.type='ORTHO';camera.ortho_scale=max(expected)*1.9
 original_action=door.animation_data.action;door.animation_data.action=None
 for view,angle in [('oblique',0),('mid',45),('open',90)]:door.rotation_euler.x=math.radians(angle);scene.render.filepath=str(f/'qa'/(view+'.png'));bpy.ops.render.render(write_still=True)
 door.animation_data.action=original_action;scene.frame_set(1)
 for o in lights+[cam]:bpy.data.objects.remove(o,do_unlink=True)
 before=len([o for o in scene.objects if o.type=='MESH'])
 for pname in ['Body','OvenDoorHinge','OvenTray']:
  parent=bpy.data.objects[pname];groups={}
  for o in list(parent.children):
   if o.type=='MESH':groups.setdefault(tuple(ma.name for ma in o.data.materials),[]).append(o)
  for materials,objects in groups.items():
   if len(objects)<2:continue
   bpy.ops.object.select_all(action='DESELECT')
   for o in objects:o.select_set(True)
   bpy.context.view_layer.objects.active=objects[0];bpy.ops.object.convert(target='MESH');bpy.ops.object.join();bpy.context.object.name=pname+'_'+materials[0]+'_web'
 dest=f/'web'/(sku+'.glb');bpy.ops.export_scene.gltf(filepath=str(dest),export_format='GLB',export_yup=True,export_animations=True,export_animation_mode='ACTIONS',export_materials='EXPORT',export_extras=True)
 rec=json.loads((f/'qa/finalize.json').read_text('utf8'));rec.update(native_source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),web_glb_sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),front_datum_repaired=True,nominal_body_size_m_cad=nominal['size'],actual_closed_size_m_cad=actual['size'],nominal_dimension_max_error_mm=error*1000,web_meshes_before=before,web_meshes_after=len([o for o in scene.objects if o.type=='MESH']));dump(f/'qa/finalize.json',rec)
 rows=[json.loads(p.read_text('utf8')) for p in M.glob('*/qa/finalize.json')];dump(R/'docs/ovens/native-source-tests.json',{'passed':len(rows)==20 and all(x.get('front_datum_repaired') for x in rows),'records':rows});print('DATUM_REPAIRED_AND_VERIFIED',sku,rec['nominal_dimension_max_error_mm'],flush=True)
