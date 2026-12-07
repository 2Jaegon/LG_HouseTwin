"""Isolated copy of the actual HouseTwin development editor, original remains intact."""
from pathlib import Path
import shutil,json,hashlib,sqlite3
R=Path(__file__).resolve().parents[2];base=R.parent/'housetwin-redesign';dev=R/'tmp/housetwin-dev';dev.mkdir(parents=True,exist_ok=True)
if not (dev/'dist').exists():shutil.copytree(base/'dist',dev/'dist')
(dev/'tools').mkdir(exist_ok=True)
for p in (base/'tools').glob('*.py'):
    dest=dev/'tools'/p.name
    if not dest.exists():shutil.copy2(p,dest)
for name in ['dishwasher_rules.json']:
    source=base/'tools'/name;dest=dev/'tools'/name
    if source.is_file() and not dest.exists():shutil.copy2(source,dest)
bootstrap="""import os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
UPSTREAM=Path(__BASE__)/'_reference/LG_P3_digitaltwin'
os.environ['STORAGE_DIR']=str(ROOT/'local-data')
os.environ['API_HOST']='127.0.0.1'
os.environ['API_PORT']=os.environ.get('LAUNDRY_DEV_PORT','4194')
os.environ['PUBLIC_BASE_URL']='http://127.0.0.1:'+os.environ['API_PORT']
os.environ['USE_BLENDER']='0'
for name in ['core','api','recommender','blender-worker','sim']:sys.path.insert(0,str(UPSTREAM/'services'/name))
""".replace('__BASE__',repr(str(base)))
(dev/'tools/local_bootstrap.py').write_text(bootstrap,'utf8')
report={'base':str(base),'development_editor_copy':str(dev),'originals':{}}
for p in [base/'dist/js/viewer.js',base/'dist/js/remodel.js',base/'dist/models/products/index.json',base/'tools/serve_housetwin.py']:
    report['originals'][str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
q=R/'docs/laundry';q.mkdir(parents=True,exist_ok=True);(q/'preservation-before.json').write_text(json.dumps(report,indent=2),'utf8');print(dev)
