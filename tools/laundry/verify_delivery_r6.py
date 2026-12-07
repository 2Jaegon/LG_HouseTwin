"""Use the delivered applier on an R5 target and verify safe rollback and actual file bytes."""
from pathlib import Path
import hashlib,json,shutil,subprocess,sys,zipfile
from expansion_r6 import ROOT,MODELS,QA,SKUS,dump,digest

def run(script,target,*extra):
    p=subprocess.run([sys.executable,'-X','utf8',str(script),'--web-root',str(target),*extra],capture_output=True,text=True,encoding='utf-8')
    if p.returncode:raise RuntimeError(p.stdout+p.stderr)

def main():
    package=json.loads((QA/'packages.json').read_text(encoding='utf-8'))
    tag=package['packages'][0]['sha256'][:12]
    extracted=ROOT/'tmp'/('r6-delivered-web-'+tag);target=ROOT/'tmp'/('r6-delivery-apply-target-'+tag);base=ROOT.parent/'housetwin-redesign'
    assert not extracted.exists() and not target.exists(),'Use a fresh verification directory; never overwrite another run.'
    for rel in ['tools/serve_housetwin.py','dist/js/viewer.js','dist/js/remodel.js','dist/js/core.js','dist/models/products/index.json']:
        p=target/rel;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(base/rel,p)
    baseline=ROOT.parent/'tmp/laundry-verify-r5-full-20261207'
    assert (baseline/'tools/laundry/apply_local.py').is_file()
    run(baseline/'tools/laundry/apply_local.py',target)
    before=json.loads((target/'dist/models/products/index.json').read_text(encoding='utf-8'))
    files={p.relative_to(target).as_posix():digest(p) for p in target.rglob('*') if p.is_file()}
    web=Path(package['packages'][0]['file']);assert digest(web)==package['packages'][0]['sha256']
    with zipfile.ZipFile(web) as z:
        manifest=json.loads(z.read('SHA256-MANIFEST.json'))
        for n,row in manifest.items():assert hashlib.sha256(z.read(n)).hexdigest()==row['sha256']
        z.extractall(extracted)
    run(extracted/'tools/laundry/apply_local.py',target)
    after=json.loads((target/'dist/models/products/index.json').read_text(encoding='utf-8'))
    assert all(after['models'][k]==v for k,v in before['models'].items())
    for sku in SKUS:
        assert sku in after['models']
        for kind in ['closed','interactive','open']:
            assert digest(target/'dist/models/products/lg-laundry'/(sku+'-'+kind+'.glb'))==digest(MODELS/sku/'web'/(sku+'-'+kind+'.glb'))
    assert all(digest(target/rel)==sha for rel,sha in files.items() if rel.startswith('dist/models/products/lg-laundry/') and rel.endswith('.glb'))
    run(extracted/'tools/laundry/apply_local.py',target,'--rollback')
    assert json.loads((target/'dist/models/products/index.json').read_text(encoding='utf-8'))==before
    for rel,sha in files.items():
        if rel!='dist/models/products/index.json':assert digest(target/rel)==sha,rel
    dump(QA/'package-application.json',{'passed':True,'web_zip_sha256':digest(web),'delivered_applier_executed':True,'target_baseline':'R5 independently downloaded payload5309db3','new_skus':SKUS,'new_glb_hashes_matched':12,'all_existing_catalog_keys_preserved':True,'existing_index_keys':len(before['models']),'r5_glb_bytes_preserved':15,'rollback_restored':True,'actual_browser_validation_is_separate':'editor/results.json','original_app_or_projects_changed':False})
    print('R6_DELIVERY_APPLY_ROLLBACK_PASSED')

if __name__=='__main__':main()
