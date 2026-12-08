"""Two existing SKU replacements; all56 prior assets required, unrelated catalog preserved."""
import json
import package_expansion_r6 as pkg
from expansion_batch12 import ROOT,MODELS,QA,SKUS,GROUPS,dump
OUTPUT=ROOT.parent/'output/lg-laundry-20261208-r6-batch12'
def main():
 reviews=json.loads((QA/'visual-review.json').read_text(encoding='utf-8'));assert len(reviews)==2 and all(r['approved'] and r['actual_editor_verified'] for r in reviews);reg=json.loads((MODELS/'shared/asset-registry-r6.json').read_text(encoding='utf-8'));prior=reg['legacy_skus']+reg['release_approved'];assert len(prior)==56
 pkg.OUTPUT=OUTPUT;OUTPUT.mkdir(exist_ok=True);web=[];native=[]
 for s in SKUS:
  web+=list((MODELS/s/'web').glob('*.glb'))+list((MODELS/s/'metadata').glob('*.json'))+list((MODELS/s/'qa').glob('*'));web+=list((MODELS/'shared/references/commerce-r3'/s).glob('*.jpg'));native.append(MODELS/s/'metadata/contract.json')
  src=MODELS/'groups'/GROUPS[s]/'source';web.append(src/('control-'+s+'.png'));native += [src/(GROUPS[s]+'-batch12-variants.blend'),src/('control-'+s+'.png'),src/'mechanical-dial-brush.png']
 web += [MODELS/'shared'/n for n in ['compatibility.json','commerce.json','site-installation-rules.json']]
 modules=['apply_local.py','laundry_service.py','installation.py','field_installation.py','commerce.py','stacking.py','laundry-controls.js','laundry-field-survey.js','laundry-commerce.js','laundry-stacking.js','expansion_r6.py','expansion_batch12.py','test_batch12.py','browser_batch12.cjs']
 web += [ROOT/'tools/laundry'/n for n in modules];web += [p for p in QA.rglob('*') if p.is_file() and p.name not in ['packages.json','remote-verification.json','package-application.json','payload-manifest.json','progress.json']]
 native += [ROOT/'tools/laundry'/n for n in ['blender_batch12.py','blender_variants_r6.py','blender_build.py','appearance_parts.py','tower_appearance_r6.py','expansion_r6.py','expansion_batch12.py','prepare_led_textures_r6.py','blend_verify_batch12.py','visual_batch12.py','visual_expansion_r6.py']];native += [QA/n for n in ['README-KO.md','blend-reopen.json','preservation.json','geometry-comparison.json','shared-native-reference.json','control-texture-evidence.json']]
 virtual={'models/lg/laundry/shared/asset-registry-r6.json':(json.dumps({'schema_version':1,'legacy_skus':[s for s in prior if s not in SKUS],'release_approved':SKUS,'review_skus':[],'required_existing_skus':prior,'delta_scope':'r6-batch12 existing two models only; prior R5 + R6 batches01..11'},ensure_ascii=False,indent=2)+'\n').encode()};progress=json.loads((QA/'progress.json').read_text(encoding='utf-8'))
 for k in ['packages_verified','pushed_and_independently_downloaded']:progress.pop(k,None)
 progress['delivery_verification']='Separate adjacent PACKAGES and repository package-application / remote-verification; this model record does not self-certify upload.';virtual['docs/laundry/expansion-60/batch-12/progress.json']=(json.dumps(progress,ensure_ascii=False,indent=2)+'\n').encode()
 for p in web+native:assert p.is_file(),p
 rows=[pkg.archive('LG-laundry-R6-batch12-web-delta.zip',web,virtual),pkg.archive('LG-laundry-R6-batch12-editable-sources.zip',native)];receipt={'revision':'r6-batch12','new_skus':[],'updated_existing_skus':SKUS,'replaced_glbs':6,'new_unique_geometry_groups':0,'new_native_CAD_files':0,'required_prior_skus':prior,'packages':rows,'installation_approved':False};dump(QA/'packages.json',receipt);dump(OUTPUT/'PACKAGES.json',receipt);print(json.dumps(receipt,ensure_ascii=False))
if __name__=='__main__':main()
