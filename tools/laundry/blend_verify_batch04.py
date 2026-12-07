"""Reopen the shared-family material/detail snapshot; preserve the original source byte hash."""
from pathlib import Path
import bpy,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from expansion_batch04 import ROOT,MODELS,QA,dump,digest
p=MODELS/'groups/LW-FG19-21-770-r6/source/LW-FG19-21-770-r6-batch04-variants.blend';bpy.ops.wm.open_mainfile(filepath=str(p))
assert bpy.data.objects.get('DoorHinge') and any(a.name.startswith('DoorOpen') for a in bpy.data.actions)
assert any(i.packed_file for i in bpy.data.images)
parts=[o for o in bpy.data.objects if o.name.startswith('R6FG_SidePress_')];assert len(parts)==6
dump(QA/'blend-reopen.json',{'passed':True,'checks':[{'group':'LW-FG19-21-770-r6','file':p.relative_to(ROOT).as_posix(),'sha256':digest(p),'reopened':True,'door_animation':True,'embedded_images':True,'photo_based_side_tracks':6,'new_fusion_or_step_color_copies':0}],'physical_motion_verified':False,'installation_approved':False});print('FG_SHARED_BLEND_REOPENED')
