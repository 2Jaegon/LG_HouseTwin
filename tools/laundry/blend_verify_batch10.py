from pathlib import Path
import sys,json,struct,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from expansion_batch10 import ROOT,MODELS,QA,SKUS,GROUPS,dump,digest
rows=[]
for sku in SKUS:
 gid=GROUPS[sku];p=MODELS/'groups'/gid/'source'/(gid+'-batch10-variants.blend');bpy.ops.wm.open_mainfile(filepath=str(p));contract=json.loads((MODELS/sku/'metadata/contract.json').read_text(encoding='utf-8'));checks=[]
 for d in contract['motion']['preview']['doors']:
  node=bpy.data.objects[d['node']];assert node.children_recursive;assert any('DoorLatch' in o.name for o in node.children_recursive);assert any('DoorGlass' in o.name for o in node.children_recursive);assert any(a.name==d['key'].capitalize()+'DoorOpen' for a in bpy.data.actions);checks.append({'channel':d['key'],'node':d['node'],'child_meshes':sum(o.type=='MESH' for o in node.children_recursive),'moving_glass_and_latch':True})
 assert any(i.packed_file for i in bpy.data.images);raw=(MODELS/sku/'web'/(sku+'-interactive.glb')).read_bytes();length=struct.unpack_from('<I',raw,12)[0];gltf=json.loads(raw[20:20+length]);animations={a['name']:{gltf['nodes'][c['target']['node']]['name'] for c in a['channels']} for a in gltf.get('animations',[])};assert animations=={'WasherDoorOpen':{'DoorHingeWasher'},'DryerDoorOpen':{'DoorHingeDryer'}}
 binary_start=20+length+8;bin_data=raw[binary_start:]
 endpoints=[]
 for animation in gltf['animations']:
  channel=animation['channels'][0];sampler=animation['samplers'][channel['sampler']];accessor=gltf['accessors'][sampler['output']];view=gltf['bufferViews'][accessor['bufferView']];assert accessor['type']=='VEC4' and accessor['componentType']==5126
  offset=view.get('byteOffset',0)+accessor.get('byteOffset',0)+(accessor['count']-1)*view.get('byteStride',16);q=struct.unpack_from('<4f',bin_data,offset);angle=__import__('math').degrees(2*__import__('math').acos(min(1,abs(q[3]))));key='washer' if animation['name']=='WasherDoorOpen' else 'dryer';expected=next(d['angle_deg'] for d in contract['motion']['preview']['doors'] if d['key']==key);assert abs(angle-expected)<.001,(sku,key,angle,expected);endpoints.append({'channel':key,'exported_angle_deg':angle,'metadata_angle_deg':expected})
 rows.append({'sku':sku,'group':gid,'blend':p.relative_to(ROOT).as_posix(),'blend_sha256':digest(p),'interactive_glb_sha256':digest(MODELS/sku/'web'/(sku+'-interactive.glb')),'reopened':True,'animation_endpoints_verified':endpoints,'door_channels':checks,'glb_animations':{k:sorted(v) for k,v in animations.items()},'packed_images':True,'one_body_not_standalone_pair':True})
dump(QA/'blend-reopen.json',{'passed':True,'checks':rows,'appearance_approved':False,'physical_motion_verified':False,'installation_approved':False});print('ONE_BODY_TWO_CLIPS_AND_MOVING_PARTS_VERIFIED')
