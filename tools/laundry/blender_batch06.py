from pathlib import Path
import sys,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import blender_variants_r6 as pipeline
from expansion_batch06 import ROOT,MODELS,QA,SKUS,GROUPS,PALETTES
pipeline.QA=QA;pipeline.SKUS=SKUS;pipeline.GROUPS=GROUPS;pipeline.PALETTES=PALETTES;pipeline.GROUP='LW-F17-650-780-r6';pipeline.SOURCE=MODELS/'groups'/pipeline.GROUP/'source'/(pipeline.GROUP+'.blend');pipeline.VARIANT_TAG='batch06';pipeline.RENDER_THREADS=8
pipeline.GEOMETRY_ACCOUNTING={'new_unique_shapes':1,'new_from_scratch_exterior_families':0,'prior_native_families_reused':1,'new_openable_derived_groups':1,'existing_catalog_shapes_reused_unchanged':0,'scope':'Prior F17 native feet/dimension basis, dedicated650x950x780 hollow body and right-service dark full-front door.'}
pipeline.VIEW_OVERRIDES={'closed-front':('closed-front',(0,-3.5,.80),(0,-.05,.48),1.10,0),'open-front':('open-front',(-.12,-3.5,.80),(-.12,-.05,.48),1.35,115),'mid-threequarter':('mid-threequarter',(1.5,-3.5,1.0),(-.10,-.05,.48),1.40,57.5),'open-threequarter':('open-threequarter',(1.25,-3.5,1.0),(-.18,-.08,.48),1.50,115),'control-detail':('control-detail',(0,-3,.92),(0,-.358,.875),.43,0),'drum-detail':('drum-detail',(0,-3,.71),(0,-.10,.510),.59,115)}
def honor_single_sided(sku,path):
 import struct,json
 data=path.read_bytes();n=struct.unpack_from('<I',data,12)[0];gltf=json.loads(data[20:20+n]);name='F17 dark front viewing glass visual estimate';definition=next(m for m in gltf['materials'] if m['name']==name);assert definition.get('doubleSided',False) is False
 material=bpy.data.materials[name];assert material.use_backface_culling
 # Cycles does not apply the glTF single-sided raster cull. Render that same
 # semantic explicitly after reimport; the delivered GLB is never modified.
 nodes=material.node_tree.nodes;links=material.node_tree.links;output=nodes.get('Material Output');surface=output.inputs['Surface'];original=surface.links[0].from_socket
 for link in list(surface.links):links.remove(link)
 geometry=nodes.new('ShaderNodeNewGeometry');transparent=nodes.new('ShaderNodeBsdfTransparent');mix=nodes.new('ShaderNodeMixShader');links.new(geometry.outputs['Backfacing'],mix.inputs[0]);links.new(original,mix.inputs[1]);links.new(transparent.outputs['BSDF'],mix.inputs[2]);links.new(mix.outputs[0],surface)
pipeline.REIMPORT_MATERIAL_HOOK=honor_single_sided
pipeline.REIMPORT_SEMANTICS={'single_sided_front_glass_backface_cull':True,'scope':'Cycles reimport renders explicitly honor the delivered GLB material doubleSided=false; no asset geometry/shader bytes changed','specification':'https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#double-sided'}
if __name__=='__main__':
 args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['export']
 if args[0]=='export':pipeline.export(args[1:] or SKUS)
 elif args[0]=='render':
  for sku in args[1:] or SKUS:pipeline.render(sku)
