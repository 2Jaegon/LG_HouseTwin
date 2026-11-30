"""Re-fetch official, model-scoped sources without modifying baseline inputs."""
from pathlib import Path
import urllib.request,hashlib,json,re
r=Path(__file__).resolve().parents[2];out=r/'tmp/g646-motion-followup';out.mkdir(parents=True,exist_ok=True)
urls={
 'support':'https://www.lge.co.kr/support/product-manuals?title=driver&mktModelCd=G646GBB341.AKOR',
 'catalogue':'https://www.lge.co.kr/kr/ebook/2026/november/elec/elec/catImage/664/20261112_elec_catalogue.pdf',
 'manual':'https://gscs-b2c.lge.com/open/downloadFile?fileId=fXD6ZNaGJ4B1URUz2phiA',
 'stopper':'https://www.lge.co.kr/support/solutions-1435733043343',
 'guide':'https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide'}
records=[]
for key,url in urls.items():
 suffix='.pdf' if key in ('catalogue','manual') else '.html';p=out/(key+suffix)
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
  with urllib.request.urlopen(req,timeout=45) as response:data=response.read();actual=response.url
  p.write_bytes(data)
  row={'key':key,'url':url,'resolved_url':actual,'cache':str(p.relative_to(r)).replace('\\','/'),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()};records.append(row)
  print(json.dumps(row,ensure_ascii=False))
  if key=='support':
   text=data.decode('utf-8',errors='replace')
   print('linked scripts',re.findall(r'<script[^>]*src=["\']([^"\']+)',text)[-12:])
   print('file links',list(dict.fromkeys(re.findall(r'https?[^\s"<>]+(?:pdf|downloadFile[^\s"<>]*)',text)))[:12])
 except Exception as error:
  records.append({'key':key,'url':url,'error':str(error)});print(key,type(error).__name__,str(error))
(out/'downloads.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n','utf-8')
