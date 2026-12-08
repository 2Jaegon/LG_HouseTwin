from pathlib import Path
import shutil,json,hashlib
R=Path(__file__).resolve().parents[2];src=R.parent/'HouseTwin-laundry-upload-r5-20261207/tmp/housetwin-dev';dst=R/'tmp/water-review-laundry-control'
assert not dst.exists()
dst.mkdir()
for name in ['tools','dist']:shutil.copytree(src/name,dst/name,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
files=['tools/serve_housetwin.py','tools/local_bootstrap.py','dist/js/viewer.js','dist/js/remodel.js','dist/models/products/index.json']
hashes={n:hashlib.sha256((src/n).read_bytes()).hexdigest() for n in files}
assert all(hashlib.sha256((dst/n).read_bytes()).hexdigest()==h for n,h in hashes.items())
(R/'docs/water/WU923ACB-review/control-copy.json').write_text(json.dumps(dict(source=str(src),isolated_copy=str(dst),hashes=hashes,laundry_source_modified=False),indent=2),'utf8')
print(str(dst))
