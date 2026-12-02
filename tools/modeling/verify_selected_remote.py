"""Verify final published LFS pointers against a freshly fetched separate store."""
from pathlib import Path
import sys,json,re,subprocess
sys.path.insert(0,str(Path(__file__).parent))
from selected_batch import R,QUEUE,read,write,sha
storage='tmp/selected-remote-lfs-20261202'
git=lambda *a:subprocess.check_output(['git',*a],cwd=R,text=True).strip()
env=git('-c','lfs.storage='+storage,'lfs','env');media=Path(next(line.split('=',1)[1] for line in env.splitlines() if line.startswith('LocalMediaDir=')))
head=git('rev-parse','HEAD');remote=git('ls-remote','origin','refs/heads/jiyeonson').split()[0];assert head==remote
files=[];lineage=0
handoff=R.parent/'output/lg-fridge-continuation-20261130/LG-Refrigerator-Continuation-20261130'
for item in QUEUE:
 m=R/'models/lg/refrigerators'/item['sku']
 for row in read(m/'metadata/delivery-manifest.json')['final_files']:
  p=m/row['path'];digest=sha(p);assert digest==row['sha256']
  rel=p.relative_to(R).as_posix();pointer=git('show',head+':'+rel);oid=re.search(r'oid sha256:([0-9a-f]{64})',pointer)[1]
  assert oid==digest
  fetched=media/oid[:2]/oid[2:4]/oid;assert fetched.is_file() and sha(fetched)==digest
  files.append(dict(path=rel,sha256=digest,bytes=p.stat().st_size,fresh_remote_object_matches=True))
 for row in read(m/'metadata/lineage.json')['inputs']:
  original=handoff/row['handoff_relative_path'] if row.get('handoff_relative_path') else R/row['parent_model_path']
  assert original.is_file() and sha(original)==row['sha256']==sha(R/row['repo_path']);lineage+=1
assert len(files)==133 and lineage==64
changed=git('diff','--name-only','ab16b80fce16f460bd5abdbe122a023fc67e909b',head,'--','models/lg/refrigerators').splitlines()
allowed=tuple('models/lg/refrigerators/'+x['sku']+'/' for x in QUEUE);assert all(p.startswith(allowed) for p in changed)
q=dict(date='2026-12-02',binary_verification_commit=head,remote_branch='origin/jiyeonson',remote_head_matched=True,models=16,files_checked=len(files),lineage_original_files_preserved=lineage,fresh_separate_LFS_store=True,earlier_eleven_model_files_unchanged=True,files=files)
write(R/'docs/modeling/selected-remote-artifacts.json',q);print('REMOTE_ARTIFACTS_VERIFIED',len(files),'ORIGINALS',lineage,'HEAD',head)
