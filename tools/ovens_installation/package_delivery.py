from common import *
import zipfile,shutil,subprocess
BASE_HASHES={'web':'60d087545d751038c3570a542e6b5c0805c1e9cd159846e09fe0ad7efce47690','editable':'2c01aee12e8231b646ad28ac206e163b540349a2c93be609d043ebcd0b857395'}
def main():
 audit=read(D/'final-audit.json');assert audit['passed'];assert all(sha(R/p)==h for p,h in audit['runtime_file_sha256'].items());assert all(sha(M/r['sku']/'metadata/contract.json')==r['contract_sha256'] for r in audit['records'])
 layout=read(D/'report-layout-tests.json');pdf=D/'설치판정-최종검수보고서.pdf';assert layout['visual_review_passed'] and layout['checked_pdf_sha256']==sha(pdf)
 OUT.mkdir(parents=True,exist_ok=True);readme=(D/'README-KO.md').read_bytes();(OUT/'README-KO.md').write_bytes(readme);checkpoint=subprocess.check_output(['git','rev-parse','HEAD'],cwd=R,text=True).strip();receipts=[]
 for kind in ['web','editable']:
  base=R.parent/f'output/lg-ovens-b2b-20261204/LG-ovens-22-{kind}-20261204.zip';assert sha(base)==BASE_HASHES[kind]
  with zipfile.ZipFile(base) as z:
   names={n for n in z.namelist() if n not in ['SHA256-MANIFEST.json','README-KO.md']};changes={}
   for folder in [R/'tools/ovens',R/'tools/ovens_installation']:
    for p in folder.glob('*'):
     if p.is_file() and p.suffix in ['.py','.js','.cjs','.mjs']:changes[p.relative_to(R).as_posix()]=p
   for p in M.glob('*/metadata/contract.json'):changes[p.relative_to(R).as_posix()]=p
   for p in D.rglob('*'):
    rel=p.relative_to(D)
    if not p.is_file() or 'references' in rel.parts or 'failure' in p.name or p.name in ['packages.json','delivery-tests.json','editor.log']:continue
    changes[p.relative_to(R).as_posix()]=p
   for p in (R/'integration/ovens-installation').rglob('*'):
    if p.is_file() and 'overlay' not in p.parts:changes[p.relative_to(R).as_posix()]=p
   names.update(changes);dest=OUT/f'LG-ovens-22-{kind}-installation-20261204.zip';manifest={}
   with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as target:
    for name in sorted(names):
     data=changes[name].read_bytes() if name in changes else z.read(name);assert not data.startswith(b'version https://git-lfs.github.com/spec/')
     target.writestr(name,data);manifest[name]={'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)}
    target.writestr('README-KO.md',readme);manifest['README-KO.md']={'sha256':hashlib.sha256(readme).hexdigest(),'bytes':len(readme)};target.writestr('SHA256-MANIFEST.json',json.dumps(manifest,ensure_ascii=False,indent=2))
   receipts.append({'file':str(dest),'sha256':sha(dest),'bytes':dest.stat().st_size,'manifest_files':len(manifest),'base_archive_sha256':BASE_HASHES[kind],'local_checkpoint':checkpoint})
 dump(D/'packages.json',receipts);shutil.copy2(pdf,OUT/pdf.name);print('INSTALLATION_PACKAGED',[(Path(r['file']).name,r['bytes'])for r in receipts])
if __name__=='__main__':main()
