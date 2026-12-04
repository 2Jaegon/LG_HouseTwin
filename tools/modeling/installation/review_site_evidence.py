"""Exact-SKU installation classification and explicitly sourced site requirements."""
from pathlib import Path
import hashlib,json,re,urllib.request,concurrent.futures,sys
from bs4 import BeautifulSoup
sys.path.append(r'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt\dependencies\python\Lib\site-packages')
from pypdf import PdfReader
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/installation-20261204';V=D/'site-assessment-v2';TMP=R/'tmp/type-review-five';FIVE=['A202S','A202W','B053S14','B053W14','B103S14']
read=lambda p:json.loads(p.read_text('utf-8-sig'))
sha=lambda b:hashlib.sha256(b).hexdigest()
def write(p,v):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('w',encoding='utf8',newline='\n') as f:f.write(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def get(u):return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=40).read()
def flight(raw):return ''.join(x[1] for x in [json.loads(x) for x in re.findall(r'self\.__next_f\.push\((.*?)\)</script>',raw.decode('utf8'),re.S)] if len(x)>1 and isinstance(x[1],str))
def object_at(s,marker):
 i=s.index(marker);return json.JSONDecoder().raw_decode(s[s.rfind('{',0,i):])[0]
def one(c):
 m=R/c['model_path'];model=c['model'];product_url='https://www.lge.co.kr/product/'+c['category']+'/'+model.lower();cached=R/'tmp/installation-20261204'/(model+'-product.html')
 raw=get(product_url) if model in FIVE or not cached.exists() else cached.read_bytes()
 if model in FIVE:(TMP/(model+'-product.html')).write_bytes(raw)
 s=flight(raw);identity=object_at(s,'"salesModelCode":"'+model+'"');assert identity['salesModelCode']+'.'+identity['salesSuffixCode']==c['sku']
 unit=object_at(s,'"tabLabel":"'+model+'"');fields=[dict(section=g['title'],label=v['name'],value=v['value']) for g in unit['sections'] for v in g['items']]
 product=dict(sku=c['sku'],url='https://www.lge.co.kr/product/'+c['category']+'/'+model.lower(),retrieved='2026-12-04',html_sha256=sha(raw),exact_identity_verified=True,fields=[x for x in fields if re.search('설치타입|디스펜서|아이스메이커|정격전압|급수|호스|다리|수평',x['label'])])
 write(m/'references/installation-20261204/site-product.json',product)
 if model in FIVE:
  listing_url='https://www.lge.co.kr/search?keyword='+model+'&tab=product';cached_list=TMP/(model+'-search.html');raw_list=cached_list.read_bytes() if cached_list.exists() else get(listing_url);cached_list.write_bytes(raw_list)
  stream=flight(raw_list);offset=stream.index('"initialData":')+len('"initialData":');listing=json.JSONDecoder().raw_decode(stream[offset:])[0]
  write(TMP/(model+'-initial.json'),listing);assert listing['totalCount']==1 and len(listing['list'])==1 and listing['list'][0]['sku']==c['sku']
  facet=next(x for x in listing['filterList']['attrs']['filterValues'] if x['name']=='설치타입');assert [x['name'] for x in facet['subFilterValues']]==['프리스탠딩']
  support_url='https://www.lge.co.kr/support/product-'+model;support=get(support_url);(TMP/(model+'-support.html')).write_bytes(support)
  assert model in support.decode('utf8');linked=sorted(set(re.findall(r'(?:open/)?downloadFile\?fileId=([A-Za-z0-9]+)',support.decode('utf8'))))
  old=read(m/'references/sources.json');known=[x for x in old.get('documents',[]) if any(k in x.get('url','') for k in linked)]
  q=dict(sku=c['sku'],status='confirmed_official_listing',normalized_type='freestanding',official_label='프리스탠딩',date='2026-12-04',
   product=dict(url=product_url,html_sha256=sha(raw),exact_identity_verified=True,installation_field=next((x['value'] for x in fields if x['label']=='설치타입'),None)),
   listing=dict(url='https://www.lge.co.kr/search?keyword='+model+'&tab=product',html_sha256=sha(raw_list),exact_result_skus=[c['sku']],total_results=1,installation_facet=facet,
    active_filter_browser_review=dict(checked_label='프리스탠딩',exact_product_remained=True,result_count=1,reviewed='2026-12-04'),ignored_field='installType=A is not interpreted as a physical installation class'),
   support=dict(url=support_url,html_sha256=sha(support),linked_document_ids=linked,existing_exact_document_bindings=[dict(url=x['url'],sha256=x.get('sha256'),file=x.get('path')) for x in known]),
   scope='Official filtered exact-SKU listing confirms category; not a clearance, fully-integrated, zero-clearance hinge, cabinet ventilation or site approval.')
  write(m/'references/installation-20261204/type-review.json',q)
 return c,product
def main():
 items=read(D/'registry.json')['models'];TMP.mkdir(parents=True,exist_ok=True);V.mkdir(exist_ok=True)
 with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:products=list(pool.map(one,items))
 pdfs={};rows=[]
 for c,p in products:
  m=R/c['model_path'];sources=read(m/'references/sources.json');candidates=[]
  for f in (m/'references').rglob('*.pdf'):
   if 'related' in f.name.lower() or f.read_bytes()[:4]!=b'%PDF':continue
   h=sha(f.read_bytes())
   if h not in pdfs:pdfs[h]=[page.extract_text() or '' for page in PdfReader(f).pages]
   doc=next((x for x in sources.get('documents',[]) if x.get('sha256')==h),{});u=doc.get('url') or 'https://gscs-b2c.lge.com/open/downloadFile?fileId='+f.stem
   for i,t in enumerate(pdfs[h]):
    if re.search('급수관|급수 호스|수도관|수평 조절|수평조절|접지|전원 콘센트|제빙기에 물|물을 부어|물을 채워',t):
     candidates.append(dict(url=u,file=f.relative_to(R).as_posix(),sha256=h,page=i+1,text=t))
  rows.append(dict(sku=c['sku'],product=p,manual_pages=candidates))
 guide='https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide';raw=get(guide);(TMP/'current-guide.html').write_bytes(raw);soup=BeautifulSoup(raw,'html.parser');titles=[h.get_text(' ',strip=True) for h in soup.find_all('h2')];text=soup.get_text(' ',strip=True)
 write(V/'guide-review.json',dict(url=guide,sha256=sha(raw),retrieved='2026-12-04',review_scope='Exact target model tokens and installation diagram section headings; absence is not proof of no ventilation requirement.',targets={m:dict(exact_token_mentions=len(re.findall(r'(?<![A-Z0-9])'+m+r'(?![A-Z0-9])',text)),matching_headings=[t for t in titles if m in t]) for m in FIVE},section_headings=titles))
 write(TMP/'official-candidates.json',dict(date='2026-12-04',models=rows,review_scope='Candidate extraction only; apply numeric rules after reviewing page context.'))
 write(V/'official-candidates.json',dict(date='2026-12-04',models=[dict(sku=r['sku'],product=r['product'],manual_pages=[{k:v for k,v in p.items() if k!='text'} for p in r['manual_pages']]) for r in rows],review_scope='Source/page index only; raw extracted text remains an ignored working cache.'))
 print('COLLECTED',len(rows),'TYPE_CONFIRMED',len(FIVE),'PDFS',len(pdfs),flush=True)
if __name__=='__main__':main()
