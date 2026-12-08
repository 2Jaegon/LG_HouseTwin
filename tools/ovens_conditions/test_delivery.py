from common import *
import zipfile,tempfile,os,subprocess,shutil
def main():
 packages=read(D/'packages.json');records=[];temp=Path(tempfile.mkdtemp(prefix='oven-conditions-delivery-',dir=R/'tmp'));extract=temp/'delivery';extract.mkdir();geometry=read(R/'docs/ovens-installation/geometry-baseline.json')
 for item in packages:
  p=Path(item['file']);assert sha(p)==item['sha256']
  with zipfile.ZipFile(p) as z:
   names=z.namelist();assert len(names)==len(set(names));manifest=json.loads(z.read('SHA256-MANIFEST.json'));assert set(names)==set(manifest)|{'SHA256-MANIFEST.json'}
   for n,row in manifest.items():
    b=z.read(n);assert len(b)==row['bytes'] and hashlib.sha256(b).hexdigest()==row['sha256'];assert not b.startswith(b'version https://git-lfs.github.com/spec/');assert (extract/n).resolve().is_relative_to(extract.resolve())
   assert not any(n.endswith(('.sqlite','.sqlite3','.env')) or '/overlay/' in n or '/references/' in n and n.endswith('.pdf') for n in names)
   counts={ext:sum(n.lower().endswith('.'+ext)for n in names)for ext in ['glb','f3d','step','blend']};assert counts==({'glb':22,'f3d':0,'step':0,'blend':0} if '-web-' in p.name else {'glb':0,'f3d':11,'step':11,'blend':22})
   pdf='docs/ovens-conditions/추가설치조건-검수보고서.pdf';assert hashlib.sha256(z.read(pdf)).hexdigest()==sha(D/Path(pdf).name);z.extractall(extract);records.append({'file':p.name,'passed':True,'sha256':item['sha256'],'manifest_files_checked':len(manifest),'asset_counts':counts,'reviewed_pdf_matches':True})
 assert all(sha(extract/n)==h for n,h in geometry.items());base=temp/'existing';base.mkdir();baseline={}
 for rel in ['dist/js/viewer.js','dist/js/remodel.js','dist/models/products/index.json']:
  p=base/rel;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(R.parent/'housetwin-redesign'/rel,p);baseline[rel]=sha(p)
 env=os.environ.copy();env['HOUSETWIN_BASE']=str(base);env['HOUSETWIN_OVEN_INTEGRATION']='integration/ovens-conditions';setup=subprocess.run([sys.executable,'-X','utf8','tools/ovens/setup_editor.py'],cwd=extract,env=env,capture_output=True,text=True,check=True)
 assert all(sha(base/n)==h for n,h in baseline.items());old=read(base/'dist/models/products/index.json')['models'];over=extract/'integration/ovens-conditions/overlay/dist';new=read(over/'models/products/index.json')['models'];targets=set(read(extract/'models/lg/ovens/shared/installation-conditions-v2.json')['models']);assert len(targets)==22 and all(new[k]==v for k,v in old.items()if k not in targets)
 for n in ['oven-controls.js','oven-planner.js','oven-conditions.js']:assert sha(over/'js'/n)==sha(R/'tools/ovens'/n)
 assert all(sha(extract/n)==h for n,h in geometry.items())
 code="import sys;from pathlib import Path;sys.path.insert(0,str(Path(sys.argv[1])/'tools'));import local_bootstrap;sys.path.insert(0,str(Path.cwd()/'tools/ovens'));from service import CONTRACTS;from installation import evaluate;from conditions import RULES;assert len(CONTRACTS)==22 and len(RULES['models'])==22;results=[evaluate(m,{})for m in CONTRACTS.values()];assert all(d['schema_version']==2 and d['verdict']=='unknown' and not d['physical_installation_guaranteed']for d in results);print('EXTRACTED_EVALUATOR22_PASSED')"
 runtime=subprocess.run([str(R.parent/'housetwin-redesign/.venv-local/Scripts/python.exe'),'-u','-B','-c',code,str(R.parent/'housetwin-redesign')],cwd=extract,capture_output=True,text=True,check=True)
 report={'passed':True,'records':records,'geometry66_preserved_after_extraction':True,'combined_web_and_editable_extracted':True,'extracted_setup_passed':True,'extracted_evaluator_22_models_passed':True,'source_rules_and_ui_copied':True,'base_files_unchanged':True,'non_target_catalog_preserved':True,'target_oven_catalog_skus':22,'other_appliance_files_written':False,'real_site_approval':False,'test_directory':str(temp),'setup_stdout':setup.stdout.strip(),'runtime_stdout':runtime.stdout.strip()};dump(D/'delivery-tests.json',report);dump(OUT/'delivery-tests.json',report);shutil.copy2(D/'packages.json',OUT/'packages.json')
 files=[Path(x['file'])for x in packages]+[OUT/'추가설치조건-검수보고서.pdf',OUT/'개발자-인계.md',OUT/'delivery-tests.json',OUT/'packages.json',OUT/'README-KO.md'];(OUT/'SHA256SUMS.txt').write_text('\n'.join(sha(p)+'  '+p.name for p in files)+'\n','utf8');assert all(sha(OUT/n)==h for h,n in (line.split('  ',1)for line in (OUT/'SHA256SUMS.txt').read_text('utf8').splitlines()));print('EXTENDED_OVEN_DELIVERY_PASSED',len(records))
if __name__=='__main__':main()
