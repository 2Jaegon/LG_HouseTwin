"""Comparison sheets only; no generated images or official photo textures in models."""
from research import *
from PIL import Image,ImageDraw,ImageOps

def main():
    groups=json.loads((OUT/'shared/geometry-groups.json').read_text('utf8'));dest=ROOT/'docs/dishwashers/visual';dest.mkdir(parents=True,exist_ok=True)
    rows=[]
    for g in groups:
        sku=g['representative'];folder=OUT/sku/'references/gallery';rec=json.loads((OUT/sku/'references/evidence.json').read_text('utf8'))
        # New-model gallery 02 is the annotated closed image; 03 is its empty open image.
        opened=folder/('03.jpg' if sku in ['DUE4BGL1E','DUE1BGL1E'] else '02.jpg')
        qa=OUT/'groups'/g['id']/'qa'
        files=[folder/'01.jpg',qa/'closed-front.png',opened,qa/'open-front.png',dest/'before-interior-v2'/(g['id']+'-open.png'),qa/'open-threequarter.png']
        sheet=Image.new('RGB',(1400,1800),'white');d=ImageDraw.Draw(sheet)
        for i,p in enumerate(files):
            col,row=i%2,i//2
            picture=Image.open(p).convert('RGB')
            image=ImageOps.contain(picture,(690,550));sheet.paste(image,(col*700+(700-image.width)//2,row*600+30+(550-image.height)//2));d.text((col*700+10,row*600+10),['LG official closed','Reconstruction closed','LG official open (same SKU)','Reconstruction open front (racks home)','Before: rectangular cages / flat liner','After: formed baskets / stamped liner'][i],fill='black')
        d.text((12,1780),g['id']+' / '+sku+' / photo-based estimates; camera calibration unknown',fill='black');file=dest/(g['id']+'-comparison.jpg');sheet.save(file,quality=92)
        rows.append({'group':g['id'],'sku':sku,'files':[p.relative_to(ROOT).as_posix() for p in files],'sheet':file.relative_to(ROOT).as_posix(),'official_source_url':rec['source_url'],'open_pair_same_camera':False,'open_comparison_uses_front_perspective_camera':True,'studio_lighting_same_for_all_current_reconstruction_views':True,'before_after_same_camera_pose':True,'lighting_revision':'Added frontal reflection softbox; same current setup for every group. Prior image uses previous studio.'})
    for start in range(0,len(rows),7):
        subset=rows[start:start+7];sheet=Image.new('RGB',(1400,len(subset)*430),'white');d=ImageDraw.Draw(sheet)
        for i,row in enumerate(subset):
            for col,p in enumerate(row['files'][2:4]):
                im=ImageOps.contain(Image.open(ROOT/p).convert('RGB'),(680,405));sheet.paste(im,(col*700+(700-im.width)//2,i*430+20))
            d.text((10,i*430+5),row['group']+' / '+row['sku']+' / official -> reconstruction',fill='black')
        sheet.save(dest/f'overview-{start//7}.jpg',quality=92)
    dump(dest/'comparison-index.json',rows);print(len(rows),'official/render comparison sheets')

if __name__=='__main__':main()
