"""Immutable batch08 frame; SKU finishes and the white/green printed/detail contrasts."""
from pathlib import Path
import sys,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import blender_tower_variants_r6 as v
from blender_variants_r6 import color
from expansion_batch09 import ROOT,MODELS,QA,SKUS,GROUPS,PALETTES

def detail(sku,c):
    lower=c['finish']['hex_approx'];upper=c['finish']['upper_hex_approx'];white=c['finish']['cabinet_hex_approx']=='#efefed'
    for name in ['finish','upper_finish']:
        n=bpy.data.materials[name].node_tree.nodes['Principled BSDF'];n.inputs['Metallic'].default_value=PALETTES[sku]['metallic'];n.inputs['Roughness'].default_value=PALETTES[sku]['roughness'];n.inputs['Specular IOR Level'].default_value=.15 if (lower if name=='finish' else upper)=='#202e29' else .5
    color(bpy.data.materials['Tower brand ink'],'#b8c0bb' if upper=='#202e29' else '#4c5254')
    color(bpy.data.materials['recess'],'#19221e' if lower=='#202e29' else '#b8b8b0')
    color(bpy.data.materials['Tower side press contour'],'#c6c8c4' if white else '#666b6d')
    n=bpy.data.materials['charcoal'].node_tree.nodes['Principled BSDF'];n.inputs['Specular IOR Level'].default_value=.24 if white else .08;n.inputs['Roughness'].default_value=.45 if white else .62
    bpy.context.scene['sku_material_presets']=__import__('json').dumps(PALETTES)
    bpy.context.scene['reuse_scope']='Exact-photo display geometry only; independently sourced installation evidence per SKU; no physical port/hinge equivalence.'

v.ROOT=ROOT;v.MODELS=MODELS;v.QA=QA;v.SKUS=SKUS;v.GROUPS=GROUPS;v.PALETTES=PALETTES;v.VARIANT_TAG='batch09';v.VARIANT_DETAIL_HOOK=detail
if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['export']
    if args[0]=='export':v.export(args[1:] or SKUS)
    elif args[0]=='render':
        for sku in args[1:] or SKUS:v.render(sku)
