from pathlib import Path
import sys,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import blender_variants_r6 as pipeline
from expansion_batch07 import ROOT,MODELS,QA,SKUS,GROUPS,PALETTES,GROUP
pipeline.QA=QA;pipeline.SKUS=SKUS;pipeline.GROUPS=GROUPS;pipeline.PALETTES=PALETTES;pipeline.GROUP=GROUP;pipeline.SOURCE=MODELS/'groups'/GROUP/'source'/(GROUP+'.blend');pipeline.VARIANT_TAG='batch07';pipeline.RENDER_THREADS=8
pipeline.GEOMETRY_ACCOUNTING={'new_unique_shapes':1,'new_from_scratch_exterior_families':1,'prior_native_families_reused':0,'color_cad_clones':0}
def hook(sku,c):
 pipeline.color(bpy.data.materials['RH10 SKU dial bezel'],'#b7b9ba' if sku=='RH10WTW' else '#25292b')
pipeline.VARIANT_DETAIL_HOOK=hook
pipeline.VIEW_OVERRIDES={
 'closed-front':('closed-front',(0,-3.5,.72),(0,-.04,.425),.99,0),
 'closed-threequarter':('closed-threequarter',(1.10,-3.5,.86),(0,-.04,.425),1.04,0),
 'closed-side':('closed-side',(3.5,0,.70),(0,-.04,.425),1.02,0),
 'mid-threequarter':('mid-threequarter',(1.5,-3.5,.90),(-.10,-.04,.425),1.30,57.5),
 'open-front':('open-front',(-.12,-3.5,.72),(-.12,-.04,.425),1.25,115),
 'open-threequarter':('open-threequarter',(1.25,-3.5,.9),(-.16,-.08,.425),1.35,115),
 'control-detail':('control-detail',(0,-3,.85),(0,-.285,.795),.43,0),
 'drum-detail':('drum-detail',(0,-3,.63),(0,-.10,.440),.52,115)}
if __name__=='__main__':
 args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['export']
 if args[0]=='export':pipeline.export(args[1:] or SKUS)
 elif args[0]=='render':
  for sku in args[1:] or SKUS:pipeline.render(sku)
