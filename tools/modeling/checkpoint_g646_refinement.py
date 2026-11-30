"""Checkpoint actual refined assets without claiming unfinished CAD parity."""
from pathlib import Path
import json,hashlib
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/G646GBB341.AKOR'
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf-8')
p=json.loads((r/'docs/modeling/progress.json').read_text('utf-8'));x=p['models']['G646GBB341.AKOR']
x.update(status='WIP: refined interior BLEND/GLBs saved; final visual review and CAD parity pending',complete=False,last_completed_stage='rounded shelf/drawer/bin profiles and corrected door-bin exposed front',source_parity={'blend_glb':'345 shared solids plus preserved exterior and 3 graphics','f3d_step':'Prior interior revision; profile synchronization is pending after Fusion tool timeout','verified':False},next_resume='Inspect r4 actual GLB renders; record fixed-rubric scores, verify CAD parity after Fusion responds, then deliver isolated controller to web developer.')
x['web_handoff']={'directory':'models/lg/refrigerators/G646GBB341.AKOR/integration','catalog_key':'G646GBB341','tested_three_revision':160,'production_deployed':False}
x['remaining']=['Final fixed-rubric closed/open visual review; 90/100 each is not yet claimed','Fusion profile synchronization/reopen verification after unresponsive operation','Lower freezer official maximum still unconfirmed; 110 is a provisional software cap','Compound Zero Clearance trajectory remains reconstructed','Check intermediate geometric interference; no physical installation approval']
outputs=[]
for path in [m/'source/v2/G646GBB341-v2.blend',*sorted((m/'web').glob('*.glb'))]:
 outputs.append({'path':str(path.relative_to(r)).replace('\\','/'),'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
x['refined_outputs']=outputs;dump(r/'docs/modeling/progress.json',p)
lineage=json.loads((m/'metadata/lineage.json').read_text('utf-8'))
lineage['changes'].append({'stage':x['last_completed_stage'],'outputs':outputs,'CAD_parity':'pending, not claimed'});dump(m/'metadata/lineage.json',lineage)
(r/'docs/modeling/NEXT.md').write_text('''# Resume G646GBB341.AKOR

WIP: current BLEND and four actual GLBs contain the interior profile refinement.
No 90-point completion claim. Read progress.json and the fixed qa/checklist.json.

Editable working source: models/lg/refrigerators/G646GBB341.AKOR/source/v2/G646GBB341-v2.blend.
The original handoff and source/baseline files remain untouched.

1. Inspect qa/closed-front.png and open-front.png against references/gallery/01 and 05.
2. Record explicit differences and scores without changing the frozen 32 criteria.
3. Fusion profile synchronization timed out while the app remained busy. Do not
   queue another mutation or overwrite existing user documents. Preserve the
   BLEND/GLB work. Reopen/check the saved F3D only when the operation has finished.
   CAD parity with the refined profile set is pending, never assumed.
4. integration/README.md contains the target app's exact G646GBB341 index key,
   Three.js r160 compatibility and per-placement controller lifecycle.
5. Run inspect_g646_glb.py, verify_g646_motion.py, viewer/verify-door-motion.mjs,
   viewer/verify-controller.mjs and viewer/verify-host-r160.mjs after any new export.
6. Build the local web handoff with package_g646_web.py. Do not deploy the site.

Upper doors are officially 0..110 degrees. Lower doors use a provisional 0..110
software cap: the actual official maximum and compound hinge translation are
unconfirmed. The closed pose is zero. Do not turn those unknowns into official data.

Keep working on this model before continuing to another SKU. Stage exact files;
commit and push each meaningful unit to origin/jiyeonson and verify the remote hash.
''','utf-8')
print('Saved refined-source checkpoint with explicit pending CAD parity')
