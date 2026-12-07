"""Exact-SKU LG evidence snapshot; unknowns stay unknown. Never borrows KC geometry."""
from pathlib import Path
import sys,json,re,hashlib,urllib.request,concurrent.futures,html
from urllib.parse import urljoin
R=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(R/'tools/dishwashers'))
import lg_parser as P
M=R/'models/lg/ovens';D=R/'docs/ovens';DATE='2026-12-03'
ORDER='MLJ39HW MLJ39KR MLJ39PR MLJ39ER MLJ32EWSO MLJ32PWSO MLJ32HWS MLJ32ERS MLJ32HRS MLJ32MRS MLJ39EWO MLJ39WW MLJ39EW ML39BW MZO38EBT MZ941CLCAT MZ385EBTA MZ385EBT1 MZL94HBT MZ3217BGS'.split()
MONTHS=['2026-01']*3+['2025-12']+['2025-04']*2+['2024-04']+['2024-03']*3+['2023-08','2023-01','2021-07','2020-09','2025-11','2021-11','2021-10','2021-10',None,None]
RANKS=[19,26,28,5,6,29,8,2,21,None,30,22,13,27]+[None]*6
def dump(p,v):
 p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n','utf8')
def get(url,p):
 if not p.exists():
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=50) as f:b=f.read();resolved=f.url
  p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
 else:b=p.read_bytes();resolved=url
 return dict(url=url,resolved_url=resolved,file=p.relative_to(R).as_posix(),sha256=hashlib.sha256(b).hexdigest(),bytes=len(b),checked_at=DATE)
def collect(sku):
 i=ORDER.index(sku);f=M/sku/'references';b2b=sku in ORDER[15:18]
 url=('https://www.lge.co.kr/kr/business/product/builtin/cooking-list/lg-'+sku if b2b else 'https://www.lge.co.kr/product/microwaves-and-ovens/'+sku.lower())
 row=dict(sku=sku,sequence=i+1,release_month_requested=MONTHS[i],rank_requested=RANKS[i],rank_date=DATE,ranking_basis='user-provided today-ranking snapshot; category includes microwave-only products; not sales volume',channel='LG B2B listing' if b2b else ('LG SKS dedicated' if sku=='MZ3217BGS' else ('LG 2026-11 catalogue' if sku=='MZL94HBT' else 'LG consumer product page')),gallery=[],specs={},identity_verified=False)
 try:
  row['product']=get(url,f/'product.html');raw=(f/'product.html').read_text('utf8');stream=P.rsc(raw)
  identity=next((v for v in P.values(stream,'modelInfo') if isinstance(v,dict) and v.get('salesModelCode')==sku),None)
  if identity:
   row['identity']={k:identity.get(k) for k in ['modelId','modelName','modelDisplayName','salesModelCode','salesSuffixCode','modelReleaseDate']};row['identity_verified']=True
   row['full_model_code']=sku+'.'+identity['salesSuffixCode']
   units=(P.first(stream,'initialSpecData',dict) or {}).get('units',[])
   matched=[u for u in units if u.get('tabLabel')==sku or u.get('key')==identity['modelId']]
   row['specs']={v['name']:v['value'] for u in matched for s in u.get('sections',[]) for v in s.get('items',[])}
   row['color_relations']=P.color_links(P.first(stream,'optionGroup',dict))
   for j,m in enumerate(x for x in (P.first(stream,'allMedias',list) or []) if x.get('type')=='IMAGE'):
    try:row['gallery'].append({**get(urljoin('https://www.lge.co.kr',m['url']).replace('www.lge.co.kr/kr/images/','static.lge.co.kr/kr/images/'),f/'gallery'/f'{j:02d}.jpg'),'alt':m.get('alt')})
    except Exception as e:row['gallery'].append({'error':str(e),'url':m['url']})
   row['faqs']=P.first(stream,'initialFaqItems',list)
   for u in matched:
    if u.get('summaryImageUrl'):
     try:row['dimension_image']=get(urljoin('https://static.lge.co.kr',u['summaryImageUrl']),f/'dimension.jpg')
     except Exception as e:row['dimension_image_error']=str(e)
  else:
   from bs4 import BeautifulSoup
   soup=BeautifulSoup(raw,'html.parser');text=soup.get_text(' ',strip=True);(f/'product-text.txt').write_text(text,'utf8')
   row['identity_verified']=bool(soup.title and sku.lower() in soup.title.get_text().lower())
   row['classic_text']=text
   for j,img in enumerate(soup.select('img')):
    src=img.get('data-src') or img.get('src') or '';alt=img.get('alt','')
    if sku.lower() in (src+' '+alt).lower() and not src.startswith('data:'):
     try:row['gallery'].append({**get(urljoin(url,src),f/'gallery'/f'{j:02d}.jpg'),'alt':alt})
     except Exception:pass
  row['support']=get('https://www.lge.co.kr/support/product-'+sku,f/'support.html')
 except Exception as e:row['error']=str(e)
 dump(f/'evidence.json',row)
 return {'sku':sku,'identity':row['identity_verified'],'full_code':row.get('full_model_code'),'specs':row['specs'],'images':len(row['gallery']),'error':row.get('error')}
def main():
 D.mkdir(parents=True,exist_ok=True)
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  for x in pool.map(collect,[s for s in sys.argv[1:] if s in ORDER] or ORDER):print(json.dumps(x,ensure_ascii=False),flush=True)
 shared={
 'builtin-2023-08':'https://www.lge.co.kr/kr/ebook/2023/august/built-In/catImage/266/202308_catalogue_DIOS_Built-In.pdf',
 'b2b-2026-11':'https://www.lge.co.kr/kr/ebook/2026/november/b2b/b2b/catImage/668/20261112_b2b_catalogue.pdf',
 'sks-2024-07':'https://www.lge.co.kr/kr/ebook/2024/july/Signature/catImage/501/202407_catalogue_Signature_Kitchen_Suite.pdf.pdf',
 'ranking':'https://www.lge.co.kr/best-ranking/todays?categoryId=CT50022010'}
 records=[]
 for name,url in shared.items():
  try:records.append({'id':name,**get(url,M/'shared/references'/(name+('.pdf' if '.pdf' in url else '.html')))})
  except Exception as e:records.append({'id':name,'url':url,'error':str(e)})
 dump(M/'shared/references/sources.json',records)
if __name__=='__main__':main()
