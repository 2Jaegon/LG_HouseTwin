"""Scoped one-body WashTower delta; prior R5 and R6 batches01/02/03/04/05/06/07/08/09/10 are explicit prerequisites."""
import json
from pathlib import Path
import package_expansion_r6 as pkg
from expansion_batch11 import ROOT,MODELS,QA,SKUS,GROUPS,dump
PRIOR=['FX25GAR', 'FX25EAR', 'RD20ENER', 'FG24EN', 'RG20GN', 'RD20KNTR', 'RD21ESER', 'RD20WSQR', 'RD20VNR', 'RD25VSR', 'RD25ESER', 'RD25TSR', 'RD20WNR', 'RD21GSGR', 'RD25GSGR', 'RD20GNGR', 'RD20KNR', 'RD25ASR', 'RD25ISR', 'RD25IS', 'FX23GNGR', 'FX23WNAR', 'FG19VNR', 'FG19WNR', 'FG21GNR', 'FG21KNR', 'FG21VNR', 'F24WDLPR', 'F24VDSPR', 'F24WDWPR', 'F21VDSKR', 'F19WDWPR', 'F17NTPR', 'RH10VTA', 'RH10WTW', 'RH10WTA', 'W2421EEAMR','W2321EEAM','W2421EGAMR','W2421GEAMR','W2421GGAMR','W2421WAMR','W2320WANR','W2520WZNM','W2420WDR','W2420EGZR']
OUTPUT=ROOT.parent/'output/lg-laundry-20261208-r6-batch11'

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
        contract=__import__('json').loads((MODELS/sku/'metadata/contract.json').read_text(encoding='utf-8'));web.append(ROOT/contract['appearance_interface']['control_texture']['texture_file'])
    web += [MODELS/'shared'/n for n in ['compatibility.json','commerce.json','site-installation-rules.json']]
    modules=['apply_local.py','laundry_service.py','installation.py','field_installation.py','commerce.py','stacking.py','laundry-controls.js','laundry-field-survey.js','laundry-commerce.js','laundry-stacking.js','expansion_r6.py','expansion_batch08.py','expansion_batch11.py','test_batch08.py','test_batch11.py','browser_batch08.cjs','browser_tower_LCD.cjs','browser_batch11.cjs','setup_tower_r6.py']
    web += [ROOT/'tools/laundry'/n for n in modules]
    web += [p for p in QA.rglob('*') if p.is_file() and p.suffix!='.zip' and p.name not in ['progress.json','packages.json','remote-verification.json','package-application.json','payload-manifest.json'] and not p.name.endswith('-manual.txt') and '-install-' not in p.name and '-anatomy-' not in p.name and p.name!='WIP-KO.md']
    # The archive intentionally contains only this batch. Existing model assets stay in the web target.
    scoped={'schema_version':1,'legacy_skus':PRIOR,'release_approved':SKUS,'review_skus':[],'required_existing_skus':PRIOR,'delta_scope':'r6-batch11; apply after R5 plus R6 batches01/02/03/04/05/06/07/08/09/10'}
    virtual={'models/lg/laundry/shared/asset-registry-r6.json':(json.dumps(scoped,ensure_ascii=False,indent=2)+'\n').encode()}
    progress=json.loads((QA/'progress.json').read_text(encoding='utf-8'))
    for key in ['packages_verified','pushed_and_independently_downloaded']:progress.pop(key,None)
    progress['delivery_verification']='Separate adjacent PACKAGES.json and repository package-application.json / remote-verification.json; this model manifest does not self-certify delivery.'
    virtual['docs/laundry/expansion-60/batch-11/progress.json']=(json.dumps(progress,ensure_ascii=False,indent=2)+'\n').encode()
    for gid in sorted(set(GROUPS.values())):
        source=MODELS/'groups'/gid/'source'
        names=[gid+'.blend',gid+'-batch11-variants.blend']  # Approved batch08 F3D/STEP/base BLEND are prerequisites, not duplicated CAD.
        native += [source/n for n in names]+list(source.glob('control-*.png'))
        # Native reopen evidence is referenced from the immutable batch08 source.
    helpers=['blender_variants_r6.py','blender_build.py','appearance_parts.py','expansion_r6.py','expansion_batch08.py','expansion_batch11.py','blender_tower_variants_r6.py','blender_batch11.py','tower_appearance_r6.py','blend_verify_batch11.py','visual_batch11.py','visual_expansion_r6.py','prepare_lcd_textures_r6.py']
    native += [ROOT/'tools/laundry'/n for n in helpers]+[QA/n for n in ['README-KO.md','blend-reopen.json','geometry-comparison.json','preservation.json','shared-native-reference.json']]
    for p in web+native:assert p.is_file(),p
    rows=[pkg.archive('LG-laundry-R6-batch11-web-delta.zip',web,virtual),pkg.archive('LG-laundry-R6-batch11-editable-sources.zip',native)]
    receipt={'revision':'r6-batch11','new_skus':SKUS,'new_glbs':len(SKUS)*3,'used_geometry_groups':3,'new_unique_geometry_groups':3,'new_native_CAD_files':0,'earlier_native_families_reused':1,'new_from_scratch_exterior_families':0,'required_prior_skus':PRIOR,'packages':rows,'installation_approved':False}
    dump(QA/'packages.json',receipt);dump(OUTPUT/'PACKAGES.json',receipt);print(json.dumps(receipt,ensure_ascii=False))

if __name__=='__main__':main()
