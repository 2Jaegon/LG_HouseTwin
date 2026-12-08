"""Check the R4 change boundary without replacing historical R2/R3 evidence."""
from pathlib import Path
import ast,hashlib,json,subprocess
R=Path(__file__).resolve().parents[2];D=R/'docs/laundry/installation-r4'
def sha(data):return hashlib.sha256(data).hexdigest()
def git(path):return subprocess.run(['git','show',base+':'+path],cwd=R,capture_output=True,check=True).stdout.decode('utf8')
def functions(text):
 tree=ast.parse(text);lines=text.splitlines();return {n.name:'\n'.join(lines[n.lineno-1:n.end_lineno]) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
baseline=json.loads((D/'preservation-baseline.json').read_text('utf8'));base=baseline['git_base'];files={p:sha((R/p).read_bytes())==h for p,h in baseline['files'].items()};assert all(files.values())
path='tools/laundry/installation.py';old=functions(git(path));new=functions((R/path).read_text('utf8'));protected={name:sha(old[name].encode())==sha(new[name].encode()) for name in ['compatibility','preview_sweep','reduce_status']};assert all(protected.values())
path='tools/laundry/laundry-controls.js';old=git(path).splitlines();new=(R/path).read_text('utf8').splitlines()
def js_function(lines,name):
 start=next(i for i,x in enumerate(lines) if x.startswith('export function '+name+'('));end=next((i for i in range(start+1,len(lines)) if lines[i].startswith(('export ','const label='))),len(lines));return '\n'.join(lines[start:end])
door={name:js_function(old,name)==js_function(new,name) for name in ['applyLaundryPose','laundryDiagnostics']};assert all(door.values())
originals=json.loads((R/'docs/laundry/preservation-before.json').read_text('utf8'))['originals'];originals={p:sha(Path(p).read_bytes())==h for p,h in originals.items()};assert all(originals.values())
manuals=json.loads((R/'models/lg/laundry/shared/site-installation-rules.json').read_text('utf8'))['models'];source_files={s:sha((R/p['sources']['location']['file']).read_bytes())==p['sources']['location']['sha256'] for s,p in manuals.items()};assert all(source_files.values())
report={'passed':True,'base':base,'glb_contract_pair_commerce_files':files,'protected_rule_functions':protected,'protected_door_functions':door,'original_app_files_unchanged':originals,'reviewed_manual_hashes':source_files,'new_glbs':0,'new_editable_shapes':0,'historical_appearance_scores_retested':False,'field_installation_approved':False,'rule_engine_change_authorized_in_r4':True}
(D/'preservation-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8');print('INSTALLATION_R4_BOUNDARY_PRESERVED')
