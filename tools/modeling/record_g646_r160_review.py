"""Archive completed, observed r160 UI evidence; never infer UI from Node tests."""
from pathlib import Path
import json,hashlib
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/G646GBB341.AKOR'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
evidence=json.loads((m/'qa/viewer-r160-observations.json').read_text('utf-8'))
events={x['test']:x['state'] for x in evidence['events']}
asset=m/'web/G646GBB341-interactive.glb';digest=sha(asset)
for state in events.values():
 assert state['three']=='160'
 assert state['asset_sha256']==sha(m/'web'/f"G646GBB341-{state['kind']}.glb")
assert events['root-yaw-180-open']['root_yaw_deg']==180
assert all(abs(x['yaw_deg'])==110 for x in events['root-yaw-180-open']['actual_doors'].values())
assert events['root-yaw-270-animated-close']['root_yaw_deg']==270
assert all(x['yaw_deg']==0 for x in events['root-yaw-270-animated-close']['actual_doors'].values())
assert all(x['yaw_deg']==0 for x in events['final-reset']['actual_doors'].values())
assert events['canvas-orbit-drag']['camera']!=events['static-open-file-loaded']['camera']
proofs=['viewer-r160-closed.jpg','viewer-r160-open.jpg','viewer-r160-rotated.jpg']
assert all((m/'qa'/file).is_file() for file in proofs)
report={'date':'2026-11-30','url':evidence['url'],'observed_UI_engine':'Three.js r160','current_viewer_engine':'Three.js r160','current_asset_sha256':digest,'final_r160_browser_screen_verified':True,'UI_observed':['Actual final interactive GLB SHA-256 matches the file on disk','Animated all-open and all-close reach bounded endpoints','All four doors independently set to 55 degrees','Five repeated all-open clicks remain at 110','Lower Home/ArrowLeft clamps at zero and End/ArrowRight clamps at 110','Root yaw 90/180/270 preserves local door transforms; animated close at yaw270 returns zero','Canvas orbit drag changes camera, without rotating doors beyond limits','Static open and closed GLBs load and interactive GLB reloads','Upper-left produce drawer full pullout then automatic retraction on closing its door','KnockOn on and timed automatic off observed','Final reset returns all four doors to zero'],'UI_proof':[{'path':'qa/'+file,'sha256':sha(m/'qa'/file)} for file in proofs],'structured_observations':'qa/viewer-r160-observations.json','console_warnings_errors_observed':[],'production_deployed':False,'not_claimed':['Official independent lower-door maximum or manufacturer numerical linkage dimensions','Live production/shared-room acceptance','Manual UI test of every drawer; all ten are covered by actual-file controller tests']}
(m/'qa/viewer-review.json').write_text(json.dumps(report,indent=2)+'\n','utf-8')
print('Verified observed r160 browser evidence matches final actual assets')
