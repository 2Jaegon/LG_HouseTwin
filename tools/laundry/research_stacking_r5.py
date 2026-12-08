"""Refresh official stacking presentation evidence without changing sales or pair facts."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import hashlib,json,urllib.request,html,re
from research import P
R=Path(__file__).resolve().parents[2];D=R/'models/lg/laundry/shared/references/stacking-r5';D.mkdir(parents=True,exist_ok=True)
rows=[]
for name,url,needles,locator in [
 ('guide','https://www.lge.co.kr/story/setup-guide/washer-installation-guide',['FX25ESC','RD22ESE','F22'],'전용 스태킹 키트 / 블루투스 연결 불가 / 범용 스태킹 키트 제외 / 원바디 유형'),
 ('KX25GA20ENR','https://www.lge.co.kr/product/all-in-one-laundry/kx25ga20enr',['FX25GAR','RD20ENER','WMKITG'],'구성품'),
 ('KX25EA20ENR','https://www.lge.co.kr/product/all-in-one-laundry/kx25ea20enr',['FX25EAR','RD20ENER','WMKITE'],'구성품'),
 ('KG24E-20G','https://www.lge.co.kr/product/all-in-one-laundry/kg24e-20g',['FG24EN','RG20GN','WMKITE1'],'구성품')]:
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=40) as response:data=response.read();resolved=response.url
 path=D/(name+'.html');path.write_bytes(data);raw=data.decode('utf8');text=html.unescape(raw+P.rsc(raw));verified={n:n in text for n in needles};assert all(verified.values()),(name,verified)
 rows.append({'id':name,'url':url,'resolved_url':resolved,'file':path.relative_to(R).as_posix(),'sha256':hashlib.sha256(data).hexdigest(),'checked_at':datetime.now(timezone(timedelta(hours=9))).date().isoformat(),'locator':locator,'exact_tokens_verified':verified,'scope':'stacking evidence only; sales state not normalized or refreshed'})
(D/'evidence.json').write_text(json.dumps({'sources':rows,'new_pairs_added':0,'commerce_registry_changed':False},ensure_ascii=False,indent=2)+'\n','utf8');print('STACKING_R5_OFFICIAL_SOURCES_VERIFIED')
