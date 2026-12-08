from pathlib import Path
import json,zipfile,hashlib
R=Path(__file__).resolve().parents[2];D=R/'docs/water/evaluated-30';T=R.parent/'HouseTwin-kimchi-20261203'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
readme='''# HouseTwin purifier 30: source-detail export correction

Base checkpoint 36e9b0ea. Includes desktop 20 / built-in 8 / floor 2, retaining original SKU separation and source files. This checkpoint fixes missing Blender modifier geometry in web GLBs and refines WD523VCT case detail in Fusion/STEP/Blender. WS511SH vertical metal surface receives a photo-based normal texture; CAD unchanged for that material-only change.

Acceptance is NOT 30/30: source mesh correspondence is separate from official appearance, complete installation evidence and actual editor acceptance. See inventory.json and PROGRESS.md. Unknown connection positions, service clearances, physical pivot paths and hose limits remain unknown. No synthetic installation permission is inferred from preview geometry.

Apply to an isolated editor/service copy. Verify listed prior hashes; if a target differs, merge only purifier changes. Merge integration/water/index-delta.json by models SKU and catalog-delta.json by products SKU. Never overwrite a complete shared index, viewer.js or remodel.js. The included water-only JS belongs in the corresponding dist/js location; service Python remains in its existing water module. Models map to dist/models/products/water-purifiers and contracts to catalog/water-purifiers, following the existing integration README. Preserve all unrelated appliance files.

Verification: run Python unittest discovery under tools/water; node tools/water/test_actual_glb_controls.mjs. Blender export_evaluated_30.py compares final triangles and bounds with evaluated source and checks existing GLB pivots. Actual editor is still blocked at same-PC HTTP connect (WinError 10013), with a prior browser URL-policy stop. No security settings changed and no repeated bypass attempt. Captures here are Blender renders, not editor screenshots.

Rollback: restore backed-up purifier assets/modules and only changed SKU catalog/index records. Restore prior hashes from apply-base.json. Do not restore whole shared application files.

Re-export: open the existing F3D/STEP sources; WD523VCT native-case-reopen.json documents the amended fourteen solids. Open each BLEND; export GLB with export_apply=True, m/Y-up/+Z-front, preserving node hierarchy. CAD uses mm/Z-up/-Y-front. Photo-derived details and normal textures are appearance approximations, not certified mounting geometry. Do not blindly rerun historical generation scripts over newer reviewed originals.
'''
(D/'README.md').write_text(readme,'utf8')
base=[]
for root in ['models/lg/water-purifiers','tools/water','integration/water']:
 for p in (R/root).rglob('*'):
  if not p.is_file() or any(x.startswith('before-') or x=='__pycache__' for x in p.parts) or p.suffix in ['.pyc','.log','.blend1']:continue
  if root=='integration/water' and p.name in ['viewer.js','remodel.js']:continue
  q=T/p.relative_to(R)
  if not q.exists() or sha(p)!=sha(q):base.append(dict(path=p.relative_to(R).as_posix(),before_sha256=sha(q) if q.exists() else None,after_sha256=sha(p)))
(D/'apply-base.json').write_text(json.dumps(base,indent=2),'utf8')
outputs=[]
for kind in ['source','web']:
 out=R.parent/f'HouseTwin-water-30-evaluated-{kind}-20261208.zip';assert not out.exists();files={}
 def add(p):
  if p.is_file() and p.suffix not in ['.pyc','.log','.blend1'] and not any(x.startswith('before-') or x=='__pycache__' for x in p.parts):files[p.relative_to(R).as_posix()]=p
 for root in ['docs/water','tools/water']:
  for p in (R/root).rglob('*'):add(p)
 for f in (R/'models/lg/water-purifiers').iterdir():
  if not (f/'metadata/contract.json').exists():continue
  for folder in ['metadata','qa']:
   for p in (f/folder).rglob('*'):add(p)
  if kind=='source':
   for p in (f/'source').glob('*'):add(p)
  else:add(f/'web'/(f.name+'.glb'))
 if kind=='web':
  for n in ['index-delta.json','catalog-delta.json','base-files.json','preservation.json']:add(R/'integration/water'/n)
  for root in ['integration/water/catalog','integration/water/patches']:
   for p in (R/root).rglob('*'):add(p)
  for p in (R/'integration/water/overlay/dist/js').glob('water-*.js'):add(p)
 manifest=[]
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  z.write(D/'README.md','README.md')
  for name,p in sorted(files.items()):z.write(p,name);manifest.append(dict(path=name,sha256=sha(p),bytes=p.stat().st_size))
  z.writestr('manifest.json',json.dumps(manifest,indent=2))
 with zipfile.ZipFile(out) as z:assert z.testzip() is None
 outputs.append(dict(path=str(out),sha256=sha(out),bytes=out.stat().st_size))
(D/'delivery.json').write_text(json.dumps(outputs,indent=2),'utf8');print(json.dumps(outputs))
