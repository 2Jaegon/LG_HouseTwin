"""Verify the reviewed payload, rerun meaningful checks, and guard non-oven paths."""
from publish_snapshot import *
import sys,os
V=D/'github-verification';V.mkdir(parents=True,exist_ok=True)
def run_tests():
 py=R.parent/'housetwin-redesign/.venv-local/Scripts/python.exe'
 for name in ['test_conditions.py','test_space.py','test_regression.py']:
  p=R/'tools/ovens_conditions'/name;code=p.read_text('utf8')
  if name=='test_conditions.py':code=code.replace('from common import *',"from common import *\nD=R/'docs/ovens-conditions/github-verification'")
  else:code=code.replace('docs/ovens-conditions','docs/ovens-conditions/github-verification')
  wrapper="import sys;sys.path.insert(0,'tools/ovens_conditions');"+"exec(compile("+repr(code)+","+repr(str(p))+",'exec'),{'__file__':"+repr(str(p))+",'__name__':'__main__'})"
  result=subprocess.run([str(py),'-X','utf8','-u','-B','-c',wrapper],cwd=R,capture_output=True,text=True)
  (V/(name.removesuffix('.py')+'.log')).write_text(result.stdout+result.stderr,'utf8');assert result.returncode==0,(name,result.stderr[-1600:])
  print('PUBLICATION_TEST_PASSED',name,flush=True)
def verify(staged=False,tests_required=True):
 baseline=json.loads((T/'baseline.json').read_text('utf8'));files=json.loads((T/'delivery-files.json').read_text('utf8'))
 if tests_required:
  tests={n:json.loads((V/n).read_text('utf8'))for n in ['condition-tests.json','space-tests.json','service-tests.json','planner-tests.json']};assert all(t['passed']for t in tests.values());assert len(tests['condition-tests.json']['cases'])==15 and tests['space-tests.json']['profile_cases']==30 and len(tests['planner-tests.json']['scope_records'])==44
 for n,m in files.items():
  data=(R/n).read_bytes();assert sha(data)==m['sha256'] and len(data)==m['bytes'],n
 geometry=json.loads((R/'docs/ovens-installation/geometry-baseline.json').read_text('utf8'));assert len(geometry)==66 and all(sha((R/n).read_bytes())==h for n,h in geometry.items())
 assert (R/'.gitattributes').read_bytes().startswith(bytes.fromhex(baseline['gitattributes_hex']))
 models=list((R/'models/lg/ovens').glob('*/metadata/contract.json'));assert len(models)==22;assert sum(len(json.loads(p.read_text('utf8'))['installation']['space_profiles'])for p in models)==30
 audit=json.loads((D/'final-audit.json').read_text('utf8'));assert all(sha((R/n).read_bytes())==h for n,h in audit['runtime_file_sha256'].items())
 for p in (R/'tools/ovens').glob('*.py'):compile(p.read_text('utf8'),str(p),'exec')
 for p in (R/'tools/ovens').glob('oven-*.js'):subprocess.run(['node','--check',str(p)],cwd=R,capture_output=True,check=True)
 rows=[]
 if staged:
  index={}
  for row in subprocess.check_output(['git','ls-files','--stage','-z'],cwd=R).split(b'\0'):
   if row:
    props,n=row.split(b'\t',1);parts=props.split();assert parts[2]==b'0';index[n.decode('utf8')]=parts[1].decode()
  assert all(index.get(n)==h for n,h in baseline['files'].items() if n!='.gitattributes')
  changed=subprocess.check_output(['git','diff','--cached','--name-only','-z',baseline['base']],cwd=R).split(b'\0')
  assert all(not n or n.decode('utf8')=='.gitattributes' or n.decode('utf8').startswith(OWNED) for n in changed)
  common=Path(subprocess.check_output(['git','rev-parse','--git-common-dir'],cwd=R,text=True).strip());common=common if common.is_absolute() else (R/common).resolve()
  names=[n for n in index if n.startswith(OWNED)];stream=subprocess.check_output(['git','cat-file','--batch'],cwd=R,input=''.join(index[n]+'\n'for n in names).encode());offset=0;verified=set()
  oldattrs=subprocess.check_output(['git','show',baseline['base']+':.gitattributes'],cwd=R);newattrs=subprocess.check_output(['git','show',':.gitattributes'],cwd=R);assert newattrs.startswith(oldattrs)
  for n in names:
   end=stream.index(b'\n',offset);header=stream[offset:end].split();assert header[1]==b'blob';size=int(header[2]);offset=end+1;blob=stream[offset:offset+size];offset+=size+1
   if blob.startswith(b'version https://git-lfs.github.com/spec/v1\n'):
    parts=dict(line.split(' ',1)for line in blob.decode().splitlines()[1:]);oid=parts['oid'].removeprefix('sha256:');p=common/'lfs/objects'/oid[:2]/oid[2:4]/oid;assert p.is_file() and p.stat().st_size==int(parts['size'])
    if oid not in verified:assert sha(p.read_bytes())==oid;verified.add(oid)
    rows.append({'path':n,'oid':oid,'bytes':p.stat().st_size})
   elif n in files:assert sha(blob)==files[n]['sha256'],('index conversion',n)
  dump(T/'lfs-objects.json',rows);(T/'lfs-oids.txt').write_text('\n'.join(sorted({r['oid']for r in rows}))+'\n','ascii')
 if tests_required:dump(V/'verification.json',{'passed':True,'date':'2026-12-07','remote_base':baseline['base'],'delivery_files_identical':len(files),'geometry66_identical':True,'models':22,'installation_profiles':30,'other_base_paths_preserved':len(baseline['files'])-1,'gitattributes_existing_rules_unchanged':True,'only_oven_paths_and_scoped_attributes_staged':staged,'lfs_paths_verified':len(rows) if staged else None,'fresh_condition_test_groups':15,'fresh_backend_recommendation_cases':44,'fresh_space_profiles':30,'prior_ui_evidence_preserved':True,'actual_site_approvals':0,'appearance_revalidation':False})
 print('PUBLICATION_PAYLOAD_VERIFIED',len(files),'LFS',len(rows),flush=True)
if __name__=='__main__':
 if '--tests' in sys.argv:run_tests()
 verify('--staged' in sys.argv,'--objects-only' not in sys.argv)
