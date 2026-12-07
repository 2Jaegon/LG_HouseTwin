"""Extract final web ZIP into an isolated fixture; verify apply, rollback, conflicts."""
from research import *
from zipfile import ZipFile
import subprocess,tempfile

def main():
    package=WORK/'output/lg-dishwashers-20261204/LG-dishwashers-21-web-20261204.zip';archive_sha=hashlib.sha256(package.read_bytes()).hexdigest()
    root=Path(tempfile.mkdtemp(prefix='dishwasher-portable-',dir=ROOT/'tmp'));payload=root/'payload';payload.mkdir();target=root/'housetwin-redesign';target.mkdir()
    with ZipFile(package) as z:
        for info in z.infolist():
            p=(payload/info.filename).resolve();assert p.is_relative_to(payload.resolve())
            if not info.is_dir():p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(info))
        rows=json.loads(z.read('SHA256-MANIFEST.json'))
    for row in rows:assert hashlib.sha256((payload/row['path']).read_bytes()).hexdigest()==row['sha256']
    # Only fixture app files are copied. No user DB, settings or full repository.
    baseline={};backup=ROOT/'tmp/dishwasher-web-backup'
    for path in ['dist/js/viewer.js','dist/js/remodel.js','dist/js/cabinet-controls.js','tools/serve_housetwin.py']:
        p=target/path;p.parent.mkdir(parents=True,exist_ok=True);b=(backup/path.replace('/','__')).read_bytes();p.write_bytes(b);baseline[path]=b
    rec=json.loads((ROOT/'docs/dishwashers/local-apply.json').read_text('utf8'))
    index={'models':{'DUE6BGE':rec['index_before']['DUE6BGE'],'BEI3QKBLOE':{'file':'sentinel-induction.glb','QA_fixture_only':True},'qa-fridge-sentinel':{'file':'sentinel-fridge.glb','QA_fixture_only':True}}};dump(target/'dist/models/products/index.json',index)
    apply=payload/'tools/dishwashers/apply_local.py'
    def run(*args):
        result=subprocess.run([sys.executable,str(apply),'--web-root',str(target),*args],cwd=payload,capture_output=True,text=True,encoding='utf8');assert result.returncode==0,result.stdout+result.stderr;return json.loads(result.stdout.strip().splitlines()[-1])
    applied=run();current=json.loads((target/'dist/models/products/index.json').read_text('utf8'))
    for key in ['BEI3QKBLOE','qa-fridge-sentinel']:assert current['models'][key]==index['models'][key]
    assert len(current['models'])==23
    for sku in ORDER:
        for kind in ['closed','interactive','open']:
            assert (target/f'dist/models/products/lg-dishwashers/{sku}-{kind}.glb').read_bytes()==(payload/f'models/lg/dishwashers/{sku}/web/{sku}-{kind}.glb').read_bytes()
    rolled=run('--rollback');assert not rolled['preserved_external_edits']
    for path,b in baseline.items():assert (target/path).read_bytes()==b,path
    assert json.loads((target/'dist/models/products/index.json').read_text('utf8'))==index
    assert not (target/'dist/js/dishwasher-controls.js').exists()
    # Reapply after a clean rollback must work. Then preserve an external edit.
    reapplied=run();external=target/'dist/js/viewer.js';external.write_bytes(external.read_bytes()+b'\n// EXTERNAL QA EDIT - must be preserved\n');external_sha=hashlib.sha256(external.read_bytes()).hexdigest()
    conflict=run('--rollback');assert 'dist/js/viewer.js' in conflict['preserved_external_edits'];assert hashlib.sha256(external.read_bytes()).hexdigest()==external_sha
    report={'passed':True,'archive':str(package),'archive_sha256':archive_sha,'manifest_entries_verified':len(rows),'isolated_fixture':str(root),'target_index_keys_only':True,'non_target_induction_and_fridge_keys_preserved':True,'actual_63_glb_bytes_verified':True,'clean_rollback_restored_baseline':True,'reapply_after_clean_rollback':True,'external_edit_preserved_on_rollback':True,'no_user_project_or_settings_copied':True,'applied':applied,'rollback':rolled,'conflict':conflict}
    dump(WORK/'output/lg-dishwashers-20261204/portable-smoke.json',report);print(json.dumps(report,ensure_ascii=False))

if __name__=='__main__':main()
