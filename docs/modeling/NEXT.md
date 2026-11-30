# G646GBB341.AKOR — web motion ready, official data limit retained

The user accepts existing interior design (prior 0cab1f2 level is sufficient).
Keep the newer refined source. No further interior micro-detail work is needed.

Finished: guide-constrained inward translation + rotation in BLEND, GLB and SDK;
four independent doors, ten drawers, coupled mullion, zero/110 clamps;
actual final GLB hash verified in a real Three.js r160 browser; animated
open/close, 55-degree individual controls, product yaw90/180/270, canvas orbit,
static GLB switching, drawer auto-retract, KnockOn and reset observed.
No console warning/error was observed. Current closed/open renders regenerated.

Evidence: models/lg/refrigerators/G646GBB341.AKOR/qa/viewer-review.json and
installation-motion.json; sources in references/installation/motion-research.json.

Remaining official-data gate: the G646 product only states upper maximum110;
the G646 top-plan110/135/442/66 diagram does not independently specify freezer
stop angle or internal lower-hinge geometry. Lower110 stays a software cap and
official_max_deg stays null. Virtual linkage dimensions are derived, not LG CAD.
Legacy M625 built-in108/22 is model-specific; do not generalize it to all
built-in/freestanding refrigerators or substitute it for this G646 Fit & Max.

Resume only when new official model-specific data is available. Update the
profile/limits, regenerate GLB and repeat motion/r160 checks before a new push.
CAD F3D/STEP remain validated editable closed geometry; animation is in BLEND/GLB.

Developer handoff: integration/README.md and package-manifest.json under the model.
Local ZIP: ../output/lg-fridge-refined-20261130/G646GBB341-web-handoff.zip.
Local viewer: python tools/modeling/serve_viewer.py --port 8767.
No production deployment or shared-room modification was performed.

## Additional official-source review and repeat QA completed

Exact support download list (2 entries), live online hinge/freezer topics,
44-page PDF and November2026 catalogue G646 pages were rechecked. All are
consistent with the prior data limit: no independent G646 freezer maximum
or numerical internal linkage law was found. Evidence is in
references/installation/followup-20261130.json. Binary geometry/animation
is unchanged from d6766e4; evidence scope was added to parts-motion metadata.

Focused actual-file regression passed 888 integer angle states across
root yaw0/90/180/270, repeated bad-input cycles, and forward/reverse clips.
Serialized/driver position difference is below0.017mm (software parity only).
Real r160 browser recheck passed freezer0/55/110, independent/paired doors,
repeated limits, animated close, product yaw and camera orbit/reset.
See qa/freezer-followup.json and qa/freezer-r160-review.json.
Only new model-specific manufacturer stop-angle/linkage evidence can close
the remaining official-data gate. Do not substitute generic stopper images,
height adjustment3mm, other-model angles or top-plan pose as that evidence.
