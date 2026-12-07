"""Reuse the existing FX native family, with exact SKU finishes and photo-reviewed cosmetic details."""
from pathlib import Path
import sys,math,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import blender_variants_r6 as pipeline
from appearance_parts import line,material
from expansion_batch04 import ROOT,MODELS,QA,SKUS,GROUPS,PALETTES

def details(sku,contract):
    body=bpy.data.objects['Body']
    # Replace the original coarse side contours, rather than layering a second outline on them.
    for obj in [o for o in bpy.data.objects if o.name.startswith(('SideChannelLineEstimate','SideChannelArcEstimate','SidePressedGrip'))]:bpy.data.objects.remove(obj,do_unlink=True)
    ink=material('FG19_21 cosmetic side press',(.18,.20,.20) if sku=='FG21GNR' or sku=='FG21KNR' else (.78,.79,.78),.62,0)
    pipeline.color(bpy.data.materials['Polished stamped stainless'],'#c8ccd1')
    bpy.data.materials['Polished stamped stainless'].node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.22
    # Exact control photos show a satin mechanical dial, rather than a glossy LCD face.
    dial=bpy.data.materials['FG RG brushed dial'].node_tree.nodes['Principled BSDF']
    dial.inputs['Roughness'].default_value=.52;dial.inputs['Metallic'].default_value=.35;dial.inputs['Specular IOR Level'].default_value=.22
    # Exact plain-dial panel photo: five bottom options, stacked course legends and LED time strokes.
    from appearance_parts import label,rounded_rect
    for obj in [o for o in bpy.data.objects if o.name.startswith(('FG_RG_Legend','FG_RG_Option','FG_RG_Indicator'))]:bpy.data.objects.remove(obj,do_unlink=True)
    dark=sku in ['FG21GNR','FG21KNR'];pipeline.color(bpy.data.materials['Brand print grey'],'#bbc0bc' if dark else '#222625')
    f=-contract['outer_dimensions_mm']['depth']/2000+.05
    legend=bpy.data.materials['FG RG panel white ink']
    for j,value in enumerate(['표준','인공지능세탁','이불','소량급속','알뜰삶음','다운로드코스']):label('R6FGCourseLegend',value,.0036,(.137,f-.003,.939-j*.008),legend,body,align='LEFT')
    for j,value in enumerate(['세탁','헹굼','탈수','물온도']):label('R6FGOptionLegend',value,.005,(.210+j*.029,f-.003,.895),legend,body)
    for x in [.192,.204,.216]:rounded_rect('R6FGTimeStroke',x,f-.003,.922,.007,.0012,.0003,legend,body)
    for x in [.240,.268,.296]:
        for z in [.933,.923,.913]:rounded_rect('R6FGIndicator',x,f-.003,z,.0016,.0016,.0003,legend,body)
    label('R6FGTurbo','터보샷',.0042,(.304,f-.003,.938),legend,body)
    # Exact-SKU side photos show three press tracks; coordinates remain visualization estimates.
    for side in [-1,1]:
        for index,center in enumerate([-.235,0,.235]):
            points=[]
            for dy,dz,start,radius in [(.070-.02,.385-.02,0,.02),(-.070+.02,.385-.02,90,.02),(-.070+.065,-.385+.065,180,.065),(.070-.065,-.385+.065,270,.065)]:
                for i in range(17):
                    a=math.radians(start+i*90/16);points.append((side*.3498,center+dy+radius*math.cos(a),.510+dz+radius*math.sin(a)))
            o=line(f'R6FG_SidePress_{side}_{index}',points+[points[0]],.0003,ink,body);o['dimension_evidence']='Exact SKU official side08; photo-estimated cosmetic press contour, no installation coordinates.'
        for center in [-.235,.235]:
            points=[(side*.3498,center+.038*math.cos(a),.330+.010*math.sin(a)) for a in [i*math.tau/64 for i in range(65)]]
            line('FG19_21SideGripEstimate',points,.0003,bpy.data.materials['Satin stainless'],body)

pipeline.GROUP='LW-FG19-21-770-r6';pipeline.SOURCE=MODELS/'groups/LW-FG19-21-770-r6/source/LW-FG19-21-770-r6.blend'
pipeline.QA=QA;pipeline.SKUS=SKUS;pipeline.GROUPS=GROUPS;pipeline.PALETTES=PALETTES;pipeline.VARIANT_TAG='batch04';pipeline.VARIANT_DETAIL_HOOK=details;pipeline.RENDER_THREADS=8
pipeline.GEOMETRY_ACCOUNTING={'new_unique_shapes':1,'reused_existing_shapes':0,'derived_steam_geometry':None,'reuse_scope':'New 770mm-deep cabinet/drum family, reused editable foot bodies and named component pattern; five exact-SKU material variants, no color CAD clones.'}
pipeline.EXTRA_RENDER_VIEWS={'FG19VNR':[('open-side',(3.5,-.24,.73),(0,-.24,.50),1.60,115)]}
if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['export']
    if args[0]=='export':pipeline.export(args[1:] or SKUS)
    elif args[0]=='render':
        for sku in args[1:] or SKUS:pipeline.render(sku)
    elif args[0]=='render-side':pipeline.RENDER_THREADS=4;pipeline.render('FG19VNR',view_names=['open-side'])
