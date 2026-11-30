"""Inspect actual serialized GLBs; geometric assertions are file checks only."""
from pathlib import Path
import struct,json,math,hashlib
import numpy as np
repo=Path(__file__).resolve().parents[2]; m=repo/'models/lg/refrigerators/G646GBB341.AKOR'
def read(path):
 raw=path.read_bytes(); magic,version,length=struct.unpack_from('<III',raw)
 assert magic==0x46546c67 and version==2 and length==len(raw)
 n,kind=struct.unpack_from('<II',raw,12); doc=json.loads(raw[20:20+n]); return raw,doc
def matrix(node):
 if 'matrix' in node: return np.array(node['matrix']).reshape(4,4).T
 x,y,z,w=node.get('rotation',[0,0,0,1]); r=np.eye(4)
 r[:3,:3]=[[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]
 r[:3,:3]=r[:3,:3]@np.diag(node.get('scale',[1,1,1])); r[:3,3]=node.get('translation',[0,0,0]); return r
def bounds(doc):
 values=[]; nodes=doc['nodes']
 def visit(i,parent):
  node=nodes[i]; world=parent@matrix(node)
  if 'mesh' in node:
   for p in doc['meshes'][node['mesh']]['primitives']:
    a=doc['accessors'][p['attributes']['POSITION']]
    for x in [a['min'][0],a['max'][0]]:
     for y in [a['min'][1],a['max'][1]]:
      for z in [a['min'][2],a['max'][2]]: values.append((world@np.array([x,y,z,1]))[:3])
  for child in node.get('children',[]): visit(child,world)
 for i in doc['scenes'][doc.get('scene',0)]['nodes']: visit(i,np.eye(4))
 a=np.array(values); return a.min(0).tolist(),a.max(0).tolist()
results={}
for p in sorted((m/'web').glob('*.glb')):
 raw,d=read(p); lo,hi=bounds(d)
 names={n.get('name'):i for i,n in enumerate(d['nodes'])}
 animations=[{'name':a.get('name'),'channels':[{'node':d['nodes'][c['target']['node']].get('name'),'path':c['target']['path']} for c in a['channels']]} for a in d.get('animations',[])]
 results[p.name]={'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'node_count':len(d['nodes']),'mesh_count':len(d['meshes']),'material_count':len(d['materials']),'bounds_glb_m':[lo,hi],'size_glb_xyz_mm':[(b-a)*1000 for a,b in zip(lo,hi)],'animations':animations,'extensions':d.get('extensionsUsed',[]),'hierarchy':{key:[d['nodes'][i].get('name') for i in d['nodes'][names[key]].get('children',[])] for key in ['door_upper_left','door_upper_right','door_lower_left','door_lower_right']}}
closed=results['G646GBB341-closed.glb']; dims=closed['size_glb_xyz_mm']; target=[914,1860,709]
closed['axis_errors_mm']=[abs(a-b) for a,b in zip(dims,target)]
closed['dimension_gate_1mm']=all(e<=1 for e in closed['axis_errors_mm'])
assert closed['dimension_gate_1mm'],closed
interactive=results['G646GBB341-interactive.glb']
assert len(interactive['animations'])>=14,interactive['animations']
assert 'KHR_materials_transmission' in interactive['extensions']
results['scope']='Serialized GLB checks. No physical measurement or visual score inferred.'
(m/'qa/glb-inspection.json').write_text(json.dumps(results,indent=2)+'\n','utf-8')
print(json.dumps({'closed_mm':dims,'axis_errors_mm':closed['axis_errors_mm'],'animation_count':len(interactive['animations']),'meshes':interactive['mesh_count']},indent=2))
