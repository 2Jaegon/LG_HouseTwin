"""Verify the twelve current v5 bytes freshly downloaded from remote Git LFS."""
from pathlib import Path
import hashlib,json,re,subprocess

R=Path(__file__).resolve().parents[3]
D=R/'docs/modeling/motion-self-collision-20261208/junction-v5-20261209'
read=lambda p:json.loads(p.read_text('utf-8-sig'))

def git(*args):
 return subprocess.check_output(['git',*args],cwd=R,text=True,encoding='utf8').strip()

def main():
 head=git('rev-parse','HEAD')
 assert head==git('ls-remote','origin','refs/heads/jiyeonson').split()[0]
 plan=read(D/'revision-plan.json');paths=[]
 for entry in plan['models']:
  c=entry['registry'];proof=read(D/(c['sku']+'-blend.json'))
  paths.append(proof['source'])
  paths.extend(c['model_path']+'/'+f['path']for f in proof['exports'])
 assert len(paths)==len(set(paths))==12
 storage='tmp/junction-v5-remote-download-20261209'
 common=Path(git('rev-parse','--git-common-dir'))
 if not common.is_absolute():common=R/common
 assert not (common/storage).exists(),'Separate remote verification store must be fresh'
 subprocess.run(['git','-c','lfs.storage='+storage,'lfs','fetch','origin',head,'--include='+','.join(paths),'--exclude='],cwd=R,check=True)
 env=git('-c','lfs.storage='+storage,'lfs','env')
 media=Path(next(s.split('=',1)[1]for s in env.splitlines()if s.startswith('LocalMediaDir=')))
 checked=[]
 for path in paths:
  pointer=git('show',head+':'+path);match=re.search(r'oid sha256:([a-f0-9]{64})',pointer)
  assert match,path
  oid=match[1];downloaded=media/oid[:2]/oid[2:4]/oid
  assert downloaded.is_file(),path
  assert hashlib.sha256(downloaded.read_bytes()).hexdigest()==oid==hashlib.sha256((R/path).read_bytes()).hexdigest(),path
  checked.append(dict(path=path,sha256=oid,bytes=downloaded.stat().st_size))
 report=dict(binary_verification_commit=head,remote_branch='origin/jiyeonson',remote_head_matched=True,fresh_separate_LFS_store=True,models=3,files_checked=12,files=checked,actual_r160_browser_QA='pending',physical_installation='needs_verification',production_deployed=False)
 (D/'remote-binary-verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8',newline='\n')
 print('REMOTE_V5_BINARY_PASS',head,len(checked),flush=True)

if __name__=='__main__':main()
