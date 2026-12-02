"""Compare current handoff files to published pointers and fresh remote LFS bytes."""
from pathlib import Path
import json,subprocess,re,hashlib,sys
from inspection_intake import R,read,write,sha
git=lambda *a:subprocess.check_output(['git',*a],cwd=R,text=True).strip()
head=git('rev-parse','HEAD');remote=git('ls-remote','origin','refs/heads/jiyeonson').split()[0];assert head==remote
env=git('-c','lfs.storage=tmp/inspection-remote-lfs-20261202','lfs','env');media=Path(next(z.split('=',1)[1] for z in env.splitlines() if z.startswith('LocalMediaDir=')))
files=[];preserved=0;minimum={'closed':100,'open':100}
for item in read(R/'docs/modeling/inspection-models.json')['models']:
 m=R/'models/lg/refrigerators'/item['sku'];manifest=read(m/'metadata/delivery-manifest.json');contract=read(m/'metadata/inspection-contract.json');shapes=read(m/contract['shapes_path']);assert len(shapes['parts'])==len({p['node'] for p in shapes['parts']}) and all('closed_transform' in p for p in shapes['parts'])
 for row in manifest['final_files']:
  p=m/row['path'];digest=sha(p);assert digest==row['sha256'];rel=p.relative_to(R).as_posix();ptr=git('show',head+':'+rel);oid=re.search(r'oid sha256:([0-9a-f]{64})',ptr)[1];assert oid==digest
  fetched=media/oid[:2]/oid[2:4]/oid;assert fetched.exists() and sha(fetched)==digest
  files.append(dict(path=rel,sha256=digest,remote_fetched_bytes_match=True))
 before=read(m/'qa/inspection-v1/before.json')
 for row in before['source_files']+before['assets']:assert sha(m/row['path'])==row['sha256'];preserved+=1
 assert read(m/'qa/inspection-v1/viewer-review.json')['asset_sha256']==contract['asset_sha256']
 for state in ['closed','open']:minimum[state]=min(minimum[state],manifest['scores'][state+'_score'])
assert min(minimum.values())>=90
changed=git('diff','--name-only','648ef04e76ee7cab3c2499d621307281cbf0ed8a',head).splitlines();assert all(p.startswith(('models/lg/refrigerators/','docs/modeling/','tools/modeling/')) or p=='.gitattributes' for p in changed)
assert not any('/source/v2/' in p or '/source/baseline/' in p or p.endswith('.zip') for p in changed)
packages=read(R/'docs/modeling/inspection-packages.json');assert packages['package_count']==27
for q in packages['individual_packages']:assert sha(R.parent/q['package'])==q['sha256'] and q['all_entries_verified']
aggregate=read(R/'docs/modeling/aggregate-package.json');assert aggregate['model_count']==27 and sha(R.parent/aggregate['package'])==aggregate['sha256']
q=dict(date='2026-12-02',binary_verification_commit=head,remote_branch='origin/jiyeonson',remote_head_matched=True,final_binary_files=len(files),fresh_separate_remote_LFS_store=True,previous_source_and_asset_files_preserved=preserved,minimum_photo_review_scores=minimum,all_model_boxes_have_unique_node_and_closed_transform=True,operational_app_paths_unchanged=True,individual_ZIPs_verified=27,aggregate_ZIP_sha256=aggregate['sha256'],files=files,site_verified=False,production_connected=False)
if '--check-only' not in sys.argv:write(R/'docs/modeling/inspection-remote-artifacts.json',q)
print(json.dumps({k:v for k,v in q.items() if k!='files'},ensure_ascii=False,indent=2))
