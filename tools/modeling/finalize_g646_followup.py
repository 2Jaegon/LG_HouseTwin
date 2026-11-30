"""Record the additional CUA observations and focused actual-GLB regression."""
from pathlib import Path
import json,hashlib,subprocess,re
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/G646GBB341.AKOR'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text('utf-8'))
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf-8')
asset=m/'web/G646GBB341-interactive.glb';digest=sha(asset)
pointer=subprocess.check_output(['git','show','d6766e4:models/lg/refrigerators/G646GBB341.AKOR/web/G646GBB341-interactive.glb'],cwd=r,text=True)
assert re.search(r'oid sha256:([0-9a-f]{64})',pointer).group(1)==digest
test=read(m/'qa/freezer-followup.json');assert test['passed'] and test['asset_sha256']==digest
assert test['source_review_sha256']==sha(m/'references/installation/followup-20261130.json')
image=m/'qa/viewer-r160-freezer-followup.jpg';assert image.is_file()
# These states were inspected in CUA AX output and screenshots in this turn.
# This is a human-readable observation record, not a claim of a Playwright run.
review={'date':'2026-11-30','method':'Agent recorded from actual CUA accessibility/screenshot observations; visible DOM diagnostic is backed by actual loaded GLB nodes','url':'http://127.0.0.1:8767/tools/modeling/viewer/','three_revision':160,'asset_sha256':digest,'passed':True,'binary_unchanged_since':'d6766e4','observed_UI_checks':[
 {'test':'closed','all_four_signed_degrees':[0,0,0,0]},
 {'test':'independent_freezer_and_upper_unchanged','signed_degrees_upperL_upperR_lowerL_lowerR':[0,0,-55,110],'lower_right_ArrowRight_stays_at110':True},
 {'test':'opposite_freezer_and_zero_clamp','signed_degrees_upperL_upperR_lowerL_lowerR':[0,0,-110,0],'lower_right_Home_ArrowLeft_stays_zero':True},
 {'test':'both_freezer_open_upper_closed','signed_degrees_upperL_upperR_lowerL_lowerR':[0,0,-110,110],'lower_local_x_m':[-.373545,.373545],'lower_local_z_m':.304819},
 {'test':'all_open_root90_and_repeated_open_root180','root_yaw_degrees':[90,180],'all_doors_remain_bounded_at110':True},
 {'test':'animated_close_after_rotating_root270','following_front_reset_all_doors_zero':True},
 {'test':'canvas_orbit','camera_before_m':[0,.96,4.8],'camera_after_m':[6.576,7.44,-3.411],'doors_remain_zero':True},
 {'test':'final_reset','all_four_signed_degrees':[0,0,0,0]}],
 'proof':{'path':'qa/viewer-r160-freezer-followup.jpg','sha256':sha(image)},'console_log_recheck_performed':False,'numeric_official_freezer_max_deg':None,'software_cap_deg':110,'factory_linkage_claim':False,'production_deployed':False}
dump(m/'qa/freezer-r160-review.json',review)
p=read(r/'docs/modeling/progress.json');x=p['models']['G646GBB341.AKOR']
x['official_motion_followup'].update(status='official_sources_and_r160_repeat_verified_data_limit_retained',focused_regression='models/lg/refrigerators/G646GBB341.AKOR/qa/freezer-followup.json',actual_browser='models/lg/refrigerators/G646GBB341.AKOR/qa/freezer-r160-review.json',r160_browser_verified=True,integer_angle_samples=test['integer_angle_samples'],software_cap_deg=110,official_freezer_max_deg=None,serialized_vs_driver_max_difference_mm=max(a['max_position_difference_mm'] for a in test['serialized_closing_and_opening']),binary_changed=False)
x['last_completed_stage']='Additional exact support/manual/catalogue review and focused actual-GLB/r160 freezer open-close/root-camera rotation recheck; no new official numeric lower limit found'
x['next_resume']='Official source gap persists after exact support list and live manual recheck. Keep lower official_max_deg null; only update angle/path when G646-specific manufacturer data is available. No further interior design work.'
dump(r/'docs/modeling/progress.json',p)
next_path=r/'docs/modeling/NEXT.md';s=next_path.read_text('utf-8').split('\n## Additional official-source review')[0]
next_path.write_text(s+'''\n## Additional official-source review and repeat QA completed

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
''','utf-8')
print('Additional source review and observed r160 repeat recorded; no physical limit fabricated')
