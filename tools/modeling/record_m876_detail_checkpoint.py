"""Record the geometry WIP independently of later material/browser approval."""
from pathlib import Path
import json,hashlib
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/M876GBB582.AKOR'
def read(p):return json.loads(p.read_text('utf-8'))
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
s=read(m/'metadata/parts-motion.json');motion=read(m/'qa/motion-regression.json');blend=read(m/'qa/blend-reopen.json')
assert motion['asset_sha256']==sha(m/'web/M876GBB582-interactive.glb') and motion['passed']
assert blend['source_sha256']==sha(m/'source/v2/M876GBB582-v2.blend') and blend['passed']
changes=['Rounded/tapered shared drawer/basket profiles and thin molded lips','Separated upper carrier and outer-leaf depth bands','White left carrier returns and stepped freezer liners','Shelf supports, utility tray, differentiated mini-cube/craft heads','Editable Blender control/UV/fresh inscriptions, mesh-exported in GLB']
q={'status':'WIP geometry saved; final materials and browser approval pending','shared_parts':len(s['parts']),'profile_extrusions_specified':sum(bool(p.get('shape')) for p in s['parts']),'blender_meshes':blend['mesh_objects'],'GLB_meshes':motion['mesh_count'],'changes':changes,'blend_and_glb_checks_current':True,'CAD_sync_currently_verified':False,'CAD_note':'Fusion operation exceeded connector300s response window; existing CAD source retained until actual export and reopen are confirmed','closed_score':None,'open_score':None,'physical_accuracy_percent':None}
dump(m/'qa/detail-checkpoint.json',q)
dump(m/'qa/delivery-audit.json',{'status':'WIP; previous full audit superseded by geometry revision','overall_complete':False,'visual_review_complete':False,'current_blend_glb_verified':True,'CAD_sync_pending':True,'actual_interactive_sha256':motion['asset_sha256']})
p=read(r/'docs/modeling/progress.json');x=p['models']['M876GBB582.AKOR'];x.update(status='photo_profile_detail_WIP',last_completed_stage='M876 profile geometry and actual BLEND/GLB checks saved; CAD synchronization and final materials/browser review remain',source_parity={'BLEND_shared_parts':len(s['parts']),'BLEND_meshes':blend['mesh_objects'],'GLB_meshes':motion['mesh_count'],'CAD_sync_pending':True},remaining=['Confirm new CAD export/reopen after Fusion connector timeout','Calibrate actual PBR glass/acrylic/metal against official gallery','Final actual r160 six-door and MagicSpace/rotation checks','Evaluate all32 frozen rubric items; target90 closed/open','Keep lower/outer official stops unconfirmed with existing temporary caps'],next_resume='Finish CAD synchronization, material calibration and final actual r160/rubric review. G646 remains accepted and parked.')
dump(r/'docs/modeling/progress.json',p)
(r/'docs/modeling/NEXT.md').write_text('''# Active: M876GBB582.AKOR — photo profile WIP

427 shared parts;447 BLEND meshes plus6 editable text graphics;453 actual GLB
meshes,6doors,9drawers,16clips. Current BLEND reopen/shared bounds and actual
r160 loader/controller/clip tests passed. CAD profile generation was submitted
but exceeded the300s connector response window; export/reopen is not yet verified.
Do not describe this intermediate checkpoint as synchronized CAD or final90QA.

Next: confirm actual CAD export and reopen; calibrate glass/acrylic/metal;
regenerate actual GLB renders; test all6doors, both MagicSpace covers and root
rotation in actual r160, then score the frozen32-item checklist.
Upper main official135; lower software135 and outer software110 remain temporary.
No G646 Fit&Max translating hinge is used for this freestanding M876.
Rebuild geometry from preserved baseline with revise_m876_blender.py and
revise_m876_fusion.py; final material pass is finish_m876_materials.py.
G646 accepted delivery is parked. Input handoff originals remain untouched.
''','utf-8')
print(json.dumps(q))
