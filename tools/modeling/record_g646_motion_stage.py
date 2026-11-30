"""Record the motion implementation checkpoint; final UI evidence is separate."""
from pathlib import Path
import json
r=Path(__file__).resolve().parents[2]
p=r/'docs/modeling/progress.json';data=json.loads(p.read_text('utf-8'));x=data['models']['G646GBB341.AKOR']
x.update(status='motion_implemented_final_browser_evidence_pending',complete=False,last_completed_stage='Guide-constrained translating/rotating BLEND/GLB and controller; source reopen, serialized path/mullion parity, actual r160 loader and cabinet envelope checks passed',remaining=['Archive final r160 browser UI evidence and developer package','Manufacturer evidence: independent freezer maximum and numerical internal hinge geometry remain unpublished'],next_resume='Finish final r160 UI evidence and web package; do not continue interior micro-detail design')
x['door_opening'].update(guide_path_profile='metadata/hinge-motion.json',official_numeric_hinge_geometry=False,all_four_serialized_translation_parity=True,source_jamb_envelope_intersections=0)
p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf-8')
(r/'docs/modeling/NEXT.md').write_text('''# G646 motion checkpoint

Current interior design is accepted by the user. Keep the refined source and
do not continue micro-detail work or roll back to 0cab1f2.

Motion implementation passed actual-file checks: 4 translated/rotated doors,
15 serialized clips including coordinated mullion, 10 drawers, clamp/sign,
3 static poses, editable BLEND reopen and unchanged CAD geometry parity.
Exact G646 installation endpoint is reconstructed; it is not factory linkage CAD.
Upper official max 110 degrees; lower official max remains null, software cap 110.

Next: archive final actual r160 browser open/close and root/camera rotation proof,
update final status and package, then commit/push QA stage. No live deployment.
Local viewer: python tools/modeling/serve_viewer.py --port 8767.
''','utf-8')
print('Motion checkpoint recorded; final browser/package stage pending')
