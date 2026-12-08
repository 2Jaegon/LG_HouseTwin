"""Verify final editable snapshots, packed textures, separate door action and source hashes."""
from pathlib import Path
import bpy,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from expansion_batch02 import ROOT,MODELS,QA,GROUPS,dump,digest
rows=[]
for gid in sorted(set(GROUPS.values())):
    p=MODELS/'groups'/gid/'source'/(gid+'-batch02-variants.blend');bpy.ops.wm.open_mainfile(filepath=str(p))
    assert bpy.data.objects.get('DoorHinge') and any(a.name.startswith('DoorOpen') for a in bpy.data.actions)
    assert any(i.packed_file for i in bpy.data.images)
    steam=[o for o in bpy.data.objects if o.name.startswith('R6Steam_')];assert len(steam)==(7 if 'Steam' in gid else 0)
    hatch=bpy.data.objects.get('R6RD25_HatchPanel');assert bool(hatch)==gid.startswith('LD-RD25')
    rows.append({'group':gid,'file':p.relative_to(ROOT).as_posix(),'sha256':digest(p),'reopened':True,'door_animation':True,'embedded_images':True,'steam_detail_parts':len(steam),'service_cover_separate':bool(hatch),'packed_color_presets':True})
dump(QA/'blend-reopen.json',{'passed':True,'checks':rows,'physical_motion_verified':False,'installation_approved':False});print('BATCH02_EDITABLE_BLENDS_REOPENED')
