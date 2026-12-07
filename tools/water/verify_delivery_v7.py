import json,zipfile,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[2];report={}
for kind in ['web','source']:
 p=R.parent/('HouseTwin-water-'+kind+'-v7-20261207.zip')
 with zipfile.ZipFile(p) as z:
  assert z.testzip() is None
  names=z.namelist();manifest=json.loads(z.read('MANIFEST-SHA256.json'))
  assert len(names)==len(set(names))
  for row in manifest:assert hashlib.sha256(z.read(row['path'])).hexdigest()==row['sha256']
  if kind=='web':
   assert sum(n.endswith('.glb') for n in names)==30
   assert not any(n.endswith(('/viewer.js','/remodel.js','.f3d','.step','.blend')) for n in names)
   assert sum(n.startswith('catalog/water-purifiers/') for n in names)==30
  else:
   for ext in ['.f3d','.step','.blend']:assert sum(n.endswith(ext) for n in names)==30
  report[kind]=dict(crc_passed=True,all_manifest_hashes_match=True,files=len(names),duplicate_paths=False)
print(json.dumps(report))
