"""Lay out existing QA renders and crop the inspected dialogs for report readability."""
from research import *
from PIL import Image,ImageDraw,ImageFont,ImageChops
P=D/'visual-v2';font=ImageFont.truetype('C:/Windows/Fonts/malgun.ttf',26)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for start in [0,10]:
 canvas=Image.new('RGB',(2000,2000),'#f4f4f1');draw=ImageDraw.Draw(canvas)
 for j,sku in enumerate(ORDER[start:start+10]):
  for k,view in enumerate(['oblique','open']):
   im=Image.open(M/sku/'qa'/(view+'.png')).convert('RGBA');im=im.crop(im.getchannel('A').getbbox());bg=Image.new('RGBA',im.size,'white');bg.alpha_composite(im);im=bg.convert('RGB');im.thumbnail((480,342));x=(j%2*2+k)*500;y=j//2*400;canvas.paste(im,(x+(500-im.width)//2,y+47+(342-im.height)//2));draw.text((x+10,y+6),sku+(' · 닫힘'if k==0 else' · 열림'),font=font,fill='#263c33')
 canvas.save(P/f'overview-{start//10}.jpg',quality=94)
rows=[]
for source,name in [('MZ3217BGS-wall-hownee.png','hownee-ui-detail.jpg'),('MLJ39HW-wall-recommend.png','wall-recommendation-ui-detail.jpg')]:
 path=D/'web-qa'/source;im=Image.open(path).convert('RGB');r,g,b=im.split();mask=ImageChops.multiply(ImageChops.multiply(r.point(lambda v:255 if v>235 else 0),g.point(lambda v:255 if v>235 else 0)),b.point(lambda v:255 if v>230 else 0));bb=mask.getbbox();assert bb
 box=(max(0,bb[0]-12),max(0,bb[1]-12),min(im.width,bb[2]+12),min(im.height,bb[3]+12));out=P/name;im.crop(box).save(out,quality=95);rows.append({'source':path.relative_to(R).as_posix(),'source_sha256':sha(path),'crop_bbox_pixels':box,'output':out.relative_to(R).as_posix(),'sha256':sha(out),'scope':'QA dialog screenshot crop; no product dimensions inferred'})
dump(D/'report-figure-index-v2.json',rows);print('REPORT_FIGURES_PREPARED')
