"""Verify final branch tip, separately fetched LFS binaries and SDK Git bytes."""
from pathlib import Path
import subprocess,hashlib,json,sys
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/B053S14.AKOR';cache=Path(sys.argv[1]).resolve();assert cache.is_relative_to(r/'tmp')
def git(*args):return subprocess.check_output(['git',*args],cwd=r)
def sha(b):return hashlib.sha256(b).hexdigest()
head=git('rev-parse','HEAD').decode().strip();remote=git('ls-remote','origin','refs/heads/jiyeonson').decode().split()[0];assert head==remote and git('branch','--show-current').decode().strip()=='jiyeonson';assert git('remote','get-url','origin').decode().strip()=='https://github.com/2Jaegon/LG_HouseTwin.git'
manifest=json.loads((m/'metadata/delivery-manifest.json').read_text('utf8'));paths=[r/x['path'] for x in manifest['outputs']]+sorted((m/'qa').glob('*.png'));rows=[]
for p in paths:
 rel=p.relative_to(r).as_posix();pointer=git('show',f'HEAD:{rel}').decode();assert pointer.startswith('version https://git-lfs.github.com/spec/v1\n');oid=next(x.split(':',1)[1] for x in pointer.splitlines() if x.startswith('oid sha256:'));blob=cache/'objects'/oid[:2]/oid[2:4]/oid;assert sha(blob.read_bytes())==oid==sha(p.read_bytes());rows.append(dict(path=rel,sha256=oid,fresh_payload_verified=True))
sdk=m/'integration/b053-controller.mjs';assert sha(git('show','HEAD:'+sdk.relative_to(r).as_posix()))==sha(sdk.read_bytes())==json.loads((m/'qa/motion-regression.json').read_text())['controller_sha256']
q=dict(local_HEAD=head,origin_jiyeonson=remote,remote_tip_matches=True,fresh_payloads_verified=len(rows),SDK_Git_bytes_match_worktree_and_QA=True,cache=str(cache),files=rows);(r/'tmp/b053-final-remote-verification.json').write_text(json.dumps(q,indent=2)+'\n','utf8');print(json.dumps({k:v for k,v in q.items() if k!='files'}))
