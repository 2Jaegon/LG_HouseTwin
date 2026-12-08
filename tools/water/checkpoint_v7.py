"""Copy only purifier files to the explicitly designated existing worktree."""
from pathlib import Path
import shutil,json,hashlib,subprocess,os
R=Path(__file__).resolve().parents[2]
T=R.parent/'HouseTwin-kimchi-20261203'
assert subprocess.check_output(['git','branch','--show-current'],cwd=T,text=True).strip()=='jiyeonson'
paths=['models/lg/water-purifiers','tools/water','docs/water','integration/water']
copied=0
prefixes=[v for v in os.environ.get('WATER_COPY_PREFIXES','').split(',') if v]
for rel in paths:
 for p in (R/rel).rglob('*'):
  if not p.is_file() or any(x=='__pycache__' or 'backup' in x.lower() or x.startswith('before-') for x in p.relative_to(R).parts) or p.suffix in ['.pyc','.blend1','.log']:continue
  if prefixes and not any(p.relative_to(R).as_posix().startswith(v) for v in prefixes):continue
  dst=T/p.relative_to(R)
  if dst.exists() and hashlib.sha256(dst.read_bytes()).digest()==hashlib.sha256(p.read_bytes()).digest():continue
  dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dst);copied+=1
print(json.dumps(dict(branch='jiyeonson',copied=copied,target=str(T))))
