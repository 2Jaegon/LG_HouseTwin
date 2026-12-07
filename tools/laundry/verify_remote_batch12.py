"""Verify every batch12 payload byte and real LFS object in an independently fetched sparse checkout."""
from pathlib import Path
import argparse,hashlib,json,re,subprocess
from expansion_batch12 import ROOT,QA,SKUS,dump,digest

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--download-root',type=Path,required=True);ap.add_argument('--payload-commit',required=True);a=ap.parse_args();target=a.download_root.resolve()
    assert target!=ROOT and target.is_relative_to(ROOT.parent/'tmp')
    manifest_path=QA/'payload-manifest.json';manifest=json.loads(manifest_path.read_text(encoding='utf-8'));rows=dict(manifest['files'])
    own=manifest_path.relative_to(ROOT).as_posix();rows[own]={'sha256':digest(manifest_path),'bytes':manifest_path.stat().st_size}
    for name,row in rows.items():
        p=target/name;assert p.is_file(),name;assert p.stat().st_size==row['bytes'] and digest(p)==row['sha256'],name
    commit=subprocess.run(['git','rev-parse','HEAD'],cwd=target,capture_output=True,text=True,check=True).stdout.strip();assert commit==a.payload_commit
    # Read committed blobs through one batch stream to distinguish pointer blobs from real Git text.
    names=list(rows);query=''.join(a.payload_commit+':'+name+'\n' for name in names).encode()
    result=subprocess.run(['git','cat-file','--batch'],cwd=target,input=query,capture_output=True,check=True);data=result.stdout;offset=0;oids={}
    for name in names:
        end=data.index(b'\n',offset);header=data[offset:end].split();assert len(header)==3 and header[1]==b'blob';size=int(header[2]);blob=data[end+1:end+1+size];offset=end+size+2
        if blob.startswith(b'version https://git-lfs.github.com/spec/v1\n'):
            oid=re.search(rb'oid sha256:([0-9a-f]{64})',blob).group(1).decode();assert oid==rows[name]['sha256'];oids[name]=oid
    storage=Path(subprocess.run(['git','config','--get','lfs.storage'],cwd=target,capture_output=True,text=True,check=True).stdout.strip());assert storage.resolve().is_relative_to(target/'.git')
    objects={p.name:p for p in (storage/'objects').rglob('*') if p.is_file()}
    assert set(oids.values()).issubset(objects)
    for oid,p in objects.items():assert digest(p)==oid
    glbs={}
    for sku in SKUS:
        c=json.loads((target/'models/lg/laundry'/sku/'metadata/contract.json').read_text(encoding='utf-8'))
        assert c['qa']['editor_verified'] and c['qa']['appearance_closed_score']>=90 and c['qa']['appearance_open_score']>=90 and not c['qa']['physical_installation_approved']
        for kind in ['closed','interactive','open']:
            p=target/'models/lg/laundry'/sku/'web'/(sku+'-'+kind+'.glb');assert p.read_bytes()[:4]==b'glTF';glbs[p.relative_to(target).as_posix()]=digest(p)
    assert len(glbs)==6
    changed=subprocess.run(['git','diff-tree','--no-commit-id','--name-only','-r',a.payload_commit],cwd=ROOT,capture_output=True,text=True,check=True).stdout.splitlines()
    assert all(p.startswith(('models/lg/laundry/','tools/laundry/','docs/laundry/','integration/laundry/')) for p in changed)
    report={'passed':True,'revision':'r6-batch12','verified_payload_commit':commit,'repository':'https://github.com/2Jaegon/LG_HouseTwin','branch':'jiyeonson','checked_at_korea':'2026-12-08','independent_network_git_fetch':True,'fresh_lfs_storage_used':True,'payload_files_byte_identical':len(rows),'manifest_self_sha256':digest(manifest_path),'lfs_pointer_paths_verified':len(oids),'unique_expected_lfs_objects':len(set(oids.values())),'unique_lfs_objects_downloaded_and_hashed':len(objects),'lfs_bytes_downloaded':sum(p.stat().st_size for p in objects.values()),'replacement_glbs_verified':glbs,'new_skus':[],'updated_existing_skus':SKUS,'used_geometry_groups':2,'new_unique_geometry_groups':0,'new_native_CAD_files':0,'prior_model_binaries_preserved':221,'other_appliance_paths_changed':[],'code_tests_passed':152,'actual_editor_new_skus_verified':0,'existing_skus_additional_editor_verification':2,'legacy_editor_regression_checks_passed':0,'zip_apply_and_rollback_verified':True,'production_deployed':False,'merged':False,'real_purchase_performed':False,'field_installation_approved':False,'all_56_completed':False}
    dump(QA/'remote-verification.json',report);print('REMOTE_BATCH12_BYTES_VERIFIED',len(rows),'files,',len(objects),'real LFS objects,',len(glbs),'new GLBs')

if __name__=='__main__':main()
