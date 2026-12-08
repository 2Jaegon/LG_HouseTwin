from pathlib import Path
import json,zipfile,hashlib
R=Path(__file__).resolve().parents[2];D=R/'docs/water/completion-30'
def pack(kind):
 out=R.parent/f'HouseTwin-water-30-{kind}-20261208.zip';assert not out.exists(),out
 files={}
 def add(p,n):
  if p.is_file() and p.suffix not in ['.log','.pyc','.blend1'] and '__pycache__' not in p.parts:files[n]=p
 for p in (R/'docs/water').rglob('*'):add(p,p.relative_to(R).as_posix())
 for p in (R/'tools/water').rglob('*'):add(p,p.relative_to(R).as_posix())
 for f in (R/'models/lg/water-purifiers').iterdir():
  if not (f/'metadata/contract.json').exists():continue
  for sub in ['metadata','qa']:
   for p in (f/sub).rglob('*'):add(p,p.relative_to(R).as_posix())
  for ext in (['f3d','step','blend'] if kind=='source' else ['glb']):
   p=f/('web' if ext=='glb' else 'source')/(f.name+'.'+ext);assert p.exists();add(p,p.relative_to(R).as_posix())
 if kind=='web-delta':
  for name in ['index-delta.json','catalog-delta.json','base-files.json','preservation.json']:add(R/'integration/water'/name,'integration/water/'+name)
  for folder in ['catalog','patches']:
   for p in (R/'integration/water'/folder).rglob('*'):add(p,p.relative_to(R).as_posix())
  for p in (R/'integration/water/overlay/dist/js').glob('water-*.js'):add(p,p.relative_to(R).as_posix())
 manifest=[]
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  z.write(D/'README.md','README.md')
  for n,p in sorted(files.items()):
   b=p.read_bytes();z.writestr(n,b);manifest.append({'path':n,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
  z.writestr('manifest.json',json.dumps(manifest,indent=2))
 with zipfile.ZipFile(out) as z:
  assert z.testzip() is None
  for r in manifest:assert hashlib.sha256(z.read(r['path'])).hexdigest()==r['sha256']
 return {'path':str(out),'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'files':len(files),'bytes':out.stat().st_size}
items=[pack('source'),pack('web-delta')];(D/'delivery.json').write_text(json.dumps(items,indent=2),'utf8');print(json.dumps(items))
