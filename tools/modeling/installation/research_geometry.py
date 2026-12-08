"""Archive exact-model official references for the drawer/door geometry review."""
from pathlib import Path
import hashlib,json,subprocess,urllib.request,shutil,sys
from PIL import Image,ImageOps,ImageDraw
R=Path(__file__).resolve().parents[3]
D=R/'docs/modeling/motion-self-collision-20261208/geometry-v2'
D.mkdir(parents=True,exist_ok=True)
T=R/'tmp/motion-geometry-research';T.mkdir(parents=True,exist_ok=True)
sources={
 'G646_03.png':'https://www.lge.co.kr/kr/story/setup-guide/images/refrigerator-index/refrigerator/G646_03.png',
 'G646MEE021-product.html':'https://www.lge.co.kr/product/refrigerators/g646mee021',
 'G646-manual-drawers.html':'https://gscs-manual.lge.com/CNZ/MFL05882501/ko-kr/topics/topic_29.html',
}
evidence=[]
for name,url in sources.items():
 p=(T if name=='G646MEE021-product.html' else D)/name
 if not p.exists():
  request=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
  with urllib.request.urlopen(request,timeout=40) as response:p.write_bytes(response.read())
 evidence.append(dict(file=p.relative_to(R).as_posix(),archived_in_delivery=p.parent==D,url=url,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),accessed='2026-12-08',exact_model_or_family='G646MEE021 product / G646 family installation guide / exact SKU linked common manual',measured=False))
 print('REFERENCE',name,p.stat().st_size,flush=True)
gallery=R/'models/lg/refrigerators/G646MEE021.AKOR/references/gallery'
sheet=Image.new('RGB',(1000,1050),'white');draw=ImageDraw.Draw(sheet)
for n,p in enumerate(sorted(gallery.glob('*.jpg'))):
 tile=ImageOps.contain(Image.open(p).convert('RGB'),(240,300));x=(n%4)*250;y=(n//4)*350
 sheet.paste(tile,(x+(250-tile.width)//2,y+25));draw.text((x+5,y+5),p.name,fill='black')
sheet.save(D/'G646MEE021-gallery-sheet.jpg',quality=92)
pop=Path(shutil.which('pdftoppm.exe'))
pdf=R/'models/lg/refrigerators/G646MEE021.AKOR/references/manual/NYAphZ9a82JCSLvQ7MY4Zw.pdf'
sys.stdout.reconfigure(encoding='utf8')
if not (T/'G646-manual-text.txt').exists():
 from pypdf import PdfReader
 (T/'G646-manual-text.txt').write_text('\f'.join(p.extract_text() for p in PdfReader(pdf).pages),'utf8')
text=(T/'G646-manual-text.txt').read_text('utf8')
for page,body in enumerate(text.split('\f'),1):
 if page in [12,19,20]:
  print('MANUAL_PAGE',page,body[:1800].replace('\n',' '),flush=True)
  target=D/f'G646-manual-p{page}.png'
  if not target.exists():subprocess.run([str(pop),'-f',str(page),'-l',str(page),'-singlefile','-scale-to','1400','-png',str(pdf),str(target.with_suffix(''))],check=True)
evidence.append(dict(file=pdf.relative_to(R).as_posix(),url='https://gscs-b2c.lge.com/open/downloadFile?fileId=NYAphZ9a82JCSLvQ7MY4Zw',sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),reviewed_pages=[12,19,20],render_folder=D.relative_to(R).as_posix(),scope='Targeted hinge description and drawer procedures; not a full-manual physical certification',numerical_hinge_path_or_drawer_travel_confirmed=False))
(D/'research-sources.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+'\n','utf8')
