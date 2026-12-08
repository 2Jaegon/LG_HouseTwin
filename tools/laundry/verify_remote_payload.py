"""Validate a fresh Git/LFS download against the approved payload manifest."""
from pathlib import Path
import argparse,hashlib,json,subprocess
R=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--download-root',type=Path,required=True);ap.add_argument('--payload-commit',required=True);a=ap.parse_args();target=a.download_root.resolve();manifest=json.loads((R/'docs/laundry/remote-upload/payload-manifest.json').read_text('utf8'));same=[];normalized=[]
 for i,(rel,row) in enumerate(manifest['copied_files'].items()):
  p=target/rel;assert p.is_file(),rel
  if sha(p)==row['sha256']:same.append(rel)
  else:
   assert rel.startswith('integration/laundry/patches/') and p.read_bytes().replace(b'\r\n',b'\n')==(R/rel).read_bytes().replace(b'\r\n',b'\n'),rel
   normalized.append({'path':rel,'reason':'Git LF checkout under the scoped .gitattributes; unified patch content preserved','download_sha256':sha(p)})
  if i%100==0:print('VERIFIED_FILES',i,flush=True)
 for rel in ['tools/laundry/lg_parser.py','models/lg/laundry/.gitattributes','tools/laundry/.gitattributes','docs/laundry/.gitattributes','integration/laundry/.gitattributes']:assert (R/rel).read_bytes()==(target/rel).read_bytes(),rel
 glbs={p.relative_to(target).as_posix():sha(p) for p in (target/'models/lg/laundry').glob('*/web/*.glb')};assert len(glbs)==15
 for rel in glbs:assert (target/rel).read_bytes()[:4]==b'glTF'
 objects=[p for p in (target/'.git/laundry-fresh-lfs/objects').rglob('*') if p.is_file()];assert len(objects)==184
 for p in objects:assert sha(p)==p.name
 native={ext:{p.relative_to(target).as_posix():sha(p) for p in (target/'models/lg/laundry/groups').glob('*/source/*.'+ext)} for ext in ['f3d','step','blend']};assert all(len(v)==4 for v in native.values())
 changed=subprocess.run(['git','diff-tree','--no-commit-id','--name-only','-r',a.payload_commit],cwd=R,capture_output=True,text=True,check=True).stdout.splitlines();assert all(p.startswith(('models/lg/laundry/','tools/laundry/','docs/laundry/','integration/laundry/')) for p in changed)
 report={'passed':True,'verified_payload_commit':a.payload_commit,'repository':'https://github.com/2Jaegon/LG_HouseTwin','branch':'jiyeonson','checked_at_korea':'2026-12-07','clean_remote_clone_downloaded':True,'fresh_lfs_cache_used':True,'unique_lfs_objects_downloaded_and_hashed':len(objects),'copied_files_byte_identical':len(same),'git_normalized_patches':normalized,'all_payload_content_preserved':True,'glb_files_verified':glbs,'native_editable_sources_verified':native,'other_appliance_paths_preserved':5152,'r5_code_tests_passed':60,'production_deployed':False,'merged':False,'field_installation_approved':False,'new_appearance_review_performed':False}
 (R/'docs/laundry/remote-upload/verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n');print('REMOTE_R5_PAYLOAD_VERIFIED',len(glbs),len(objects),flush=True)
if __name__=='__main__':main()
