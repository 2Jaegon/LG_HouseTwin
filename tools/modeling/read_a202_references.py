"""Read the official PDF and online archive; render reference pages for review."""
from pathlib import Path
import json,re,shutil
from pypdf import PdfReader
import pypdfium2 as pdfium
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/A202S.AKOR';tmp=r/'tmp/a202';pdf=m/'references/manual/A202S-20230912.pdf';reader=PdfReader(pdf)
texts=[p.extract_text() for p in reader.pages];(tmp/'manual-pages.json').write_text(json.dumps(texts,ensure_ascii=False,indent=2),'utf8');print('PDF_PAGES',len(texts))
for n,t in enumerate(texts,1):print('PAGE',n,t[:170].replace('\n',' '))
doc=pdfium.PdfDocument(str(pdf))
for n in [1,8,9,10,11,12,13,14,15,16]:
 if n<=len(doc):doc[n-1].render(scale=1.4).to_pil().save(tmp/f'pdf-{n:02}.png')
selected=[]
for p in sorted((tmp/'online/ko-kr/topics').glob('*.html')):
 s=p.read_text('utf8');title=re.search(r'<title>(.*?)</title>',s,re.S);title=title[1].strip() if title else ''
 text=re.sub('<[^>]+>',' ',s);text=re.sub(r'\s+',' ',text).strip()
 if any(k in title for k in ['외부 및 내부','치수','서랍 분리','제어창','아이스 트레이','설치할 때','수평 조절']):
  shutil.copyfile(p,m/'references/manual'/p.name);selected.append({'file':p.name,'title':title,'text':text});print('ONLINE',p.name,title,text[:500])
(tmp/'selected-topics.json').write_text(json.dumps(selected,ensure_ascii=False,indent=2),'utf8')
