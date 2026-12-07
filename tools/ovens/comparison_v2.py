"""Same-SKU reference comparisons; extracts only relevant manual product figures."""
from research import *
from PIL import Image,ImageDraw,ImageFont,ImageOps
import zipfile
FONT=ImageFont.truetype('C:/Windows/Fonts/malgun.ttf',20)
SMALL=ImageFont.truetype('C:/Windows/Fonts/malgun.ttf',16)
OUT=D/'visual-v2';OUT.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def flatten(p):
 im=Image.open(p).convert('RGBA');bg=Image.new('RGBA',im.size,'white');bg.alpha_composite(im);return bg.convert('RGB')
def fit(im,size):
 im=im.copy();im.thumbnail(size);return im
def manual_figure(sku):
 rows=json.loads((M/sku/'references/manual-evidence-v2.json').read_text('utf8'))
 choices=[]
 for row in rows:
  if not row.get('exact_sku_on_cover'):continue
  for fig in row.get('figures',[]):
   if '모습 살펴보기' in fig.get('text','') and '목차' not in fig.get('text','') and fig['page']>5:choices.append((row,fig))
 if not choices:return None
 row,fig=choices[0];im=Image.open(R/fig['file']).convert('RGB');W,H=im.size
 # Product front/opened diagram column. SKS has its inside drawing below the front.
 crop=(.08,.23,.55,.57) if sku=='MZ3217BGS' else (.08,.20,.56,.62)
 if sku=='MZ3217BGS':crop=(.10,.61,.45,.795)
 if sku in ['MZ941CLCAT','MZ385EBTA','MZ385EBT1']:crop=(.09,.235,.48,.46)
 if sku=='ML39BW':crop=(.09,.373,.48,.555)
 im=im.crop(tuple(round(v*[W,H,W,H][i])for i,v in enumerate(crop)))
 path=OUT/(sku+'-manual-figure.jpg');im.save(path,quality=94)
 return {'file':path.relative_to(R).as_posix(),'sha256':sha(path),'url':row['url'],'support_url':row['support_url'],'manual_pdf_sha256':row['sha256'],'page':fig['page'],'cover_exact_sku_verified':True,'basis':'same SKU official usage manual; appearance diagram, no numeric hinge inference'}
def main():
 selected=[s for s in sys.argv[1:] if s in ORDER] or ORDER;records=[]
 for sku in selected:
  m=json.loads((M/sku/'metadata/contract.json').read_text('utf8'));e=json.loads((M/sku/'references/evidence.json').read_text('utf8'));gallery=[v for v in e['gallery'] if 'file'in v];manual=manual_figure(sku);classic=m['visual_kind']in['builtin941','builtin385'];sks=sku=='MZ3217BGS'
  num=7 if sku in ORDER[:10] else 5 if sku in ORDER[10:14] else 3
  ref=next((v for v in gallery if Path(v['file']).stem==f'{num:02d}'),None)
  use_manual=classic or sks or sku=='ML39BW'
  if use_manual:opened=R/manual['file'] if manual else R/gallery[0]['file'];open_basis='공식 사용설명서 열린 구조 도해';pose='open'
  else:opened=R/ref['file'] if ref else R/manual['file'];open_basis='공식 열린/부분 열림 사진';pose='mid'
  canvas=Image.new('RGB',(1800,1500),'#f4f4f1');draw=ImageDraw.Draw(canvas)
  items=[(M/sku/'source/front-photo-texture.jpg','공식 정면 사진'),(M/sku/'qa/front.png','개선 정면'),(opened,open_basis),(M/sku/'qa'/(pose+'.png'),'개선 열린 상태 · 미리보기 자세'),(M/sku/'qa/oblique.png','개선 사선'),(M/sku/'qa/interior.png','개선 내부 · 미리보기 90°')]
  for j,(p,title) in enumerate(items):
   x=j%2*900;y=j//2*500;draw.text((x+18,y+12),sku+' | '+title,font=FONT,fill='#263c33');im=fit(flatten(p),(860,440));canvas.paste(im,(x+(900-im.width)//2,y+48+(440-im.height)//2))
  dest=OUT/(sku+'-comparison.jpg');canvas.save(dest,quality=92)
  records.append({'sku':sku,'group':m['geometry_group'],'comparison':dest.relative_to(R).as_posix(),'comparison_sha256':sha(dest),'closed_render_sha256':sha(M/sku/'qa/front.png'),'open_render_sha256':sha(M/sku/'qa'/(pose+'.png')),'opened_reference_basis':open_basis,'open_reference':manual if use_manual else ref,'manual':manual,'preview_pose_does_not_establish_official_angle':True})
 for start in ([0,10] if len(selected)==20 else []):
  canvas=Image.new('RGB',(2000,1400),'#f4f4f1');draw=ImageDraw.Draw(canvas)
  for j,sku in enumerate(ORDER[start:start+10]):
   for k,view in enumerate(['oblique','open']):
    x=(j%2*2+k)*500;y=j//2*280;im=fit(flatten(M/sku/'qa'/(view+'.png')),(480,238));canvas.paste(im,(x+(500-im.width)//2,y+32+(238-im.height)//2));draw.text((x+10,y+5),sku+' '+view,font=SMALL,fill='#263c33')
  canvas.save(OUT/f'overview-{start//10}.jpg',quality=92)
 dump(D/('comparison-index.json' if len(selected)==20 else 'comparison-index-reps-v2.json'),records);print('V2_COMPARISONS',len(records))
if __name__=='__main__':main()
