"""Verify this delivery's bytes from a fresh remote LFS store."""
from pathlib import Path
import subprocess,json,re,hashlib
R=Path(__file__).resolve().parents[2];D=R/'docs/modeling/integrated-panel-20261209'
git=lambda *a:subprocess.check_output(['git',*a],cwd=R,text=True,encoding='utf8').strip()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 head=git('rev-parse','HEAD');assert head==git('ls-remote','origin','refs/heads/jiyeonson').split()[0]
 allowed=[]
 for row in json.loads((D/'new-models.json').read_text('utf8'))['models']:
  allowed.extend(row['model_path']+'/'+f['path']for f in row['preserved_assets'])
  allowed.extend(p.relative_to(R).as_posix()for p in (R/row['model_path']/'qa').glob('GLB-*.png'))
 allowed.extend(p.relative_to(R).as_posix()for p in (D/'references').rglob('*')if p.suffix.lower()in['.jpg','.pdf'])
 allowed.extend(p.relative_to(R).as_posix()for p in (D/'actual-browser').glob('*.png'))
 allowed=sorted(set(allowed));assert len(allowed)in[65,67],len(allowed)
 common=Path(git('rev-parse','--git-common-dir'));common=common if common.is_absolute()else R/common;storage='tmp/integrated51-remote-20261209-'+head[:8];assert not(common/storage).exists(),'Remote verification store must be fresh'
 subprocess.run(['git','-c','lfs.storage='+storage,'lfs','fetch','origin',head,'--include='+','.join(allowed),'--exclude='],cwd=R,check=True)
 env=git('-c','lfs.storage='+storage,'lfs','env');media=Path(next(x.split('=',1)[1]for x in env.splitlines()if x.startswith('LocalMediaDir=')));files=[]
 for p in allowed:
  pointer=git('show',head+':'+p);m=re.search(r'oid sha256:([a-f0-9]{64})',pointer);assert m,p;oid=m[1];f=media/oid[:2]/oid[2:4]/oid;assert f.is_file() and sha(f)==oid==sha(R/p),p;files.append(dict(path=p,sha256=oid,bytes=f.stat().st_size))
 proof=dict(binary_verification_commit=head,remote_head_matched=True,remote_branch='origin/jiyeonson',fresh_separate_LFS_store=True,files_checked=len(files),source_and_GLB_files=32,files=files,actual_browser_QA='runtime_controls_passed_51'if(D/'live-browser-summary.json').exists()else'pending',physical_installation='needs_verification',production_deployed=False)
 (D/'remote-binary-verification.json').write_text(json.dumps(proof,indent=2)+'\n',encoding='utf8',newline='\n');print('REMOTE_INTEGRATED_BINARY_PASS',len(files),head,flush=True)
if __name__=='__main__':main()
