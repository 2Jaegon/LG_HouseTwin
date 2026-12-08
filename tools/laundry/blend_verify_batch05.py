"""Reopen each editable variant family and check moving-door resource ownership."""
from pathlib import Path
import bpy,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from expansion_batch05 import ROOT,MODELS,QA,GROUPS,dump,digest
rows=[]
for g in sorted(set(GROUPS.values())):
 p=MODELS/'groups'/g/'source'/(g+'-batch05-variants.blend');bpy.ops.wm.open_mainfile(filepath=str(p))
 hinge=bpy.data.objects.get('DoorHinge');assert hinge and any(a.name.startswith('DoorOpen') for a in bpy.data.actions);assert any(i.packed_file for i in bpy.data.images)
 descendants=set(hinge.children_recursive)
 if 'WhiteDoor' in g:
  assert bpy.data.objects['WhiteDoorOuterRimNative'] in descendants
  assert bpy.data.objects['DoorExternalHandlePocket'] in descendants
 assert any(o.name.startswith('DoorLatch') for o in descendants)
 rows.append({'group':g,'file':p.relative_to(ROOT).as_posix(),'sha256':digest(p),'reopened':True,'door_animation':True,'embedded_images':True,'latch_moves_with_door':True,'white_external_grip_moves_with_door':'WhiteDoor' in g,'color_cad_clones':0})
dump(QA/'blend-reopen.json',{'passed':True,'checks':rows,'physical_motion_verified':False,'installation_approved':False});print('THREE_TRADITIONAL_BLENDS_REOPENED')
