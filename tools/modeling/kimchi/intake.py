"""Exact official kimchi SKU intake; browser-observed order is not a sales count."""
from pathlib import Path
import json,re,hashlib,urllib.request,concurrent.futures,sys

R=Path(__file__).resolve().parents[3]
D=R/'docs/modeling/kimchi-20261203'
T=R/'tmp/kimchi-20261203'
LATEST='Z386SLL281 Z386SVV281 Z386GBB281 Z386GQQ261 Z386GBB221 Z386MQQ221 Z386SVV261 Z386MEE241 Z386SLL261'.split()
SALES='Z330MEEF11 FM-KIT2 OC-KIT8 Z490MPSF11 Z386GBB281 K225MB131 K220S111 Z495GBB271 OC-KIT82EA Z225MEE151 Z484GBB172 Z135MEE123 FM-KIT1 Z386GBB221 OC-KIT7 Z386SLL281 K135LW123 Z484GBB173 Z403MEEF53 Z495GBB261 OC-KIT6 Z495SVV271 K225LW121 Z386MQQ221'.split()
EXCLUDED={'Z403MEEF53':'Exact product page has no installation type and it is absent from the official freestanding-filter list. Keep research/source work as unaccepted WIP; choose next verified freestanding product.'}
ADDED=[x for x in SALES if not x.startswith(('FM-','OC-')) and x not in LATEST and x not in EXCLUDED][:11]
ORDER=LATEST+ADDED
assert len(ORDER)==len(set(ORDER))==20

def read(p):return json.loads(p.read_text('utf-8-sig'))
def write(p,q):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def get(url,p):
 req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
 with urllib.request.urlopen(req,timeout=60) as f:b=f.read();resolved=f.url
 p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
 return dict(url=url,resolved_url=resolved,bytes=len(b),sha256=sha(p),accessed='2026-12-03')

def exact(model):
 url='https://www.lge.co.kr/product/kimchi-refrigerators/'+model.lower();cache=T/(model+'.html')
 if not cache.exists():get(url,cache)
 html=cache.read_text('utf8');cs=[json.loads(x) for x in re.findall(r'self\.__next_f\.push\((.*?)\)</script>',html,re.S)]
 s=''.join(c[1] for c in cs if len(c)>1 and isinstance(c[1],str));dec=json.JSONDecoder()
 def obj(marker):
  i=s.index(marker);return dec.raw_decode(s[s.rfind('{',0,i):])[0]
 unit=obj('"tabLabel":"'+model+'"');identity=obj('"salesModelCode":"'+model+'"');assert identity['salesModelCode']==model
 sku=model+'.'+identity['salesSuffixCode'];m=R/'models/lg/kimchi-refrigerators'/sku
 fields=[dict(section=g['title'],label=x['name'],value=x['value']) for g in unit['sections'] for x in g['items']]
 value=lambda key:next((x['value'] for x in fields if x['label']==key),None)
 urls=list(dict.fromkeys(re.findall(r'"url":"(https://www\.lge\.co\.kr/kr/images/[^" ]+/gallery/[^" ]+)"',s)))
 if not urls:urls=list(dict.fromkeys('https://www.lge.co.kr'+x for x in re.findall(r'"url":"(/kr/images/[^" ]+/gallery/[^" ]+)"',s)))
 dim=unit.get('summaryImageUrl');dim=('https://static.lge.co.kr'+dim if dim and dim.startswith('/') else dim)
 if dim and dim not in urls:urls.append(dim)
 for folder in ['source/v1','web','metadata','references/gallery','references/manual','qa','integration']:(m/folder).mkdir(parents=True,exist_ok=True)
 q=dict(model=model,sku=sku,product_url=url,accessed='2026-12-03',identity={k:identity.get(k) for k in ['modelId','modelName','salesModelCode','salesSuffixCode','modelDisplayName']},fields=fields,raw_spec_tab=unit,html_cache_local=cache.relative_to(R).as_posix(),html_sha256=sha(cache),gallery_urls=urls,downloaded_not_visually_reviewed=True)
 write(m/'references/official-product.json',q)
 whd=[int(x.replace(',','')) for x in re.findall(r'\d[\d,]*',value('제품 크기 (WxHxD, mm)') or '')];assert len(whd)==3,(model,whd)
 install=value('설치타입');kind='fit_max' if install=='Fit & Max' else 'freestanding' if install=='프리스탠딩' else 'unknown'
 config=dict(model=model,sku=sku,whd_mm=whd,installation_type=kind,official_installation_label=install,product_type=value('타입'),doors=value('도어 개수'),capacity_l=value('전체 용량 (L)'),finish=value('도어스타일/재질'),color=value('색상'),handle=value('핸들'),metal_fresh=value('메탈 프레시'),upper_angle_text=value('문열림 각도'),official_url=url,selection_group='newest_2026' if model in LATEST else 'sales_supplement',newest_rank=LATEST.index(model)+1 if model in LATEST else None,sales_category_position=SALES.index(model)+1 if model in SALES else None)
 write(m/'metadata/model-configuration.json',config)
 gallery=[]
 for i,u in enumerate(urls):
  p=m/'references/gallery'/(f'{i:02}_'+u.split('/')[-1].split('?')[0]);info=get(u,p) if not p.exists() else dict(url=u,bytes=p.stat().st_size,sha256=sha(p),accessed='2026-12-03')
  gallery.append(dict(info,path=p.relative_to(m).as_posix(),review_status='downloaded_not_reviewed'))
 write(m/'references/sources.json',dict(sku=sku,product_url=url,gallery=gallery,manual_review_status='pending_exact_support_linkage',full_gallery_review_complete=False))
 return config

if __name__=='__main__':
 D.mkdir(parents=True,exist_ok=True);T.mkdir(parents=True,exist_ok=True)
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:configs=list(pool.map(exact,ORDER))
 ledger=dict(date='2026-12-03',canonical_count=20,models=configs,selection=dict(newest=LATEST,sales_supplement=ADDED,sales_category_observed_order_including_accessories=SALES,source='https://www.lge.co.kr/category/kimchi-refrigerators',method='Actual official category UI: latest sort first nine non-accessory 2026 products; then sales sort first eleven additional non-accessory products. Color/family variants remain separate sales SKUs.',sorts_observed=['최신순','판매량순'],sales_count=None,ranking_window_not_published=True,not_marketwide_sales_ranking=True,browser_tab_observed='11',built_in_interpretation='Fit & Max flush-installation candidates; not integrated furniture-panel products'),stage='official_intake_WIP',physical_installation='needs_verification')
 write(D/'selection.json',ledger)
 print(json.dumps(configs,ensure_ascii=False,indent=2))
