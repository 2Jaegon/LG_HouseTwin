from pathlib import Path
import sys,json,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from expansion_batch07 import ROOT,MODELS,QA,SKUS,GROUP,dump,digest
p=MODELS/'groups'/GROUP/'source'/(GROUP+'-batch07-variants.blend');bpy.ops.wm.open_mainfile(filepath=str(p));hinge=bpy.data.objects['DoorHinge'];assert any(a.name.startswith('DoorOpen') for a in bpy.data.actions);assert any(i.packed_file for i in bpy.data.images);assert len([o for o in bpy.data.objects if o.name.startswith('RH10SidePress')])==10;assert len([o for o in bpy.data.objects if o.name.startswith('RH10ThreeSector')])==3;assert any(o.name.startswith('DoorLatch') for o in hinge.children_recursive);assert bpy.data.objects.get('RH10TankGrip');assert not bpy.data.objects.get('RH10FullBodyScaled')
dump(QA/'blend-reopen.json',{'passed':True,'checks':[{'group':GROUP,'file':p.relative_to(ROOT).as_posix(),'sha256':digest(p),'reopened':True,'door_animation':True,'packed_images':True,'side_press_count':10,'rear_drum_sectors':3,'moving_latch':True,'upper_condensate_tank':True}],'physical_motion_verified':False,'installation_approved':False});print('RH10_BLEND_VERIFIED')
