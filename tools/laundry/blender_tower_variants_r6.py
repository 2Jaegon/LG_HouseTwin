"""Export/reimport the actual one-body GLB with separately addressed door channels."""
from pathlib import Path
import sys,json,math,os,shutil,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from expansion_batch08 import ROOT,MODELS,QA,SKUS,GROUPS,PALETTES
from expansion_r6 import dump,digest
from blender_build import bounds,aim
from blender_variants_r6 import color
VARIANT_TAG='batch08'
def export(skus=None):
 rows=[];saved=set()
 for sku in skus or SKUS:
  c=json.loads((MODELS/sku/'metadata/contract.json').read_text(encoding='utf-8'));gid=GROUPS[sku];p=MODELS/'groups'/gid/'source'/(gid+'.blend');before=digest(p);bpy.ops.wm.open_mainfile(filepath=str(p));color(bpy.data.materials['finish'],c['finish']['hex_approx']);color(bpy.data.materials['upper_finish'],c['finish']['upper_hex_approx']);color(bpy.data.materials['charcoal'],c['finish']['cabinet_hex_approx']);doors=c['motion']['preview']['doors'];bpy.context.scene['sku']=sku;bpy.context.scene['physical_motion_verified']=False
  for d in doors:bpy.data.objects[d['node']].rotation_euler.z=0
  hook=globals().get('VARIANT_DETAIL_HOOK')
  if hook:hook(sku,c)
  bpy.context.scene['sku_material_presets']=json.dumps(PALETTES);bpy.ops.file.pack_all();dest=MODELS/'groups'/gid/'source'/(gid+'-'+VARIANT_TAG+'-variants.blend');
  if gid not in saved:bpy.ops.wm.save_as_mainfile(filepath=str(dest));saved.add(gid)
  web=MODELS/sku/'web';web.mkdir(parents=True,exist_ok=True)
  for state in ['interactive','closed','open']:
   bpy.context.scene.frame_set(1)
   for d in doors:bpy.data.objects[d['node']].rotation_euler.z=-math.radians(d['angle_deg'] if state=='open' else 0)
   bpy.context.view_layer.update();out=web/(sku+'-'+state+'.glb');bpy.ops.export_scene.gltf(filepath=str(out),export_format='GLB',export_yup=True,export_animations=state=='interactive',export_animation_mode='NLA_TRACKS',export_apply=True,export_extras=True);rows.append({'sku':sku,'state':state,'file':out.relative_to(ROOT).as_posix(),'sha256':digest(out),'bytes':out.stat().st_size})
  assert digest(p)==before
 dump(QA/'exports.json',{'one_body':True,'single_product_purchase':True,'separate_door_channels':True,'source_unchanged':True,'exports':rows,'appearance_approved':False})
