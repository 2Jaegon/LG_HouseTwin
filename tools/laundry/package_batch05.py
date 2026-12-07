"""Scoped five-SKU delta; prior R5 and R6 batches01/02/03/04 are explicit prerequisites."""
import json
from pathlib import Path
import package_expansion_r6 as pkg
from expansion_batch05 import ROOT,MODELS,QA,SKUS,GROUPS,dump
PRIOR=['FX25GAR','FX25EAR','RD20ENER','FG24EN','RG20GN','RD20KNTR','RD21ESER','RD20WSQR','RD20VNR','RD25VSR','RD25ESER','RD25TSR','RD20WNR','RD21GSGR','RD25GSGR','RD20GNGR','RD20KNR','RD25ASR','RD25ISR','RD25IS','FX23GNGR','FX23WNAR','FG19VNR','FG19WNR','FG21GNR','FG21KNR','FG21VNR']
OUTPUT=ROOT.parent/'output/lg-laundry-20261207-r6-batch05'

def main():
    registry=json.loads((MODELS/'shared/asset-registry-r6.json').read_text(encoding='utf-8'))
    assert all(s in registry['release_approved'] for s in SKUS)
    reviews=json.loads((QA/'visual-review.json').read_text(encoding='utf-8'))
    assert len(reviews)==len(SKUS) and all(r['approved'] and r['actual_editor_verified'] for r in reviews)
    pkg.OUTPUT=OUTPUT;OUTPUT.mkdir(parents=True,exist_ok=True);web=[];native=[]
    for sku in SKUS:
        web+=list((MODELS/sku/'web').glob('*.glb'))+list((MODELS/sku/'metadata').glob('*.json'))+list((MODELS/sku/'qa').glob('*'))
        ref=next((MODELS/'shared/references/expansion-60-20261207/products').glob(sku+'.*'))
        web += [p for p in ref.rglob('*') if p.is_file() and p.name not in ['manual-current.pdf','support-current.html']]
        native.append(MODELS/sku/'metadata/contract.json')
    web += [MODELS/'shared'/n for n in ['compatibility.json','commerce.json','site-installation-rules.json']]
    modules=['apply_local.py','laundry_service.py','installation.py','field_installation.py','commerce.py','stacking.py','laundry-controls.js','laundry-field-survey.js','laundry-commerce.js','laundry-stacking.js']
    web += [ROOT/'tools/laundry'/n for n in modules]
    web += [p for p in QA.rglob('*') if p.is_file() and p.suffix!='.zip' and p.name not in ['progress.json','packages.json','remote-verification.json','package-application.json','payload-manifest.json'] and not p.name.endswith('-manual.txt') and '-install-' not in p.name and '-anatomy-' not in p.name]
    # The archive intentionally contains only this batch. Existing model assets stay in the web target.
    scoped={'schema_version':1,'legacy_skus':PRIOR,'release_approved':SKUS,'review_skus':[],'required_existing_skus':PRIOR,'delta_scope':'r6-batch05; apply after R5 plus R6 batches01/02/03/04'}
    virtual={'models/lg/laundry/shared/asset-registry-r6.json':(json.dumps(scoped,ensure_ascii=False,indent=2)+'\n').encode()}
    progress=json.loads((QA/'progress.json').read_text(encoding='utf-8'))
    for key in ['packages_verified','pushed_and_independently_downloaded']:progress.pop(key,None)
    progress['delivery_verification']='Separate adjacent PACKAGES.json and repository package-application.json / remote-verification.json; this model manifest does not self-certify delivery.'
    virtual['docs/laundry/expansion-60/batch-05/progress.json']=(json.dumps(progress,ensure_ascii=False,indent=2)+'\n').encode()
    for gid in sorted(set(GROUPS.values())):
        source=MODELS/'groups'/gid/'source'
        names=[gid+'.f3d',gid+'.step',gid+'-mm.obj',gid+'-mm.mtl',gid+'-batch05-variants.blend']
        names.append(gid+'.blend')
        native += [source/n for n in names]
        native += list((MODELS/'groups'/gid/'qa').glob('*.json'))+list((MODELS/'groups'/gid/'qa').glob('*.png'))
    helpers=['blender_variants_r6.py','blender_batch05.py','blender_build.py','appearance_parts.py','commerce_appearance.py','traditional_appearance.py','expansion_r6.py','expansion_batch05.py','manual_profiles_batch05.py','blend_base_batch05.py','fusion_build.py','fusion_refine_rear_batch05.py','fusion_repair_names_batch05.py','fusion_refine_white_grip_batch05.py','fusion_verify_batch05.py','blend_verify_batch05.py']
    native += [ROOT/'tools/laundry'/n for n in helpers]+[QA/n for n in ['README-KO.md','blend-reopen.json','geometry-comparison.json','preservation.json']]
    for p in web+native:assert p.is_file(),p
    rows=[pkg.archive('LG-laundry-R6-batch05-web-delta.zip',web,virtual),pkg.archive('LG-laundry-R6-batch05-editable-sources.zip',native)]
    receipt={'revision':'r6-batch05','new_skus':SKUS,'new_glbs':len(SKUS)*3,'used_geometry_groups':3,'new_unique_geometry_groups':3,'earlier_native_families_reused':3,'new_from_scratch_exterior_families':0,'required_prior_skus':PRIOR,'packages':rows,'installation_approved':False}
    dump(QA/'packages.json',receipt);dump(OUTPUT/'PACKAGES.json',receipt);print(json.dumps(receipt,ensure_ascii=False))

if __name__=='__main__':main()
