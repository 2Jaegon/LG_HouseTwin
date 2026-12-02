"""Exact-SKU intake for the user-selected 19 products; never models a generic box."""
from pathlib import Path
import concurrent.futures,hashlib,json,re,shutil,sys,urllib.request,zipfile
R=Path(__file__).resolve().parents[2]
H=R.parent/'output/lg-fridge-continuation-20261130/LG-Refrigerator-Continuation-20261130'
TMP=R/'tmp/priority-20261202';TMP.mkdir(parents=True,exist_ok=True)
NAMES='T876MEE1H1 D646GBB041 G646GBB031 G646GBB021 G646MEE021 D646MEE021 H876GBB111 Q405MEE131 S836MDS002 T876MEE012 T876MQQ1H1 H876GBB011 Q405MEE133 D646SLL041 S834MEE111 M876GBB231 S836MEE022 M616GBB0M1 T873MEE111'.split()
TARGETS=json.loads((H/'inventory/targets.json').read_text('utf8'))
REFS=json.loads((H/'inventory/reference-index.json').read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,q):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
def get(url,p):
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=60) as f:b=f.read();resolved=f.url
 p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
 return dict(url=url,resolved_url=resolved,sha256=sha(p),bytes=len(b))
def exact(model):
 p=TMP/(model+'.html');url='https://www.lge.co.kr/product/refrigerators/'+model.lower()
 if not p.exists():get(url,p)
 html=p.read_text('utf8');chunks=[json.loads(x) for x in re.findall(r'self\.__next_f\.push\((.*?)\)</script>',html,re.S)]
 s=''.join(c[1] for c in chunks if len(c)>1 and isinstance(c[1],str));decoder=json.JSONDecoder()
 def obj(marker):
  i=s.index(marker);start=s.rfind('{',0,i);return decoder.raw_decode(s[start:])[0]
 unit=obj('"tabLabel":"'+model+'"');assert unit['tabLabel']==model
 identity=obj('"salesModelCode":"'+model+'"');assert identity['salesModelCode']==model
 fields=[dict(section=section['title'],label=x['name'],value=x['value']) for section in unit['sections'] for x in section['items']]
 gallery=list(dict.fromkeys(re.findall(r'"url":"(https://www\.lge\.co\.kr/kr/images/[^" ]+/gallery/[^" ]+)"',s)))
 if not gallery:gallery=list(dict.fromkeys('https://www.lge.co.kr'+x for x in re.findall(r'"url":"(/kr/images/[^" ]+/gallery/[^" ]+)"',s)))
 q=dict(model=model,sku=model+'.'+identity['salesSuffixCode'],identity={k:identity[k] for k in ['modelId','modelName','salesModelCode','salesSuffixCode']},product_url=url,accessed='2026-12-02',product_html_sha256=sha(p),fields=fields,gallery_urls=gallery,dimension_url='https://static.lge.co.kr'+unit['summaryImageUrl'],fresh_exact_page_verified=True,content_visually_reviewed=False)
 dump(TMP/(model+'.json'),q);return q
def discover():
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  result=list(pool.map(exact,NAMES))
 rows=[]
 for i,q in enumerate(result):
  t=next((x for x in TARGETS if x['model']==q['model']),None)
  rows.append(dict(priority=i+1,model=q['model'],sku=q['sku'],user_group='2026 launch selection' if i<14 else 'popular supplemental selection',baseline=t['baseline_files'] if t else [],status='exact_official_page_acquired_not_modeled',baseline_status='own_inventory_source_available' if t else 'missing_requires_verified_master_relation',official_fields=q['fields'],official_product_url=q['product_url'],official_snapshot_sha256=q['product_html_sha256'],visual_review_complete=False,closed_score=None,open_score=None))
 batch=dict(requested='2026-12-02',existing_handoff='G646GBB341.AKOR',selected_models=19,order=NAMES,items=rows,no_physical_accuracy_claim=True)
 dump(R/'docs/modeling/priority-20261202.json',batch)
 p=R/'docs/modeling/progress.json';progress=json.loads(p.read_text('utf8'));progress.update(updated='2026-12-02',active_priority_batch='docs/modeling/priority-20261202.json');dump(p,progress)
 p=R/'docs/modeling/queue.json';queue=json.loads(p.read_text('utf8'));queue['priority']=[q['sku'] for q in result];queue['priority_request_date']='2026-12-02';dump(p,queue)
 print(json.dumps([dict(model=q['model'],sku=q['sku'],gallery=len(q['gallery_urls']),dimensions=next(x['value'] for x in q['fields'] if '제품 크기' in x['label'])) for q in result],ensure_ascii=False))
