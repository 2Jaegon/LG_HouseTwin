"""Read-only official support evidence; new snapshots never overwrite prior deliveries."""
from pathlib import Path
import urllib.request,html,re,json,hashlib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone,timedelta
R=Path(__file__).resolve().parents[2];DEST=R/'models/lg/laundry/shared/references/installation-r4';DEST.mkdir(parents=True,exist_ok=True)
DATE=datetime.now(timezone(timedelta(hours=9))).date().isoformat()
def save(url,path):
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=40) as response:data=response.read();final=response.url
 path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
 return {'url':url,'resolved_url':final,'file':path.relative_to(R).as_posix(),'sha256':hashlib.sha256(data).hexdigest(),'checked_at':DATE,'bytes':len(data)}
def collect(sku):
 row={'sku':sku,'checked_at':DATE,'manual_candidates':[]}
 try:
  row['support']=save('https://www.lge.co.kr/support/product-'+sku,DEST/sku/'support.html');raw=html.unescape((R/row['support']['file']).read_text('utf8'));links=list(dict.fromkeys(re.findall(r'https?[^\s"<>]+downloadFile[^\s"<>]*',raw)))
  for i,url in enumerate(links[:6]):
   url=url.replace('\\u0026','&').rstrip('\\');part={'url':url}
   try:part=save(url,DEST/sku/f'manual-{i}.pdf')
   except Exception as e:part['error']=str(e)
   row['manual_candidates'].append(part)
 except Exception as e:row['error']=str(e)
 return row
def collect_fg_mapping():
 from research import P
 out={'sku':'FG24EN','full_sales_code':'FG24EN.AKOR2'}
 out['product']=save('https://www.lge.co.kr/product/washing-machines/fg24en-akor2',DEST/'FG24EN/product.html')
 raw=(R/out['product']['file']).read_text('utf8');stream=html.unescape(raw+P.rsc(raw));out['official_body_codes']=list(dict.fromkeys(re.findall(r'mktModelCd=([A-Z0-9.]+)',stream)))
 if 'F8Q6CNVKG.AKOR' not in out['official_body_codes']:raise ValueError('FG24EN body-code mapping changed; review before using manual facts')
 out['mapped_support']=save('https://www.lge.co.kr/support/product-F8Q6CNVKG',DEST/'FG24EN/mapped-support.html')
 raw=html.unescape((R/out['mapped_support']['file']).read_text('utf8'));url='https://gscs-b2c.lge.com/open/downloadFile?fileId=HePzePoyaPhap1gGHrQKw';out['mapped_link_verified']='HePzePoyaPhap1gGHrQKw' in raw
 if not out['mapped_link_verified']:raise ValueError('Mapped support manual changed; review again')
 out['manual']=save(url,DEST/'FG24EN/manual-0.pdf');(DEST/'FG24EN/mapping.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n','utf8')
 return out
if __name__=='__main__':
 with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(collect,['FX25GAR','FX25EAR','RD20ENER','FG24EN','RG20GN']))
 guide={'id':'official-setup-guide'}
 try:guide.update(save('https://www.lge.co.kr/story/setup-guide/washer-installation-guide',DEST/'setup-guide.html'))
 except Exception as e:guide['error']=str(e)
 mapping=collect_fg_mapping()
 result={'checked_at':DATE,'support':rows,'guide':guide,'fg24en_mapping':mapping};(DEST/'evidence.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf8');print(json.dumps(result,ensure_ascii=False))
