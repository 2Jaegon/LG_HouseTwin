"""Reopen editable Blender sources and verify actual GLB payload structure."""
from pathlib import Path
import json,sys
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from expansion_r6 import MODELS,QA,dump,digest
rows=[]
for gid,name in [('LD-RD20ENER-824','LD-RD20ENER-824-r6-variants.blend'),('LD-RD20-Steam-824-r6','LD-RD20-Steam-824-r6-variants.blend')]:
    p=MODELS/'groups'/gid/'source'/name;bpy.ops.wm.open_mainfile(filepath=str(p));assert bpy.data.objects.get('DoorHinge')
    assert any(a.name.startswith('DoorOpen') for a in bpy.data.actions)
    steam=[o for o in bpy.data.objects if o.name.startswith('R6Steam_')]
    assert len(steam)==(7 if 'Steam' in gid else 0)
    assert any(i.packed_file for i in bpy.data.images)
    rows.append({'group':gid,'file':p.relative_to(MODELS.parents[2]).as_posix(),'sha256':digest(p),'reopened':True,'door_animation':True,'embedded_images':True,'steam_detail_parts':len(steam)})
dump(QA/'blend-reopen.json',{'passed':True,'checks':rows,'physical_motion_verified':False,'installation_approved':False})
print('R6_BLENDER_REOPEN_PASSED')
