# Active: M876GBB582.AKOR — foundation revised WIP

G646 accepted handoff: keep lower official_max=null, software0..110 and documented
reconstructed path. Its delivery_complete is true; official-data gate stays false.

M876 now has actual revised F3D/STEP/BLEND and4GLBs. Baseline b125 originals remain
unchanged.272 shared parts /292solids-meshes,6door nodes (4full+2outer),9drawers,
16clips. CAD archive reopen, width edit/revert, BLEND reopen/vertex edit/revert,
shared bounds and exact r160 GLB/controller checks passed. See qa/*.json.

Next: open http://127.0.0.1:8767/tools/modeling/viewer/m876.html in actual browser.
Test right/left outer MagicSpace with main closed; combined main+outer; independent
full doors, reset, drawers, KnockOn and product/camera rotation. Archive evidence.
Then refine M876-specific basket/bin profiles and ice units against gallery09/11;
score the frozen32-item checklist. No visual90-point pass has been assigned.
Upper main official135; lower cap135 and outer cap110 remain software-only.
Do not apply G646 Fit&Max translating hinge to M876 freestanding.
Scripts: revise_m876_blender.py, revise_m876_fusion.py, verify_m876_blend.py,
verify_m876_fusion.py and viewer/verify-m876.mjs. Preserve CAD/BLEND parity.
