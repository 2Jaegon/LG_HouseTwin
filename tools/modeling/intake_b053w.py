"""Exact W-SKU intake; preserve common originals and own official gallery."""
from pathlib import Path
import json,shutil,hashlib,urllib.request
r=Path(__file__).resolve().parents[2];h=r.parent/'output/lg-fridge-continuation-20261130/LG-Refrigerator-Continuation-20261130';m=r/'models/lg/refrigerators/B053W14.AKOR';s=r/'models/lg/refrigerators/B053S14.AKOR';tmp=r/'tmp/b053w'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,q):p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
assert not (m/'metadata/lineage.json').exists(),'One-time intake, never overwrite revisions'
for f in ['source/baseline','source/v2','web','metadata','references/gallery','references/manual','qa','integration']:(m/f).mkdir(parents=True,exist_ok=True)
tmp.mkdir(parents=True,exist_ok=True)
t=next(x for x in json.loads((h/'inventory/targets.json').read_text('utf8')) if x['sku']=='B053W14.AKOR');ref=next(x for x in json.loads((h/'inventory/reference-index.json').read_text('utf8')) if x['sku']==t['sku']);rows=[]
for f in t['baseline_files']:
 p=h/f;dst=m/'source/baseline'/p.name;shutil.copyfile(p,dst);assert sha(p)==sha(dst)==sha(s/'source/baseline'/p.name);rows.append(dict(repo_path=dst.relative_to(r).as_posix(),handoff_relative_path=f,sha256=sha(dst)))
shutil.copyfile(h/'baseline/library'/t['source_release_record']['metadata_file'],m/'references/baseline-metadata.json');dump(m/'references/intake-reference-index.json',ref)
def get(url,p):
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=60) as response:p.write_bytes(response.read())
 return dict(url=url,path=p.relative_to(m).as_posix() if p.is_relative_to(m) else p.relative_to(r).as_posix(),sha256=sha(p),review_status='downloaded_not_reviewed')
gallery=[get(g['url'],m/'references/gallery'/f'{i:02}_{g["url"].rsplit("/",1)[1]}') for i,g in enumerate(ref['gallery'])];gallery.append(get(ref['dimension_images'][0]['url'],m/'references/gallery/08_B051W15.akor_2p.jpg'))
get(t['product_url'],tmp/'product.html');get(t['support_url'],tmp/'support.html');support=(tmp/'support.html').read_text('utf8')
docs=[]
for d in ref['documents']:
 assert d['key'] in support,'Support links changed: review new manual before deriving'
 if d['kind']=='pdf':
  dst=m/'references/manual'/(d['key']+'.pdf');shutil.copyfile(h/d['file'],dst);assert sha(dst)==d['sha256'];docs.append(dict(d,path=dst.relative_to(m).as_posix()))
shutil.copytree(s/'references/manual/online',m/'references/manual/online')
q=json.loads((s/'references/sources.json').read_text('utf8'));q.update(sku=t['sku'],product_url=t['product_url'],support_url=t['support_url'],official_color_label='슈퍼화이트',gallery=gallery,documents=docs,reference_content_review_complete=False,exact_W_support_again_links_same_three_document_ids=True)
q['dimension_image_shared_filename']='B051W15.akor_2p.jpg; verify443x501x450 with exact W spec/newer type1 manual';q['additional_official_search']={'date':'2026-12-01','queries':['site:lge.co.kr B053W14 개방각','site:lge.co.kr B053W14 설치 각도'],'no_exact_numeric_maximum_found':True,'not_exhaustive_internet_claim':True};dump(m/'references/sources.json',q)
dump(m/'metadata/lineage.json',dict(sku=t['sku'],selected_source='color-batch03 / B053-batch03',inputs=rows,input_handoff_preserved=True,shared_baseline_with='B053S14.AKOR',shared_baseline_all_four_hashes_equal=True,variant_derivation_pending_photo_review=True,geometry_parent_commit='ac52ed9d44b818c71dcb8378fc57bf1611b19916',geometry_parent_assets=[dict(path=p.relative_to(r).as_posix(),sha256=sha(p)) for p in sorted((s/'source/v2').glob('*')) if p.suffix in ['.f3d','.step','.blend']]))
print(json.dumps(dict(sku=t['sku'],own_gallery=len(gallery),originals=len(rows),same_original_hashes=True,same_official_manual_links=True)))
