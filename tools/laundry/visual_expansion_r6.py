"""Prepare official-vs-GLB sheets; scoring requires separately recorded human-readable assessments."""
import json,hashlib,sys
from pathlib import Path
from PIL import Image,ImageChops,ImageDraw
from expansion_r6 import ROOT,MODELS,QA,SKUS,dump,digest
PLAN_CATEGORY='dryers'

def picture(path):
    im=Image.open(path).convert('RGBA')
    if im.getextrema()[3][0]<255:bb=im.getchannel('A').point(lambda v:255 if v>20 else 0).getbbox()
    else:bb=ImageChops.difference(im.convert('RGB'),Image.new('RGB',im.size,'white')).convert('L').point(lambda v:255 if v>18 else 0).getbbox()
    if bb:im=im.crop(bb)
    bg=Image.new('RGBA',im.size,'white');bg.alpha_composite(im)
    return bg.convert('RGB')

def main():
    plan=json.loads((ROOT/'docs/laundry/expansion-60/PLAN-56.json').read_text(encoding='utf-8'))
    selected=sys.argv[1:] or SKUS
    for sku in selected:
        row=next(r for r in plan['selected'][PLAN_CATEGORY] if r['sku']==sku)
        gallery=ROOT/Path(row['source']['file']).parent/'gallery';qa=MODELS/sku/'qa';images=[]
        sheet=Image.new('RGB',(1100,1840),'white');draw=ImageDraw.Draw(sheet)
        layout=globals().get('PHOTO_LAYOUT',{}).get(sku,{'front':1,'threequarter':2,'side':7,'open':4,'control':11})
        views=[('front',f"{layout['front']:02}.jpg",'closed-front.png'),('three-quarter',f"{layout['threequarter']:02}.jpg",'closed-threequarter.png'),('side',f"{layout['side']:02}.jpg",layout.get('side_render','closed-side.png')),('open',f"{layout['open']:02}.jpg",layout.get('open_render','open-front.png'))]
        for y,(name,reference,render) in enumerate(views):
            for x,path in enumerate([gallery/reference,qa/render]):
                im=picture(path);im.thumbnail((530,414));sheet.paste(im,(x*550+(550-im.width)//2,y*460+36+(414-im.height)//2))
                draw.text((x*550+10,y*460+12),sku+' '+name+(' OFFICIAL' if x==0 else ' GLB REIMPORT'),fill='black')
                images.append({'file':path.relative_to(ROOT).as_posix(),'sha256':digest(path)})
        dest=QA/'visual'/(sku+'-comparison.jpg');dest.parent.mkdir(parents=True,exist_ok=True);sheet.save(dest,quality=95)
        details=Image.new('RGB',(1400,1200),'white');draw=ImageDraw.Draw(details)
        for x,(path,title) in enumerate([(gallery/f"{layout['control']:02}.jpg",'OFFICIAL control'),(qa/'control-detail.png','GLB control')]):
            im=picture(path);im.thumbnail((680,420));details.paste(im,(x*700+(700-im.width)//2,30));draw.text((x*700+10,10),sku+' '+title,fill='black');images.append({'file':path.relative_to(ROOT).as_posix(),'sha256':digest(path)})
        for x,(path,title) in enumerate([(gallery/f"{layout.get('drum_reference',layout['open']):02}.jpg",layout.get('drum_reference_title','OFFICIAL open')),(qa/'drum-detail.png','GLB drum')]):
            im=picture(path);im.thumbnail((680,690));details.paste(im,(x*700+(700-im.width)//2,490));draw.text((x*700+10,460),sku+' '+title,fill='black');images.append({'file':path.relative_to(ROOT).as_posix(),'sha256':digest(path)})
        details.save(QA/'visual'/(sku+'-details.jpg'),quality=95)
        dump(qa/'appearance-evidence-r6.json',{'sku':sku,'image_sources':images,'comparison':dest.relative_to(ROOT).as_posix(),'asset_sha256':{k:digest(MODELS/sku/'web'/(sku+'-'+k+'.glb')) for k in ['closed','interactive','open']},'scored':False})
        print('COMPARISON_PREPARED',sku)

if __name__=='__main__':main()
