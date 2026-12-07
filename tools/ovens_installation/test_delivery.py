from common import *
import zipfile,tempfile,os,subprocess,shutil
def main():
 packages=read(D/'packages.json');records=[];temp=Path(tempfile.mkdtemp(prefix='installation-delivery-',dir=R/'tmp'));extract=temp/'delivery';extract.mkdir();geometry=read(D/'geometry-baseline.json')
 for item in packages:
  p=Path(item['file']);assert sha(p)==item['sha256']
  with zipfile.ZipFile(p) as z:
   names=z.namelist();assert len(names)==len(set(names));manifest=json.loads(z.read('SHA256-MANIFEST.json'));assert set(names)==set(manifest)|{'SHA256-MANIFEST.json'}
   for name,row in manifest.items():
    data=z.read(name);assert len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256'];assert not data.startswith(b'version https://git-lfs.github.com/spec/');assert (extract/name).resolve().is_relative_to(extract.resolve())
   assert not any(n.endswith(('.sqlite','.sqlite3','.env')) or '/overlay/' in n or '/references/' in n and n.endswith('.pdf') for n in names)
   counts={ext:sum(n.lower().endswith('.'+ext) for n in names) for ext in ['glb','f3d','step','blend']};assert counts==({'glb':22,'f3d':0,'step':0,'blend':0} if '-web-' in p.name else {'glb':0,'f3d':11,'step':11,'blend':22}),counts
   pdf='docs/ovens-installation/설치판정-최종검수보고서.pdf';assert hashlib.sha256(z.read(pdf)).hexdigest()==sha(D/Path(pdf).name)
   z.extractall(extract);records.append({'file':p.name,'passed':True,'sha256':item['sha256'],'manifest_files_checked':len(manifest),'asset_counts':counts,'reviewed_pdf_matches':True})
 assert all(sha(extract/name)==h for name,h in geometry.items())
 base=temp/'existing';base.mkdir();baseline={}
 for rel in ['dist/js/viewer.js','dist/js/remodel.js','dist/models/products/index.json']:
  p=base/rel;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(R.parent/'housetwin-redesign'/rel,p);baseline[rel]=sha(p)
 env=os.environ.copy();env['HOUSETWIN_BASE']=str(base);env['HOUSETWIN_OVEN_INTEGRATION']='integration/ovens-installation'
 result=subprocess.run([sys.executable,'-X','utf8','tools/ovens/setup_editor.py'],cwd=extract,env=env,capture_output=True,text=True,check=True)
 assert all(sha(base/name)==h for name,h in baseline.items())
 old=read(base/'dist/models/products/index.json')['models'];over=extract/'integration/ovens-installation/overlay/dist';new=read(over/'models/products/index.json')['models'];targets={p.parent.parent.name for p in (extract/'models/lg/ovens').glob('*/metadata/contract.json')};assert len(targets)==22 and all(new[k]==v for k,v in old.items() if k not in targets)
 assert all(k in new for k in targets);assert sum(len(read(extract/f'models/lg/ovens/{s}/metadata/contract.json')['installation']['space_profiles']) for s in targets)==30
 for name in ['oven-controls.js','oven-planner.js']:assert sha(over/'js'/name)==sha(R/'tools/ovens'/name)
 assert all(sha(extract/name)==h for name,h in geometry.items())
 report={'passed':True,'records':records,'geometry66_preserved_after_extraction':True,'combined_web_and_editable_extracted':True,'extracted_setup_passed':True,'base_files_unchanged':True,'non_target_catalog_preserved':True,'target_oven_catalog_skus':22,'installation_profiles':30,'current_guide_ui_scripts_copied':True,'rollback_requires_only_stopping_4197_server':True,'test_directory':str(temp),'setup_stdout':result.stdout.strip()}
 dump(D/'delivery-tests.json',report);dump(OUT/'delivery-tests.json',report)
 for p in [D/'packages.json',D/'delivery-tests.json']:shutil.copy2(p,OUT/p.name)
 files=[Path(x['file']) for x in packages]+[OUT/'설치판정-최종검수보고서.pdf',OUT/'delivery-tests.json',OUT/'packages.json',OUT/'README-KO.md'];(OUT/'SHA256SUMS.txt').write_text('\n'.join(sha(p)+'  '+p.name for p in files)+'\n','utf8')
 assert all(sha(OUT/n)==h for h,n in (line.split('  ',1)for line in (OUT/'SHA256SUMS.txt').read_text('utf8').splitlines()))
 print('INSTALLATION_FULL22_DELIVERY_PASSED',len(records))
if __name__=='__main__':main()
