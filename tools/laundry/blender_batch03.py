"""Reuse the existing FX native family, with exact SKU finishes and photo-reviewed cosmetic details."""
from pathlib import Path
import sys,math,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import blender_variants_r6 as pipeline
from appearance_parts import line,material
from expansion_batch03 import ROOT,MODELS,QA,SKUS,GROUPS,PALETTES

def details(sku,contract):
    body=bpy.data.objects['Body']
    # Replace the original coarse side contours, rather than layering a second outline on them.
    for obj in [o for o in bpy.data.objects if o.name.startswith(('SideChannelLineEstimate','SideChannelArcEstimate','SidePressedGrip'))]:bpy.data.objects.remove(obj,do_unlink=True)
    ink=material('FX23 cosmetic side press',(.18,.20,.20) if sku=='FX23GNGR' else (.78,.79,.78),.62,0)
    pipeline.color(bpy.data.materials['Polished stamped stainless'],'#c8ccd1')
    bpy.data.materials['Polished stamped stainless'].node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.22
    # Full-size official side08 photos show the same three press tracks in both finishes.
    for side in [-1,1]:
        for index,center in enumerate([-.235,0,.235]):
            points=[]
            for dy,dz,start,radius in [(.070-.02,.385-.02,0,.02),(-.070+.02,.385-.02,90,.02),(-.070+.065,-.385+.065,180,.065),(.070-.065,-.385+.065,270,.065)]:
                for i in range(17):
                    a=math.radians(start+i*90/16);points.append((side*.3498,center+dy+radius*math.cos(a),.510+dz+radius*math.sin(a)))
            o=line(f'R6FX23_SidePress_{side}_{index}',points+[points[0]],.0003,ink,body);o['dimension_evidence']='Exact SKU official side08; photo-estimated cosmetic press contour, no installation coordinates.'
        for center in [-.235,.235]:
            points=[(side*.3498,center+.038*math.cos(a),.330+.010*math.sin(a)) for a in [i*math.tau/64 for i in range(65)]]
            line('FX23SideGripEstimate',points,.0003,bpy.data.materials['Satin stainless'],body)

pipeline.GROUP='LW-FX25';pipeline.SOURCE=MODELS/'groups/LW-FX25/source/LW-FX25.blend'
pipeline.QA=QA;pipeline.SKUS=SKUS;pipeline.GROUPS=GROUPS;pipeline.PALETTES=PALETTES;pipeline.VARIANT_TAG='batch03';pipeline.VARIANT_DETAIL_HOOK=details;pipeline.RENDER_THREADS=8
pipeline.GEOMETRY_ACCOUNTING={'new_unique_shapes':0,'reused_existing_shapes':1,'derived_steam_geometry':None,'reuse_scope':'Shared native FX family with exact-SKU photo-based cosmetic/material presets; no color CAD clones.'}
if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['export']
    if args[0]=='export':pipeline.export(args[1:] or SKUS)
    elif args[0]=='render':
        for sku in args[1:] or SKUS:pipeline.render(sku)
