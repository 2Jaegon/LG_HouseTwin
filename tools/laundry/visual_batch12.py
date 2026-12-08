"""Exact legacy official photos vs final exported GLB renders; no automatic score."""
import json
from PIL import Image,ImageDraw
from expansion_batch12 import ROOT,MODELS,QA,SKUS,PHOTO_LAYOUT,dump,digest
from visual_expansion_r6 import picture
def main():
 for s in SKUS:
  gallery=MODELS/'shared/references/commerce-r3'/s;qa=MODELS/s/'qa';j=json.loads((qa/'glb-r6.json').read_text(encoding='utf-8'));assert len(j['renders'])==10 and j['source_glb_sha256']==digest(MODELS/s/'web'/(s+'-interactive.glb'));images=[];sheet=Image.new('RGB',(1100,1840),'white');d=ImageDraw.Draw(sheet)
  for y,(title,i,view) in enumerate([('front',1,'closed-front'),('threequarter',2,'closed-threequarter'),('side',6,'closed-side'),('open',4,'open-front')]):
   for x,p in enumerate([gallery/f'{i:02}.jpg',qa/(view+'.png')]):
    im=picture(p);im.thumbnail((530,414));sheet.paste(im,(x*550+(550-im.width)//2,y*460+36+(414-im.height)//2));d.text((x*550+10,y*460+12),s+' '+title+(' OFFICIAL' if x==0 else ' GLB REIMPORT'),fill='black');images.append({'file':p.relative_to(ROOT).as_posix(),'sha256':digest(p)})
  out=QA/'visual';out.mkdir(exist_ok=True);dest=out/(s+'-comparison.jpg');sheet.save(dest,quality=95)
  details=Image.new('RGB',(1400,1200),'white');d=ImageDraw.Draw(details)
  for y,paths in enumerate([[gallery/'10.jpg',qa/'control-detail.png'],[gallery/'04.jpg',qa/'drum-detail.png']]):
   for x,p in enumerate(paths):
    im=picture(p);im.thumbnail((680,560));details.paste(im,(x*700+(700-im.width)//2,y*600+30));d.text((x*700+10,y*600+10),s+(' OFFICIAL' if x==0 else ' GLB REIMPORT'),fill='black');images.append({'file':p.relative_to(ROOT).as_posix(),'sha256':digest(p)})
  details.save(out/(s+'-details.jpg'),quality=95);allview=Image.new('RGB',(1600,1560),'white');d=ImageDraw.Draw(allview)
  for i,r in enumerate(j['renders']):
   p=qa/r['file'];assert digest(p)==r['sha256'];images.append({'file':p.relative_to(ROOT).as_posix(),'sha256':digest(p)});im=picture(p);im.thumbnail((390,465));x=i%4*400;y=i//4*520;allview.paste(im,(x+(400-im.width)//2,y+35+(465-im.height)//2));d.text((x+5,y+10),s+' '+r['file'],fill='black')
  allview.save(out/(s+'-all10.jpg'),quality=94);dump(qa/'appearance-evidence-r6.json',{'sku':s,'image_sources':images,'comparison':dest.relative_to(ROOT).as_posix(),'asset_sha256':{k:digest(MODELS/s/'web'/(s+'-'+k+'.glb')) for k in ['closed','interactive','open']},'scored':False});print('LEGACY_COMPARISON_PREPARED',s)
if __name__=='__main__':main()