def intake(model):
 assert model in NAMES;q=exact(model);sku=q['sku'];m=R/'models/lg/refrigerators'/sku;t=next((x for x in TARGETS if x['model']==model),None);ref=next((x for x in REFS if x['model']==model),None)
 for f in ['source/baseline','source/v2','web','metadata','references/gallery','references/manual','qa','integration']:(m/f).mkdir(parents=True,exist_ok=True)
 inputs=[]
 if t:
  for rel in t['baseline_files']:
   src=H/rel;dst=m/'source/baseline'/src.name
   if dst.exists():assert sha(dst)==sha(src)
   else:shutil.copyfile(src,dst)
   inputs.append(dict(repo_path=dst.relative_to(R).as_posix(),handoff_relative_path=rel,sha256=sha(src)))
  meta=H/'sources/products'/sku/'existing-metadata.json'
  if meta.exists():shutil.copyfile(meta,m/'references/baseline-metadata.json')
 dump(m/'metadata/lineage.json',dict(sku=sku,inputs=inputs,input_handoff_preserved=True,baseline_is_closed_draft=True,selected_family=t['family_id'] if t else None,new_source_relation_required=not bool(t)))
 dump(m/'references/official-product.json',q)
 if ref:dump(m/'references/intake-reference-index.json',ref)
 urls=q['gallery_urls'] or [g['url'] for g in ref['gallery']];urls=urls+[q['dimension_url']]
 def download(row):
  i,url=row;p=m/'references/gallery'/f'{i:02}_{url.rsplit("/",1)[1]}'
  if not p.exists():info=get(url,p)
  else:info=dict(url=url,sha256=sha(p),bytes=p.stat().st_size)
  return dict(**info,path=p.relative_to(m).as_posix(),review_status='downloaded_not_reviewed')
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:gallery=list(pool.map(download,enumerate(urls)))
 docs=[]
 for d in ref['documents'] if ref else []:
  src=H/d['file'];dst=m/'references/manual'/src.name if d['kind']=='pdf' else TMP/model/src.name
  dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst);assert sha(dst)==d['sha256']
  docs.append(dict(d,path=dst.relative_to(m).as_posix() if dst.is_relative_to(m) else dst.relative_to(R).as_posix()))
  if d['kind']=='archive':
   folder=TMP/model/'online'
   with zipfile.ZipFile(dst) as z:
    for info in z.infolist():
     assert (folder/info.filename).resolve().is_relative_to(folder.resolve());z.extract(info,folder)
 dump(m/'references/sources.json',dict(sku=sku,accessed='2026-12-02',product_url=q['product_url'],support_url='https://www.lge.co.kr/support/product-'+model,product_snapshot='references/official-product.json',gallery=gallery,documents=docs,review_complete=False,full_manual_archive_committed=False))
 p=R/'docs/modeling/progress.json';progress=json.loads(p.read_text('utf8'));progress['models'].setdefault(sku,{}).update(status='original_reference_intake_WIP',complete=False,delivery_complete=False,active_work=True,closed_score=None,open_score=None,physical_accuracy_percent=None,last_completed_stage='Exact official page and own preserved sources acquired; detailed review pending',remaining=['Freeze exact-photo criteria before revision','Revise closed exterior and SKU-specific interior/motion','Save editable sources/actual GLBs; compare and exercise actual r160','Individual/aggregate ZIP']);dump(p,progress)
 (R/'docs/modeling/NEXT.md').write_text('# Priority batch 2026-12-02\n\n19 requested models in docs/modeling/priority-20261202.json.\nCurrent:'+sku+'; exact-page and baseline intake saved. Preserve earlier eight models.\nInspect actual originals/manual/gallery, freeze criterion/photos before edits, then\nfinish each model WIP and stage commits/pushes to origin/jiyeonson.\nUnknown maxima/linkages remain explicitly temporary. No web deployment.\n','utf8')
 print(json.dumps(dict(sku=sku,originals=len(inputs),gallery=len(gallery),manuals=len(docs))))
if __name__=='__main__':
 if sys.argv[1]=='discover':discover()
 else:intake(sys.argv[1])
