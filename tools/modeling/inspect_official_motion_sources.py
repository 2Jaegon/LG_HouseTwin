from pathlib import Path
import urllib.request,re,json,hashlib
r=Path(__file__).resolve().parents[2];out=r/'tmp';out.mkdir(exist_ok=True)
urls={'guide':'https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide','product':'https://www.lge.co.kr/product/refrigerators/g646gbb341'}
for key,url in urls.items():
 data=urllib.request.urlopen(url,timeout=60).read();(out/f'official-motion-{key}.html').write_bytes(data)
 text=data.decode('utf-8');links=re.findall(r'(?:src|href|data-src|data-video-url|data-mp4)=["\']([^"\']+)["\']',text)
 print(key,'bytes',len(data),'sha256',hashlib.sha256(data).hexdigest())
 if key=='product':print('\n'.join(dict.fromkeys(x for x in links if any(ext in x for ext in ['.mp4','.pdf','vimeo']))))
dest=r/'models/lg/refrigerators/G646GBB341.AKOR/references/installation';dest.mkdir(exist_ok=True)
for name in ['G646_01.png','G646_02.png','G646_03.png']:
 url='https://static.lge.co.kr/kr/story/setup-guide/images/refrigerator-index/refrigerator/'+name
 data=urllib.request.urlopen(url,timeout=60).read();(dest/name).write_bytes(data)
 print(name,len(data),hashlib.sha256(data).hexdigest())
