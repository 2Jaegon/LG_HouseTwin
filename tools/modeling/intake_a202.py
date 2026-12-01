"""Preserve A202S b77 originals and acquire exact official references only."""
from pathlib import Path
import json,shutil,hashlib,urllib.request,zipfile
r=Path(__file__).resolve().parents[2];h=r.parent/'output/lg-fridge-continuation-20261130/LG-Refrigerator-Continuation-20261130';sku='A202S.AKOR';m=r/'models/lg/refrigerators'/sku
assert not (m/'metadata/lineage.json').exists(),'One-time intake, never overwrite revisions'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf8')
for name in ['source/baseline','source/v2','web','metadata','references/gallery','references/manual','qa','integration']:(m/name).mkdir(parents=True,exist_ok=True)
tmp=r/'tmp/a202';tmp.mkdir(parents=True,exist_ok=True)
t=next(x for x in json.loads((h/'inventory/targets.json').read_text('utf8')) if x['sku']==sku);ref=next(x for x in json.loads((h/'inventory/reference-index.json').read_text('utf8')) if x['sku']==sku)
rows=[]
for path in t['baseline_files']:
 src=h/path;dest=m/'source/baseline'/src.name;shutil.copyfile(src,dest);assert sha(src)==sha(dest);rows.append({'repo_path':dest.relative_to(r).as_posix(),'handoff_relative_path':path,'sha256':sha(src)})
meta=h/'baseline/library'/t['source_release_record']['metadata_file'];shutil.copyfile(meta,m/'references/baseline-metadata.json');dump(m/'references/intake-reference-index.json',ref)
dump(m/'metadata/lineage.json',{'sku':sku,'selected_source':'continuation-b77-series02 / A202-b77','inputs':rows,'input_handoff_preserved':True})
def get(url,p):
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=60) as response:p.write_bytes(response.read())
 return {'url':url,'path':p.relative_to(m).as_posix() if p.is_relative_to(m) else p.relative_to(r).as_posix(),'sha256':sha(p),'review_status':'downloaded_not_yet_reviewed'}
gallery=[]
for i,g in enumerate(ref['gallery']):gallery.append(get(g['url'],m/'references/gallery'/f'{i:02}_{g["url"].rsplit("/",1)[1]}'))
gallery.append(get(ref['dimension_images'][0]['url'],m/'references/gallery/07_a202s.akor_2p.jpg'))
docs=[]
for d in ref['documents']:
 src=h/d['file'];dest=m/'references/manual/A202S-20230912.pdf' if d['kind']=='pdf' else tmp/'online-manual.zip';shutil.copyfile(src,dest);assert sha(src)==d['sha256'];docs.append({**d,'path':dest.relative_to(m).as_posix() if dest.is_relative_to(m) else dest.relative_to(r).as_posix()})
 if d['kind']=='archive':
  with zipfile.ZipFile(dest) as z:
   for info in z.infolist():
    target=(tmp/'online'/info.filename).resolve();assert target.is_relative_to((tmp/'online').resolve());z.extract(info,tmp/'online')
get(t['product_url'],tmp/'product.html');get(t['support_url'],tmp/'support.html')
dump(m/'references/sources.json',{'sku':sku,'accessed':'2026-12-01','product_url':t['product_url'],'support_url':t['support_url'],'official_whd_mm':[600,1383,629],'official_door_max_deg':None,'gallery':gallery,'documents':docs,'online_manual_url':'https://gscs-manual.lge.com/CNZ/MFL69140222/ko-kr/main.html','full_manual_zip_committed':False,'reference_content_review_complete':False})
print(json.dumps({'inputs':len(rows),'gallery':len(gallery),'pdf_and_online_archive_preserved':True}))
