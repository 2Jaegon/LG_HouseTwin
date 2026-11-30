"""Verify remote tip and fresh LFS payloads, without modifying tracked assets."""
from pathlib import Path
import json,subprocess,hashlib,sys
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/P606GBB092.CKOR';cache=Path(sys.argv[1]).resolve()
assert cache.is_relative_to(r/'tmp')
def git(*args):return subprocess.run(['git',*args],cwd=r,capture_output=True,check=True).stdout.decode().strip()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
local=git('rev-parse','HEAD');remote=git('ls-remote','origin','refs/heads/jiyeonson').split()[0]
assert local==remote and git('branch','--show-current')=='jiyeonson'
assert git('remote','get-url','origin')=='https://github.com/2Jaegon/LG_HouseTwin.git'
manifest=json.loads((m/'metadata/delivery-manifest.json').read_text('utf8'))
paths=[r/x['path'] for x in manifest['outputs']]+sorted((m/'qa').glob('*.png'))
rows=[]
for p in paths:
 path=p.relative_to(r).as_posix();pointer=git('show',f'HEAD:{path}');assert pointer.startswith('version https://git-lfs.github.com/spec/v1\n')
 oid=next(l.split(':',1)[1] for l in pointer.splitlines() if l.startswith('oid sha256:'))
 blob=cache/'objects'/oid[:2]/oid[2:4]/oid
 assert blob.exists() and sha(blob)==oid==sha(p)
 rows.append({'path':path,'sha256':oid,'fresh_download_payload_verified':True})
report={'local_HEAD':local,'origin_jiyeonson':remote,'remote_tip_matches':True,'payloads_verified':len(rows),'fresh_cache':str(cache),'files':rows}
(r/'tmp/p606-final-remote-verification.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
print(json.dumps({k:v for k,v in report.items() if k!='files'}))
