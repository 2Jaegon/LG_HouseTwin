"""Freeze visually reviewed, per-SKU reconstruction assumptions before source edits."""
from pathlib import Path
import json,hashlib
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/motion-self-collision-20261208/geometry-v4';read=lambda p:json.loads(p.read_text('utf-8-sig'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert not (D/'revision-plan.json').exists(),'Preserve the reviewed revision plan'
intake=read(D/'intake.json');probe=read(D/'candidate-probe.json');rows=[]
for row in intake['models']:
 p=next(p for p in probe['models'] if p['sku']==row['sku']);sources=row['official_sources'];images=sources.get('gallery',sources.get('images',[]));photos=[]
 for image in images:
  name=image.get('path',image.get('file','')).replace('\\','/');file=R/row['model_path']/name
  if file.is_file() and name.endswith('.jpg'):photos.append(dict(file=file.relative_to(R).as_posix(),url=image.get('resolved_url',image.get('url')),sha256=sha(file),review_status='Exact product-page gallery reviewed; empty interior, main/outer door relationship and drawer-mouth geometry checked. Photos are not metrology.'))
 for id,h in p['hinges'].items():
  h.update(revision='remaining14-photo-20261208-v4',category='visualization_reconstruction',physical_path_verified=False,installation_eligible=False,reference_photos=[x['file'] for x in photos],interpolation_status='Smooth display interpolation; neither intermediate manufacturer linkage nor a physical maximum is certified')
  if h['limits']['software_max_deg']!=h['limits']['previous_software_max_deg']:
   h['limits']['basis']='Reviewed exact-model empty full-open photos: ordinary four-door lower leaves visually follow the upper leaf plane; side-by-side reference shows a wider-open inside face. Rounded authored photo pose/preview cap only, not an angular measurement or copied official freezer limit.'
  else:h['limits']['basis']='Existing limit retained; main/outer door control and geometry relationship separately reviewed'
 row.update(hinges=p['hinges'],photos=photos,review_status='Gallery contact sheet and applicable open states visually reviewed; linked video frames reviewed where available',source_geometry_change=False,drawer_dimensions_changed=False,travel_limits_changed=False,official_angles_changed=False,temporary_preview_caps_may_change=True,previous_CAD_sources_retained=True)
 if row['model'].startswith('P606'):row['special_scope']='Exact P606 source nominal 914x1863x709 retained. P616-labelled gallery drawing is NOT used to change P606 dimensions, limits or rail travel; shared-looking photos are qualitative context only. Display advance is defined from this own source primary leaf depth, not a manufacturer translation.'
 if row['model'].startswith('G646'):row['special_scope']='Own G646GBB341 compound display path reviewed independently. Lower 110-degree temporary cap retained; own prior forward endpoint retained. Published plan endpoints are not re-inverted into a new physical hinge.'
 rows.append(row)
plan=dict(revision='remaining14-photo-20261208-v4',models=rows,scope='Continue fourteen own BLEND sources. Preserve closed geometry, all drawer sizes/travel and official angles. Adjust only reviewed visualization reference poses/temporary viewing caps; installation always needs verification.',physical_kinematics_verified=False)
(D/'revision-plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n','utf8')
progress=read(R/'docs/modeling/progress.json');progress['remaining14_motion_revision']=dict(status='WIP references reviewed; source edits and r160 review pending',models=[x['sku']for x in rows],official_unknowns_stay_pending=True,production_deployed=False);(R/'docs/modeling/progress.json').write_text(json.dumps(progress,ensure_ascii=False,indent=2)+'\n','utf8')
(D/'NEXT.md').write_text('# 남은14종 동작 보완\n\n모델별 원본과 공식 사진·연결 영상을 검토했다. revision-plan.json의 시각화 보정과 임시 상한을 원본·GLB에 반영하고 검수한다. 공식 각도/서랍 인출량과 실제 설치는 미확인을 유지한다. G646 냉동110 임시 상한은 유지한다.\n','utf8')
print('REVIEWED_PLAN_FROZEN',len(rows))
