"""Build additional SKU previews. Not a substitute for Fusion or visual acceptance."""
import bpy,json,math
from pathlib import Path
from mathutils import Vector
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers'
manifest=json.loads((M/'shared/expansion-manifest.json').read_text('utf8'))
def empty(name):
 o=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(o);return o
def material(name,c,metal=0):
 m=bpy.data.materials.new(name);m.diffuse_color=(*c,1);m.use_nodes=True;p=m.node_tree.nodes['Principled BSDF'];p.inputs['Base Color'].default_value=(*c,1);p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=.3;return m
def box(name,size,center,mat,parent=None,bevel=3):
 bpy.ops.mesh.primitive_cube_add(size=1,location=[v/1000 for v in center]);o=bpy.context.object;o.name=name;o.dimensions=[v/1000 for v in size];bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(mat)
 if bevel:
  mod=o.modifiers.new('Estimated edge radius','BEVEL');mod.width=bevel/1000;mod.segments=5;o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
 if parent:o.parent=parent
 o['detail_verified']=False;return o
for row in manifest['products']:
 sku=row['sku']
 if sku in ['WD522MC','WU523ACB','WU923ACB']:continue
 folder=M/sku;source=folder/'source';web=folder/'web';qa=folder/'qa'
 for d in [source,web,qa]:d.mkdir(parents=True,exist_ok=True)
 m=json.loads((folder/'metadata/contract.json').read_text('utf8'));family=row['family'];reuse='WD522MC' if family=='slim522' else 'WU523ACB' if family=='single' else 'WU923ACB' if family.startswith('dual') else None
 if reuse:
  bpy.ops.wm.open_mainfile(filepath=str(M/reuse/'source'/(reuse+'.blend')))
  for o in list(bpy.data.objects):
   if o.type in ['CAMERA','LIGHT']:bpy.data.objects.remove(o,do_unlink=True)
  for o in bpy.context.scene.objects:
   o['sku']=sku
   if o.animation_data:o.animation_data_clear()
  # Shared form is a review candidate, not proof of exact-SKU component equivalence.
 else:
  bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
 scene=bpy.context.scene;scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=1
 h=m['finish']['hex_approx'].lstrip('#');rgb=tuple(int(h[i:i+2],16)/255 for i in (0,2,4));finish=material('SKU_'+sku,rgb,.5 if '실버' in m['finish']['name'] else 0);dark=material('Graphite',(.025,.027,.03));steel=material('Nozzle steel',(.6,.62,.64),.8)
 if reuse:
  for o in scene.objects:
   if o.type=='MESH' and any('Finish_' in a.name for a in o.data.materials if a):o.data.materials.clear();o.data.materials.append(finish)
 else:
  fixed=empty('FixedAssembly');head=empty('WaterHeadPivot');vertical=empty('DesktopOutletPivot');w,height,depth=row['dimensions']
  if family.startswith('floor'):
   lower=743 if family=='floor513' else 742;bay=285;cap=height-lower-bay
   box('FloorCabinet',[w,depth,lower],[0,0,lower/2],finish,fixed,8)
   box('RearRiser',[w,depth-140,bay],[0,70,lower+bay/2],finish,fixed,6)
   box('DispensingRecess',[w-28,5,bay-20],[0,-depth/2+142,lower+bay/2],dark,fixed,1)
   box('UpperControls',[w,depth,cap],[0,0,height-cap/2],finish,fixed,8)
   box('Tray',[w-18,142,16],[0,-depth/2+71,lower+8],dark,fixed)
   for x in [-w*.22,w*.22]:
    box('Outlet',[20,25,27],[x,-depth/2+68,lower+bay-13],steel,fixed,4)
    box('Lever',[32,12,55],[x,-depth/2+28,lower+bay-50],dark,fixed)
   for i in range(3):box('StatusIndicator',[9,3,9],[(i-1)*25,-depth/2+1.5,height-50],dark,fixed,1)
  elif family=='moving523':
   # WD523VCT spec image separates body 168x398x400 from
   # outlet-included depth 485 and height 418; preserve both datums.
   front=-242.5
   box('Body',[168,400,398],[0,42.5,199],finish,fixed,10)
   box('ControlHead',[122,85,174],[0,front+42.5,331],finish,vertical,8)
   box('ControlPanel',[106,4,140],[0,front+2,338],dark,vertical,1)
   box('WaterNozzle',[18,23,18],[0,front+35,235],steel,vertical,5)
   box('DripTray',[168,85,16],[0,front+42.5,8],finish,fixed,10)
   box('TrayGrid',[154,73,2],[0,front+42.5,17],dark,fixed,2)
  elif family=='light520':
   # Official WD520MH spec drawing: 132 x 363 x 425 mm; outlet 256 mm.
   # Top LCD and compact cube dispenser, not the tall front panel of other families.
   front=-depth/2;extension=85;bodyd=depth-extension
   box('Body',[w,bodyd,height],[0,extension/2,height/2],finish,fixed,10)
   box('CompactOutletHead',[76,extension,62],[0,front+extension/2,295],finish,fixed,8)
   box('WaterNozzle',[18,22,8],[0,front+42,260],steel,fixed,4)
   box('TopLCD',[68,106,.8],[0,-48,height-.4],dark,fixed,.2)
   box('DripTray',[w,extension,16],[0,front+extension/2,8],finish,fixed,10)
   box('TrayGrid',[w-14,extension-12,2],[0,front+extension/2,17],dark,fixed,2)
  elif family in ['moving525','cold325']:
   bodyd=410;front=-depth/2;back=depth/2;bodyy=back-bodyd/2
   box('RoundedBody',[w,bodyd,height],[0,bodyy,height/2],finish,fixed,32)
   box('TopPanel',[w-12,bodyd-18,12],[0,bodyy,height-6],dark,fixed,25)
   box('OutletArm',[w-22,145,110],[0,front+72.5,365],finish,vertical,22)
   box('ControlDisplay',[w-32,135,16],[0,front+72.5,452],dark,vertical,10)
   box('Nozzle',[20,20,30],[0,front+55,257],steel,vertical,8)
   box('DripTray',[w,150,18],[0,front+75,9],finish,fixed,24)
   box('TrayGrid',[w-18,130,3],[0,front+75,19],dark,fixed,12)
  else:
   extension=85 if family=='moving523' else 65;bodyd=depth-extension;bodyy=extension/2;front=-depth/2
   box('Body',[w,bodyd,height],[0,bodyy,height/2],finish,fixed,10)
   box('Recess',[w-18,4,height*.54],[0,front+extension-1,height*.3],dark,fixed,4)
   box('ControlHead',[w if family=='ice723' else w*.72,extension+20,height*.32],[0,front+(extension+20)/2,height*.82],finish,vertical,8)
   box('ControlPanel',[w*.63,4,height*.24],[0,front+2,height*.83],dark,vertical,1)
   box('WaterNozzle',[18,23,18],[0,front+35,height*.63],steel,vertical,5)
   if family=='ice723':box('IceOutlet',[48,40,26],[-w*.23,front+33,height*.65],dark,fixed,8)
   box('DripTray',[w,extension+20,16],[0,front+(extension+20)/2,8],finish,fixed,10)
   box('TrayGrid',[w-14,extension+8,3],[0,front+(extension+20)/2,17],dark,fixed,5)
 scene.frame_set(1)
 for o in scene.objects:
  if o.type=='EMPTY':o['sku']=sku;o['preview_only']=True
 bpy.ops.wm.save_as_mainfile(filepath=str(source/(sku+'.blend')))
 bpy.ops.object.select_all(action='SELECT');bpy.ops.export_scene.gltf(filepath=str(web/(sku+'.glb')),export_format='GLB',export_yup=True,export_extras=True,export_animations=False)
 (source/'build-spec.json').write_text(json.dumps(dict(sku=sku,geometry_reuse_candidate=reuse,pipeline=m['asset']['source_pipeline'],native_cad_pending=True,detail_dimensions_estimated=True,official_product_whd_mm=row['dimensions']),ensure_ascii=False,indent=2),'utf8')
 scene.render.engine='BLENDER_EEVEE';scene.render.resolution_x=400;scene.render.resolution_y=400;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG';scene.world.color=(.65,.65,.65)
 bpy.ops.object.light_add(type='AREA',location=(1,-2,3));bpy.context.object.data.energy=450;bpy.context.object.data.size=3
 bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=1.25 if row['placement']=='under_sink' else row['dimensions'][1]/1000*1.4+.15
 target=Vector((0,0,-.2 if row['placement']=='under_sink' else row['dimensions'][1]/2000))
 for name,pos in [('front',(0,-3,target.z)),('side',(3,0,target.z)),('threequarter',(2,-3,target.z+1))]:
  cam.location=pos;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(qa/(name+'.png'));bpy.ops.render.render(write_still=True)
 (qa/'build.json').write_text(json.dumps(dict(sku=sku,appearance_verified=False,appearance_score=None,geometry_reuse_candidate=reuse,official_photo_comparison_complete=False,physical_connections_modeled=False,native_cad_pending=True)), 'utf8')
 print('BUILT',sku,flush=True)
