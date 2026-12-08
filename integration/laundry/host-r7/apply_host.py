"""Apply only the reviewed laundry delta to a local HouseTwin copy, with exact preflight and rollback."""
from __future__ import annotations
import argparse,base64,hashlib,json,os
from pathlib import Path
import tempfile

HERE=Path(__file__).resolve().parent
ALLOWED=('apps/web/','services/core/core/','services/api/api/','data/catalog/')
def sha(raw):return hashlib.sha256(raw).hexdigest()
def load(path):return json.loads(path.read_text(encoding='utf-8'))
def within(root,name):
 if not name.startswith(ALLOWED) or '..' in Path(name).parts:raise ValueError('Path outside owned host integration scope')
 p=(root/name).resolve();p.relative_to(root.resolve())
 if 'storage' in p.relative_to(root.resolve()).parts:raise ValueError('Project storage is never an integration target')
 return p
def atomic(path,raw):
 path.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as out:out.write(raw);tmp=Path(out.name)
 os.replace(tmp,path)
def check(target,manifest):
 if not (target/'services/core/core/service.py').is_file():raise ValueError('Not a HouseTwin app root')
 problems=[]
 for name,row in manifest['files'].items():
  dest=within(target,name);payload=HERE/'payload'/name
  if not payload.is_file() or sha(payload.read_bytes())!=row['after_sha256']:problems.append(name+': payload hash mismatch');continue
  current=sha(dest.read_bytes()) if dest.is_file() else None
  if current!=row['before_sha256']:problems.append(name+': target changed since reviewed baseline')
 if problems:raise ValueError('Preflight refused before mutation:\n'+'\n'.join(problems))
 return True
def apply(target,receipt):
 manifest=load(HERE/'manifest.json');check(target,manifest)
 if receipt.exists():raise ValueError('Receipt already exists; choose a fresh receipt or rollback first')
 before={name:base64.b64encode(within(target,name).read_bytes()).decode() if within(target,name).is_file() else None for name in manifest['files']}
 for name,encoded in before.items():
  if (sha(base64.b64decode(encoded)) if encoded is not None else None)!=manifest['files'][name]['before_sha256']:
   raise ValueError('Target changed while capturing backup: '+name)
 record={'revision':manifest['revision'],'target':str(target.resolve()),'files':manifest['files'],'before_base64':before,'storage_touched':False,'complete':False}
 receipt.parent.mkdir(parents=True,exist_ok=True);atomic(receipt,(json.dumps(record,ensure_ascii=False,indent=2)+'\n').encode())
 written=[]
 try:
  for name,row in manifest['files'].items():
   dest=within(target,name);current=sha(dest.read_bytes()) if dest.is_file() else None
   if current!=row['before_sha256']:raise ValueError('Target changed during apply: '+name)
   atomic(dest,(HERE/'payload'/name).read_bytes());written.append(name)
 except Exception:
  restored=[];conflicts=[]
  for name in reversed(written):
   dest=within(target,name);current=sha(dest.read_bytes()) if dest.is_file() else None
   if current!=manifest['files'][name]['after_sha256']:conflicts.append(name);continue
   if before[name] is None:dest.unlink()
   else:atomic(dest,base64.b64decode(before[name]))
   restored.append(name)
  record.update(apply_failed=True,automatically_restored_written_files=restored,newer_changes_preserved=conflicts)
  atomic(receipt,(json.dumps(record,ensure_ascii=False,indent=2)+'\n').encode())
  raise
 record['complete']=True;atomic(receipt,(json.dumps(record,ensure_ascii=False,indent=2)+'\n').encode())
 return {'passed':True,'applied_files':len(manifest['files']),'storage_touched':False,'receipt':str(receipt)}
def verify_installed(target):
 manifest=load(HERE/'manifest.json');different=[]
 for name,row in manifest['files'].items():
  p=within(target,name);current=sha(p.read_bytes()) if p.is_file() else None
  if current!=row['after_sha256']:different.append(name)
 if different:raise ValueError('Installed payload differs:\n'+'\n'.join(different))
 return {'passed':True,'installed_files_verified':len(manifest['files']),'storage_touched':False,'physical_installation_approved':False}
def rollback(target,receipt):
 record=load(receipt)
 if Path(record['target']).resolve()!=target.resolve():raise ValueError('Receipt belongs to a different target')
 for name,row in record['files'].items():
  p=within(target,name);current=sha(p.read_bytes()) if p.is_file() else None
  if current not in (row['after_sha256'],row['before_sha256']):raise ValueError('Rollback conflict: '+name)
 for name,encoded in record['before_base64'].items():
  p=within(target,name)
  if encoded is None:
   if p.exists():p.unlink()
  else:atomic(p,base64.b64decode(encoded))
 record['rolled_back']=True;atomic(receipt,(json.dumps(record,ensure_ascii=False,indent=2)+'\n').encode())
 return {'passed':True,'rolled_back_files':len(record['files']),'storage_touched':False}
def update_assets(source_root,dependencies):
 import subprocess
 subprocess.run(['node',str(HERE/'pack_assets.mjs'),'--source',str(source_root),'--deps',str(dependencies)],check=True)
 report=load(HERE/'asset-conversion.json')
 return {'passed':report['passed'],'host_derivative_models':len(report['records']),'no_texture_recompression':report['no_texture_recompression'],'canonical_files_written':report['canonical_files_written']}
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--target',type=Path);parser.add_argument('--receipt',type=Path);parser.add_argument('--deps',type=Path)
 group=parser.add_mutually_exclusive_group(required=True);group.add_argument('--check',action='store_true');group.add_argument('--apply',action='store_true');group.add_argument('--rollback',action='store_true');group.add_argument('--update-assets',type=Path);group.add_argument('--verify-installed',action='store_true')
 args=parser.parse_args()
 if args.update_assets:
  if not args.deps:parser.error('--deps must point to the existing gltf-transform dependency folder')
  result=update_assets(args.update_assets.resolve(),args.deps.resolve())
 else:
  if not args.target:parser.error('--target is required')
  target=args.target.resolve()
  if args.check:check(target,load(HERE/'manifest.json'));result={'passed':True,'preflight_only':True,'storage_touched':False}
  elif args.verify_installed:result=verify_installed(target)
  else:
   if not args.receipt:parser.error('--receipt is required for apply/rollback')
   result=rollback(target,args.receipt.resolve()) if args.rollback else apply(target,args.receipt.resolve())
 print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':main()
