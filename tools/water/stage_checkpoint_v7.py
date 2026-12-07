"""Direct LFS clean invocation when the Git-for-Windows shell cannot launch."""
import subprocess,shutil,json,hashlib,tempfile,os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
R=Path(__file__).resolve().parents[2];T=R.parent/'HouseTwin-kimchi-20261203'
roots=['models/lg/water-purifiers','tools/water','docs/water','integration/water']
def git(*args,data=None):return subprocess.check_output(['git',*args],cwd=T,input=data)
assert git('branch','--show-current').decode().strip()=='jiyeonson'
assert not git('diff','--cached','--name-only').strip(), 'Stage must initially be empty'
files=[]
for rel in roots:
 for p in (T/rel).rglob('*'):
  if p.is_file() and not any(x=='__pycache__' or 'backup' in x.lower() or x=='before-v8' for x in p.relative_to(T).parts) and p.suffix not in ['.pyc','.blend1','.log']:files.append(p)
attrs=git('check-attr','-z','--stdin','filter',data=b'\0'.join(p.relative_to(T).as_posix().encode() for p in files)+b'\0').split(b'\0')
filters={attrs[i].decode():attrs[i+2].decode() for i in range(0,len(attrs)-1,3)}
prefixes=[v for v in os.environ.get('WATER_STAGE_PREFIXES','').split(',') if v]
if prefixes:files=[p for p in files if any(p.relative_to(T).as_posix().startswith(v) for v in prefixes)]
index=[];lfs=0;temp=Path(tempfile.mkdtemp(prefix='water-stage-'));pending=[]
media=next(x.split('=',1)[1] for x in subprocess.check_output([shutil.which('git-lfs'),'env'],cwd=T).decode('utf8').splitlines() if x.startswith('LocalMediaDir='))
def prepare(pair):
 i,p=pair
 rel=p.relative_to(T).as_posix();data=p.read_bytes()
 if filters.get(rel)=='lfs':
  digest=hashlib.sha256(data).hexdigest();obj=Path(media)/digest[:2]/digest[2:4]/digest
  if obj.exists() and hashlib.sha256(obj.read_bytes()).hexdigest()==digest:
   data=f'version https://git-lfs.github.com/spec/v1\noid sha256:{digest}\nsize {len(data)}\n'.encode()
  else:data=subprocess.check_output([shutil.which('git-lfs'),'clean','--',rel],cwd=T,input=data)
  assert data.startswith(b'version https://git-lfs.github.com/spec/v1\n')
 f=temp/str(i);f.write_bytes(data);return f,rel
with ThreadPoolExecutor(max_workers=4) as pool:pending=list(pool.map(prepare,enumerate(files)))
lfs=sum(v=='lfs' for v in filters.values())
oids=git('hash-object','-w','--no-filters','--stdin-paths',data=''.join(f.as_posix()+'\n' for f,rel in pending).encode()).decode().splitlines()
assert len(oids)==len(pending)
index=[f'100644 {oid}\t{rel}\n' for oid,(_,rel) in zip(oids,pending)]
git('update-index','--index-info',data=''.join(index).encode())
names=git('diff','--cached','--name-only').decode().splitlines();assert all(any(n.startswith(r+'/') for r in roots) for n in names)
print(json.dumps(dict(staged=len(names),lfs_files=lfs)))
