"""Verify actual LFS bytes downloaded into a separate store, not local cache hits."""
from pathlib import Path
import subprocess,json,hashlib,re
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/motion-self-collision-20261208/geometry-v4'
read=lambda p:json.loads(p.read_text('utf-8-sig'))
def git(*args):return subprocess.check_output(['git',*args],cwd=R,text=True,encoding='utf8').strip()
def main():
 head=git('rev-parse','HEAD');remote=git('ls-remote','origin','refs/heads/jiyeonson').split()[0];assert head==remote
 plan=read(D/'revision-plan.json');paths=[]
 for c in plan['models']:
  proof=read(D/(c['sku']+'-blend.json'));paths.append(proof['source']);paths.extend(c['model_path']+'/'+x['path'] for x in proof['exports'])
 assert len(paths)==56 and len(set(paths))==56
 storage='tmp/remaining14-remote-lfs-final';assert not (R/storage).exists(),'Use a fresh separate download store'
 subprocess.run(['git','-c','lfs.storage='+storage,'lfs','fetch','origin',head,'--include='+','.join(paths),'--exclude='],cwd=R,check=True)
 env=git('-c','lfs.storage='+storage,'lfs','env');media=Path(next(x.split('=',1)[1]for x in env.splitlines()if x.startswith('LocalMediaDir=')));files=[]
 for p in paths:
  pointer=git('show',head+':'+p);match=re.search(r'oid sha256:([a-f0-9]{64})',pointer);assert match,p;oid=match[1];f=media/oid[:2]/oid[2:4]/oid
  expected=hashlib.sha256((R/p).read_bytes()).hexdigest();assert f.is_file() and hashlib.sha256(f.read_bytes()).hexdigest()==oid==expected,p
  files.append(dict(path=p,sha256=oid,bytes=f.stat().st_size))
 report=dict(binary_verification_commit=head,remote_branch='origin/jiyeonson',remote_head_matched=True,fresh_separate_LFS_store=True,models=14,files_checked=56,files=files,production_deployed=False)
 (D/'remote-binary-verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8',newline='\n');print('REMOTE_14_BINARY_PASS',head,len(files),flush=True)
if __name__=='__main__':main()
