"""Actual evaluated source-mesh surface crossings, independent of the controller.
This is a reconstruction QA gate, not certified hardware/installation clearance.
"""
from pathlib import Path
import bpy,json,math,hashlib
from mathutils import Vector
from mathutils.bvhtree import BVHTree
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/P606GBB092.CKOR';spec=json.loads((m/'metadata/parts-motion.json').read_text('utf8'));p=m/'source/v2/P606GBB092-v2.blend';bpy.ops.wm.open_mainfile(filepath=str(p))
def bvh(o):
 e=o.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=e.to_mesh();v=[e.matrix_world@a.co for a in mesh.vertices];faces=[list(a.vertices) for a in mesh.polygons];t=BVHTree.FromPolygons(v,faces);e.to_mesh_clear();return t
fixed_ids=['Body','upper_left_wall','upper_right_wall','upper_filter_cover','shelf_1_full_glass','shelf_0_back_glass','upper_floor']
fixed={id:bvh(bpy.data.objects[id]) for id in fixed_ids};rows=[];problems=[]
for deg in [0,27.5,55,82.5,110]:
 for id,d in spec['hinges'].items():
  f=deg/110;s=math.sin(math.pi*f);o=bpy.data.objects[id];o.rotation_euler.z=math.radians(d['sign']*deg);o.location=Vector(d['pivot_mm'])*.001+Vector((-d['sign']*d['inboard_peak_mm']*s,-d['forward_peak_mm']*s,0))*.001
 bpy.context.view_layer.update()
 for side in ['left','right']:
  names=['UpperDoor_-1','left_ice_housing','door_upper_left_liner'] if side=='left' else ['UpperDoor_1','door_upper_right_liner','basket_right_1_front','basket_right_2_front','basket_right_3_front']
  for name in names:
   t=bvh(bpy.data.objects[name]);hits=[id for id,b in fixed.items() if t.overlap(b)]
   if hits:problems.append({'deg':deg,'moving':name,'fixed':hits})
 rows.append({'upper_degrees':deg,'checked_moving_parts':8,'checked_fixed_parts':len(fixed)})
q={'passed':not problems,'source_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'samples':rows,'surface_crossings':problems,'scope':'Selected visible moving parts vs fixed case/liners/shelves; not full hardware, gasket compression or site installation certification'};(m/'qa/clearance-review.json').write_text(json.dumps(q,indent=2)+'\n','utf8');print(json.dumps(q));assert not problems,problems
