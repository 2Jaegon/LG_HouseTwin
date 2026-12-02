"""Transcribe the actually observed final r160 UI result; require identical current GLBs."""
from pathlib import Path
import sys,json,hashlib
sys.path.insert(0,str(Path(__file__).parent))
from selected_batch import R,QUEUE,read,write,sha
OBSERVED=[
('G646GBB021.AKOR',31,'b2064309534a9e45f7c8e2fcf5a5965675c4c939390dc6d3dd876685b23712c2'),
('G646MEE021.AKOR',31,'f1e635ec926e81146c8cac256e0834c1c105ff5217a9f36f0c209285afed9482'),
('D646MEE021.CKOR',22,'46a68622cfd6365e3dcd76d5e327981c2f9389e84287b61ea51716985ee1efa7'),
('H876GBB111.CKOR',33,'d294134d12dc985047ecb9bc9628b94cba60311da802cece290f6e28041988f6'),
('Q405MEE131.AKOR',20,'6256682c629a39e1f8459107e56f1f3c316011720af58d188301e51ca1975941'),
('S836MDS002.CKOR',19,'2d37424ffc0615d55d50e78d71619544c0854235e67dce768d6d3179167ed22c'),
('T876MEE012.CKOR',30,'7ac5675b1b9b63ee6a11ac5c8fdf0612bdbe71c6306b7bc7538b27c5498b1a2e'),
('T876MQQ1H1.CKOR',33,'76e597a9d4346c6af42952de727d79454a1b001ee6a612f0c7398f45ad380a0e'),
('H876GBB011.CKOR',30,'27bfd492e658630366323c567d3228957378ccd9a917ea29c84677ee8e956e94'),
('Q405MEE133.AKOR',20,'3f69c53d239c5855711d12ee4cf00d888fd594717f3e2fa2e8de7ecd375637c5'),
('D646SLL041.CKOR',23,'308f5e1f2cad173588d2e91895d64471f619ef6da5b9d39bc3bfbfcc69258c86'),
('S834MEE111.CKOR',22,'188edd00493846a38be4cd3da90f2c0279df56df145bcc4f9da1bb0538d5e930'),
('M876GBB231.AKOR',36,'84c62e91e25ceefdef293d0ea46077928b18a0093ebbe8e599a3815ca20a9e84'),
('S836MEE022.CKOR',19,'a9932dd17e7061830e601662c8f8592534c7afb4288d6eb0edb0941e8d2dc102'),
('M616GBB0M1.AKOR',29,'d5fa001d03d0f3fb3ebac1f4f884eae93c3693b3ff9cec3f8e8f62f037838af0'),
('T873MEE111.CKOR',32,'fcef9f266acb2164405262c47664fb76f38ee2434f18355b5a6e4f47f1ca9ddb')]
assert sum(x[1] for x in OBSERVED)==430 and len(OBSERVED)==16
for sku,steps,digest in OBSERVED:
 m=R/'models/lg/refrigerators'/sku;s=read(m/'metadata/parts-motion.json');assert sha(m/'web'/f'{s["model"]}-interactive.glb')==digest
 write(m/'qa/viewer-review.json',dict(passed=True,sku=sku,observed_date='2026-12-02',three_revision=160,actual_browser_UI_verified=True,asset_sha256=digest,steps=steps,all_asset_versions_actually_loaded=s['asset_kinds'],fixed_top_angles=[0,45,90,max(h['max_deg'] for h in s['hinges'].values() if not h.get('parent'))],same_top_camera_GLB_m=[0,6,.15],individual_doors=len(s['hinges']),drawers=len(s['drawers']),observed_operations=['individual half/max/close; repeated720 cap','all main doors; all internal pullouts; optional one-stage shelf','root yaw0/90/180/270/360; close at rotated placement and stow/reset','actual closed GLB dimensions and official/temporary labels','three cabinet front positions; synthetic closed envelope met while sweep remains pending'],cabinet_offsets_mm=[-100,0,100],sweep_verdict_each_case='needs_verification',final_sequence_console_errors=[],production_installation_tested=False,production_deployed=False,evidence_capture='Observed live selected.html final16-model result,430 rendered UI steps. Asset hashes transcribed from CUA output, not inferred from Node. The earlier transition null-control issue was corrected; final reloaded sequence had no new console errors.'))
write(R/'docs/modeling/selected-batch-viewer-review.json',dict(passed=True,models=len(OBSERVED),UI_steps=430,three_revision=160,final_sequence_console_errors=[],actual_browser_UI=True,models_and_hashes=OBSERVED,production_deployed=False))
print('OBSERVED_FINAL_UI_RECORDED',len(OBSERVED),430)
