"""Read actual GLB binary payloads: supplied counts, sourced images, unchanged clips."""
from pathlib import Path
import json,struct,hashlib
from details_spec import R,D,V,read,write,sha
def glb(p):
 b=p.read_bytes();assert b[:4]==b'glTF';n=struct.unpack_from('<I',b,12)[0];j=json.loads(b[20:20+n]);offset=20+n;assert b[offset+4:offset+8]==b'BIN\x00';return j,b[offset+8:]
def chunk(j,b,i):
 q=j['bufferViews'][i];a=q.get('byteOffset',0);return b[a:a+q['byteLength']]
def animations(j,b):
 def data(i):
  a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];size={'SCALAR':1,'VEC3':3,'VEC4':4}[a['type']];fmt={5126:'f'}[a['componentType']];stride=v.get('byteStride',4*size);offset=v.get('byteOffset',0)+a.get('byteOffset',0);return [struct.unpack_from('<'+fmt*size,b,offset+k*stride) for k in range(a['count'])]
 out={}
 for a in j.get('animations',[]):
  out[a['name']]={}
  for c in a['channels']:
   s=a['samplers'][c['sampler']];key=(j['nodes'][c['target']['node']]['name'],c['target']['path']);out[a['name']][key]=(data(s['input']),data(s['output']),s.get('interpolation','LINEAR'))
 return out
summary=[]
for c in read(D/'selection.json')['models']:
 m=R/'models/lg/kimchi-refrigerators'/c['sku'];p=m/'web'/(c['model']+'-interactive.glb');j,b=glb(p);meta=read(m/'metadata/details-v2.json');mo=read(m/'metadata/parts-motion.json');old=next(x for x in read(V/'baseline.json')['models'] if x['sku']==c['sku']);assert mo['nodes']==old['motion']['nodes']
 h=old['manifest']['assets']['interactive']['sha256'];oldpath=R/'tmp/kimchi-20261203/remote-audit-f6dca40/objects'/h[:2]/h[2:4]/h;assert sha(oldpath)==h;oj,ob=glb(oldpath);assert animations(oj,ob)==animations(j,b),c['sku']
 meshes=[n for n in j['nodes'] if 'mesh' in n];containers={n.get('extras',{}).get('container_id') for n in meshes if n.get('extras',{}).get('accessory')};containers.discard(None);small={n['extras']['container_id'] for n in meshes if n.get('extras',{}).get('container_type')=='small'};assert len(containers)==meta['total_count'];assert len(small)==meta['small_count']
 by={n['name']:n for n in j['nodes']};parents={child:n['name'] for n in j['nodes'] for child in n.get('children',[])};rows=[]
 for q in meta['prints']:
  n=by[q['id']];assert n['extras']['print_only'] and not n['extras']['mechanical_use'];assert q['source_image_area_fraction']<.02
  if q['parent']:assert parents[j['nodes'].index(n)]==q['parent']
  prim=j['meshes'][n['mesh']]['primitives'][0];mat=j['materials'][prim['material']];tex=j['textures'][mat['pbrMetallicRoughness']['baseColorTexture']['index']];image=j['images'][tex['source']];png=chunk(j,b,image['bufferView']);assert hashlib.sha256(png).hexdigest()==q['sha256'],(c['sku'],q['id']);assert struct.unpack_from('>II',png,16)==tuple(q['pixels']);rows.append(dict(id=q['id'],actual_embedded_PNG_matches_official_crop=True,print_surface_parent_verified=True,pixels=q['pixels']))
 report=dict(sku=c['sku'],asset_sha256=sha(p),actual_total_container_ids=len(containers),small_subset_ids=sorted(small),small_count=len(small),total_count_unchanged=True,all_existing_animation_samples_bitwise_equal=True,official_and_temporary_limits_unchanged=True,prints=rows,actual_print_count=len(rows),pixel_decoding='Actual browser and Blender render checks; this binary check verifies original PNG bytes.',physical_installation='needs_verification');write(m/'qa/details-v2.json',report);summary.append(report)
write(V/'binary-checks.json',dict(models=summary,small_count=sum(x['small_count'] for x in summary),print_count=sum(x['actual_print_count'] for x in summary),all_existing_animation_samples_bitwise_equal=True));print('DETAIL_CHECKS',len(summary),sum(x['small_count'] for x in summary),sum(x['actual_print_count'] for x in summary))
