from pathlib import Path
import json,hashlib
from PIL import Image,ImageDraw,ImageOps
R=Path(__file__).resolve().parents[3];read=lambda p:json.loads(p.read_text('utf8'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for c in read(R/'docs/modeling/kimchi-20261203/selection.json')['models']:
 m=R/'models/lg/kimchi-refrigerators'/c['sku'];proof=m/'qa/render-review.json'
 if not proof.exists():continue
 q=read(proof)
 if q['source_sha256']!=sha(m/q['source_glb']) or not all(sha(m/x['path'])==x['sha256'] for x in q['images']):continue
 src=read(m/'references/sources.json')['gallery'];closed=next(x for x in src if '01_medium01' in x['path']);opening='04_medium04' if c['model']=='Z225MEE151' else '02_medium02' if c['model'].startswith('Z484') else '04_medium04' if c['model'].startswith('Z386') else '03_medium03';opened=next(x for x in src if opening in x['path'])
 cells=[('OFFICIAL CLOSED',m/closed['path']),('GLB CLOSED FRONT',m/'qa/closed-front.png'),('GLB CLOSED 3/4',m/'qa/closed-threequarter.png'),('GLB CLOSED SIDE',m/'qa/closed-side.png'),('OFFICIAL OPEN',m/opened['path']),('GLB OPEN FRONT',m/'qa/open-front.png'),('GLB OPEN 3/4',m/'qa/open-threequarter.png'),('OFFICIAL DETAIL',m/src[min(5,len(src)-1)]['path'])]
 im=Image.new('RGB',(1200,780),'#e7ebee');draw=ImageDraw.Draw(im);draw.text((12,8),c['sku']+' | real GLB: '+q['source_sha256'][:16],fill='black')
 for i,(label,p) in enumerate(cells):
  x=(i%4)*300;y=30+(i//4)*375;tile=ImageOps.contain(Image.open(p).convert('RGB'),(292,345));im.paste(tile,(x+(300-tile.width)//2,y+20+(345-tile.height)//2));draw.text((x+5,y+3),label,fill='black')
 out=m/'qa/comparison.png';im.save(out);print(c['model'])
