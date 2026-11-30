"""Keep the resumable record synchronized with the actual saved deliverables."""
from pathlib import Path
import json,hashlib
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/G646GBB341.AKOR'
def read(p):return json.loads(p.read_text('utf-8'))
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
cad=read(m/'qa/cad-sync-status.json');saved=read(m/'qa/fusion-profile-sync.json')
assert saved['shared_parts']==345 and saved['total_CAD_bodies']==368
if not cad.get('cad_profile_parity_verified'):
 cad={'status':'r4 F3D/STEP exported; archive reopen/edit-revert verification pending after tool timeout','cad_profile_parity_verified':False,'shared_parts_checked_at_export':345,'total_CAD_bodies':368,'envelope_tolerance_at_export_mm':.05,'source_sha256':sha(m/'source/v2/G646GBB341-v2.f3d'),'step_sha256':sha(m/'source/v2/G646GBB341-v2.step'),'preservation_history':cad.get('preservation_history',cad),'resume_script':'tools/modeling/verify_g646_fusion_source.py'}
 dump(m/'qa/cad-sync-status.json',cad)
 reopened=read(m/'qa/fusion-reopen.json')
 if reopened.get('source_sha256')!=cad['source_sha256']:
  reopened.update(valid_for_current_source=False,revision_status='Prior CAD revision test only; current 368-body archive reopen is pending')
  dump(m/'qa/fusion-reopen.json',reopened)
verified=cad.get('cad_profile_parity_verified',False)
p=read(r/'docs/modeling/progress.json');x=p['models']['G646GBB341.AKOR']
x['source_parity']={'shared_parts':345,'CAD_bodies':368,'GLB_meshes_including_graphics':371,'shared_envelope_tolerance_mm':.05,'archive_reopen_edit_revert_verified':verified,'verified':verified,'differences':['Three graphic inscriptions remain Blender/GLB only','Small Blender edge bevels are visual finishing approximations']}
x['last_completed_stage']='Refined actual GLB/BLEND and 345 shared CAD solids saved; fixed-rubric comparison and isolated web control verified'
x['status']='WIP: visual checklist >=90 each; official lower opening range/compound hinge unresolved'+('' if verified else '; CAD archive reopen pending')
x['complete']=False
x['web_handoff'].update(local_zip='output/lg-fridge-refined-20261130/G646GBB341-web-handoff.zip',production_deployed=False,viewer_package_three_revision=160,last_observed_browser_revision=180,browser_r160_final_screen='Not verified: computer-use helper timed out; r160 GLB loading/controller Node tests passed')
dump(r/'docs/modeling/progress.json',p)
lineage=read(m/'metadata/lineage.json')
snapshot=[{'path':str(path.relative_to(r)).replace('\\','/'),'sha256':sha(path),'bytes':path.stat().st_size} for path in [m/'source/v2/G646GBB341-v2.f3d',m/'source/v2/G646GBB341-v2.step',m/'source/v2/G646GBB341-v2.blend',*sorted((m/'web').glob('*.glb'))]]
entry={'stage':'Refined profile CAD reopen and final reference review','outputs':snapshot,'CAD_reopen_verified':verified,'overall_complete':False,'limits':'Lower official maximum/compound hinge unknown; final r160 browser screen recheck blocked by helper timeout'}
if lineage['changes'][-1]!=entry:lineage['changes'].append(entry)
dump(m/'metadata/lineage.json',lineage)
source_note='Archive reopening, parameter edit/revert, bounds and feature health passed.' if verified else 'Archive reopening/edit-revert is pending after tool timeout; do not treat this as a passed source reopen check.'
(m/'source/v2/README.md').write_text('''# Current source revisions

The BLEND and four actual GLBs contain 345 refined shared solid parts, the
preserved exterior/rig and three editable graphic inscriptions. F3D/STEP now
contain the same 345 shared parts (368 CAD bodies), including 68 profile
extrusions and 16 corrective door-bin move features. All shared main envelopes
were compared to the specification at export within 0.05 mm.

'''+source_note+'''

Three Blender text graphics and small finishing bevels are documented visual
differences. Interior parts do not automatically resize with the exterior seed
width parameter: this is editable reconstruction CAD, not manufacturing CAD.

Original handoff and source/baseline files remain unchanged. An earlier timed-out
draft is retained locally under tmp/cad-sync-timeout-20261130, excluded from Git.
See qa/cad-sync-status.json and fusion-reopen.json for the actual current status.
''','utf-8')
(r/'docs/modeling/NEXT.md').write_text('''# Resume G646GBB341.AKOR

Fixed 32-item visual checklist: closed 90.625/100, open 91.25/100. These are agent
reference-review scores, not physical accuracy. Overall completion remains false:
the lower official maximum and actual compound hinge translation are unresolved.

Current sources and four GLBs: models/lg/refrigerators/G646GBB341.AKOR/source/v2
and web. 345 shared interior/detail solids, 368 CAD bodies and 371 GLB meshes
(three extra graphic inscriptions). Original baseline/handoff hashes preserved.

CAD status: '''+source_note+'''

Next actions:

1. Read progress.json, qa/checklist.json, cad-sync-status.json and the two comparison
   images. Do not rerun old record_g646_review.py: it contains the earlier review.
2. If Fusion is still busy, let the current QA finish and inspect its actual JSON.
   Never queue another mutation or close/reset other user documents. The final
   archive reopen script is tools/modeling/verify_g646_fusion_source.py.
3. Resolve lower opening-angle evidence on exact-model official sources. Keep
   official_max_deg=null for lower doors until supported. Upper 0..110 is official;
   lower 0..110 is a provisional software cap; closed is zero for every door.
4. Improve remaining partial grip/control/glass/vent/ice details and reconstructed
   hinge path; preserve the frozen rubric denominator. Do not claim exact
   manufacturing dimensions or installation certification.
5. Web handoff: integration/WEB-DEVELOPER-KO.md and README.md. The exact HouseTwin
   key is G646GBB341. Bind the controller after host mesh finishing and before
   g.add(m), once per placement. Do not deploy the live site without instruction.
6. The local viewer is pinned to r160. Earlier browser interactions were observed
   at r180; final r160 screen capture was blocked by a computer-use helper timeout.
   r160 actual GLB parsing and controller/placement tests passed. Recheck the live
   local viewport when computer use recovers. Earlier UI proof is labeled r180.

After any new export: inspect_g646_glb.py, verify_g646_motion.py,
verify_g646_blend_source.py; node viewer/verify-door-motion.mjs,
verify-controller.mjs, verify-host-r160.mjs and verify-clearance.mjs.
Then record_g646_refined_review.py, audit_g646_delivery.py and package_g646_web.py.
All tools above are under tools/modeling (viewer scripts in its viewer folder).
Do not remove partial items to raise scores. Save, commit exact task files, push
origin/jiyeonson and compare remote hash/LFS objects. No other SKU is completed.
''','utf-8')
print('Final resumable status updated; CAD archive reopen verified:',verified)
