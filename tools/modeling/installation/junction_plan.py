"""Freeze a photo-guided, explicitly provisional junction correction plan."""
from pathlib import Path
import json,hashlib
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/motion-self-collision-20261208/junction-v5-20261209'
read=lambda p:json.loads(p.read_text('utf-8-sig'));write=lambda p,v:p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
plan=read(D/'intake.json');plan.update(revision='photo-junctions-20261209-v5',numeric_status='visualization estimates derived from existing source apertures; not manufacturer dimensions',official_limits_changed=False,installation_eligible=False)
for row in plan['models']:
 c=row['registry'];model=c['model'];m=R/c['model_path'];mo=read(m/'metadata/parts-motion.json');ops=[]
 if model=='G646GBB341':
  for id in ['door_upper_left_liner','door_upper_right_liner_bottom','door_upper_right_liner_left','door_upper_right_liner_right','door_upper_right_liner_top']:
   ops.append(dict(mode='clip_box_xy',names=[id],bounds_mm=[-413,413,886,1807]))
  ops.extend([dict(mode='clip_box_xy',names=['door_lower_left_liner'],bounds_mm=[-413,-21,66,799]),dict(mode='clip_box_xy',names=['door_lower_right_liner'],bounds_mm=[21,413,66,799])])
  photos=['05_medium05.jpg','04_medium04.jpg','03_medium03.jpg'];finding='Inset white liner ends sit inside dark sealing perimeter; lower liners have a shorter recessed inner field. Correct oversized inherited plates; preserve door leaf, baskets and source hinge path.'
 elif model=='M876GBB582':
  for side,sign in [('left',-1),('right',1)]:
   ids=[p['id']for p in mo['parts']if p['id'].startswith('door_lower_'+side+'_liner')]
   ops.append(dict(mode='map_box_xy',names=ids,from_mm=[-434,-24,44,796]if sign<0 else[24,434,44,796],to_mm=[-413,-24,63,790]if sign<0 else[24,413,63,790]))
   ids=['door_upper_'+side+'_white_portal_'+x for x in ['bottom','left','right','top']]
   ops.append(dict(mode='taper_x',names=ids,from_x_mm=[-441,-18]if sign<0 else[18,441],to_x_mm=[-412,-18]if sign<0 else[18,412],rear_front_z_mm=[345,428]))
  ops.append(dict(mode='map_box_xy',names=['magic_left_inner_return_'+str(i)for i in range(4)],from_mm=[-431,-28,898,1771],to_mm=[-413,-28,898,1771]))
  row['reference_pose_updates']={id:dict(virtual_origin_offset_glb_mm=[h['sign']*458-h['closed_position_glb_m'][0]*1000,0,350-h['closed_position_glb_m'][2]*1000],method='Source BodyCase outer side457mm/front349mm plus1mm software visual separation; provisional virtual rotation reference, not measured hinge geometry',physical_path_verified=False,installation_eligible=False)for id,h in mo['hinges'].items()if h.get('reference_pose')}
  photos=['09_medium09.jpg','11_medium11.jpg','13_medium13.jpg','05_medium05.jpg'];finding='Retain open MagicSpace portal outer contour and taper its rear return into the source aperture. Fit lower liner fields inside the source aperture; keep actual frame meshes. Existing virtual reference was inside the outside casing edge.'
 else:
  ops=[dict(mode='group_y_top',root=mo['mullion']['node'],new_top_mm=1808)]
  photos=['03_medium03.jpg','06_medium06.jpg'];finding='Central folding mullion terminates below the refrigerator opening head. Existing plate extends into the source header. Shorten only its upper end region; preserve door and drawer mechanisms.'
 row.update(operations=ops,photo_findings=finding,reference_photos=[dict(path=(m/'references/gallery'/p).relative_to(R).as_posix(),sha256=hashlib.sha256((m/'references/gallery'/p).read_bytes()).hexdigest(),url='https://www.lge.co.kr/product/refrigerators/'+model.lower())for p in photos])
assert not (D/'revision-plan.json').exists();write(D/'revision-plan.json',plan)
print('JUNCTION_PLAN_FROZEN',len(plan['models']))
