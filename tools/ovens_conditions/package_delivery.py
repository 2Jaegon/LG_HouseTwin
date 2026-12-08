from common import *
import zipfile,shutil,subprocess
BASE_HASHES={'web':'e2b4a9cdc9b756cf33cb68cb3e0b8cb1acc76ab863fd9893f0cb8fc43b6de5c0','editable':'8e09d7ce18f21e7e3b43e5411fdae9416bc949d4c0312e3d0963b813c52dc694'}
def main():
 audit=read(D/'final-audit.json');assert audit['passed'];assert all(sha(R/n)==h for n,h in audit['runtime_file_sha256'].items())
 pdf=D/'추가설치조건-검수보고서.pdf';layout=read(D/'report-layout-tests.json');assert layout['visual_review_passed'] and layout['checked_pdf_sha256']==sha(pdf)
 OUT.mkdir(parents=True,exist_ok=True);readme=(D/'README-KO.md').read_bytes();(OUT/'README-KO.md').write_bytes(readme);checkpoint=subprocess.check_output(['git','rev-parse','HEAD'],cwd=R,text=True).strip();receipts=[]
 for kind in ['web','editable']:
  base=R.parent/f'output/lg-ovens-installation-20261204/LG-ovens-22-{kind}-installation-20261204.zip';assert sha(base)==BASE_HASHES[kind]
  with zipfile.ZipFile(base) as z:
   names={n for n in z.namelist() if n not in ['SHA256-MANIFEST.json','README-KO.md']};changes={}
   for folder in [R/'tools/ovens',R/'tools/ovens_conditions']:
    for p in folder.glob('*'):
     if p.is_file() and p.suffix in ['.py','.js','.cjs','.mjs']:changes[p.relative_to(R).as_posix()]=p
   for p in [M/'shared/installation-conditions-v2.json',M/'shared/combination-registry-v1.json']:changes[p.relative_to(R).as_posix()]=p
   for folder in [D,R/'examples/ovens-conditions',R/'integration/ovens-conditions']:
    for p in folder.rglob('*'):
     if not p.is_file() or 'overlay' in p.parts or 'references' in p.relative_to(folder).parts or 'failure' in p.name or p.name in ['editor.log','packages.json','delivery-tests.json']:continue
     changes[p.relative_to(R).as_posix()]=p
   names.update(changes);dest=OUT/f'LG-ovens-22-{kind}-conditions-20261204.zip';manifest={}
   with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as target:
    for name in sorted(names):
     data=changes[name].read_bytes() if name in changes else z.read(name);assert not data.startswith(b'version https://git-lfs.github.com/spec/');target.writestr(name,data);manifest[name]={'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)}
    target.writestr('README-KO.md',readme);manifest['README-KO.md']={'sha256':hashlib.sha256(readme).hexdigest(),'bytes':len(readme)};target.writestr('SHA256-MANIFEST.json',json.dumps(manifest,ensure_ascii=False,indent=2))
   receipts.append({'file':str(dest),'sha256':sha(dest),'bytes':dest.stat().st_size,'manifest_files':len(manifest),'base_archive_sha256':BASE_HASHES[kind],'local_checkpoint':checkpoint})
 dump(D/'packages.json',receipts);shutil.copy2(pdf,OUT/pdf.name);shutil.copy2(D/'개발자-인계.md',OUT/'개발자-인계.md');print('EXTENDED_OVEN_PACKAGED',[(Path(r['file']).name,r['bytes'])for r in receipts])
if __name__=='__main__':main()
