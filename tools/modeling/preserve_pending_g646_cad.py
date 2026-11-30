"""Retain our timed-out CAD draft, then restore last committed validated CAD bytes.
No reset/checkout/cleanup and no user/handoff files are modified.
"""
from pathlib import Path
import subprocess,hashlib,shutil,json
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/G646GBB341.AKOR';out=r/'tmp/cad-sync-timeout-20261130';out.mkdir(parents=True,exist_ok=True)
if (m/'qa/cad-sync-status.json').exists() and json.loads((m/'qa/cad-sync-status.json').read_text()).get('cad_profile_parity_verified'):
 raise SystemExit('CAD recovery already resolved; no files changed. Use the saved validated source.')
report={'status':'pending after Fusion operation exceeded tool timeout; app remained busy','refined_blend_glb_saved':True,'cad_profile_parity_verified':False,'recovered_from':'last committed validated CAD bytes; no forced Git operation','files':[]}
for name in ['G646GBB341-v2.f3d','G646GBB341-v2.step']:
 p=m/'source/v2'/name;rel=p.relative_to(r).as_posix()
 ptr=subprocess.check_output(['git','show','HEAD:'+rel],cwd=r).decode()
 oid=next(s.split(':',1)[1] for s in ptr.splitlines() if s.startswith('oid sha256:'))
 data=subprocess.check_output(['git','lfs','smudge'],input=ptr.encode(),cwd=r);assert hashlib.sha256(data).hexdigest()==oid
 before=p.read_bytes();draft=out/name;draft.write_bytes(before)
 assert p.read_bytes()==before,'CAD changed concurrently; refusing to overwrite'
 p.write_bytes(data)
 report['files'].append({'path':rel,'restored_sha256':oid,'preserved_draft_sha256':hashlib.sha256(before).hexdigest(),'draft_local_only':str(draft.relative_to(r)).replace('\\','/')})
(m/'qa/cad-sync-status.json').write_text(json.dumps(report,indent=2)+'\n','utf-8');print(json.dumps(report))
