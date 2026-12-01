"""Save meaningful A202 stages; WIP checkpoints do not grant final approval."""
from pathlib import Path
import json,hashlib,sys
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/A202S.AKOR';stage=sys.argv[1];spec=json.loads((m/'metadata/parts-motion.json').read_text('utf8'))
def read(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,q):p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
for path,q in [('source/v2/A202S-v2.blend','blend-reopen.json'),('source/v2/A202S-v2.f3d','fusion-reopen.json')]:
 t=read(m/'qa'/q);assert t['passed'] and t['source_sha256']==sha(m/path) and t['shared_parts_checked']==20+len(spec['parts'])
assert read(m/'qa/fusion-reopen.json')['step_sha256']==sha(m/'source/v2/A202S-v2.step')
file_test=read(m/'qa'/('closed-file-check.json' if stage=='closed' else 'motion-regression.json'));asset=m/'web'/('A202S-closed.glb' if stage=='closed' else 'A202S-interactive.glb');assert file_test['passed'] and file_test['asset_sha256']==sha(asset)
if stage=='closed':
 q=read(m/'qa/closed-render-config.json');assert q['source_sha256']==sha(m/'web/A202S-closed.glb');remaining=['Add six clear drawer tiers and upper opaque ice tier with real hollow bodies','Add molded door liner and seven bounded pulls; verify source parity/clearances','Finish actual GLB renders/frozen32 rubric/r160 review and package'];description='Actual original exterior corrected;28 shared CAD-BLEND solids plus7 editable text graphics, exact closed GLB dimensions and actual source reopen verified'
else:
 remaining=['Inspect final actual-GLB reference renders','Complete fixed32 rubric, real r160 UI gate and developer package'];description='Full internal geometry and bounded main-door/seven-drawer motion saved; actual source and exact r160 programmatic checks passed'
report={'stage':stage,'saved':True,'final_visual_approval':False,'shared_solids':20+len(spec['parts']),'source_and_actual_GLB_checks_passed':True,'asset_sha256':sha(asset),'remaining':remaining,'official_max_angle_deg':None,'software_door_cap_deg':135,'all_drawer_strokes_temporary':True};dump(m/'qa'/f'{stage}-checkpoint.json',report)
p=read(r/'docs/modeling/progress.json');x=p['models']['A202S.AKOR'];x.update(status=stage+'_saved_remaining_WIP',last_completed_stage=description,remaining=remaining,next_resume='Continue remaining WIP now, in the same request. Preserve provisional limits and pending actual-browser gate.');dump(r/'docs/modeling/progress.json',p)
(r/'docs/modeling/NEXT.md').write_text(f'''# Active A202S.AKOR — {stage} checkpoint

{description}.
Exact product/manual15 envelope600x1383x629, E599 without30mm rear projection.
Retained12 original CAD components/85 original history items and20 BLEND meshes;
eight prior BLEND-only exterior details now have editable CAD counterparts.
Fixed rubric: initial research commit a365119,32 items, no weights changed.
Official maximum angle and runner strokes remain unknown;135 cap/photo125 and
drawer275/bottom245/ice220mm are temporary. Manual F/G lengths are envelope targets,
not confirmation of angle or factory axes. No Fit&Max path used for this freezer.

Continue now: {'; '.join(remaining)}.
Computer-use bridge service_info failed at intake; retry actual r160 UI at the end.
Do not claim full UI approval from programmatic tests. P606 pending record remains.
No deployment. Finish WIP through handoff in this request and push each stage.
''','utf8');print(json.dumps(report))
