"""Prepare explicitly scoped, visually reviewable manual gap supplements."""
from pathlib import Path
import json,re,subprocess,shutil,collections
from PIL import Image,ImageOps,ImageDraw
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/clearance-audit-20261208';refs=D/'references';refs.mkdir(exist_ok=True)
read=lambda p:json.loads(p.read_text('utf-8-sig'));reg=read(R/'docs/modeling/installation-20261204/registry.json');candidates=read(D/'candidate-additional-gaps.json');selected=[];pages={}
for c in reg['models']:
 con=read(R/c['contract']);p=next(x for x in con['profiles'] if x['id']=='manual_general');source=p['sources'][0]
 if not source['file'].endswith('.pdf'):continue
 hits=[x for x in candidates if c['sku'] in x['skus'] and x['sha256']==source['sha256'] and re.search(r'천장과\s*좌우\s*벽면에서\s*최소\s*10\s*cm',x['context'])]
 axes=[a for a in ['left','right','top'] if p['clearances_mm'][a] is None]
 if not hits or not axes:continue
 x=hits[0];key=(x['sha256'],x['page']);target=refs/f'{key[0][:12]}-p{key[1]}.png'
 pages[key]=dict(file=x['file'],page=x['page'],render=target.relative_to(R).as_posix(),sha256=x['sha256'])
 selected.append(dict(sku=c['sku'],model_path=c['model_path'],contract=c['contract'],axes=axes,values_mm={a:100 for a in axes},source=dict(source,page=x['page'],render=target.relative_to(R).as_posix(),category='official_exact_support_linked_manual_general_troubleshooting',section='고장 신고 전 확인하기 > 냉장·냉동 > 주위 공간',reviewed='2026-12-08',scope='General cooling troubleshooting advice only. Kept in manual_general; not copied into Fit & Max guide profile, not a universal clearance and not an actual airflow approval.'),context=x['context'],visually_reviewed=False))
pop=shutil.which('pdftoppm.exe')
for x in pages.values():
 p=R/x['render']
 if not p.exists():subprocess.run([pop,'-f',str(x['page']),'-l',str(x['page']),'-singlefile','-scale-to','1600','-png',str(R/x['file']),str(p.with_suffix(''))],check=True)
print('SUPPLEMENT_CANDIDATES',len(selected),'UNIQUE_PAGES',len(pages),flush=True)
(D/'supplement-review.json').write_text(json.dumps(dict(models=selected,pages=list(pages.values()),visually_reviewed=False),ensure_ascii=False,indent=2)+'\n','utf8')
pages=list(pages.values())
for n in range((len(pages)+5)//6):
 out=Image.new('RGB',(2100,1700),'white');dr=ImageDraw.Draw(out)
 for i,x in enumerate(pages[n*6:n*6+6]):
  image=Image.open(R/x['render']).convert('RGB');image=image.crop((0,0,image.width,int(image.height*.77)));image=ImageOps.contain(image,(695,820));a=i%3*700;b=i//3*850
  dr.text((a+8,b+5),x['sha256'][:12]+' p'+str(x['page']),fill='black');out.paste(image,(a,b+25))
 out.save(refs/f'supplement-sheet-{n}.jpg',quality=94)
