# Resume G646GBB341.AKOR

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
