"""Scoped one-body WashTower delta; prior R5 and R6 batches01/02/03/04/05/06/07/08/09 are explicit prerequisites."""
import json
from pathlib import Path
import package_expansion_r6 as pkg
from expansion_batch10 import ROOT,MODELS,QA,SKUS,GROUPS,dump
PRIOR=['FX25GAR', 'FX25EAR', 'RD20ENER', 'FG24EN', 'RG20GN', 'RD20KNTR', 'RD21ESER', 'RD20WSQR', 'RD20VNR', 'RD25VSR', 'RD25ESER', 'RD25TSR', 'RD20WNR', 'RD21GSGR', 'RD25GSGR', 'RD20GNGR', 'RD20KNR', 'RD25ASR', 'RD25ISR', 'RD25IS', 'FX23GNGR', 'FX23WNAR', 'FG19VNR', 'FG19WNR', 'FG21GNR', 'FG21KNR', 'FG21VNR', 'F24WDLPR', 'F24VDSPR', 'F24WDWPR', 'F21VDSKR', 'F19WDWPR', 'F17NTPR', 'RH10VTA', 'RH10WTW', 'RH10WTA', 'W2421EEAMR','W2321EEAM','W2421EGAMR','W2421GEAMR','W2421GGAMR','W2421WAMR']
OUTPUT=ROOT.parent/'output/lg-laundry-20261208-r6-batch10'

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
    modules=['apply_local.py','laundry_service.py','installation.py','field_installation.py','commerce.py','stacking.py','laundry-controls.js','laundry-field-survey.js','laundry-commerce.js','laundry-stacking.js','expansion_r6.py','expansion_batch08.py','expansion_batch09.py','expansion_batch10.py','test_batch08.py','test_batch09.py','test_batch10.py','browser_batch08.cjs','browser_tower_D20.cjs','browser_batch10.cjs','setup_tower_r6.py']
    web += [ROOT/'tools/laundry'/n for n in modules]
    web += [p for p in QA.rglob('*') if p.is_file() and p.suffix!='.zip' and p.name not in ['progress.json','packages.json','remote-verification.json','package-application.json','payload-manifest.json'] and not p.name.endswith('-manual.txt') and '-install-' not in p.name and '-anatomy-' not in p.name]
    # The archive intentionally contains only this batch. Existing model assets stay in the web target.
    scoped={'schema_version':1,'legacy_skus':PRIOR,'release_approved':SKUS,'review_skus':[],'required_existing_skus':PRIOR,'delta_scope':'r6-batch10; apply after R5 plus R6 batches01/02/03/04/05/06/07/08/09'}
    virtual={'models/lg/laundry/shared/asset-registry-r6.json':(json.dumps(scoped,ensure_ascii=False,indent=2)+'\n').encode()}
    progress=json.loads((QA/'progress.json').read_text(encoding='utf-8'))
    for key in ['packages_verified','pushed_and_independently_downloaded']:progress.pop(key,None)
    progress['delivery_verification']='Separate adjacent PACKAGES.json and repository package-application.json / remote-verification.json; this model manifest does not self-certify delivery.'
    virtual['docs/laundry/expansion-60/batch-10/progress.json']=(json.dumps(progress,ensure_ascii=False,indent=2)+'\n').encode()
    for gid in sorted(set(GROUPS.values())):
        source=MODELS/'groups'/gid/'source'
        names=[gid+'.blend',gid+'-batch10-variants.blend']  # Approved batch08 F3D/STEP/base BLEND are prerequisites, not duplicated CAD.
        native += [source/n for n in names]
        # Native reopen evidence is referenced from the immutable batch08 source.
    helpers=['blender_variants_r6.py','blender_build.py','appearance_parts.py','expansion_r6.py','expansion_batch08.py','expansion_batch10.py','blender_tower_variants_r6.py','blender_batch10.py','tower_appearance_r6.py','blend_verify_batch10.py','visual_batch10.py','visual_expansion_r6.py']
    native += [ROOT/'tools/laundry'/n for n in helpers]+[QA/n for n in ['README-KO.md','blend-reopen.json','geometry-comparison.json','preservation.json','shared-native-reference.json']]
    for p in web+native:assert p.is_file(),p
    rows=[pkg.archive('LG-laundry-R6-batch10-web-delta.zip',web,virtual),pkg.archive('LG-laundry-R6-batch10-editable-sources.zip',native)]
    receipt={'revision':'r6-batch10','new_skus':SKUS,'new_glbs':len(SKUS)*3,'used_geometry_groups':1,'new_unique_geometry_groups':1,'new_native_CAD_files':0,'earlier_native_families_reused':1,'new_from_scratch_exterior_families':0,'required_prior_skus':PRIOR,'packages':rows,'installation_approved':False}
    dump(QA/'packages.json',receipt);dump(OUTPUT/'PACKAGES.json',receipt);print(json.dumps(receipt,ensure_ascii=False))

if __name__=='__main__':main()
