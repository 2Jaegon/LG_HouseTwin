# Resume G646GBB341.AKOR

Last checkpoint: revised F3D/STEP/BLEND and four real GLBs; editable-source reopen,
nominal dimensions, imported door/drawer clips and independent viewer checked.
WIP: closed 72.5 / open 71.25 out of 100; both must reach 90.

Current editable file: `models/lg/refrigerators/G646GBB341.AKOR/source/v2/G646GBB341-v2.blend`.
Corresponding F3D/STEP and geometry metadata are beside it / in metadata.
Do not rerun the exterior builder over this interior checkpoint.

Next concrete work:

1. Read `qa/checklist.json`, the two comparison images and `references/sources.json`.
2. Tune glass/basket transmission, warmer beige and reference lighting first.
3. Refine folding shelf, top freezer bin/ice tray, gasket and concealed grip profiles.
4. Review remaining manual illustration variants and official feature video.
5. Check intermediate door/basket interference, then repeat current-source export
   and actual GLB reimport QA. Update scores without removing rubric items.
6. Finish this representative model before M876GBB582 and P606GBB092.

Commands (repository root, PowerShell):

```powershell
git status --short --branch
git log -5 --oneline
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' --background --python tools/modeling/export_g646_current.py
python tools/modeling/inspect_g646_glb.py
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' --background --python tools/modeling/verify_g646_motion.py
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' --background --python tools/modeling/render_g646_qa.py -- open
cd tools/modeling/viewer
npm install
cd ../../..
python -m http.server 8766 --bind 127.0.0.1
```

Viewer: http://127.0.0.1:8766/tools/modeling/viewer/ . Dependencies are pinned;
node_modules is excluded. This is local-only QA, with no web deployment.

The full input handoff remains untouched outside the repository. Exact input
paths and SHA256 are in metadata/lineage.json. The 247-SKU queue is not a list
of completed products or a claim about the entire current LG catalog.
