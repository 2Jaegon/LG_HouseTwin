"""Freeze exact reference criteria before modifying A202 source geometry."""
from pathlib import Path
import json,re,shutil,hashlib
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/A202S.AKOR';tmp=r/'tmp/a202';p=m/'qa/checklist.json';assert not p.exists()
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
selected=[]
for f in sorted((tmp/'online/ko-kr/topics').glob('topic_*.html')):
 s=f.read_text('utf8');title=re.search(r'name="Topic_Title" content="([^"]+)"',s)[1]
 if not any(k in title for k in ['외부 및 내부','치수','서랍 분리','제어창','아이스 트레이','설치할 때','수평 조절']):continue
 dst=m/'references/manual/online/topics'/f.name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(f,dst)
 assets=[]
 for rel in re.findall(r'<img src="\./([^\"]+)"',s):
  src=tmp/'online/ko-kr'/rel;dest=m/'references/manual/online'/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dest);assets.append({'path':dest.relative_to(m).as_posix(),'sha256':sha(dest)})
 selected.append({'path':dst.relative_to(m).as_posix(),'title':title,'sha256':sha(dst),'review_status':'text_reviewed; diagrams corroborated with PDF9/11/12/15','assets':assets})
q=json.loads((m/'references/sources.json').read_text('utf8'))
for x in q['gallery']:x['review_status']='visually_reviewed'
q.update(reference_content_review_complete=True,manual_pdf={'support_registered':'2023-09-12','part_no':'MFL69140222','revision':'Rev06_09082023','pages':28,'visually_reviewed_pages':[1,9,11,12,15],'text_reviewed_pages':[9,10,11,12,13,15,16],'official_whd_mm':[600,1383,629],'manual15_envelope_table':{'D':30,'E':599,'F':1160,'G':1025},'numeric_max_angle_supplied':False},online_manual={'support_registered':'2024-04-18','part_no':'MFL69140222','revision':'06','selected_topics':selected,'full_archive_hash':'2f08b5a0268e7b18d41de7ec744d9526caac3273c2924489eb34f6871d4c85b6'},search_findings=['Exact A202S support links both PDF and HTML/ZIP','No numeric maximum opening angle or runner stroke found in exact product spec, PDF or online topics','PDF15 nominal10cm wall gap differs from generic troubleshooting5cm; retain source scope, no installation certification','Manual F/G are open/swept envelopes, not directly angle or rail stroke']);dump(m/'references/sources.json',q)
closed=[['600x1383x629 official whole envelope, rear30/E599 distinction','Single full-height panel and fixed control/header proportions','Top pocket handle silhouette and recessed depth','Side case, rear projections and feet/base'],['One right-hinged main door; no false split or external drawers','True recessed top grip with lower/upper lips','Fixed black upper control strip and grey surround','Door perimeter, hinge ends and lower trim'],['Defrost/fast-freeze/temperature controls and digital display','Small control labels and product markings','Door seal and top/bottom return structure','Separate smooth pure-silver door and grey case'],['Metallic silver appearance, changing reflections','Matte case/grip/gasket separation','Control glass/plastic material separation','Unbaked lighting and detail readability']]
opened=[['Six transparent freezer drawers plus one ice-storage tier','Correct drawer level heights and deepest bottom compartment','Separate upper opaque ice compartment and ice tray','Hollow white liner, shelf/support planes and rear cavity'],['Pocketed/scooped clear drawer fronts and rounded rims','Drawer floors, backs, sides and internal capacity','Door white liner, five relief bands and perimeter gasket','Molded liner texture, drawer guides and latch detail'],['Correct right-hinge direction, bounded range and provisional stop labeled','Seven independent bounded linear drawer pulls','Intermediate/combined states and root placement preserved','Door-clearance guards/auto retract; unconfirmed travel labeled'],['Clear drawer walls distinguished from white ice and liner','Silver outside/white inside and dark seams','Control, ice tray and tiny printing details','Actual exported-GLB reimport renders and real r160 interaction review']]
items=[]
for state,groups,weights in [('closed',closed,[25,30,20,25]),('open',opened,[40,25,20,15])]:
 for g,(criteria,w) in enumerate(zip(groups,weights),1):
  for j,c in enumerate(criteria,1):items.append({'id':f'{state}.{g}.{j}','state':state,'weight':w/4,'criterion':c,'source_photos':['references/gallery/'+x for x in (['01_medium01.jpg','02_medium02.jpg','07_a202s.akor_2p.jpg'] if state=='closed' else ['03_medium03.jpg','05_medium05.jpg'])],'fulfillment':None,'evidence':'Not reviewed on modified file yet'})
