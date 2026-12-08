# WD523VCT actual model revision and four-SKU manual rules

Base checkpoint: 4cf257d0. Scope: WD523VCT geometry/print/material, WD523VCT/WD523VHT/WD520VCT/WD520VHT manual rules. Other appliance files unchanged. This is a follow-up delta, not a complete new 30-model delivery.

## Evidence and status
- Fusion four parts amended, F3D and STEP reopened, STEP-derived geometry passed through Blender, BLEND reopened and final GLB reimported. Seven mesh bounds compared with CAD recipe; official body dimensions are distinct from assembly bounds.
- Fixed 100-point rubric: 57.5/100, not passed. Tray comparison unreviewed (5 points remain in denominator). Missing side cover seam, front lower seam and base feet; photo lighting/perspective not calibrated. See comparison.html and appearance-review.json. Photo-estimated details do not certify collision or installation.
- Manual pages 4,7,21,22,24,32 reviewed for four exact matching model families. Wall 100 mm, ambient 5–35 C, water pressure 147–780 kPa, cold potable water, 220 V, outlet use and grounding, drainage and filter access are separate rules. Filter clearance and hose limits remain unknown. No whole-installation approval.
- Editor: server startup reported 127.0.0.1:4195, same-PC HTTP failed WinError 10013. Existing browser error page then blocked by URL policy; stopped. No security change. This is environment-blocked, not an actual editor pass. No publish/push/deploy.

## Apply to an isolated developer copy
1. Keep the prior delivery and back up every target listed in apply-manifest.json. Verify its expected-before hash. If it differs, stop replacement and merge the water changes against the current file.
2. Apply only listed purifier files. For a web repository, the overlay/dist entries map to dist. Python files belong to the purifier service package, not the static web root.
3. Merge index-delta.json by models key and catalog-delta.json by sku. They contain one model index entry and four contract entries. Never replace the complete editor index/catalog/viewer.js/remodel.js.
4. Restart the purifier service. Run Python unittest discovery in tools/water and node tools/water/test_actual_glb_controls.mjs in the complete existing workspace. The delta requires that baseline workspace; it is not a standalone viewer.
5. Actual editor acceptance remains required: catalog/GLB hash, selected countertop, preview-only 70-mm travel, two-instance isolation, missing utilities, result evidence, save/refresh. Capture build ID and screenshots before counting a pass.

## Revert
Restore backed-up listed files and only the changed SKU records. Do not overwrite another appliance or whole shared index. Restart only the purifier service.

## Regenerate source
Preserved source/before-wd523-photo local backups are not in this delta. Open the included F3D to inspect final CAD. fusion_wd523_photo_refine.py documents the four edits and exports STEP; run via the existing Fusion runner in the original workspace. Reopen STEP and export its OBJ. blender_wd523_photo_refine.py uses that OBJ, existing scene and the packed official control texture to export GLB. audit_wd523_bounds.py checks final GLB mesh bounds. Files use CAD mm/Z-up/-Y-front, Blender m/Z-up/-Y-front, GLB m/Y-up/+Z-front. Unknown connection and pivot dimensions stay unverified.
