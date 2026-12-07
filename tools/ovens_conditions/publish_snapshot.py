"""Import only the reviewed oven delivery into an isolated remote-based worktree."""
from pathlib import Path
import subprocess,json,hashlib,zipfile
R=Path(__file__).resolve().parents[2];T=R/'tmp/github-publish-20261207';D=R/'docs/ovens-conditions';T.mkdir(parents=True,exist_ok=True)
OWNED=('models/lg/ovens/','tools/ovens/','tools/ovens_b2b/','tools/ovens_installation/','tools/ovens_conditions/','docs/ovens/','docs/ovens-b2b/','docs/ovens-installation/','docs/ovens-conditions/','integration/ovens/','integration/ovens-b2b/','integration/ovens-installation/','integration/ovens-conditions/','examples/ovens-conditions/')
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n','utf8')
def tree(ref):
 rows=subprocess.check_output(['git','ls-tree','-r','-z',ref],cwd=R).split(b'\0');out={}
 for row in rows:
  if row:
   props,name=row.split(b'\t',1);out[name.decode('utf8')]=props.split()[2].decode()
 return out
def main():
 base=subprocess.check_output(['git','rev-parse','HEAD'],cwd=R,text=True).strip();old=tree(base);assert not any(n.startswith(OWNED) for n in old),'Existing oven paths require an explicit conflict review'
 delivery=R.parent/'output/lg-ovens-conditions-20261204';expected={'web':'66a77455f52684f0295b6d617f2cdb8cbdaff6d3bf4f0fd811c0f0ae6cfeef22','editable':'1c39e49781711a816b79dc22952e5417f59eb727d66cc79a658d98c28e569589'};files={};receipts=[]
 for kind,h in expected.items():
  p=delivery/f'LG-ovens-22-{kind}-conditions-20261204.zip';assert sha(p.read_bytes())==h
  with zipfile.ZipFile(p) as z:
   manifest=json.loads(z.read('SHA256-MANIFEST.json'))
   for n,m in manifest.items():
    if n=='README-KO.md':continue
    assert n.startswith(OWNED),n;dest=R/n;assert dest.resolve().is_relative_to(R.resolve())
    data=z.read(n);assert sha(data)==m['sha256'] and len(data)==m['bytes'];assert n not in files or files[n]==m,'Different payload for shared archive path: '+n
    if n not in files:dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data);files[n]=m
  receipts.append({'name':p.name,'sha256':h})
 source=R.parent/'HouseTwin-ovens-20261203'
 for n in ['docs/ovens-conditions/packages.json','docs/ovens-conditions/delivery-tests.json']:
  data=(source/n).read_bytes();(R/n).write_bytes(data);files[n]={'sha256':sha(data),'bytes':len(data)}
 original=(R/'.gitattributes').read_bytes();patterns=[]
 for prefix in OWNED:patterns.append(prefix+'** -text whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol')
 for folder in ['models/lg/ovens','docs/ovens','docs/ovens-b2b','docs/ovens-installation','docs/ovens-conditions']:
  exts=['f3d','step','blend','glb','png','jpg','jpeg','pdf'] if folder.startswith('models/') else ['png','jpg','jpeg','pdf']
  patterns.extend(folder+'/**/*.'+ext+' filter=lfs diff=lfs merge=lfs -text' for ext in exts)
 addition=b'\n# Reviewed LG oven delivery: scoped assets and byte-stable rule evidence\n'+('\n'.join(patterns)+'\n').encode();(R/'.gitattributes').write_bytes(original+addition)
 dump(T/'baseline.json',{'base':base,'files':old,'gitattributes_hex':original.hex()});dump(T/'delivery-files.json',files)
 dump(D/'github-upload-20261207.json',{'date':'2026-12-07','source_local_commit':'901530d','remote_base':base,'scope':'22 ovens only; latest reviewed web + editable delivery union','delivery_archives':receipts,'imported_delivery_files':len(files),'model_skus':22,'model_files':{'glb':22,'blend':22,'f3d':11,'step':11},'full_downloaded_manuals_or_html_added':False,'other_worktrees_modified':False,'publication_validation':'github-verification/verification.json'})
 print('OVEN_PUBLISH_SNAPSHOT_IMPORTED',len(files),'BASE',base)
if __name__=='__main__':main()
