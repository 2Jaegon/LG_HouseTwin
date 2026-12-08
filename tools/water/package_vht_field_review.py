from pathlib import Path
import json,hashlib,zipfile
R=Path(__file__).resolve().parents[2];T=R.parent/'HouseTwin-kimchi-20261203';D=R/'docs/water/WD523VHT-review'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text('utf8'))
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),'utf8')
web=[R/'tools/water'/f for f in ['field_route.py','installation_review.py','test_field_route.py','water-field-route-controls.js','water-review-controls.js']]
web += [R/'integration/water/overlay/dist/js'/f for f in ['water-field-route-controls.js','water-review-controls.js']]
for sku in ['WD523VCT','WD523VHT']:
 web += [R/'models/lg/water-purifiers'/sku/'metadata/contract.json',R/'integration/water/catalog/water-purifiers'/f'{sku}.json']
web += [R/'models/lg/water-purifiers/WD523VHT/metadata/parts-motion.json',R/'models/lg/water-purifiers/WD523VHT/web/WD523VHT.glb']
web += list((R/'integration/water/overlay').rglob('WD523VHT.glb'))
write(D/'apply-manifest.json',dict(base_commit='3c71722c',files=[dict(path=p.relative_to(R).as_posix(),expected_before_sha256=sha(T/p.relative_to(R)) if (T/p.relative_to(R)).exists() else None,after_sha256=sha(p)) for p in web]))
index=read(R/'integration/water/index-delta.json');index['models']={s:v for s,v in index['models'].items() if s=='WD523VHT'};write(D/'index-delta.json',index)
cat=read(R/'integration/water/catalog-delta.json');cat['products']=[v for v in cat['products'] if v['sku'] in ['WD523VCT','WD523VHT']];write(D/'catalog-delta.json',cat)
text='''# WD523VHT actual model and WD523VCT field-route delta

Requires the existing full 30-model delivery at 3c71722c. This is a reviewed change set, not all-30 acceptance.

Apply only files in apply-manifest.json after checking expected-before hashes. Merge the enclosed index entry and two catalog entries by SKU; never replace the complete editor index, viewer.js or remodel.js. The new water-field-route-controls.js must accompany water-review-controls.js. Copy tools/water Python modules together, restart the isolated development service, and retain all unrelated appliance files.

Source: WD523VHT.blend now reuses WD523VCT native geometry. current-source.json identifies the authoritative shared F3D/STEP; the historical VHT F3D/STEP are preserved but do not generate this revised asset. Shared F3D and STEP reopened with 14 solids each. Body group 168×398×400 mm; exclude outlet/tray from the body measurement. Blender source reopened and final GLB reimported with embedded texture. For re-export open VHT.blend and use glTF GLB, Y-up, apply modifiers, export extras; preserve node names and pivots.

QA: 63 Python tests passed; 30 GLB graph control checks passed (not browser tests). VHT appearance 62.5/100, not passed. Missing tray evidence and approximate nozzle/base/seams; installation and motion geometry are not certified. WD523VCT official Q&A leaves exact hose length to field assessment. No numeric maximum invented or inherited by another SKU. Dated installer record must match endpoints, actual route and pose and include pressure/drain-layout checks.

Actual editor remains environment-blocked at HTTP/browser access. This delta contains no new actual-editor pass. Required next checks: correct GLB hash/color, selected surface, 70-mm preview movement, two-instance isolation, field-route record invalidation after movement, cards and save/refresh. Capture build ID and screenshots before counting acceptance. Whole-installation evidence and appearance >90 also remain incomplete.

Rollback: restore each apply-manifest baseline file and the previous VHT index/catalog entries; remove only newly added water modules after restoring their callers. Keep saved projects and other appliance files. No remote push, merge or deployment performed.
'''
(D/'README.md').write_text(text,'utf8')
html='<!doctype html><meta charset="utf-8"><title>WD523VHT review</title><style>body{font:16px sans-serif}section{display:flex}img{width:45%;object-fit:contain}h1{font-size:24px}</style><h1>WD523VHT 62.5/100 — 미통과</h1><p>공식 사진 / 최종 GLB. 투영과 조명이 완전히 동일하지 않음. 물받이 미검수 5점은 분모에 유지.</p>'
for view,i in [('front',1),('side',3),('threequarter',2)]:html+=f'<h2>{view}</h2><section><img src="official-{i}.png"><img src="{view}-after.png"></section>'
(D/'comparison.html').write_text(html,'utf8')
qa=[p for p in D.iterdir() if p.is_file() and p.suffix not in ['.log'] and p.name!='delivery.json']+[R/'docs/water/field-route-review/official-evidence.json']
source=[R/'models/lg/water-purifiers/WD523VHT/source/WD523VHT.blend',R/'models/lg/water-purifiers/WD523VHT/source/current-source.json']+[R/'models/lg/water-purifiers/WD523VCT/source'/f for f in ['WD523VCT.f3d','WD523VCT.step','cad-recipe.json']]+[R/'tools/water'/f for f in ['blender_wd523vht_finish.py','audit_wd523vht_bounds.py']]
receipts=[]
for label,files in [('source',source+qa),('web-delta',web+qa)]:
 out=R.parent/f'HouseTwin-water-VHT-field-{label}-20261208.zip';assert not out.exists()
 unique=sorted(set(files));manifest=[dict(path=p.relative_to(R).as_posix(),sha256=sha(p),bytes=p.stat().st_size) for p in unique]
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for p in unique:z.write(p,p.relative_to(R).as_posix())
  z.writestr('file-manifest.json',json.dumps(manifest,indent=2))
  z.writestr('README.md',text)
 with zipfile.ZipFile(out) as z:assert z.testzip() is None
 receipts.append(dict(path=str(out),sha256=sha(out),bytes=out.stat().st_size))
write(D/'delivery.json',receipts);print(json.dumps(receipts))
