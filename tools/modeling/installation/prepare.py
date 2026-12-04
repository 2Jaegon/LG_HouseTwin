"""47 existing deliveries, fresh official product identity, installation evidence discovery."""
from pathlib import Path
import json,hashlib,re,urllib.request,concurrent.futures,subprocess
from bs4 import BeautifulSoup
import sys
sys.path.append(r"C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt\dependencies\python\Lib\site-packages")
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/installation-20261204';T=R/'tmp/installation-20261204';T.mkdir(parents=True,exist_ok=True)
GUIDE='https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide'
read=lambda p:json.loads(p.read_text('utf-8-sig'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,q):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
def get(u):return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=60).read()
def models():
 out=[]
 for cat in ['refrigerators','kimchi-refrigerators']:
  for m in sorted((R/'models/lg'/cat).iterdir()):
   if m.name=='Z403MEEF53.AKOR' or not (m/'metadata/delivery-manifest.json').exists():continue
   mf=read(m/'metadata/delivery-manifest.json');policy=read(m/'metadata/installation-policy.json');mo=read(m/'metadata/parts-motion.json')
   if cat=='refrigerators':
    contract=read(m/'metadata/inspection-contract.json');asset=contract['asset'];whd=contract['nominal_whd_mm'];factory=contract['controller_factory'];controller=contract['controller_path'];assets=mf['final_files']
   else:asset=mf['assets']['interactive']['path'];whd=mf['nominal_whd_mm'];factory='createKimchiController';controller='tools/modeling/kimchi/viewer/kimchi-controller.mjs';assets=[dict(kind=k,**v) for k,v in mf['assets'].items()]
   if asset.startswith('models/'):asset=(R/asset).relative_to(m).as_posix()
   if not controller.startswith('models/') and cat=='refrigerators':controller=(m/controller).relative_to(R).as_posix()
   out.append(dict(sku=m.name,model=m.name.split('.')[0],category=cat,model_path=m.relative_to(R).as_posix(),asset=asset,asset_sha256=sha(m/asset),nominal_whd_mm=whd,controller=controller,factory=factory,previous_type=policy.get('product_type',policy.get('installation_type')),preserved_assets=[dict(path=v['path'],sha256=v['sha256']) for v in assets],previous_policy=policy))
 assert len(out)==47;return out
def product(c):
 m=R/c['model_path'];url='https://www.lge.co.kr/product/'+c['category']+'/'+c['model'].lower();target=m/'references/installation-20261204/product.json'
 if target.exists():return read(target)
 try:
  raw=get(url);(T/(c['model']+'-product.html')).write_bytes(raw);chunks=[json.loads(x) for x in re.findall(r'self\.__next_f\.push\((.*?)\)</script>',raw.decode('utf8'),re.S)];text=''.join(x[1] for x in chunks if len(x)>1 and isinstance(x[1],str));decoder=json.JSONDecoder()
  def obj(marker):
   i=text.index(marker);return decoder.raw_decode(text[text.rfind('{',0,i):])[0]
  unit=obj('"tabLabel":"'+c['model']+'"');identity=obj('"salesModelCode":"'+c['model']+'"');actual=identity['salesModelCode']+'.'+identity['salesSuffixCode'];assert actual==c['sku'],actual
  fields=[dict(section=s['title'],label=x['name'],value=x['value']) for s in unit['sections'] for x in s['items']];label=next((x['value'] for x in fields if x['label']=='설치타입'),None)
  q=dict(sku=c['sku'],url=url,retrieved='2026-12-04',fresh_exact_SKU_verified=True,html_sha256=hashlib.sha256(raw).hexdigest(),official_installation_label=label,fields=[x for x in fields if x['label'] in ['설치타입','타입','제품 크기 (WxHxD, mm)','도어 개수']],physical_type_confirmed=label is not None)
 except Exception as e:q=dict(sku=c['sku'],url=url,retrieved='2026-12-04',fresh_exact_SKU_verified=False,error=str(e),official_installation_label=None,physical_type_confirmed=False,previous_evidence_preserved=True)
 write(target,q);return q
def main():
 items=models();write(D/'intake.json',dict(models=items,model_count=47,base_commit='38ba43b',geometry_modified=False))
 with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:products=list(pool.map(product,items))
 p=D/'references/installation-guide.html';p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(get(GUIDE));soup=BeautifulSoup(p.read_text('utf8'),'html.parser');sections=[]
 for h in soup.find_all(['h2']):
  title=h.get_text(' ',strip=True)
  if not re.search(r'[A-Z]\d{2,3}',title):continue
  nodes=[]
  for n in h.next_elements:
   if n is not h and getattr(n,'name',None)=='h2':break
   if getattr(n,'name',None) in ['p','li','img','h3','h4']:nodes.append(n)
  texts=list(dict.fromkeys(n.get_text(' ',strip=True) for n in nodes if n.name!='img' and n.get_text(' ',strip=True)));images=[]
  for n in nodes:
   if n.name=='img':
    u=n.get('src') or n.get('data-src');alt=n.get('alt','')
    if u and ('refrigerator' in u or '도면' in alt):images.append(dict(url=u,alt=alt))
  sections.append(dict(title=title,text=texts,images=images))
 write(D/'guide-sections.json',dict(url=GUIDE,retrieved='2026-12-04',sha256=sha(p),sections=sections))
 online=[];pdfs={}
 for c in items:
  m=R/c['model_path'];sources=read(m/'references/sources.json')
  for p in (m/'references').rglob('*.pdf'):
   if p.read_bytes()[:4]!=b'%PDF':continue
   h=sha(p)
   if h not in pdfs:
    from pypdf import PdfReader
    pages=[page.extract_text() or '' for page in PdfReader(p).pages];hits=[]
    for i,t in enumerate(pages):
     if any(w in t for w in ['벽면','벽 사이','후면 벽','여유 공간','간격을 유지','설치 공간','천장 사이']):hits.append(dict(page=i+1,text=t[:16000]))
    pdfs[h]=dict(sha256=h,file=p.relative_to(R).as_posix(),skus=[],candidate_pages=hits,review_status='candidate text; pending visual page confirmation')
   pdfs[h]['skus'].append(c['sku'])
  for p in (m/'references/manual/online/topics').glob('*.html'):
   t=BeautifulSoup(p.read_text('utf8'),'html.parser').get_text(' ',strip=True)
   if any(w in t for w in ['간격을 유지','벽 사이','벽면 사이']):online.append(dict(sku=c['sku'],file=p.relative_to(R).as_posix(),sha256=sha(p),text=t,support_url=sources.get('support_url'),document_links=[x.get('url') for x in sources.get('documents',[]) if x.get('kind')=='archive']))
 write(D/'manual-candidates.json',dict(pdfs=list(pdfs.values()),online=online,registration_is_not_automatic=True));write(D/'product-review.json',dict(models=products))
 print('INTAKE',len(items),'PRODUCTS',sum(x['fresh_exact_SKU_verified'] for x in products),'GUIDE_SECTIONS',len(sections),'PDFS',len(pdfs),'ONLINE',len(online),flush=True)
if __name__=='__main__':main()
