"""Apply the established Fusion-derived export pipeline to the second reviewed candidate family."""
from pathlib import Path
import sys,math
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import blender_variants_r6 as pipeline
from expansion_batch02 import ROOT,MODELS,QA,SKUS,PALETTES,GROUPS
from appearance_parts import rounded_rect,label,line

def details(sku,contract):
    body=bpy.data.objects['Body']
    # Side press tracks are rounded cosmetic strokes, separately from the native envelope.
    for obj in [o for o in bpy.data.objects if o.name.startswith('SidePressLineEstimate')]:bpy.data.objects.remove(obj,do_unlink=True)
    soft=bpy.data.materials['Subtle printed legends']
    for side in [-1,1]:
        for index,center in enumerate([-.225,0,.225]):
            points=[]
            for dy,dz,start in [(.064-.02,.38-.02,0),(-.064+.02,.38-.02,90),(-.064+.02,-.38+.02,180),(.064-.02,-.38+.02,270)]:
                for i in range(13):
                    a=math.radians(start+i*90/12);points.append((side*.3499,center+dy+.02*math.cos(a),.49+dz+.02*math.sin(a)))
            o=line(f'R6SideRoundedPress_{side}_{index}',points+[points[0]],.00035,soft,body);o['native_correspondence']='SidePressLineEstimate';o['dimension_evidence']='photo-estimated cosmetic surface, not installation geometry'
    if sku=='RD25VSR':pipeline.color(bpy.data.materials['Brand print grey'],'#353737')
    if sku.startswith('RD25'):
        names=[o for o in bpy.data.objects if o.name.startswith('R6RD25_Hatch')]
        for obj in names:bpy.data.objects.remove(obj,do_unlink=True)
        finish=bpy.data.materials['finish'];edge=bpy.data.materials['Subtle printed legends']
        panel=rounded_rect('R6RD25_HatchPanel',.180,-.3628,.100,.240,.140,.010,finish,body)
        panel['native_correspondence']='R6RD25_HatchPanel';panel['dimension_evidence']='Exact-SKU photos and manual service cover; local detail sizes photo-estimated.'
        rounded_rect('R6RD25_HatchSeam',.180,-.363,.100,.241,.141,.010,edge,body,True)
    if sku=='RD20WNR':
        ink=bpy.data.materials['Brand print grey']
        label('TromWordmark','TROM',.010,(-.166,-.3655,.939),ink,body)
        label('MotorWarrantyMark','10',.010,(.295,-.3655,.880),ink,body)

pipeline.QA=QA;pipeline.SKUS=SKUS;pipeline.PALETTES=PALETTES;pipeline.GROUPS=GROUPS
pipeline.VARIANT_TAG='batch02';pipeline.VARIANT_DETAIL_HOOK=details
pipeline.GEOMETRY_ACCOUNTING={'new_unique_shapes':1,'reused_existing_shapes':2,'derived_steam_geometry':'LD-RD25-Steam-824-r6'}
if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['export']
    if args[0]=='export':pipeline.export(args[1:] or SKUS)
    elif args[0]=='render':
        for sku in (args[1:] or SKUS):pipeline.render(sku)
