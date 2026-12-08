"""Apply the sealed web delta after R5 + frozen01..10; preserve and roll back."""
from pathlib import Path
import json,shutil,subprocess,sys,uuid
from expansion_batch11 import ROOT,MODELS,QA,SKUS,dump,digest
from verify_delivery_batch10 import extract
from verify_delivery_r6 import run

def main():
    package=json.loads((QA/'packages.json').read_text(encoding='utf-8'));tag=package['packages'][0]['sha256'][:12]+'-'+uuid.uuid4().hex[:8];extracted=ROOT/'tmp'/('batch11-delivered-'+tag);target=ROOT/'tmp'/('batch11-apply-target-'+tag);assert not extracted.exists() and not target.exists()
    base=ROOT.parent/'housetwin-redesign'
    for rel in ['tools/serve_housetwin.py','dist/js/viewer.js','dist/js/remodel.js','dist/js/core.js','dist/models/products/index.json']:
        p=target/rel;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(base/rel,p)
    extract(package['packages'][0],extracted);initial={p.relative_to(target).as_posix():digest(p) for p in target.rglob('*') if p.is_file()};failure=subprocess.run([sys.executable,'-X','utf8',str(extracted/'tools/laundry/apply_local.py'),'--web-root',str(target)],capture_output=True,encoding='utf-8');assert failure.returncode and '선행 전달본' in failure.stderr;assert all(digest(target/n)==sha for n,sha in initial.items())
    baseline=ROOT.parent/'tmp/laundry-verify-r5-full-20261207';run(baseline/'tools/laundry/apply_local.py',target);priors={}
    for n in range(1,11):
        row=json.loads((ROOT/f'docs/laundry/expansion-60/batch-{n:02}/packages.json').read_text(encoding='utf-8'))['packages'][0];prior=ROOT/'tmp'/(f'batch{n:02}-baseline-for-'+tag);extract(row,prior);run(prior/'tools/laundry/apply_local.py',target);priors[n]=prior
    before=json.loads((target/'dist/models/products/index.json').read_text(encoding='utf-8'));files={p.relative_to(target).as_posix():digest(p) for p in target.rglob('*') if p.is_file()};run(extracted/'tools/laundry/apply_local.py',target);after=json.loads((target/'dist/models/products/index.json').read_text(encoding='utf-8'));assert all(after['models'][k]==v for k,v in before['models'].items())
    for s in SKUS:
        for state in ['closed','interactive','open']:assert digest(target/'dist/models/products/lg-laundry'/(s+'-'+state+'.glb'))==digest(MODELS/s/'web'/(s+'-'+state+'.glb'))
    old_glbs={n:sha for n,sha in files.items() if n.startswith('dist/models/products/lg-laundry/') and n.endswith('.glb')};assert len(old_glbs)==138;assert all(digest(target/n)==sha for n,sha in old_glbs.items())
    # Focused tests run from the actual archive, supplying only unchanged prerequisites.
    for sku,source in [('FX25GAR',baseline),('W2421EEAMR',priors[8])]:
        dest=extracted/'models/lg/laundry'/sku/'metadata/contract.json';dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source/'models/lg/laundry'/sku/'metadata/contract.json',dest)
    focused=subprocess.run([sys.executable,'-X','utf8','-m','unittest','test_batch08','test_batch11'],cwd=extracted/'tools/laundry',capture_output=True,text=True,encoding='utf-8');assert focused.returncode==0,focused.stdout+focused.stderr;assert 'Ran 21 tests' in focused.stderr;(QA/'delivered-focused-code-tests.txt').write_text(focused.stdout+focused.stderr,encoding='utf-8')
    run(extracted/'tools/laundry/apply_local.py',target,'--rollback');assert json.loads((target/'dist/models/products/index.json').read_text(encoding='utf-8'))==before
    for n,sha in files.items():
        if n!='dist/models/products/index.json':assert digest(target/n)==sha,n
    dump(QA/'package-application.json',{'passed':True,'delivered_applier_executed':True,'web_zip_sha256':package['packages'][0]['sha256'],'prior_baseline':'Independent R5 payload5309db3 + frozen R6 batches01..10 ZIPs','new_skus':SKUS,'new_glb_hashes_matched':30,'actual_delivered_boundary_unknown_tests_passed':21,'prior_glb_bytes_preserved':138,'existing_index_keys':len(before['models']),'all_existing_catalog_keys_preserved':True,'missing_prerequisites_rejected_without_mutation':True,'rollback_restored':True,'actual_browser_validation_is_separate':'editor/results.json','original_app_or_projects_changed':False});print('BATCH11_SEALED_DELIVERY_APPLY_TESTS_AND_ROLLBACK_PASSED')
if __name__=='__main__':main()
