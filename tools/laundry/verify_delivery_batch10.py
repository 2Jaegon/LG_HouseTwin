"""Exercise the actual delivered delta after independently downloaded R5 and frozen batch01."""
from pathlib import Path
import hashlib,json,shutil,subprocess,sys,zipfile,uuid
from expansion_batch10 import ROOT,MODELS,QA,SKUS,dump,digest
from verify_delivery_r6 import run

def extract(package,dest):
    p=Path(package['file']);assert digest(p)==package['sha256']
    with zipfile.ZipFile(p) as z:
        assert z.testzip() is None
        for name,row in json.loads(z.read('SHA256-MANIFEST.json')).items():
            assert not Path(name).is_absolute() and '..' not in Path(name).parts
            assert hashlib.sha256(z.read(name)).hexdigest()==row['sha256'],name
        z.extractall(dest)

def main():
    package=json.loads((QA/'packages.json').read_text(encoding='utf-8'));tag=package['packages'][0]['sha256'][:12]+'-'+uuid.uuid4().hex[:8]
    extracted=ROOT/'tmp'/('batch10-delivered-'+tag);target=ROOT/'tmp'/('batch10-apply-target-'+tag)
    assert not extracted.exists() and not target.exists(),'Require fresh verification paths'
    base=ROOT.parent/'housetwin-redesign'
    for rel in ['tools/serve_housetwin.py','dist/js/viewer.js','dist/js/remodel.js','dist/js/core.js','dist/models/products/index.json']:
        p=target/rel;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(base/rel,p)
    extract(package['packages'][0],extracted)
    initial={p.relative_to(target).as_posix():digest(p) for p in target.rglob('*') if p.is_file()}
    failure=subprocess.run([sys.executable,'-X','utf8',str(extracted/'tools/laundry/apply_local.py'),'--web-root',str(target)],capture_output=True,encoding='utf-8')
    assert failure.returncode and '선행 전달본' in failure.stderr
    assert all(digest(target/rel)==sha for rel,sha in initial.items())
    baseline=ROOT.parent/'tmp/laundry-verify-r5-full-20261207';run(baseline/'tools/laundry/apply_local.py',target)
    first=json.loads((ROOT/'docs/laundry/expansion-60/batch-01/packages.json').read_text(encoding='utf-8'))['packages'][0]
    prior=ROOT/'tmp'/('batch01-baseline-for-'+tag);extract(first,prior);run(prior/'tools/laundry/apply_local.py',target)
    second=json.loads((ROOT/'docs/laundry/expansion-60/batch-02/packages.json').read_text(encoding='utf-8'))['packages'][0]
    prior2=ROOT/'tmp'/('batch02-baseline-for-'+tag);extract(second,prior2);run(prior2/'tools/laundry/apply_local.py',target)
    third=json.loads((ROOT/'docs/laundry/expansion-60/batch-03/packages.json').read_text(encoding='utf-8'))['packages'][0]
    prior3=ROOT/'tmp'/('batch03-baseline-for-'+tag);extract(third,prior3);run(prior3/'tools/laundry/apply_local.py',target)
    fourth=json.loads((ROOT/'docs/laundry/expansion-60/batch-04/packages.json').read_text(encoding='utf-8'))['packages'][0]
    prior4=ROOT/'tmp'/('batch04-baseline-for-'+tag);extract(fourth,prior4);run(prior4/'tools/laundry/apply_local.py',target)
    fifth=json.loads((ROOT/'docs/laundry/expansion-60/batch-05/packages.json').read_text(encoding='utf-8'))['packages'][0]
    prior5=ROOT/'tmp'/('batch05-baseline-for-'+tag);extract(fifth,prior5);run(prior5/'tools/laundry/apply_local.py',target)
    sixth=json.loads((ROOT/'docs/laundry/expansion-60/batch-06/packages.json').read_text(encoding='utf-8'))['packages'][0]
    prior6=ROOT/'tmp'/('batch06-baseline-for-'+tag);extract(sixth,prior6);run(prior6/'tools/laundry/apply_local.py',target)
    seventh=json.loads((ROOT/'docs/laundry/expansion-60/batch-07/packages.json').read_text(encoding='utf-8'))['packages'][0]
    prior7=ROOT/'tmp'/('batch07-baseline-for-'+tag);extract(seventh,prior7);run(prior7/'tools/laundry/apply_local.py',target)
    eighth=json.loads((ROOT/'docs/laundry/expansion-60/batch-08/packages.json').read_text(encoding='utf-8'))['packages'][0]
    prior8=ROOT/'tmp'/('batch08-baseline-for-'+tag);extract(eighth,prior8);run(prior8/'tools/laundry/apply_local.py',target)
    ninth=json.loads((ROOT/'docs/laundry/expansion-60/batch-09/packages.json').read_text(encoding='utf-8'))['packages'][0]
    prior9=ROOT/'tmp'/('batch09-baseline-for-'+tag);extract(ninth,prior9);run(prior9/'tools/laundry/apply_local.py',target)
    before=json.loads((target/'dist/models/products/index.json').read_text(encoding='utf-8'));files={p.relative_to(target).as_posix():digest(p) for p in target.rglob('*') if p.is_file()}
    run(extracted/'tools/laundry/apply_local.py',target)
    after=json.loads((target/'dist/models/products/index.json').read_text(encoding='utf-8'));assert all(after['models'][k]==v for k,v in before['models'].items())
    for sku in SKUS:
        for kind in ['closed','interactive','open']:assert digest(target/'dist/models/products/lg-laundry'/(sku+'-'+kind+'.glb'))==digest(MODELS/sku/'web'/(sku+'-'+kind+'.glb'))
    prior_glbs={rel:sha for rel,sha in files.items() if rel.startswith('dist/models/products/lg-laundry/') and rel.endswith('.glb')};assert len(prior_glbs)==126
    assert all(digest(target/rel)==sha for rel,sha in prior_glbs.items())
    # The delta depends on R5. Supply its unchanged FX25GAR contract from the
    # independently downloaded baseline, then execute the actual delivered tests.
    old_contract=extracted/'models/lg/laundry/FX25GAR/metadata/contract.json'
    old_contract.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(baseline/'models/lg/laundry/FX25GAR/metadata/contract.json',old_contract)
    old_tower=extracted/'models/lg/laundry/W2421EEAMR/metadata/contract.json'
    old_tower.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(prior8/'models/lg/laundry/W2421EEAMR/metadata/contract.json',old_tower)
    for sku in ['W2321EEAM','W2421EGAMR','W2421GEAMR','W2421GGAMR','W2421WAMR']:
        dest=extracted/'models/lg/laundry'/sku/'metadata/contract.json';dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(prior9/'models/lg/laundry'/sku/'metadata/contract.json',dest)
    focused=subprocess.run([sys.executable,'-X','utf8','-m','unittest','test_batch08','test_batch09','test_batch10'],cwd=extracted/'tools/laundry',capture_output=True,text=True,encoding='utf-8')
    assert focused.returncode==0,focused.stdout+focused.stderr
    assert 'Ran 24 tests' in focused.stderr
    (QA/'delivered-focused-code-tests.txt').write_text(focused.stdout+focused.stderr,encoding='utf-8')
    run(extracted/'tools/laundry/apply_local.py',target,'--rollback');assert json.loads((target/'dist/models/products/index.json').read_text(encoding='utf-8'))==before
    for rel,sha in files.items():
        if rel!='dist/models/products/index.json':assert digest(target/rel)==sha,rel
    dump(QA/'package-application.json',{'passed':True,'delivered_applier_executed':True,'web_zip_sha256':package['packages'][0]['sha256'],'prior_baseline':'independent R5 payload5309db3 plus frozen R6 batches01/02/03/04/05/06/07/08/09 ZIPs','new_skus':SKUS,'new_glb_hashes_matched':12,'actual_delivered_boundary_unknown_tests_passed':24,'prior_glb_bytes_preserved':126,'existing_index_keys':len(before['models']),'all_existing_catalog_keys_preserved':True,'missing_prerequisites_rejected_without_mutation':True,'rollback_restored':True,'actual_browser_validation_is_separate':'editor/results.json','original_app_or_projects_changed':False})
    print('BATCH10_DELIVERED_APPLY_AND_ROLLBACK_PASSED')

if __name__=='__main__':main()
