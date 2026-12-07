from research import *
from PIL import Image,ImageDraw
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 comparisons=[]
 for sku in ORDER:
  m=json.loads((M/sku/'metadata/contract.json').read_text('utf8'));e=json.loads((M/sku/'references/evidence.json').read_text('utf8'));gallery=[x for x in e['gallery'] if 'file' in x]
  sheet=Image.new('RGB',(1600,800),'#eeeDE9');draw=ImageDraw.Draw(sheet)
  preferred=7 if sku in ORDER[:10] else (5 if sku in ORDER[10:14] else (3 if sku in ['MZO38EBT','MZL94HBT'] else (21 if sku=='MZ3217BGS' else 0)))
  ref=next((R/v['file'] for v in gallery if Path(v['file']).stem==f'{preferred:02d}'),R/gallery[0]['file'])
  imgs=[(M/sku/'source/front-photo-texture.jpg','Official front photograph'),(M/sku/'qa/oblique.png','Blender closed'),(ref,'Official opened/partial reference' if preferred else 'Official front; full open reference unavailable'),(M/sku/'qa/open.png','Blender open preview')]
  for i,(p,title) in enumerate(imgs):
   im=Image.open(p).convert('RGB');im.thumbnail((780,360));x=(i%2)*800;y=(i//2)*400;sheet.paste(im,(x+(800-im.width)//2,y+30));draw.text((x+12,y+8),sku+' | '+title,fill='black')
  dest=D/'visual'/f'{sku}-comparison.jpg';dest.parent.mkdir(parents=True,exist_ok=True);sheet.save(dest,quality=90);comparisons.append({'sku':sku,'group':m['geometry_group'],'comparison':dest.relative_to(R).as_posix(),'closed_render_sha256':sha(M/sku/'qa/oblique.png'),'open_render_sha256':sha(M/sku/'qa/open.png'),'official_comparison_reference':next((v for v in gallery if R/v['file']==ref),None),'reference_sheet_sha256':sha(D/'references'/f'{sku}.jpg')})
 for start in [0,10]:
  canvas=Image.new('RGB',(1600,1000),'#ecebe7');d=ImageDraw.Draw(canvas)
  for j,sku in enumerate(ORDER[start:start+10]):
   for k,view in enumerate(['oblique','open']):
    im=Image.open(M/sku/'qa'/(view+'.png')).convert('RGB');im.thumbnail((390,180));col=(j%2)*2+k;row=j//2;x=col*400;y=row*200;canvas.paste(im,(x+(400-im.width)//2,y+20));d.text((x+6,y+4),sku+' '+view,fill='black')
  canvas.save(D/'visual'/f'overview-{start//10}.jpg',quality=90)
 dump(D/'comparison-index.json',comparisons)
 print('COMPARISON_SHEETS',len(comparisons))
if __name__=='__main__':main()
