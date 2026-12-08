# HouseTwin purifier 30: source-detail export correction

Base checkpoint 36e9b0ea. Includes desktop 20 / built-in 8 / floor 2, retaining original SKU separation and source files. This checkpoint fixes missing Blender modifier geometry in web GLBs and refines WD523VCT case detail in Fusion/STEP/Blender. WS511SH vertical metal surface receives a photo-based normal texture; CAD unchanged for that material-only change.

Acceptance is NOT 30/30: source mesh correspondence is separate from official appearance, complete installation evidence and actual editor acceptance. See inventory.json and PROGRESS.md. Unknown connection positions, service clearances, physical pivot paths and hose limits remain unknown. No synthetic installation permission is inferred from preview geometry.

Apply to an isolated editor/service copy. Verify listed prior hashes; if a target differs, merge only purifier changes. Merge integration/water/index-delta.json by models SKU and catalog-delta.json by products SKU. Never overwrite a complete shared index, viewer.js or remodel.js. The included water-only JS belongs in the corresponding dist/js location; service Python remains in its existing water module. Models map to dist/models/products/water-purifiers and contracts to catalog/water-purifiers, following the existing integration README. Preserve all unrelated appliance files.

Verification: run Python unittest discovery under tools/water; node tools/water/test_actual_glb_controls.mjs. Blender export_evaluated_30.py compares final triangles and bounds with evaluated source and checks existing GLB pivots. Actual editor is still blocked at same-PC HTTP connect (WinError 10013), with a prior browser URL-policy stop. No security settings changed and no repeated bypass attempt. Captures here are Blender renders, not editor screenshots.

Rollback: restore backed-up purifier assets/modules and only changed SKU catalog/index records. Restore prior hashes from apply-base.json. Do not restore whole shared application files.

Re-export: open the existing F3D/STEP sources; WD523VCT native-case-reopen.json documents the amended fourteen solids. Open each BLEND; export GLB with export_apply=True, m/Y-up/+Z-front, preserving node hierarchy. CAD uses mm/Z-up/-Y-front. Photo-derived details and normal textures are appearance approximations, not certified mounting geometry. Do not blindly rerun historical generation scripts over newer reviewed originals.
