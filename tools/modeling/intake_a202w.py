"""One-time exact-SKU intake. Preserve b77 and explicitly establish variant lineage."""
from pathlib import Path
import hashlib,json,shutil,urllib.request
r=Path(__file__).resolve().parents[2]
h=r.parent/'output/lg-fridge-continuation-20261130/LG-Refrigerator-Continuation-20261130'
m=r/'models/lg/refrigerators/A202W.AKOR';s=r/'models/lg/refrigerators/A202S.AKOR';tmp=r/'tmp/a202w'
assert not (m/'metadata/lineage.json').exists(),'Do not overwrite completed intake'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,q):p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
for f in ['source/baseline','source/v2','references/gallery','references/manual','metadata','qa','integration']:(m/f).mkdir(parents=True,exist_ok=True)
tmp.mkdir(parents=True,exist_ok=True)
t=next(x for x in json.loads((h/'inventory/targets.json').read_text('utf8')) if x['sku']=='A202W.AKOR')
ref=next(x for x in json.loads((h/'inventory/reference-index.json').read_text('utf8')) if x['sku']=='A202W.AKOR')
inputs=[]
for f in t['baseline_files']:
 p=h/f;dst=m/'source/baseline'/p.name;shutil.copyfile(p,dst)
 assert sha(p)==sha(dst)==sha(s/'source/baseline'/p.name)
 inputs.append(dict(repo_path=dst.relative_to(r).as_posix(),handoff_relative_path=f,sha256=sha(dst)))
shutil.copyfile(h/'baseline/library'/t['source_release_record']['metadata_file'],m/'references/baseline-metadata.json')
dump(m/'references/intake-reference-index.json',ref)
def get(url,p):
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=60) as response:p.write_bytes(response.read())
 return dict(url=url,path=p.relative_to(m).as_posix() if p.is_relative_to(m) else p.relative_to(r).as_posix(),sha256=sha(p),review_status='downloaded_not_reviewed')
gallery=[get(g['url'],m/'references/gallery'/f'{i:02}_{g["url"].rsplit("/",1)[1]}') for i,g in enumerate(ref['gallery'])]
gallery.append(get(ref['dimension_images'][0]['url'],m/'references/gallery/07_a202w.akor_2p.jpg'))
get(t['product_url'],tmp/'product.html');get(t['support_url'],tmp/'support.html')
pdf=next(x for x in ref['documents'] if x['kind']=='pdf');p=m/'references/manual/A202W-20230912.pdf';shutil.copyfile(h/pdf['file'],p);assert sha(p)==pdf['sha256']
shutil.copytree(s/'references/manual/online',m/'references/manual/online')
sources=json.loads((s/'references/sources.json').read_text('utf8'));sources.update(sku='A202W.AKOR',product_url=t['product_url'],support_url=t['support_url'],gallery=gallery,reference_content_review_complete=False)
sources['documents']=[dict(pdf,path=p.relative_to(m).as_posix())]
sources['search_findings']=['2026-12-01 exact A202W support again links the same PDF and online manual as A202S; common manual includes variant disclaimer.','Product spec: Super White,200L,600x1383x629,pocket grip,6 clear drawers plus1 ice tier,direct cooling.','No numeric maximum door angle or drawer travel identified in linked manual. F1160/G1025 are envelope lengths.']
dump(m/'references/sources.json',sources)
dump(m/'metadata/lineage.json',dict(sku='A202W.AKOR',selected_source='continuation-b77-series02 / A202-b77',inputs=inputs,input_handoff_preserved=True,shared_baseline_with='A202S.AKOR',shared_baseline_all_four_hashes_equal=True,variant_derivation_pending_photo_review=True))
print(json.dumps(dict(sku='A202W.AKOR',baseline_files=len(inputs),own_gallery=len(gallery),same_baseline_hashes=True)))
