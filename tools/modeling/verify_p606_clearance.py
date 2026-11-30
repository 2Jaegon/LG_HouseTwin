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
  f=deg/110;s=math.sin(math.pi*f);o=bpy.data.objects[id];o.rotation_euler.z=math.radians(d['sign']*deg);o.location=Vector(d['pivot_mm'])*.001+Vector((-d['sign']*(d['inboard_peak_mm']*s+d['inboard_endpoint_mm']*f),-d['forward_peak_mm']*s,0))*.001
 bpy.context.view_layer.update()
 for side in ['left','right']:
  names=['UpperDoor_-1','left_ice_housing','door_upper_left_liner'] if side=='left' else ['UpperDoor_1','door_upper_right_liner','basket_right_1_front','basket_right_2_front','basket_right_3_front']
  for name in names:
   t=bvh(bpy.data.objects[name]);hits=[id for id,b in fixed.items() if t.overlap(b)]
   if hits:problems.append({'deg':deg,'moving':name,'fixed':hits})
 rows.append({'upper_degrees':deg,'checked_moving_parts':8,'checked_fixed_parts':len(fixed)})
drawer_rows=[]
for f,additional in [(0,0),(.5,0),(.8,1),(1,0),(1,1)]:
 bpy.data.objects['drawer_freezer'].location.y=-.398*f;bpy.data.objects['tray_freezer_upper'].location.y=.208*f-.170*additional;bpy.context.view_layer.update()
 tray_names=['freezer_upper_tray_front','freezer_upper_tray_floor','freezer_upper_tray_left','freezer_upper_tray_right','freezer_upper_tray_back']
 pocket_names=[f'freezer_front_quick_{side}_{edge}' for side in ['left','right'] for edge in ['front','back','left','right','floor']]
 for name in tray_names+pocket_names:
  t=bvh(bpy.data.objects[name])
  if t.overlap(fixed['Body']):problems.append({'freezer_fraction':f,'additional_tray':additional,'moving':name,'fixed':['Body']})
 for name in tray_names:
  t=bvh(bpy.data.objects[name]);hits=[x for x in pocket_names if t.overlap(bvh(bpy.data.objects[x]))]
  if hits:problems.append({'freezer_fraction':f,'additional_tray':additional,'tray':name,'quick_pockets':hits})
 drawer_rows.append({'freezer_fraction':f,'additional_tray':additional,'checked_tray_walls':5,'checked_pocket_walls':10})
q={'passed':not problems,'source_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'samples':rows,'drawer_samples':drawer_rows,'surface_crossings':problems,'scope':'Selected evaluated moving surfaces vs fixed case/liners/shelves and upper freezer tray vs front pockets; not full hardware, gasket compression or site installation certification'};(m/'qa/clearance-review.json').write_text(json.dumps(q,indent=2)+'\n','utf8');print(json.dumps(q));assert not problems,problems
