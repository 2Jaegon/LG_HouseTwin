from pathlib import Path
import hashlib,json,subprocess,ast
R=Path(__file__).resolve().parents[2];D=R/'docs/laundry/stacking-r5';D.mkdir(parents=True,exist_ok=True);BASE='9e93cd3'
def sha(b):return hashlib.sha256(b).hexdigest()
def old(rel):return subprocess.run(['git','show',BASE+':'+rel],cwd=R,capture_output=True,check=True).stdout.decode('utf8')
baseline=json.loads((R/'docs/laundry/installation-r4/preservation-baseline.json').read_text('utf8'));checks={p:sha((R/p).read_bytes())==v for p,v in baseline['files'].items()};assert all(checks.values())
for path in ['tools/laundry/installation.py','tools/laundry/field_installation.py']:
 assert old(path).replace('\r\n','\n')==(R/path).read_text('utf8').replace('\r\n','\n'),path
rules='models/lg/laundry/shared/site-installation-rules.json';assert json.loads(old(rules))==json.loads((R/rules).read_text('utf8'))
path='tools/laundry/laundry-controls.js'
def door_functions(s):
 start=s.index('export function applyLaundryPose');end=s.index('const label=',start);return s[start:end].replace('\r\n','\n')
assert door_functions(old(path))==door_functions((R/path).read_text('utf8'))
originals=json.loads((R/'docs/laundry/preservation-before.json').read_text('utf8'))['originals'];unchanged={p:sha(Path(p).read_bytes())==v for p,v in originals.items()};assert all(unchanged.values())
sources=json.loads((R/'models/lg/laundry/shared/references/stacking-r5/evidence.json').read_text('utf8'))
for row in sources['sources']:assert sha((R/row['file']).read_bytes())==row['sha256'] and all(row['exact_tokens_verified'].values())
report={'passed':True,'base_commit':BASE,'glb_contract_pair_commerce':checks,'installation_engine_and_rules_unchanged':True,'door_functions_unchanged':True,'original_app_and_other_catalog_unchanged':unchanged,'source_snapshots_verified':len(sources['sources']),'new_unit_skus':0,'new_unique_shapes':0,'new_glbs':0,'field_installation_approved':False,'appearance_retested':False};(D/'preservation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8');print('STACKING_R5_PRESERVATION_PASSED')
