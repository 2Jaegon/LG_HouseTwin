"""Exact-support-page manual evidence for appearance. Does not populate mechanism facts."""
from research import *
from bs4 import BeautifulSoup
import concurrent.futures
sys.path.insert(0,str(R.parent/'tmp/oven-pdf-runtime'))
import pymupdf as fitz
def collect(sku):
 folder=M/sku/'references';raw=(folder/'support.html').read_text('utf8');soup=BeautifulSoup(raw,'html.parser');links=[]
 for a in soup.select('a[href]'):
  u=a.get('href','').replace('http://','https://')
  if 'gscs-' not in u or 'downloadFile' not in u or a.get('data-type','').upper()!='PDF':continue
  context=a.parent.parent.get_text(' ',strip=True)
  if '쿡북' in context or 'Cook Book' in context:continue
  links.append({'url':u,'context':context[:450],'support_url':'https://www.lge.co.kr/support/product-'+sku})
 records=[]
 for row in links[:2]:
  fid=re.search('fileId=([A-Za-z0-9]+)',row['url'])[1];path=M/'shared/references/manuals-v2'/(fid+'.pdf')
  try:
   row.update(get(row['url'],path));doc=fitz.open(path);row['pages']=len(doc);row['cover_text']=doc[0].get_text();row['exact_sku_on_cover']=sku in ''.join(doc[i].get_text() for i in range(min(3,len(doc))));row['figures']=[]
   for i,p in enumerate(doc):
    t=p.get_text()
    if (i<20 and any(k in t for k in ['각 부분','제품의 모습','구성품','조리실','제품 알아보기','부속품'])) or any(k in t for k in ['모습 살펴보기','각 부분의 명칭','제품의 모습']) or i==0:
     dest=folder/'manual-figures'/f'{fid}-p{i+1}.png';dest.parent.mkdir(parents=True,exist_ok=True);p.get_pixmap(matrix=fitz.Matrix(1.5,1.5)).save(dest);row['figures'].append({'file':dest.relative_to(R).as_posix(),'page':i+1,'sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'text':t[:2500]})
   records.append(row)
  except Exception as exc:records.append({**row,'error':str(exc)})
 dump(folder/'manual-evidence-v2.json',records);return {'sku':sku,'manuals':[(x.get('pages'),x.get('exact_sku_on_cover'),len(x.get('figures',[])),x.get('error')) for x in records]}
if __name__=='__main__':
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  for r in pool.map(collect,ORDER):print(json.dumps(r,ensure_ascii=False),flush=True)
