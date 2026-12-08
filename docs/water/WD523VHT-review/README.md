# WD523VHT actual model and WD523VCT field-route delta

Requires the existing full 30-model delivery at 3c71722c. This is a reviewed change set, not all-30 acceptance.

Apply only files in apply-manifest.json after checking expected-before hashes. Merge the enclosed index entry and two catalog entries by SKU; never replace the complete editor index, viewer.js or remodel.js. The new water-field-route-controls.js must accompany water-review-controls.js. Copy tools/water Python modules together, restart the isolated development service, and retain all unrelated appliance files.

Source: WD523VHT.blend now reuses WD523VCT native geometry. current-source.json identifies the authoritative shared F3D/STEP; the historical VHT F3D/STEP are preserved but do not generate this revised asset. Shared F3D and STEP reopened with 14 solids each. Body group 168×398×400 mm; exclude outlet/tray from the body measurement. Blender source reopened and final GLB reimported with embedded texture. For re-export open VHT.blend and use glTF GLB, Y-up, apply modifiers, export extras; preserve node names and pivots.

QA: 63 Python tests passed; 30 GLB graph control checks passed (not browser tests). VHT appearance 62.5/100, not passed. Missing tray evidence and approximate nozzle/base/seams; installation and motion geometry are not certified. WD523VCT official Q&A leaves exact hose length to field assessment. No numeric maximum invented or inherited by another SKU. Dated installer record must match endpoints, actual route and pose and include pressure/drain-layout checks.

Actual editor remains environment-blocked at HTTP/browser access. This delta contains no new actual-editor pass. Required next checks: correct GLB hash/color, selected surface, 70-mm preview movement, two-instance isolation, field-route record invalidation after movement, cards and save/refresh. Capture build ID and screenshots before counting acceptance. Whole-installation evidence and appearance >90 also remain incomplete.

Rollback: restore each apply-manifest baseline file and the previous VHT index/catalog entries; remove only newly added water modules after restoring their callers. Keep saved projects and other appliance files. No remote push, merge or deployment performed.
