"""Reopen all current full editing scenes; verify packed images and door tracks."""
from pathlib import Path
import sys,json
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from rear_r7 import ROOT,MODELS,QA,digest,dump

rows=[]
for row in json.loads((QA/'native-input.json').read_text(encoding='utf8')):
    group=row['group'];p=MODELS/'groups'/group/'source/r7'/(group+'-complete-r7.blend')
    bpy.ops.wm.open_mainfile(filepath=str(p))
    assert bpy.data.objects.get('Body') and bpy.data.objects.get('DoorHinge') and bpy.data.objects.get('R7RearPlate')
    assert not bpy.data.objects.get('RearMotorCover')
    door=bpy.data.objects['DoorHinge']
    assert door.animation_data and any(t.name=='DoorOpen' for t in door.animation_data.nla_tracks)
    images=[im for im in bpy.data.images if im.source=='FILE' and im.type!='RENDER_RESULT']
    assert images and all(im.packed_file or len(im.packed_files) for im in images)
    rows.append({'group':group,'sku_representative':row['sku'],'file':p.relative_to(ROOT).as_posix(),'sha256':digest(p),
                 'reopened_in_Blender':True,'packed_images':len(images),'editable_DoorOpen_track':True,
                 'new_rear_plate_present':True,'old_generic_rear_slab_absent':True})
dump(QA/'blend-source-verification.json',{'passed':True,'editing_scenes_reopened':len(rows),'scenes':rows,
     'manufacturer_rear_accuracy_or_installation_approved':False})
print('R7_ALL12_FULL_EDITING_SCENES_REOPENED',flush=True)
