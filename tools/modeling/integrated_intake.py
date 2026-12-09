"""Retrieve exact B2B product images and support links; no wholesale catalogue import."""
from pathlib import Path
from html.parser import HTMLParser
from html import unescape
from urllib.parse import urljoin,urlparse
from urllib.request import Request,urlopen
import json,hashlib,re,sys,concurrent.futures
R=Path(__file__).resolve().parents[2];D=R/'docs/modeling/integrated-panel-20261209'
sys.stdout.reconfigure(encoding='utf8')
class Text(HTMLParser):
 def __init__(self):super().__init__();self.text=[];self.skip=0
 def handle_starttag(self,t,a):
  if t in ['script','style']:self.skip+=1
 def handle_endtag(self,t):
  if t in ['script','style']:self.skip=max(0,self.skip-1)
 def handle_data(self,s):
  if not self.skip:self.text.append(s)
def plain(s):p=Text();p.feed(s);return ' '.join(' '.join(p.text).split())
def get(url):
 with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=40)as q:return q.read(),q.url
def write(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
def main():
 families={'M272PR34':'https://www.lge.co.kr/kr/business/product/builtin/cooling-list/lg-M272PR34BL-R','RSK221JVP':'https://www.lge.co.kr/kr/business/product/builtin/cooling-list/lg-RSK221JVPL-R'};result=[]
 for family,url in families.items():
  body,final=get(url);s=body.decode('utf8','replace');folder=D/'references'/family;folder.mkdir(parents=True,exist_ok=True);(folder/'official-product-text.txt').write_text(plain(s),encoding='utf8');cache=R/'tmp/integrated-panel-input';cache.mkdir(exist_ok=True);(cache/(family+'.html')).write_bytes(body)
  imgs=sorted(set(urljoin(url,unescape(x))for x in re.findall(r'["\x27]([^"\x27]+\.(?:jpg|png)(?:\?[^"\x27]*)?)["\x27]',s)if '/business/images/RF/'in x))
  def download(u):
   raw,_=get(u);p=folder/Path(urlparse(u).path).name;p.write_bytes(raw);return dict(url=u,file=p.relative_to(R).as_posix(),sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw))
  with concurrent.futures.ThreadPoolExecutor(max_workers=4)as pool:images=list(pool.map(download,imgs))
  result.append(dict(family=family,product_url=url,raw_product_sha256=hashlib.sha256(body).hexdigest(),product_text_file=(folder/'official-product-text.txt').relative_to(R).as_posix(),images=images));print('PRODUCT',family,'IMAGES',len(images),flush=True)
 models=['M272PR34BL','M272PR34BR','RSK221JVPL','RSK221JVPR'];support=[]
 for model in models:
  url='https://www.lge.co.kr/support/product-'+model
  try:
   raw,final=get(url);s=raw.decode('utf8','replace');links=sorted(set(unescape(x)for x in re.findall(r'https?[^\s"\x27<>]+downloadFile[^\s"\x27<>]*',s)));support.append(dict(model=model,url=url,final_url=final,sha256=hashlib.sha256(raw).hexdigest(),download_links=links,retrieved=True));(cache/(model+'-support.html')).write_bytes(raw)
  except Exception as e:support.append(dict(model=model,url=url,retrieved=False,error=str(e)))
  print('SUPPORT',model,support[-1].get('download_links',support[-1].get('error')),flush=True)
 write(D/'source-intake.json',dict(date='2026-12-09',families=result,support=support,full_service_SKU_suffix='not_verified_do_not_invent_AKOR',physical_installation='needs_verification'))
if __name__=='__main__':main()
