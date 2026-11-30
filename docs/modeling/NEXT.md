# Resume G646GBB341.AKOR

Fixed 32-item visual checklist: closed 90.625/100, open 91.25/100. These are agent
reference-review scores, not physical accuracy. Overall completion remains false:
the lower official maximum and actual compound hinge translation are unresolved.

Current sources and four GLBs: models/lg/refrigerators/G646GBB341.AKOR/source/v2
and web. 345 shared interior/detail solids, 368 CAD bodies and 371 GLB meshes
(three extra graphic inscriptions). Original baseline/handoff hashes preserved.

CAD status: Archive reopening, parameter edit/revert, bounds and feature health passed.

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
