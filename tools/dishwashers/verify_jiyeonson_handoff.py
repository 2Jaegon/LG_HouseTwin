"""Verify transferred files without installing packages or altering model data."""
import hashlib,json,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def blob_sha(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def main():
    receipt=json.loads((ROOT/'docs/dishwashers/JIYEONSON-TRANSFER-20261207.json').read_text('utf8'))
    lfs={r['file']:r for r in receipt['lfs_objects']};verified=[]
    for r in receipt['source_files']:
        p=ROOT/r['path'];assert p.is_file(),'Missing '+r['path'];digest=sha(p);mode='exact SHA-256'
        if digest!=r['sha256']:
            assert r['path'] not in lfs,'Missing/corrupt Git LFS content: '+r['path']
            assert p.suffix.lower() in ['.json','.md','.py','.js','.mjs','.cjs','.txt','.patch'] or p.name in ['.gitattributes','.gitignore'],r['path']
            b=p.read_bytes();assert blob_sha(b)==r['git_blob'] or blob_sha(b.replace(b'\r\n',b'\n'))==r['git_blob'],'Changed source: '+r['path'];mode='Git blob content / checkout line endings'
        verified.append({'file':r['path'],'sha256':digest,'method':mode})
    for r in receipt['packages']:assert sha(ROOT/r['file'])==r['sha256'],r['file']
    models=ROOT/'models/lg/dishwashers';contracts=list(models.glob('*/metadata/contract.json'));glbs=list(models.glob('*/web/*.glb'));native=[p for p in models.glob('groups/*/source/*') if p.suffix in ['.f3d','.step','.blend']]
    assert len(contracts)==21 and len(glbs)==63 and len(native)==42
    for p in contracts:
        m=json.loads(p.read_text('utf8'));assert all(m['motion'][k]['value'] is None for k in ['axis','max_angle_deg','rack_travel_mm','auto_angle_deg'])
    for p in glbs:
        with p.open('rb') as f:b=f.read(12)
        assert b[:4]==b'glTF' and struct.unpack_from('<I',b,4)[0]==2 and struct.unpack_from('<I',b,8)[0]==p.stat().st_size,p
    result={'passed':True,'date':'2026-12-07','source_files_verified':len(verified),'LFS_objects_verified':len(lfs),'contracts':21,'GLBs':63,'native_files':42,'archives':len(receipt['packages']),'physical_motion_unknowns_preserved_skus':21,'records':verified}
    out=ROOT/'docs/dishwashers/jiyeonson-20261207/integrity.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf8');print(json.dumps({k:v for k,v in result.items() if k!='records'},ensure_ascii=False))
if __name__=='__main__':main()
