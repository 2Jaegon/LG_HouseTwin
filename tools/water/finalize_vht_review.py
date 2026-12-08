from pathlib import Path
import json,hashlib,struct,shutil
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers';F=M/'WD523VHT';D=R/'docs/water/WD523VHT-review'
def read(p):return json.loads(p.read_text('utf8'))
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),'utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
review=read(R/'docs/water/WD523VCT-case-review/appearance-review.json')
review.update(sku='WD523VHT',glb_sha256=sha(F/'web/WD523VHT.glb'),previous_score=None,rubric_source='docs/water/WD523VCT-review/rubric.json',status='below_threshold_incomplete_evidence',passed=False)
reasons={'front':'White control face and narrower head agree broadly; foot and seam geometry remain approximate.', 'side':'Side cover exists; base recess and nozzle exposure differ from official photo. Opposite side direction must be aligned for a scored overlay.', 'threequarter':'General silhouette agrees; exact camera projection and rear base details are unverified.', 'panel_outline':'White rectangular control plate follows official front image.', 'body_color':'White material set separately; illumination/white balance are not calibrated.', 'seams':'Case boundaries present; panel thickness and seam depth are photo estimates.'}
for x in review['items']:
 if x['item'] in reasons:x['reason']=reasons[x['item']]
review['comparison_views']=[dict(view=v,official=f'official-{i}.png',render=v+'-after.png',official_sha256=sha(D/f'official-{i}.png'),render_sha256=sha(D/(v+'-after.png'))) for v,i in [('front',1),('side',3),('threequarter',2)]]
review['before_image']='../evaluated-30/WD523VHT/threequarter.png';review['before_after_camera_identical']=False
write(D/'appearance-review.json',review)
alias=dict(sku='WD523VHT',canonical_geometry_sku='WD523VCT',f3d='../WD523VCT/source/WD523VCT.f3d',step='../WD523VCT/source/WD523VCT.step',recipe='../WD523VCT/source/cad-recipe.json',reason='Official WD523VHT front/side/dimension views and common manual support reuse of observed exterior geometry. Finish and control texture remain SKU-specific. Hidden connector geometry and installation conditions are not inherited.',official_body_whd_mm=[168,398,400],source_url='https://www.lge.co.kr/product/water-purifiers/wd523vht',legacy_native_files='WD523VHT.f3d and WD523VHT.step are preserved historical originals, NOT the current render source',native_checks='docs/water/WD523VHT-review/shared-cad-reopen.json')
write(F/'source/current-source.json',alias)
c=read(F/'metadata/contract.json');c['appearance']=dict(score=review['score'],denominator=100,status=review['status'],evidence='docs/water/WD523VHT-review/appearance-review.json',unreviewed_points=5);c['asset'].update(glb_sha256=review['glb_sha256'],roundtrip_evidence='docs/water/WD523VHT-review/roundtrip.json',source_manifest='models/lg/water-purifiers/WD523VHT/source/current-source.json');c['finish'].update(render_hex_approx='#f0efec',render_color_basis='WD523VHT official photo approximation, not measured color');write(F/'metadata/contract.json',c)
raw=(F/'web/WD523VHT.glb').read_bytes();gltf=json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]]);nodes=[n['name'] for n in gltf['nodes'] if n.get('name')];pm=read(F/'metadata/parts-motion.json');pm.update(node_names=nodes,glb_sha256=review['glb_sha256']);write(F/'metadata/parts-motion.json',pm)
write(R/'integration/water/catalog/water-purifiers/WD523VHT.json',c)
p=R/'integration/water/catalog-delta.json';cat=read(p);cat['products']=[c if x['sku']=='WD523VHT' else x for x in cat['products']];write(p,cat)
p=R/'integration/water/index-delta.json';index=read(p);index['models']['WD523VHT'].update(parts=nodes,glb_sha256=review['glb_sha256'],appearance_verified=False);write(p,index)
for p in (R/'integration/water/overlay').rglob('WD523VHT.glb'):shutil.copy2(F/'web/WD523VHT.glb',p)
(D/'PROGRESS.md').write_text('''# WD523VHT and field-route checkpoint

Base: 3c71722c. WD523VHT now uses the photo-matched shared WD523VCT CAD geometry with its own white Blender material and official control texture. Existing native originals are preserved; current-source.json identifies the actual shared F3D/STEP. No CAD duplicate was created for a finish change.

External views: 62.5/100, below >90 threshold; tray evidence missing, base/nozzle/seam details approximate, camera projection differs. All 30 still require acceptance; 0/30 appearance pass, 0/30 whole installation evidence verified, 0/30 captured actual editor pass.

WD523VCT official Q&A supplies a field-dependent hose policy, not a numeric maximum. Exact current endpoints/path, installation pose, dated installer record, pressure and drainage-layout checks are required for that row. A successful row cannot approve the entire installation. Policy not copied to VHT.

Service startup import is idempotent in the existing base, so no speculative restart fix was made. Actual editor remains blocked at local HTTP/browser access as previously recorded; no security settings changed and no production deployment.

Next: exact matched camera/tray references and remaining photo differences, followed by missing SKU-specific connector/service data. Continue from this checkpoint without overwriting other appliance files.
''','utf8')
print('Updated VHT model, source alias, metadata, index and catalog')
