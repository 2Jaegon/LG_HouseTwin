"""Reopen both derivative BLENDs and verify final single-door GLTF clips and parts."""
from pathlib import Path
import sys,json,struct,math,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from expansion_batch12 import ROOT,MODELS,QA,SKUS,GROUPS,dump,digest
rows=[]
for s in SKUS:
 p=MODELS/'groups'/GROUPS[s]/'source'/(GROUPS[s]+'-batch12-variants.blend');bpy.ops.wm.open_mainfile(filepath=str(p));door=bpy.data.objects['DoorHinge'];assert any('DoorGlass' in o.name for o in door.children_recursive) and any('Latch' in o.name for o in door.children_recursive);assert bpy.data.objects.get('FG_RG_ExactLEDPanel') and bpy.data.objects.get('PlainDialFlatBrushedFace');assert not any(o.name.startswith('FG_RG_Legend') for o in bpy.data.objects);assert any(i.packed_file for i in bpy.data.images)
 raw=(MODELS/s/'web'/(s+'-interactive.glb')).read_bytes();n=struct.unpack_from('<I',raw,12)[0];g=json.loads(raw[20:20+n]);assert len(g['animations'])==1;animation=g['animations'][0];assert animation['name']=='DoorOpen';ch=animation['channels'][0];assert g['nodes'][ch['target']['node']]['name']=='DoorHinge';sampler=animation['samplers'][ch['sampler']];a=g['accessors'][sampler['output']];v=g['bufferViews'][a['bufferView']];off=20+n+8+v.get('byteOffset',0)+a.get('byteOffset',0)+(a['count']-1)*v.get('byteStride',16);q=struct.unpack_from('<4f',raw,off);angle=math.degrees(2*math.acos(min(1,abs(q[3]))));c=json.loads((MODELS/s/'metadata/contract.json').read_text(encoding='utf-8'));assert abs(angle-c['motion']['preview']['angle_deg'])<.001
 rows.append({'sku':s,'blend':p.relative_to(ROOT).as_posix(),'blend_sha256':digest(p),'source_blend_sha256':digest(MODELS/'groups'/GROUPS[s]/'source'/(GROUPS[s]+'.blend')),'reopened':True,'packed_images':True,'moving_glass_and_latch':True,'exact_static_led_and_flat_mechanical_dial':True,'exported_angle_deg':angle,'metadata_angle_deg':c['motion']['preview']['angle_deg'],'interactive_glb_sha256':digest(MODELS/s/'web'/(s+'-interactive.glb'))})
dump(QA/'blend-reopen.json',{'passed':True,'checks':rows,'appearance_approved':False,'physical_motion_verified':False,'installation_approved':False});print('TWO_EDITABLE_VARIANTS_AND_FINAL_CLIPS_VERIFIED')
