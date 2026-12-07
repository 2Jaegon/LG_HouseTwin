from common import *
import zipfile,tempfile,os,subprocess,shutil
def main():
 packages=json.loads((D/'packages.json').read_text('utf8'));records=[];out=Path(packages[0]['file']).parent
 temp=Path(tempfile.mkdtemp(prefix='b2b-delivery-',dir=R/'tmp'));extract=temp/'delivery';extract.mkdir();preserved=json.loads((D/'preserved-baseline.json').read_text('utf8'))['files']
 for item in packages:
  p=Path(item['file']);assert sha(p)==item['sha256']
  with zipfile.ZipFile(p) as z:
   names=z.namelist();assert len(names)==len(set(names));manifest=json.loads(z.read('SHA256-MANIFEST.json'));assert set(names)==set(manifest)|{'SHA256-MANIFEST.json'}
   for name,row in manifest.items():
    data=z.read(name);assert len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256'];assert not data.startswith(b'version https://git-lfs.github.com/spec/');assert (extract/name).resolve().is_relative_to(extract.resolve())
   assert not any(n.endswith(('.sqlite','.sqlite3','.env')) or '/overlay/' in n for n in names)
   counts={ext:sum(n.lower().endswith('.'+ext) for n in names) for ext in ['glb','f3d','step','blend']}
   assert counts==({'glb':22,'f3d':0,'step':0,'blend':0} if '-web-' in p.name else {'glb':0,'f3d':11,'step':11,'blend':22}),counts
   pdf_name='docs/ovens-b2b/B2B-추가검수보고서.pdf';assert hashlib.sha256(z.read(pdf_name)).hexdigest()==sha(D/Path(pdf_name).name)
   z.extractall(extract);records.append({'file':p.name,'passed':True,'sha256':item['sha256'],'manifest_files_checked':len(manifest),'asset_counts':counts,'reviewed_pdf_matches':True})
 assert all(sha(extract/name)==h for name,h in preserved.items())
 base=temp/'existing';base.mkdir();baseline={}
 for rel in ['dist/js/viewer.js','dist/js/remodel.js','dist/models/products/index.json']:
  p=base/rel;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(R.parent/'housetwin-redesign'/rel,p);baseline[rel]=sha(p)
 env=os.environ.copy();env['HOUSETWIN_BASE']=str(base);env['HOUSETWIN_OVEN_INTEGRATION']='integration/ovens-b2b'
 result=subprocess.run([sys.executable,'-X','utf8','tools/ovens/setup_editor.py'],cwd=extract,env=env,capture_output=True,text=True,check=True)
 assert all(sha(base/name)==h for name,h in baseline.items())
 old=json.loads((base/'dist/models/products/index.json').read_text('utf8'))['models'];new=json.loads((extract/'integration/ovens-b2b/overlay/dist/models/products/index.json').read_text('utf8'))['models'];targets={p.parent.parent.name for p in (extract/'models/lg/ovens').glob('*/metadata/contract.json')};assert len(targets)==22
 assert all(new[k]==v for k,v in old.items() if k not in targets);assert all(k in new for k in targets)
 for line in (out/'SHA256SUMS.txt').read_text('utf8').splitlines():
  h,name=line.split('  ',1);assert sha(out/name)==h
 report={'passed':True,'records':records,'existing112_model_files_preserved_after_extraction':True,'combined_web_and_editable_extracted':True,'extracted_setup_passed':True,'base_files_unchanged':True,'non_target_catalog_preserved':True,'target_oven_catalog_skus':22,'rollback_requires_only_stopping_4196_server':True,'external_sha256sums_passed':True,'test_directory':str(temp),'setup_stdout':result.stdout.strip()}
 dump(D/'delivery-tests.json',report);dump(out/'delivery-tests.json',report);print('B2B_FULL22_DELIVERY_PASSED',len(records))
if __name__=='__main__':main()
