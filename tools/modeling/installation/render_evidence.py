from prepare import *
from PIL import Image,ImageOps,ImageDraw
POP=Path(r'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt\dependencies\native\poppler\Library\bin\pdftoppm.exe')
def main():
 q=read(D/'manual-candidates.json');jobs=[]
 for p in q['pdfs']:
  pages=[x for x in p['candidate_pages'] if '설치할 때 알아두기' in x['text']]
  if not pages:continue
  page=pages[0]['page'];out=D/'references/manual-pages'/(p['sha256'][:12]+'-p'+str(page));out.parent.mkdir(parents=True,exist_ok=True);jobs.append((p,page,out))
 def render(job):
  p,page,out=job;subprocess.run([str(POP),'-f',str(page),'-l',str(page),'-singlefile','-scale-to','1400','-png',str(R/p['file']),str(out)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);return dict(sha256=p['sha256'],file=p['file'],page=page,render=out.with_suffix('.png').relative_to(R).as_posix(),skus=p['skus'])
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(render,jobs))
 families=['Q405','G646','M626','D646','M876','S836','Z484','Z386','Z330','Z225','Z135'];sections=read(D/'guide-sections.json')['sections'];drawings=[]
 for family in families:
  s=next(x for x in sections if family in x['title'] and '+' not in x['title'])
  for x in s['images']:
   if not re.search('/'+family+r'_0[12]\.png$',x['url']):continue
   url='https://static.lge.co.kr'+x['url'];p=D/'references/drawings'/url.rsplit('/',1)[-1];p.parent.mkdir(parents=True,exist_ok=True)
   if not p.exists():p.write_bytes(get(url))
   drawings.append(dict(family=family,section=s['title'],url=url,path=p.relative_to(R).as_posix(),sha256=sha(p),alt=x['alt']))
 write(D/'rendered-evidence.json',dict(manual_pages=rows,drawings=drawings,visual_review_pending=True))
 for g in range((len(rows)+5)//6):
  out=Image.new('RGB',(1800,1700),'#ddd');dr=ImageDraw.Draw(out)
  for i,row in enumerate(rows[g*6:g*6+6]):
   im=ImageOps.contain(Image.open(R/row['render']),(590,810));x=i%3*600;y=i//3*850;dr.text((x+5,y+5),row['sha256'][:12]+' p'+str(row['page'])+' '+row['skus'][0],fill='black');out.paste(im,(x,y+25))
  out.save(T/f'manual-review-{g}.png')
 for g in range(2):
  xs=drawings[g*12:g*12+12];out=Image.new('RGB',(1800,1800),'#ddd');dr=ImageDraw.Draw(out)
  for i,row in enumerate(xs):
   im=ImageOps.contain(Image.open(R/row['path']),(590,420));x=i%3*600;y=i//3*450;dr.text((x+5,y+4),Path(row['path']).name,fill='black');out.paste(im,(x,y+25))
  out.save(T/f'drawing-review-{g}.png')
 print('RENDERED',len(rows),len(drawings),flush=True)
if __name__=='__main__':main()
