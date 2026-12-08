from pathlib import Path
import json,hashlib,zipfile,difflib
R=Path(__file__).resolve().parents[2];T=R.parent/'HouseTwin-kimchi-20261203';D=R/'docs/water/WD523VCT-review';OUT=R.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),'utf8')
skus=['WD523VCT','WD523VHT','WD520VCT','WD520VHT']
web=[R/'tools/water'/f for f in ['rules.py','water-site-controls.js','test_manual_wd523.py','test_expansion.py']]
web+=[R/'models/lg/water-purifiers'/s/'metadata/contract.json' for s in skus]
web += [R/'models/lg/water-purifiers/WD523VCT/web/WD523VCT.glb',R/'models/lg/water-purifiers/WD523VCT/metadata/parts-motion.json']
web += [R/'integration/water/catalog/water-purifiers'/f'{s}.json' for s in skus]
web += [R/'integration/water/overlay/dist/js/water-site-controls.js']
web += list((R/'integration/water/overlay').rglob('WD523VCT.glb'))
baseline=[]
for p in web:
 q=T/p.relative_to(R);baseline.append(dict(path=p.relative_to(R).as_posix(),expected_before_sha256=sha(q) if q.exists() else None,after_sha256=sha(p)))
write(D/'apply-manifest.json',{'base_commit':'4cf257d0','files':baseline,'merge_only': ['index-delta.json models.WD523VCT','catalog-delta.json products by sku, four entries']})
index=json.loads((R/'integration/water/index-delta.json').read_text('utf8'));index['models']={s:x for s,x in index['models'].items() if s=='WD523VCT'};write(D/'index-delta.json',index)
cat=json.loads((R/'integration/water/catalog-delta.json').read_text('utf8'));cat['products']=[x for x in cat['products'] if x['sku'] in skus];write(D/'catalog-delta.json',cat)
readme='''# WD523VCT actual model revision and four-SKU manual rules

Base checkpoint: 4cf257d0. Scope: WD523VCT geometry/print/material, WD523VCT/WD523VHT/WD520VCT/WD520VHT manual rules. Other appliance files unchanged. This is a follow-up delta, not a complete new 30-model delivery.

## Evidence and status
- Fusion four parts amended, F3D and STEP reopened, STEP-derived geometry passed through Blender, BLEND reopened and final GLB reimported. Seven mesh bounds compared with CAD recipe; official body dimensions are distinct from assembly bounds.
- Fixed 100-point rubric: 57.5/100, not passed. Tray comparison unreviewed (5 points remain in denominator). Missing side cover seam, front lower seam and base feet; photo lighting/perspective not calibrated. See comparison.html and appearance-review.json. Photo-estimated details do not certify collision or installation.
- Manual pages 4,7,21,22,24,32 reviewed for four exact matching model families. Wall 100 mm, ambient 5–35 C, water pressure 147–780 kPa, cold potable water, 220 V, outlet use and grounding, drainage and filter access are separate rules. Filter clearance and hose limits remain unknown. No whole-installation approval.
- Editor: server startup reported 127.0.0.1:4195, same-PC HTTP failed WinError 10013. Existing browser error page then blocked by URL policy; stopped. No security change. This is environment-blocked, not an actual editor pass. No publish/push/deploy.

## Apply to an isolated developer copy
1. Keep the prior delivery and back up every target listed in apply-manifest.json. Verify its expected-before hash. If it differs, stop replacement and merge the water changes against the current file.
2. Apply only listed purifier files. For a web repository, the overlay/dist entries map to dist. Python files belong to the purifier service package, not the static web root.
3. Merge index-delta.json by models key and catalog-delta.json by sku. They contain one model index entry and four contract entries. Never replace the complete editor index/catalog/viewer.js/remodel.js.
4. Restart the purifier service. Run Python unittest discovery in tools/water and node tools/water/test_actual_glb_controls.mjs in the complete existing workspace. The delta requires that baseline workspace; it is not a standalone viewer.
5. Actual editor acceptance remains required: catalog/GLB hash, selected countertop, preview-only 70-mm travel, two-instance isolation, missing utilities, result evidence, save/refresh. Capture build ID and screenshots before counting a pass.

## Revert
Restore backed-up listed files and only the changed SKU records. Do not overwrite another appliance or whole shared index. Restart only the purifier service.

## Regenerate source
Preserved source/before-wd523-photo local backups are not in this delta. Open the included F3D to inspect final CAD. fusion_wd523_photo_refine.py documents the four edits and exports STEP; run via the existing Fusion runner in the original workspace. Reopen STEP and export its OBJ. blender_wd523_photo_refine.py uses that OBJ, existing scene and the packed official control texture to export GLB. audit_wd523_bounds.py checks final GLB mesh bounds. Files use CAD mm/Z-up/-Y-front, Blender m/Z-up/-Y-front, GLB m/Y-up/+Z-front. Unknown connection and pivot dimensions stay unverified.
'''
(D/'README.md').write_text(readme,'utf8')
(D/'PROGRESS.md').write_text('''# Checkpoint 2026-12-08
Previous commit 4cf257d0. Revised WD523VCT F3D/STEP/BLEND/GLB; four native parts and printed cream control panel. Appearance 57.5/100, not passed. Manual conditions expanded for four SKUs, whole installation remains unverified. Actual editor environment blocked at same-PC connect (10013), no browser pass.

30-SKU acceptance counts: appearance >90: 0/30; all installation evidence: 0/30; actual editor: 0/30. This checkpoint geometry changed: 1/30. Original 30 retained. Score is appearance only, not physical accuracy percent.

Next: WD523VCT side cover seam, lower front seam and base feet, nozzle exposure; get matching tray photo before rescoring. Then WU923ACB missing views and WD522MC/WS511SH. Do not propagate geometry/color across SKUs without equivalence evidence. Editor requires same-PC reachable permitted development endpoint; do not disable firewall or bypass browser policy.
''','utf8')
qa=[p for p in D.iterdir() if p.is_file() and p.suffix not in ['.log']]
source=list((R/'models/lg/water-purifiers/WD523VCT/source').glob('*'))
source=[p for p in source if p.is_file() and p.suffix not in ['.blend1']]
source += [R/'tools/water'/f for f in ['fusion_wd523_photo_refine.py','blender_wd523_photo_refine.py','audit_wd523_bounds.py']]
source += [R/'models/lg/water-purifiers/WD523VCT/qa/native-photo-reopen.json']
for label,files in [('source',source+qa),('web-delta',web+qa)]:
 path=OUT/f'HouseTwin-water-WD523-review-{label}-20261208.zip';assert not path.exists(),str(path)
 with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
  entries={p.relative_to(R).as_posix():p for p in files};manifest=[]
  for name,p in sorted(entries.items()):z.write(p,name);manifest.append(dict(path=name,bytes=p.stat().st_size,sha256=sha(p)))
  z.writestr('file-manifest.json',json.dumps(manifest,indent=2))
 with zipfile.ZipFile(path) as z:assert z.testzip() is None
 print(path.name,path.stat().st_size,sha(path))
