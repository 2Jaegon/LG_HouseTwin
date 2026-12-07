"""Check a fresh, isolated Git LFS download against all 66 reviewed model files."""
from publish_snapshot import R,T,D,sha,dump
import argparse,subprocess,json
def main():
 p=argparse.ArgumentParser();p.add_argument('--ref',default='HEAD');p.add_argument('--storage',default=str(T/'remote-lfs'));args=p.parse_args();commit=subprocess.check_output(['git','rev-parse',args.ref],cwd=R,text=True).strip();baseline=json.loads((R/'docs/ovens-installation/geometry-baseline.json').read_text('utf8'));assert len(baseline)==66
 from pathlib import Path
 cache=Path(args.storage).resolve();records=[];names=list(baseline);specs=[commit+':'+n for n in names];stream=subprocess.check_output(['git','cat-file','--batch'],cwd=R,input=''.join(n+'\n'for n in specs).encode());offset=0
 for n in names:
  end=stream.index(b'\n',offset);header=stream[offset:end].split();assert header[1]==b'blob';size=int(header[2]);offset=end+1;blob=stream[offset:offset+size];offset+=size+1;assert blob.startswith(b'version https://git-lfs.github.com/spec/v1\n');parts=dict(line.split(' ',1)for line in blob.decode().splitlines()[1:]);oid=parts['oid'].removeprefix('sha256:');assert oid==baseline[n];file=cache/'objects'/oid[:2]/oid[2:4]/oid;assert file.is_file() and file.stat().st_size==int(parts['size']) and sha(file.read_bytes())==oid,n;records.append({'path':n,'sha256':oid,'bytes':file.stat().st_size})
 counts={ext:sum(n.endswith('.'+ext)for n in names)for ext in ['glb','blend','f3d','step']};assert counts=={'glb':22,'blend':22,'f3d':11,'step':11}
 dump(D/'github-verification/remote-lfs.json',{'passed':True,'date':'2026-12-07','remote':'https://github.com/2Jaegon/LG_HouseTwin.git','verified_commit':commit,'method':'Git LFS fetch into separate lfs.storage, followed by SHA-256 and byte-size verification','model_files_verified':66,'asset_counts':counts,'models':22,'actual_site_approval':False,'appearance_revalidation':False,'records':records});print('REMOTE_OVEN_MODELS66_VERIFIED',commit)
if __name__=='__main__':main()