dump(p,{'frozen_before_revision':'2026-12-01','items':items,'scores':{'closed':None,'open':None},'target_each':90,'physical_accuracy_percent':None,'hard_gates':{k:False for k in ['exact_sku','dimensions_1mm','editable_source_reopen','CAD_Blend_GLb_shared_bounds','correct_motion_types','actual_r160_viewer','closed_visual90','open_visual90']},'status':'WIP reference intake, no revised-model approval'})
dump(m/'qa/revision-scope.json',{'baseline_CAD_bodies':12,'baseline_CAD_history':85,'baseline_BLENDER_meshes':20,'baseline_actions':0,'defects':['Solid case and solid seal obstruct opening','No internal drawers/ice compartment/liner','No parent hierarchy or bounded motion','Fine control markings and silver finish need refinement'],'retain':['Original12 parametric CAD components and85-feature history','Original20 BLEND meshes including8 existing BLEND-only exterior details; mirror these into CAD'],'planned_software_limits':{'door_deg':135,'regular_drawer_mm':275,'bottom_drawer_mm':245,'ice_mm':220,'minimum_door_deg':100},'official_max_angle_or_strokes':None,'photo_comparison_pose_deg':125,'factory_hinge_verified':False})
prog=json.loads((r/'docs/modeling/progress.json').read_text('utf8'));prog['updated']='2026-12-01';prog['active_model']='A202S.AKOR';prog['models']['A202S.AKOR']={'status':'reference_review_and_original_inspection_WIP','complete':False,'delivery_complete':False,'active_work':True,'closed_score':None,'open_score':None,'physical_accuracy_percent':None,'baseline_revision':'continuation-b77-series02','dimensions_mm':[600,1383,629],'remaining':['Modify actual closed original, including CAD parity for legacy BLEND exterior details','Add hollow liner, six transparent drawers and opaque ice-storage tier','Bounded right door/seven drawer animation and SDK','Actual exported GLB renders, fixed rubric, r160 interaction review and developer package'],'next_resume':'Continue all WIP in this request; provisional door135 and all strokes remain clearly temporary. Browser bridge unavailable at intake, retry at final verification.','lineage':(m/'metadata/lineage.json').relative_to(r).as_posix()};dump(r/'docs/modeling/progress.json',prog)
(r/'docs/modeling/NEXT.md').write_text('''# Active A202S.AKOR — reference/original review saved

Next untouched inventory entry after the three priority representatives. A202S is
a200L upright freezer registered in the refrigerator category, not a kimchi model.
Actual b77 F3D/STEP/BLEND/GLB preserved with hashes.12 CAD bodies/85 history items;
20 BLEND meshes and no actions. Original case and seal are solid, interior absent.
Exact official product/PDF15 and dimension gallery agree600x1383x629mm.
Manual D30/E599/F1160/G1025 are envelope lengths, not a confirmed maximum angle.
Six transparent drawer tiers plus opaque upper ice-storage tier; right main hinge.
Freeze32 criteria before editing; source photos and weights are in qa/checklist.json.
Continue actual closed correction, interior/motion, final detail/materials and QA
in this same request. Door135, photo pose125, ordinary drawers275/bottom245/ice220mm
are provisional reconstruction limits, not manufacturer values. No Fit&Max copied path.
Computer-use bridge failed at intake; retry actual r160 UI gate at final review and
never replace it with the programmatic checks. P606 pending UI record is preserved.
G646/M876 accepted handoffs are parked. No web deployment authorized/performed.
''','utf8')
print(json.dumps({'sku':'A202S.AKOR','frozen_criteria':len(items),'selected_online_topics':len(selected),'dimensions':[600,1383,629]}))
