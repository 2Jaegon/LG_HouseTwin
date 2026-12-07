"""Exact photo crop -> aspect-preserving padded static panel; no controller simulation."""
import json
from PIL import Image
from expansion_batch11 import ROOT,MODELS,QA,SKUS,GROUPS,dump,digest
def main():
    rows=[]
    for sku in SKUS:
        p=MODELS/sku/'metadata/contract.json';c=json.loads(p.read_text(encoding='utf-8'));a=c['appearance_interface'];source=ROOT/a['source']['file'];assert digest(source)==a['source']['sha256'];box=a['control_texture_crop_px'];im=Image.open(source).convert('RGB');crop=im.crop(box);height=a['control_panel_display_height_m'];tw=round(crop.height*.700/height);dest=Image.new('RGB',(tw,crop.height));offset=(tw-crop.width)//2
        # Extend only the already blank panel margins; retain image/font aspect.
        for x in range(tw):dest.paste(crop.crop((min(max(x-offset,0),crop.width-1),0,min(max(x-offset,0),crop.width-1)+1,crop.height)),(x,0))
        gamma=1.25 if sku.startswith('WA') else 1.0
        if gamma!=1:dest=dest.point([round(255*(i/255)**gamma) for i in range(256)]*3)
        texture=MODELS/'groups'/GROUPS[sku]/'source'/('control-'+sku+'.png');texture.parent.mkdir(parents=True,exist_ok=True);dest.save(texture)
        row={'sku':sku,'source_file':source.relative_to(ROOT).as_posix(),'source_sha256':digest(source),'crop_box_px':box,'source_size_px':list(im.size),'texture_file':texture.relative_to(ROOT).as_posix(),'texture_sha256':digest(texture),'texture_size_px':list(dest.size),'center_offset_px':offset,'display_plane_m':[.700,height],'aspect_preserved':True,'padding_or_crop':'Blank margins extended or centre-cropped; no stretching of lettering.','display_gamma_correction':gamma,'gamma_scope':'Compensate the baked photo lighting under PBR; not a measured LCD calibration.','representative_static_display_only':True,'physical_measurement':False}
        a['control_texture']=row;dump(p,c);rows.append(row)
    dump(QA/'control-texture-evidence.json',rows);print('TEN_EXACT_LCD_TEXTURES_PREPARED')
if __name__=='__main__':main()
