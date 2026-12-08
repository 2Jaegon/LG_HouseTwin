from research import *
import zipfile,subprocess,tempfile,shutil,os
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 packages=json.loads((D/'packages.json').read_text('utf8'));reports=[]
 for item in packages:
  p=Path(item['file']);assert sha(p)==item['sha256']
  with zipfile.ZipFile(p) as z:
   manifest=json.loads(z.read('SHA256-MANIFEST.json'));assert all(hashlib.sha256(z.read(name)).hexdigest()==row['sha256'] for name,row in manifest.items());assert not any(n.endswith(('.sqlite3','.env')) for n in z.namelist())
   report={'archive':str(p),'sha256':sha(p),'manifest_files_checked':len(manifest),'passed':True}
   if '-web-' in p.name:
    temp=Path(tempfile.mkdtemp(prefix='oven-portable-',dir=R/'tmp'));extract=temp/'web';extract.mkdir();base=temp/'existing';base.mkdir()
    for n in z.namelist():assert (extract/n).resolve().is_relative_to(extract.resolve()),n
    z.extractall(extract)
    baseline={}
    for rel in ['dist/js/viewer.js','dist/js/remodel.js','dist/models/products/index.json']:
     source=R.parent/'housetwin-redesign'/rel;dest=base/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(source.read_bytes());baseline[rel]=sha(dest)
    env=os.environ.copy();env['HOUSETWIN_BASE']=str(base)
    out=subprocess.run([sys.executable,'-X','utf8','tools/ovens/setup_editor.py'],cwd=extract,env=env,capture_output=True,text=True,check=True)
    assert all(sha(base/rel)==v for rel,v in baseline.items());original=json.loads((base/'dist/models/products/index.json').read_text('utf8'));merged=json.loads((extract/'integration/ovens/overlay/dist/models/products/index.json').read_text('utf8'));assert all(merged['models'][k]==v for k,v in original['models'].items() if k not in ORDER);assert all(s in merged['models'] for s in ORDER)
    report.update(extracted_workflow_passed=True,base_files_unchanged=True,non_target_catalog_preserved=True,rollback_requires_only_stopping_overlay=True,test_directory=str(temp),stdout=out.stdout.strip())
   reports.append(report)
 dump(D/'portable-tests.json',{'passed':True,'records':reports});print('PORTABLE_ARCHIVES_PASSED',len(reports))
if __name__=='__main__':main()
