"""Transcribe the actually observed27-model r160 UI result; pin current GLB hashes."""
from inspection_intake import R,read,write,sha
OBSERVED=[
('G646GBB341.AKOR',37,'bd6594e9cf1edd420ab9aaf6cd9af7e572450027b7c0d081fd3b0ed5d3404268'),
('T876MEE1H1.CKOR',38,'bbbcd3f97ebec483179057313fbab7637e798a4cf53732a8e5316b4d3e8ff514'),
('M876GBB582.AKOR',42,'cdf9ece2718fef90ee0ebb1b6927b405124863a18fe78fdb178f81c3f31f90b2'),
('P606GBB092.CKOR',27,'ef1f7e60f9e9a72d650da7f2144c29d9957483426936ba5ab9ac92faed566b79'),
('A202S.AKOR',25,'4eb5a4f498f1cfc0e32299ef929a834b506dfaaea889b0db2a2b7822330dcaf3'),
('A202W.AKOR',25,'515bccb1abed03a102a5e99fce200abec6d46c90da1bb93af05d0dd681856129'),
('B053S14.AKOR',18,'f9e0290eb332e246fc85f49ca53f7d34a86873ca88c5b7e95479b4b47ce5d5fb'),
('B053W14.AKOR',18,'13bbde298a933e1adb87a479f0c1e210d6252763ecb72e69095ce93a22b32f97'),
('B103S14.AKOR',18,'5c7692b3ceef121e7fbec19088fc0f0d86a28cc3c60b5f99b1f4154082a4ef54'),
('D646GBB041.CKOR',28,'98557a750c9064731029df56c753e99f539392068d0b607094ab7e073a51fc9f'),
('G646GBB031.AKOR',37,'11c9a157e2bacb354e4499e3c93bce69b74404a3de14c24e690a377ad61205fe'),
('G646GBB021.AKOR',37,'ac26f1cb0ea27cdb018c0ab8f5e08cc916a699ac427d90257d03348a7bb19072'),
('G646MEE021.AKOR',37,'a16966bb6d9f5eaa4999afe86dfd68864d3d762cc0c4a3bab6eb2ee4d260c414'),
('D646MEE021.CKOR',28,'9eed25c358190290f7b27fe1e9a303ad2875e220adbdf8f714f82526e0a1d7ef'),
('H876GBB111.CKOR',38,'f2f30998ba0da4a2f3798e7e00541f05a8000059ae7d82453396a623d44d0d3d'),
('Q405MEE131.AKOR',26,'565ae2469831e11b0e0d23f74de2a939b9adfc9298b00e2516bff37fa4b82aea'),
('S836MDS002.CKOR',25,'15e47be35efc34d772b698f414efe39336d532bc202ddfc7ef31f399b876955c'),
('T876MEE012.CKOR',35,'7383164470e3e0bb756e035f77d3f7a062ba172d0c7417c86c9a6d66bd67e87e'),
('T876MQQ1H1.CKOR',38,'6ec160d5aaabb9e5169b072debf6cf5e02634d79b85e6fdce441cb4de86ba059'),
('H876GBB011.CKOR',35,'ff24799d83a9b4611665df85eeae1b0b3fe7f1317efcbb9b0992f19a8ba6a9d6'),
('Q405MEE133.AKOR',26,'7f4b5b406dc7b2aabfce0f9203d33fc2ba409679f864274e8237555f6168384a'),
('D646SLL041.CKOR',28,'d9d8d0e53c7c8c5f6ea1e77810c49631c4c5313715d2c0186d48ec4a54ca9e50'),
('S834MEE111.CKOR',28,'4d91130e2946e2ab82aee40c88532fa18c594bc7035d94bd0c93a7370c473dcc'),
('M876GBB231.AKOR',41,'5e594820c903fb850814cbf6963b32d07351a0d921717d419768213a17dd4167'),
('S836MEE022.CKOR',25,'4622526f0af7cbb717706b556c80131aa23d25c49bd1ff66da987106c0485fb1'),
('M616GBB0M1.AKOR',35,'63c1614148b8bd5e9fe535604cf4bf93f1a47dbc2b338efc689a42de24222a41'),
('T873MEE111.CKOR',38,'8db37ef8625d28b1ab9e526b8f662c49e023eae579da518208c5cba38f38e042')]
assert len(OBSERVED)==27 and sum(n for _,n,_ in OBSERVED)==833
for sku,steps,digest in OBSERVED:
 m=R/'models/lg/refrigerators'/sku;c=read(m/'metadata/inspection-contract.json');assert sha(m/c['asset'])==digest
 write(m/'qa/inspection-v1/viewer-review.json',dict(sku=sku,passed=True,actual_browser_UI_verified=True,observed_date='2026-12-02',three_revision=160,asset_sha256=digest,steps=steps,source='Live inspection.html27/27 batch result read through CUA; hashes and steps transcribed from rendered DOM, not inferred from Node',operations=['each door45/max720 clamp/close','individual drawers with parent guards','two clones independent; B movement does not alter A and vice versa','root yaw0/90/180/270/360 and explicit forward50mm; reset preserves placement','six independently rendered cabinet/obstacle/neighbor scenes; physical verdict pending','actual complete reconstructed interval enclosure and stale-result invalidation'],same_top_camera_additional_manual_review=[0,45,90,110] if sku=='G646GBB341.AKOR' else [0,45,90,135] if sku=='T876MEE1H1.CKOR' else None,console_errors=[],production_connected=False,field_verified=False,physical_installation='needs_verification'))
write(R/'docs/modeling/inspection-viewer-review.json',dict(passed=True,actual_browser_UI_verified=True,models=27,steps=833,three_revision=160,console_errors=[],model_switching_verified=True,observed=OBSERVED,production_connected=False,field_verified=False))
print('ACTUAL_INSPECTION_UI_RECORDED',27,833)