def render(sku):
 c=json.loads((MODELS/sku/'metadata/contract.json').read_text(encoding='utf-8'));p=MODELS/sku/'web'/(sku+'-interactive.glb');bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(p));scene=bpy.context.scene;doors={d['key']:bpy.data.objects[d['node']] for d in c['motion']['preview']['doors']};limits={d['key']:d['angle_deg'] for d in c['motion']['preview']['doors']}
 for d in doors.values():d.animation_data_clear();d.rotation_mode='XYZ';d.rotation_euler=(0,0,0)
 bb=bounds(list(scene.objects));assert max(abs(a-b) for a,b in zip(bb['size'],[.700,.830,1.890]))<.001
 from tower_appearance_r6 import cycles_backface_preview
 cycles_backface_preview()
 scene.world=bpy.data.worlds.new('One-body QA neutral studio');scene.world.use_nodes=True;wn=scene.world.node_tree.nodes;wl=scene.world.node_tree.links;wn['Background'].inputs['Color'].default_value=(.8,.8,.8,1);lp=wn.new('ShaderNodeLightPath');mix=wn.new('ShaderNodeMixRGB');mix.inputs[1].default_value=(.18,.18,.18,1);mix.inputs[2].default_value=(.95,.95,.95,1);wl.new(lp.outputs['Is Glossy Ray'],mix.inputs[0]);wl.new(mix.outputs['Color'],wn['Background'].inputs['Strength']);scene.render.engine='CYCLES';scene.cycles.samples=32;scene.cycles.use_denoising=True;scene.render.threads_mode='FIXED';scene.render.threads=8;scene.render.film_transparent=True;scene.render.image_settings.color_mode='RGBA';scene.view_settings.view_transform='AgX';bpy.ops.object.camera_add();cam=bpy.context.object;cam.data.type='ORTHO';scene.camera=cam
 for loc,power,size in [((1.6,-2.4,2.8),220,2.5),((-1.9,-1.8,1.8),170,1.8),((0,.3,3.1),90,1.8)]:
  bpy.ops.object.light_add(type='AREA',location=loc);light=bpy.context.object;light.data.energy=power;light.data.shape='DISK';light.data.size=size;aim(light,(0,0,.95))
 full=dict(limits);zero={'washer':0,'dryer':0};mid={k:v/2 for k,v in limits.items()};views=[('closed-front',(0,-4,.945),(0,-.04,.945),2.05,zero),('closed-threequarter',(1.25,-4,1.45),(0,-.04,.945),2.10,zero),('closed-side',(4,0,.945),(0,0,.945),2.10,zero),('mid-threequarter',(1.5,-4,1.45),(-.10,-.04,.945),2.30,mid),('open-front',(-.10,-4,1.25),(-.15,-.04,.945),2.30,full),('open-threequarter',(1.5,-4,1.45),(-.18,-.04,.945),2.35,full),('control-detail',(0,-3,1.08),(0,-.365,1.020),.78,zero),('drum-detail',(0,-3,.75),(0,-.10,.520),.57,{'washer':limits['washer'],'dryer':0}),('washer-only-open',(0,-4,1.25),(-.15,-.04,.945),2.30,{'washer':limits['washer'],'dryer':0}),('dryer-only-open',(0,-4,1.25),(-.15,-.04,.945),2.30,{'washer':0,'dryer':limits['dryer']}),('washer-drum-detail',(0,-3,.75),(0,-.10,.520),.57,{'washer':limits['washer'],'dryer':0}),('dryer-drum-detail',(0,-3,1.70),(0,-.10,1.478),.57,{'washer':0,'dryer':limits['dryer']})]
 if os.environ.get('LAUNDRY_RENDER_DRAFT')=='1':views=[v for v in views if v[0] in ['closed-front','open-front']]
 qa=MODELS/sku/'qa';qa.mkdir(parents=True,exist_ok=True);rows=[];view_cache={}
 for name,pos,target,scale,angles in views:
  for key,node in doors.items():node.rotation_euler.z=-math.radians(angles[key])
  cam.location=pos;cam.data.ortho_scale=scale;aim(cam,target);scene.render.resolution_x,scene.render.resolution_y=(1200,650) if name=='control-detail' else (1000,1000) if 'detail' in name else (880,1400);scene.render.resolution_percentage=100;scene.render.filepath=str(qa/(name+'.png'))
  config=(tuple(pos),tuple(target),scale,tuple(sorted(angles.items())),scene.render.resolution_x,scene.render.resolution_y);alias=view_cache.get(config) if globals().get('REUSE_IDENTICAL_RENDER_VIEWS',False) else None
  if alias:shutil.copyfile(qa/alias,qa/(name+'.png'))
  else:bpy.ops.render.render(write_still=True);view_cache[config]=name+'.png'
  row={'file':name+'.png','sha256':digest(qa/(name+'.png')),'preview_door_angles_deg':angles}
  if alias:row['reused_identical_view']=alias
  rows.append(row);print('TOWER_REIMPORT_VIEW_ALIAS' if alias else 'TOWER_REIMPORT_RENDER_DONE',sku,name,flush=True)
 dump(qa/'glb-r6.json',{'sku':sku,'source_glb_sha256':digest(p),'export_reimported':True,'bounds_m':bb,'renders':rows,'render_calls':sum('reused_identical_view' not in r for r in rows),'view_alias_policy':'Only identical camera, pose, resolution, source GLB and materials within the same SKU; never cross-SKU reuse.','one_body':True,'separate_door_nodes':{d['key']:d['node'] for d in c['motion']['preview']['doors']},'native_to_glb_tolerance_mm':1,'tolerance_scope':'Internal file QA, not LG manufacturer tolerance','preview_pivot_and_angle_estimated':True,'physical_collision_eligible':False})
if __name__=='__main__':
 args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['export']
 if args[0]=='export':export(args[1:] or SKUS)
 elif args[0]=='render':
  for sku in args[1:] or SKUS:render(sku)
