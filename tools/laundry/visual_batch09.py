"""Per-SKU gallery indexing; W2321EEAM open/control photos are05/04, not08/12."""
import json
from PIL import Image,ImageDraw,ImageChops
import visual_expansion_r6 as v
from expansion_batch09 import ROOT,MODELS,QA,SKUS,PHOTO_LAYOUT,dump,digest
def main():
    v.QA=QA;v.SKUS=SKUS;v.PLAN_CATEGORY='towers';v.PHOTO_LAYOUT=PHOTO_LAYOUT;v.main()
    plan=json.loads((ROOT/'docs/laundry/expansion-60/PLAN-56.json').read_text(encoding='utf-8'))
    for sku in SKUS:
        row=next(r for r in plan['selected']['towers'] if r['sku']==sku);source=(ROOT/row['source']['file']).parent/'gallery'/f"{PHOTO_LAYOUT[sku]['open']:02}.jpg";im=Image.open(source).convert('RGB');w,h=im.size;sheet=Image.new('RGB',(1400,1700),'white');draw=ImageDraw.Draw(sheet);crops=[]
        for y,(key,box) in enumerate([('dryer',(0,0,w,int(h*.51))),('washer',(0,int(h*.49),w,h))]):
            crop=im.crop(box);content_box=ImageChops.difference(crop,Image.new('RGB',crop.size,'white')).convert('L').point(lambda x:255 if x>18 else 0).getbbox()
            if content_box:crop=crop.crop(content_box)
            for x,picture in enumerate([crop,v.picture(MODELS/sku/'qa'/(key+'-drum-detail.png'))]):
                picture.thumbnail((680,790));sheet.paste(picture,(x*700+(700-picture.width)//2,y*850+45+(790-picture.height)//2));draw.text((x*700+12,y*850+15),sku+' '+key+(' OFFICIAL open crop' if x==0 else ' GLB REIMPORT'),fill='black')
            crops.append({'source_file':source.relative_to(ROOT).as_posix(),'source_sha256':digest(source),'source_size_px':[w,h],'crop_box_px':box,'content_bbox_within_crop_px':content_box,'door_channel':key,'purpose':'Visual comparison only; not dimensional measurement'})
        dest=QA/'visual'/(sku+'-two-interiors.jpg');sheet.save(dest,quality=95);p=MODELS/sku/'qa/appearance-evidence-r6.json';e=json.loads(p.read_text(encoding='utf-8'));e.update(two_interior_crop_provenance=crops,two_interiors_comparison=dest.relative_to(ROOT).as_posix())
        for name in ['washer-drum-detail.png','dryer-drum-detail.png','washer-only-open.png','dryer-only-open.png','mid-threequarter.png']:
            pp=MODELS/sku/'qa'/name;e['image_sources'].append({'file':pp.relative_to(ROOT).as_posix(),'sha256':digest(pp)})
        dump(p,e)
if __name__=='__main__':main()
