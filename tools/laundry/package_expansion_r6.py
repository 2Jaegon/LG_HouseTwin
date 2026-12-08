"""Two scoped R6 delta archives with byte hashes; never include an unfinished model."""
from pathlib import Path
import json,hashlib,zipfile
from expansion_r6 import ROOT,MODELS,QA,SKUS,dump,digest

OUTPUT=ROOT.parent/'output/lg-laundry-20261207-r6-batch01'

def archive(name,paths,virtual=None):
    dest=OUTPUT/name;files={p.relative_to(ROOT).as_posix():p for p in paths if p.is_file()}
    virtual=virtual or {}
    files={n:p for n,p in files.items() if n not in virtual}
    manifest={n:{'sha256':digest(p),'bytes':p.stat().st_size} for n,p in files.items()}
    for n,b in virtual.items():manifest[n]={'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}
    with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for n,p in sorted(files.items()):z.writestr(n,p.read_bytes())
        for n,b in virtual.items():z.writestr(n,b)
        z.writestr('SHA256-MANIFEST.json',json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    with zipfile.ZipFile(dest) as z:
        assert len(z.namelist())==len(set(z.namelist())), 'Duplicate ZIP entries'
        assert z.testzip() is None
        for n,row in manifest.items():assert hashlib.sha256(z.read(n)).hexdigest()==row['sha256'],n
    return {'file':str(dest),'sha256':digest(dest),'bytes':dest.stat().st_size,'files':len(files)+len(virtual),'integrity_verified':True}

def main():
    registry=json.loads((MODELS/'shared/asset-registry-r6.json').read_text(encoding='utf-8'))
    assert all(s in registry['release_approved'] for s in SKUS) and not registry['review_skus']
    reviews=json.loads((QA/'visual-review.json').read_text(encoding='utf-8'))
    assert len(reviews)==4 and all(r['approved'] and r['actual_editor_verified'] for r in reviews)
    OUTPUT.mkdir(parents=True,exist_ok=True);web=[];native=[]
    for sku in SKUS:
        web += list((MODELS/sku).rglob('*.glb'))+list((MODELS/sku/'metadata').glob('*.json'))+list((MODELS/sku/'qa').glob('*'))
        refs=MODELS/'shared/references/expansion-60-20261207/products'/(sku+'.AKOR');web += [p for p in refs.rglob('*') if p.name not in ['manual-current.pdf','support-current.html']]
        native.append(MODELS/sku/'metadata/contract.json')
    for name in ['compatibility.json','commerce.json','site-installation-rules.json','asset-registry-r6.json']:web.append(MODELS/'shared'/name)
    modules=['apply_local.py','laundry_service.py','installation.py','field_installation.py','commerce.py','stacking.py','laundry-controls.js','laundry-field-survey.js','laundry-commerce.js','laundry-stacking.js']
    web += [ROOT/'tools/laundry'/n for n in modules]
    web += [p for p in QA.rglob('*') if p.is_file() and p.suffix not in ['.zip'] and p.name not in ['packages.json','remote-verification.json','package-application.json'] and not p.name.endswith('-manual.txt') and '-install-' not in p.name and '-anatomy-' not in p.name]
    web += [ROOT/'integration/laundry/index-delta.json']
    for gid in ['LD-RD20ENER-824','LD-RD20-Steam-824-r6']:
        source=MODELS/'groups'/gid/'source'
        names=[gid+'.f3d',gid+'.step',gid+'-mm.obj',gid+'-mm.mtl',gid+('-variants.blend' if gid.endswith('-r6') else '-r6-variants.blend')]
        if gid=='LD-RD20ENER-824':names.append(gid+'.blend')
        native += [source/n for n in names]
        native += list((MODELS/'groups'/gid/'qa').glob('*.json'))
    native += [ROOT/'tools/laundry'/n for n in ['blender_variants_r6.py','blender_build.py','appearance_parts.py','expansion_r6.py','fusion_steam_r6.py','manual_profiles_r6.py','blender_verify_r6.py','collect_manual_r6.py']]
    native += [QA/n for n in ['README-KO.md','blend-reopen.json','geometry-comparison.json','preservation.json']]
    rows=[archive('LG-laundry-R6-batch01-web-delta.zip',web),archive('LG-laundry-R6-batch01-editable-sources.zip',native)]
    receipt={'revision':'r6-batch01','new_skus':SKUS,'new_glbs':12,'used_geometry_groups':2,'new_unique_geometry_groups':1,'existing_shared_groups_reused':1,'packages':rows,'installation_approved':False}
    dump(QA/'packages.json',receipt);dump(OUTPUT/'PACKAGES.json',receipt);print(json.dumps(receipt,ensure_ascii=False))

if __name__=='__main__':main()
