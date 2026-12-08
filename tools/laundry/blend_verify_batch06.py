from pathlib import Path
import bpy,json,sys,struct
sys.path.insert(0,str(Path(__file__).resolve().parent))
from expansion_batch06 import ROOT,MODELS,QA,dump,digest
g='LW-F17-650-780-r6';p=MODELS/'groups'/g/'source'/(g+'-batch06-variants.blend');bpy.ops.wm.open_mainfile(filepath=str(p));hinge=bpy.data.objects['DoorHinge'];assert any(a.name.startswith('DoorOpen') for a in bpy.data.actions);assert any(i.packed_file for i in bpy.data.images);assert len([o for o in bpy.data.objects if o.name.startswith('F17SidePress')])==8;assert bpy.data.objects['F17FullDarkDoorFront'] in hinge.children_recursive;assert bpy.data.materials['F17 dark front viewing glass visual estimate'].use_backface_culling
raw=(MODELS/'F17NTPR/web/F17NTPR-interactive.glb').read_bytes();n=struct.unpack_from('<I',raw,12)[0];gltf=json.loads(raw[20:20+n]);material=next(m for m in gltf['materials'] if m['name']=='F17 dark front viewing glass visual estimate');assert material.get('doubleSided',False) is False
assert bpy.data.objects.get('F17RightServiceCover') and any(o.name.startswith('DoorLatch') for o in hinge.children_recursive)
dump(QA/'blend-reopen.json',{'passed':True,'checks':[{'group':g,'file':p.relative_to(ROOT).as_posix(),'sha256':digest(p),'reopened':True,'door_animation':True,'packed_images':True,'side_press_count':8,'right_service_cover':True,'dark_glass_moves_with_door':True,'delivered_glb_front_glass_single_sided':True}],'physical_motion_verified':False,'installation_approved':False});print('F17_BLEND_AND_GLTF_FACE_SEMANTICS_VERIFIED')
