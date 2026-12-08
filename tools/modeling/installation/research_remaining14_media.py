"""Archive official product-page links and review frames, excluding user-review media."""
from pathlib import Path
import json,sys,urllib.request,urllib.parse,hashlib,subprocess,concurrent.futures,re
from bs4 import BeautifulSoup
from PIL import Image,ImageOps,ImageDraw
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/motion-self-collision-20261208/geometry-v4';T=R/'tmp/motion14-media';T.mkdir(exist_ok=True);sys.path.insert(0,str(R/'tmp/motion14-media-deps'))
import imageio_ffmpeg
rows=json.loads((D/'intake.json').read_text('utf-8-sig'))['models']
def get(row):
 url='https://www.lge.co.kr/product/refrigerators/'+row['model'].lower();p=T/(row['model']+'.html')
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
  with urllib.request.urlopen(req,timeout=40) as res:body=res.read();resolved=res.url
  p.write_bytes(body);soup=BeautifulSoup(body,'html.parser');links=set()
  for e in soup.find_all(['source','video']):
   for v in e.attrs.values():
    if isinstance(v,str) and '.mp4' in v and '/kr/images/refrigerators/' in v:links.add(urllib.parse.urljoin('https://static.lge.co.kr',v))
  return dict(sku=row['sku'],url=url,resolved_url=resolved,sha256=hashlib.sha256(body).hexdigest(),cache=p.relative_to(R).as_posix(),exact_model_code_present=row['model'].lower() in soup.get_text(' ',strip=True).lower(),official_asset_links=sorted(links),review='Page linkage collected; each selected video visually reviewed separately')
 except Exception as error:return dict(sku=row['sku'],url=url,error=str(error),official_asset_links=[],exact_model_code_present=False)
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:pages=list(pool.map(get,rows))
(D/'official-product-media-links.json').write_text(json.dumps(pages,ensure_ascii=False,indent=2)+'\n','utf8')
for page in pages:print('EXACT_PAGE_MEDIA',page['sku'],page['exact_model_code_present'],len(page['official_asset_links']),flush=True)
selected={}
for page in pages:
 if not page['exact_model_code_present']:continue
 candidates=[u for u in page['official_asset_links'] if re.search('magic|door|swing|storage|drawer|basket',u,re.I)]
 if candidates:selected.setdefault(candidates[0],[]).append(page['sku'])
proof=[];ff=imageio_ffmpeg.get_ffmpeg_exe()
for n,(url,skus) in enumerate(selected.items()):
 p=T/('motion-'+str(n)+'.mp4')
 if not p.exists():
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=45) as res:p.write_bytes(res.read())
 subprocess.run([ff,'-y','-i',str(p),'-t','24','-vf','fps=0.5,scale=690:-1',str(T/('motion-'+str(n)+'-%03d.png'))],check=True,capture_output=True)
 frames=sorted(T.glob('motion-'+str(n)+'-*.png'));sheet=Image.new('RGB',(1200,((len(frames)+2)//3)*280),'white');draw=ImageDraw.Draw(sheet)
 for i,f in enumerate(frames):
  im=ImageOps.contain(Image.open(f).convert('RGB'),(396,250));x=i%3*400;y=i//3*280;sheet.paste(im,(x+(400-im.width)//2,y+25));draw.text((x+5,y+5),f.name,fill='black')
 output=D/('official-motion-'+str(n)+'.jpg');sheet.save(output,quality=92);proof.append(dict(url=url,linked_skus=skus,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size,frames=output.relative_to(R).as_posix(),scope='Official product-page linked demonstration, may be family-shared; no numerical hinge/travel measurement inferred'))
 print('OFFICIAL_MOTION_FRAMES',n,len(frames),skus,flush=True)
(D/'official-motion-review.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8')
