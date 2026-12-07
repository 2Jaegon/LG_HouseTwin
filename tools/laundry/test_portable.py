"""Target-only apply/rollback in a relocated copy; retain an unrelated catalog key."""
from pathlib import Path
import json,shutil,subprocess,sys,hashlib
R=Path(__file__).resolve().parents[2];base=R.parent/'housetwin-redesign';target=R/'tmp/portable-dev';target.mkdir(parents=True,exist_ok=True);SKUS=['FX25GAR','FX25EAR','RD20ENER','FG24EN','RG20GN']
for rel in ['tools/serve_housetwin.py','dist/js/viewer.js','dist/js/remodel.js','dist/js/core.js','dist/models/products/index.json']:
    p=target/rel;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(base/rel,p)
index=target/'dist/models/products/index.json';data=json.loads(index.read_text('utf8'));data['models']['UNRELATED_PORTABLE_SENTINEL']={'file':'preserve.glb','note':'synthetic retention assertion only'};index.write_text(json.dumps(data,ensure_ascii=False),'utf8');before=json.loads(index.read_text('utf8'));files={str(p.relative_to(target)):hashlib.sha256(p.read_bytes()).hexdigest() for p in target.rglob('*') if p.is_file()}
subprocess.run([sys.executable,str(R/'tools/laundry/apply_local.py'),'--web-root',str(target)],check=True,capture_output=True);after=json.loads(index.read_text('utf8'));assert all(after['models'][k]==v for k,v in before['models'].items() if k not in SKUS)
subprocess.run([sys.executable,str(R/'tools/laundry/apply_local.py'),'--web-root',str(target),'--rollback'],check=True,capture_output=True);restored=json.loads(index.read_text('utf8'));assert restored==before
for rel,digest in files.items():
    if Path(rel).as_posix()=='dist/models/products/index.json':continue
    assert hashlib.sha256((target/rel).read_bytes()).hexdigest()==digest,rel
report={'passed':True,'relocated_apply':True,'target_skus_only':True,'unrelated_catalog_keys_retained':len(before['models'])-sum(k in before['models'] for k in SKUS),'rollback_restored_code':True,'rollback_restored_index_semantics':True};out=R/'docs/laundry/portable-verification.json';out.write_text(json.dumps(report,indent=2),'utf8');print(json.dumps(report))
