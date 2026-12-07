"""Three self-contained laundry asset archives; existing HouseTwin app remains the host."""
from pathlib import Path
import json,hashlib,sys
import package_expansion_r6 as pkg
from expansion_r6 import ROOT,MODELS,dump,digest
FINAL=ROOT/'docs/laundry/expansion-60/final';OUTPUT=ROOT.parent/'output/LG-Laundry-R6-56-FINAL'
RUNTIME=['apply_local.py','laundry_service.py','installation.py','field_installation.py','commerce.py','stacking.py','laundry-controls.js','laundry-field-survey.js','laundry-commerce.js','laundry-stacking.js','laundry-hownee.js']
TESTS=['test_installation.py','test_field_installation.py','test_stacking.py','test_commerce.py','test_final_r6.py']
def main():
 report=json.loads((FINAL/'editor/results.json').read_text(encoding='utf-8'));assert report['passed'] and report['verified_model_skus']==56;catalog=json.loads((FINAL/'MODEL-CATALOG.json').read_text(encoding='utf-8'));rows=catalog['models'];native_manifest=json.loads((FINAL/'PRESERVED-NATIVE-FILES.json').read_text(encoding='utf-8'))['files'];native=[ROOT/n for n in native_manifest];assert all(digest(ROOT/n)==r['sha256'] for n,r in native_manifest.items());web=[];core=set(native)
 for r in rows:
  sku=r['sku'];assets=[MODELS/sku/'metadata/contract.json']+[ROOT/r[k] for k in ['closed_glb','interactive_glb','open_glb']];web+=assets;core.update(assets)
 shared=[MODELS/'shared'/n for n in ['asset-registry-r6.json','compatibility.json','commerce.json','site-installation-rules.json']];web+=shared;core.update(shared)
 web += [ROOT/'tools/laundry'/n for n in RUNTIME+TESTS+['prepare_commerce.py','commerce_research.py','research.py','lg_parser.py','collect_current_sales_r6.py','refresh_commerce_r6.py']];core.update(ROOT/'tools/laundry'/n for n in RUNTIME+['lg_parser.py'])
 current=json.loads((MODELS/'shared/commerce.json').read_text(encoding='utf-8'));refs=set()
 for r in current['records'].values():refs.update([ROOT/r['source']['file'],ROOT/Path(r['source']['file']).with_suffix('.json')])
 web+=list(refs);core.update(refs);web += [ROOT/'docs/laundry/history/r6/commerce-before-current.json',ROOT/'docs/laundry/expansion-60/PLAN-56.json',MODELS/'shared/references/commerce-r3/KG24E-20G.html',MODELS/'shared/references/commerce-r3/KG24E-20G.json']
 handoff=[p for p in FINAL.iterdir() if p.is_file() and p.suffix in ['.md','.txt','.json'] and p.name not in ['packages.json','package-application.json','remote-verification.json','payload-manifest.json','CORE-INVENTORY.json','progress.json']];web+=handoff
 native += [MODELS/r['sku']/'metadata/contract.json' for r in rows];native += [p for p in (ROOT/'tools/laundry').iterdir() if p.is_file() and p.suffix in ['.py','.js','.cjs']];native += handoff
 for gid in sorted({r['geometry_group'] for r in rows}):native+=list((MODELS/'groups'/gid/'qa').glob('*.json'))
 qa=[p for p in FINAL.rglob('*') if p.is_file() and p.suffix not in ['.zip'] and p.name not in ['packages.json','package-application.json','remote-verification.json','payload-manifest.json','CORE-INVENTORY.json','progress.json']];qa+=handoff
 # Only official photos used by the final reviewed evidence; full manuals stay URL/page/hash references.
 reviews=set();evidence_paths=[]
 for r in rows:
  sku=r['sku'];q=MODELS/sku/'qa';ep=q/'appearance-evidence-r6.json'
  if ep.exists():
   e=json.loads(ep.read_text(encoding='utf-8'));qa.append(ep);qa += [ROOT/ref['file'] for ref in e['image_sources']];evidence_paths.append(ep)
  else:qa += list(q.glob('*.png'))+list(q.glob('*.json'))
  rp=ROOT/r['appearance']['review'];reviews.add(rp)
 for p in reviews:
  qa.append(p);folder=p.parent
  if folder.name.startswith('batch-'):
   qa += [folder/n for n in ['assessments.json','geometry-comparison.json','blend-reopen.json'] if (folder/n).is_file()]
   qa += list((folder/'visual').glob('*.jpg'))
 qa += [ROOT/'docs/laundry/appearance-r2-assessments.json',ROOT/'docs/laundry/visual-review.json']
 # Freeze all56 current GLBs, source families, metadata and runtime bytes for a fresh remote fetch.
 inventory={p.relative_to(ROOT).as_posix():{'sha256':digest(p),'bytes':p.stat().st_size} for p in sorted(core)}
 for n in inventory:
  p=ROOT/n
  if p.suffix.lower() in ['.glb','.blend','.f3d','.step','.png','.obj']:assert not p.read_bytes().startswith(b'version https://git-lfs.github.com/spec/v1'),n
 dump(FINAL/'CORE-INVENTORY.json',{'revision':'r6-final56','model_skus':56,'glbs':168,'active_display_geometry_groups':17,'native_fusion_step_families':13,'model_binary_files':229,'files':inventory,'field_installation_approved':False});web.append(FINAL/'CORE-INVENTORY.json');native.append(FINAL/'CORE-INVENTORY.json');qa.append(FINAL/'CORE-INVENTORY.json')
 registry=json.loads((MODELS/'shared/asset-registry-r6.json').read_text(encoding='utf-8'));registry.pop('required_existing_skus',None);registry['delta_scope']='Self-contained56 laundry model assets; merge into existing HouseTwin developer host. No prior laundry ZIP chain required.'
 progress=json.loads((FINAL/'progress.json').read_text(encoding='utf-8'))
 for k in ['packages_verified','pushed_and_independently_downloaded']:progress.pop(k,None)
 progress['delivery_verification']='Adjacent PACKAGES / DELIVERY-VERIFIED / UPLOAD-VERIFIED and repository receipts; sealed model record does not self-certify later delivery.'
 assert not registry.get('required_existing_skus')
 virtual={'docs/laundry/expansion-60/final/progress.json':(json.dumps(progress,ensure_ascii=False,indent=2)+'\n').encode()}
 for p in web+native+qa:assert p.is_file(),p
 pkg.OUTPUT=OUTPUT;OUTPUT.mkdir(exist_ok=True);previous=json.loads((FINAL/'packages.json').read_text(encoding='utf-8')) if '--reuse-qa' in sys.argv else None
 if previous:
  oldqa=previous['packages'][2];assert digest(Path(oldqa['file']))==oldqa['sha256']
 packages=[pkg.archive('LG-Laundry-R6-56-Web.zip',web,virtual),pkg.archive('LG-Laundry-R6-56-Sources.zip',native),oldqa if previous else pkg.archive('LG-Laundry-R6-56-QA.zip',qa)];receipt={'revision':'r6-final56','models':56,'unit_skus':36,'one_body_towers':20,'active_geometry_groups':17,'native_fusion_step_families':13,'glbs':168,'required_existing_laundry_assets':[],'requires_existing_HouseTwin_host':True,'packages':packages,'field_installation_approved':False};dump(FINAL/'packages.json',receipt);dump(OUTPUT/'PACKAGES.json',receipt)
 for name in ['README-KO.md','INSTALLATION-HANDOFF-KO.md','MODEL-CATALOG.json','MODEL-SKUS-KO.txt','MODEL-PATHS-KO.txt','WASHERS-SKUS.txt','DRYERS-SKUS.txt','WASH-TOWERS-SKUS.txt']:(OUTPUT/name).write_bytes((FINAL/name).read_bytes())
 print('THREE_FINAL_ARCHIVES_INTEGRITY_VERIFIED',[(p['file'],p['bytes'],p['files']) for p in packages])
if __name__=='__main__':main()
