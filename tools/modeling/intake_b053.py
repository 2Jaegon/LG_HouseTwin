"""Preserve exact B053S14 originals and acquire SKU-specific references."""
from pathlib import Path
import json,hashlib,shutil,urllib.request,zipfile
r=Path(__file__).resolve().parents[2];h=r.parent/'output/lg-fridge-continuation-20261130/LG-Refrigerator-Continuation-20261130';m=r/'models/lg/refrigerators/B053S14.AKOR';tmp=r/'tmp/b053'
assert not (m/'metadata/lineage.json').exists(),'One-time intake'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,q):p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
for f in ['source/baseline','source/v2','web','metadata','references/gallery','references/manual','qa','integration']:(m/f).mkdir(parents=True,exist_ok=True)
tmp.mkdir(parents=True,exist_ok=True)
t=next(x for x in json.loads((h/'inventory/targets.json').read_text('utf8')) if x['sku']=='B053S14.AKOR');ref=next(x for x in json.loads((h/'inventory/reference-index.json').read_text('utf8')) if x['sku']==t['sku']);rows=[]
for f in t['baseline_files']:
 src=h/f;dst=m/'source/baseline'/src.name;shutil.copyfile(src,dst);assert sha(src)==sha(dst);rows.append(dict(repo_path=dst.relative_to(r).as_posix(),handoff_relative_path=f,sha256=sha(src)))
dump(m/'metadata/lineage.json',dict(sku=t['sku'],selected_source='color-batch03 / B053-batch03',inputs=rows,input_handoff_preserved=True))
shutil.copyfile(h/'baseline/library'/t['source_release_record']['metadata_file'],m/'references/baseline-metadata.json');dump(m/'references/intake-reference-index.json',ref)
def get(url,p):
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=60) as response:p.write_bytes(response.read())
 return dict(url=url,path=p.relative_to(m).as_posix() if p.is_relative_to(m) else p.relative_to(r).as_posix(),sha256=sha(p),review_status='downloaded_not_reviewed')
gallery=[get(g['url'],m/'references/gallery'/f'{i:02}_{g["url"].rsplit("/",1)[1]}') for i,g in enumerate(ref['gallery'])]
gallery.append(get(ref['dimension_images'][0]['url'],m/'references/gallery/08_B051S15.akor_2p.jpg'))
docs=[]
for d in ref['documents']:
 src=h/d['file'];dst=m/'references/manual'/(d['key']+'.pdf') if d['kind']=='pdf' else tmp/'online-manual.zip';shutil.copyfile(src,dst);assert sha(dst)==d['sha256'];docs.append(dict(d,path=dst.relative_to(m).as_posix() if dst.is_relative_to(m) else dst.relative_to(r).as_posix()))
 if d['kind']=='archive':
  with zipfile.ZipFile(dst) as z:
   for info in z.infolist():
    target=(tmp/'online'/info.filename).resolve();assert target.is_relative_to((tmp/'online').resolve());z.extract(info,tmp/'online')
get(t['product_url'],tmp/'product.html');get(t['support_url'],tmp/'support.html')
dump(m/'references/sources.json',dict(sku=t['sku'],accessed='2026-12-01',product_url=t['product_url'],support_url=t['support_url'],official_whd_mm=[443,501,450],official_color_label='퓨어',gallery=gallery,documents=docs,reference_content_review_complete=False,full_archive_committed=False,official_door_max_deg=None,dimension_image_shared_filename='B051S15.akor_2p.jpg; verify illustrated measurements against exact model spec/manual'))
print(json.dumps(dict(originals=len(rows),gallery=len(gallery),manuals=len(docs))))
