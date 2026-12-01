"""Freeze B053S14-specific review before source edits; retain manual conflicts."""
from pathlib import Path
import json,hashlib,re,shutil
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/B053S14.AKOR';tmp=r/'tmp/b053'
def dump(p,q):p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert not (m/'qa/checklist.json').exists()
selected=[]
for name in ['topic_10.html','topic_11.html','topic_14.html','topic_15.html','topic_16.html','topic_21.html','topic_22.html','topic_24.html']:
 p=tmp/'online/ko-kr/topics'/name;s=p.read_text('utf8');dst=m/'references/manual/online/topics'/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dst);assets=[]
 for rel in re.findall(r'<img src="\./([^\"]+)"',s):
  src=tmp/'online/ko-kr'/rel;out=m/'references/manual/online'/rel;out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,out);assets.append(dict(path=out.relative_to(m).as_posix(),sha256=sha(out)))
 selected.append(dict(path=dst.relative_to(m).as_posix(),sha256=sha(dst),title=re.search(r'name="Topic_Title" content="([^\"]+)"',s)[1],review_status='text/diagrams reviewed with PDF9/10/12/13/15 and exact gallery06/07',assets=assets))
q=json.loads((m/'references/sources.json').read_text('utf8'))
for x in q['gallery']:x['review_status']='visually_reviewed'
q.update(reference_content_review_complete=True,manuals={'part_no':'MFL69140220','older_pdf':'3Ppb5rFuU8tyT5Cj1nLdoQ.pdf Rev04_080422','newer_pdf':'MZtKFUFDpyYUOg55iw.pdf Rev06_240623','support_registered':'2024-11-04','pages_visually_reviewed':[1,9,10,11,15],'exact_model_type':'Type1:443x501x450, not taller Type2','type1_newer_dimensions_mm':{'A':443,'B':501,'C':450,'D':395,'E':405,'F':450,'G':850,'H':850},'conflict':'Older PDF/online E450 differs from newer Rev06 E405; use newer E405 for case+rear body depth, keep nominal total450. G/H opening envelopes not official degrees.'},selected_online_topics=selected,findings=['All8 gallery photos reviewed;00/01 are room scenes,06 empty open,07 stocked open.','Dimension image B051 filename is shared; visible443x501x450 corroborated by exact model product spec and newer manual type1.','43L refrigerator only; open cooling/ice area is not a separate freezer door.','One plastic shelf/drip tray, upper ice tray and right thermostat, integrated upper egg pocket and lower large bottle basket. No lower sliding drawer visible in exact photo.','Official maximum angle/hidden hinge axis not found;130deg software cap and110deg comparison pose are provisional.','Freestanding ordinary hinge; no Fit&Max or built-in compound hinge law copied.'])
dump(m/'references/sources.json',q)
closed=[['443x501x450 nominal envelope, floor anchor, newer body D395/E405','Compact continuous single panel proportions','Right-hand top pocket grip, not generic full-width dark stripe','Case/top/rear return and four feet'],['One full-height right-hinged outer door','Real recessed top pocket with lip and side walls','Top-right hinge cover and lower trim silhouette','Perimeter seam, seal and front panel edge'],['Small upper LG marking','Pocket/hinge fine profiles','Door perimeter and lower base details','Stable individual retained source parts'],['Pure metallic silver face','Dark grey case/trim separated from silver','Dark rubber/feet and white liner separation','Dynamic reflections and readable edges without baked lighting']]
opened=[['One correct plastic shelf at middle, no invented lower drawer','Open top cooling/ice area with tray, no false freezer flap','Right thermostat housing and dial','Stepped white liner/rear lower ribs/floor'],['Integrated upper multipurpose/egg pocket','Large lower bottle basket floor/front/sides','Door inner molded surround and perimeter gasket','Shelf/rack/drip tray profiles and raised edges'],['Right-hinge outward direction and bounded temporary stop','Door liner/baskets follow door independently from fixed shelf','Photo comparison/intermediate/repeated close and reset','Root yaw/placement and independent instances preserved'],['White plastics versus upper metallic cooling surface','Plastic shelf/ice tray/egg tray and dark dial markings','Small profile/rib/radius and printing fidelity','Actual exported GLB renders plus actual r160 UI review']]
items=[]
for state,groups,weights in [('closed',closed,[25,30,20,25]),('open',opened,[40,25,20,15])]:
 for g,(group,w) in enumerate(zip(groups,weights),1):
  for j,c in enumerate(group,1):items.append(dict(id=f'{state}.{g}.{j}',state=state,weight=w/4,criterion=c,source_photos=['references/gallery/'+f for f in (['02_medium01.jpg','03_medium02.jpg','04_medium03.jpg','08_B051S15.akor_2p.jpg'] if state=='closed' else ['06_medium05.jpg','07_medium06.jpg'])],fulfillment=None,evidence='Not reviewed on revised exported file yet'))
dump(m/'qa/checklist.json',dict(frozen_before_revision='2026-12-01',items=items,scores={'closed':None,'open':None},target_each=90,physical_accuracy_percent=None,hard_gates={k:False for k in ['exact_sku','dimensions_1mm','editable_source_reopen','CAD_Blend_GLB_shared_bounds','correct_motion_types','actual_r160_viewer','closed_visual90','open_visual90']},status='WIP originals/reference review only'))
dump(m/'qa/revision-scope.json',dict(original_CAD_bodies=12,original_CAD_history=53,original_BLEND_meshes=12,original_actions=0,retain='all12 original parts/history; reshape body depth and top grip to exact SKU evidence',planned_door_cap_deg=130,photo_comparison_pose_deg=110,official_max_angle_deg=None,hidden_axis='photo reconstruction, not manufacturer linkage',ordinary_drawers=0))
p=json.loads((r/'docs/modeling/progress.json').read_text('utf8'));p.update(updated='2026-12-01',active_model='B053S14.AKOR');p['models']['B053S14.AKOR']=dict(status='references_and_original_inspection_WIP',active_work=True,complete=False,delivery_complete=False,closed_score=None,open_score=None,physical_accuracy_percent=None,dimensions_mm=[443,501,450],remaining=['Modify actual closed originals and hollow body/seal','Add exact type1 shelf/cooling tray/thermostat and door pockets','Actual source/GLB checks, frozen reference review, r160 UI and developer package'],next_resume='Finish visible WIP and packaging in same request; door130/photo110 remain temporary');dump(r/'docs/modeling/progress.json',p)
(r/'docs/modeling/NEXT.md').write_text('''# Active B053S14.AKOR — reference/original review frozen

12 original CAD/BLEND parts,53 CAD history items,0 actions. Preserve inputs.
Type1 exact443x501x450mm,43L refrigerator. Newer Rev06 D395/E405, older online
E450 conflict retained; total450 independently corroborated by exact product.
Own8 gallery+shared filename dimension reviewed. One plastic shelf/drip tray,
top open cooling/ice area and right thermostat; upper egg pocket and lower
bottle basket follow main door. No separate freezer door or lower drawer.
Continue actual closed edits, hollow interior and independent door, all visible
detail/material WIP, own GLB/source/r160 checks and developer package this request.
32 photo criteria frozen.130deg stop/110deg photo pose are temporary; no factory
compound hinge/built-in assumption. Prior models' pending UI gates preserved.
Also aggregate all current individual handoff ZIPs after this model package.
''','utf8')
print('B05332 criteria frozen; manual conflict scoped')
