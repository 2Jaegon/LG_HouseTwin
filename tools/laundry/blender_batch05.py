"""Independent native families, common rendering pipeline and exact SKU material presets."""
from pathlib import Path
import sys,bpy,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
import blender_variants_r6 as pipeline
from expansion_batch05 import ROOT,MODELS,QA,SKUS,GROUPS,PALETTES

def details(sku,contract):
    from appearance_parts import material,line,mesh
    palette=PALETTES[sku]
    body=bpy.data.objects['Body'];f=-contract['outer_dimensions_mm']['depth']/2000+.05
    for name in ['Traditional dial metal','Traditional bezel metal']:pipeline.color(bpy.data.materials[name],palette['accent'])
    pipeline.color(bpy.data.materials['Brand print grey'],'#202423' if sku in ['F24VDSPR','F21VDSKR'] else '#515453')
    pipeline.color(bpy.data.materials['Recessed warm polymer'],'#282d2c' if sku in ['F24VDSPR','F21VDSKR'] else '#c4c7c4')
    # Only the bezel/dial are champagne on WDLPR; button trim and latch stay neutral.
    button=bpy.data.materials['Traditional bezel metal'].copy();button.name='Traditional neutral button trim';pipeline.color(button,'#929998')
    button.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.45
    for obj in bpy.data.objects:
        if obj.name.startswith('TraditionalButtonBezel'):obj.data.materials.clear();obj.data.materials.append(button)
    pipeline.color(bpy.data.materials['Traditional fascia print'],'#202322')
    # Retained old CAD contours are behind the new side skin. Replace their GLB
    # cosmetics explicitly; these are photo estimates, never installation datums.
    for obj in [o for o in bpy.data.objects if o.name.startswith(('B63_SideChannel','B63_CarryGrip'))]:bpy.data.objects.remove(obj,do_unlink=True)
    dark=sku in ['F24VDSPR','F21VDSKR']
    contour=material('Traditional side press shadow',(.35,.38,.37) if dark else (.73,.75,.73),.65,0)
    lip=material('Traditional side grip lip',(.63,.67,.66) if dark else (.91,.93,.91),.52,.1)
    pocket=material('Traditional side grip recess',(.17,.19,.18) if dark else (.49,.52,.50),.75,0)
    for side in [-1,1]:
        for index,center in enumerate([-.215,0,.215]):
            points=[]
            for dy,dz,start,r in [(.058-.018,.385-.018,0,.018),(-.058+.018,.385-.018,90,.018),(-.058+.054,-.385+.054,180,.054),(.058-.054,-.385+.054,270,.054)]:
                for i in range(17):
                    a=math.radians(start+i*90/16);points.append((side*.35004,center+dy+r*math.cos(a),.505+dz+r*math.sin(a)))
            line(f'TraditionalSidePress_{side}_{index}',points+[points[0]],.00028,contour,body)
        for center in ([-.215] if sku=='F19WDWPR' else [-.215,.215]):
            points=[(side*.35008,center+.036*math.cos(a),.320+.011*math.sin(a)) for a in [i*math.tau/64 for i in range(65)]]
            mesh('TraditionalSideGripPocket',[(side*.35009,center,.320)]+points,[(0,i+1,(i+1)%len(points)+1) for i in range(len(points))],pocket,body)
            line('TraditionalSideGripLip',points,.00035,lip,body)
    # Painted corner infill turns the native rectangular drawer cut into the
    # rounded grip opening shown in the exact control photographs.
    rings=[]
    for w,h,r in [(.162,.034,.0005),(.152,.027,.010)]:
        ring=[]
        for dx,dz,start in [(w/2-r,h/2-r,0),(-w/2+r,h/2-r,90),(-w/2+r,-h/2+r,180),(w/2-r,-h/2+r,270)]:
            for i in range(17):
                a=math.radians(start+i*90/16);ring.append((-.235+dx+r*math.cos(a),f-.0016,.873+dz+r*math.sin(a)))
        rings+=ring
    n=len(rings)//2;mesh('TraditionalRoundedDrawerGripCorners',rings,[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],bpy.data.materials['finish'],body)
    bpy.context.scene['source_shape_groups_independent']=True

pipeline.QA=QA;pipeline.SKUS=SKUS;pipeline.GROUPS=GROUPS;pipeline.PALETTES=PALETTES
pipeline.GROUP='LW-F24-Traditional-830-r6';pipeline.SOURCE=MODELS/'groups'/pipeline.GROUP/'source'/(pipeline.GROUP+'.blend')
pipeline.SOURCE_BY_GROUP={g:MODELS/'groups'/g/'source'/(g+'.blend') for g in sorted(set(GROUPS.values()))}
pipeline.VARIANT_TAG='batch05';pipeline.VARIANT_DETAIL_HOOK=details;pipeline.RENDER_THREADS=8
pipeline.GEOMETRY_ACCOUNTING={'new_unique_shapes':3,'new_from_scratch_exterior_families':0,'prior_native_families_reused':3,'new_openable_derived_groups':3,'existing_catalog_shapes_reused_unchanged':0,'derived_steam_geometry':None,'scope':'Three earlier closed families are improved into three openable catalog groups; no color CAD clones.'}
pipeline.VIEW_OVERRIDES={'open-threequarter':('open-threequarter',(1.25,-3.5,1.0),(-.18,-.08,.50),1.50,115),'mid-threequarter':('mid-threequarter',(1.5,-3.5,1.0),(-.10,-.05,.50),1.40,57.5)}
pipeline.EXTRA_RENDER_VIEWS={'F21VDSKR':[('open-side',(3.5,-.24,.73),(0,-.24,.50),1.60,115)]}
if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['export']
    if args[0]=='export':pipeline.export(args[1:] or SKUS)
    elif args[0]=='render':
        for sku in args[1:] or SKUS:pipeline.render(sku)
