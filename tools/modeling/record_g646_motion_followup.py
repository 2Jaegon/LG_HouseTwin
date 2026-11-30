"""Persist the additional official-source review without guessing new geometry."""
from pathlib import Path
import hashlib,json,shutil,re
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/G646GBB341.AKOR';cache=r/'tmp/g646-motion-followup'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text('utf-8'))
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf-8')
support=read(cache/'support-list.json');manual=support['data']['manual'];assert manual['listPage']['totalCount']=='2'
assert all(x['salesModelCd']=='G646GBB341' for x in manual['listData'])
assert sha(cache/'manual.pdf')==sha(m/'references/manual/fXD6ZNaGJ4B1URUz2phiA.pdf')
online=read(cache/'online-recheck.json');assert all(x.get('matches_previous_archive_entry') for x in online)
copies=[('support-list.json','references/manual/support-list-20261130.json'),('online-topics-topic_15.html','references/manual/online/ko-kr/topics/topic_15.html'),('online-topics-topic_46.html','references/manual/online/ko-kr/topics/topic_46.html'),('online-topics-topic_47.html','references/manual/online/ko-kr/topics/topic_47.html'),('catalogue-p50.png','references/installation/catalogue-202611-p50.png'),('catalogue-p51.png','references/installation/catalogue-202611-p51.png')]
for src,dest in copies:shutil.copyfile(cache/src,m/dest)
linked_figures=[]
for src,_ in copies:
 if not src.endswith('.html'):continue
 for relative in re.findall(r'<img[^>]*src="\./(res/fig/[^"]+)',(cache/src).read_text('utf-8')):
  target=m/'references/manual/online/ko-kr'/relative;target.parent.mkdir(parents=True,exist_ok=True)
  shutil.copyfile(r/'tmp/online-manual/ko-kr'/relative,target)
  row={'path':str(target.relative_to(m)).replace('\\','/'),'sha256':sha(target)}
  if row not in linked_figures:linked_figures.append(row)
params={'category':'CT50019441','categoryNm':'냉장고/김치냉장고','subCategory':'CT50109002','subCategoryNm':'상냉장/하냉동','modelCode':'G646GBB341','productCode':'ULSBS','type':'manual','page':1}
facts={
 'review_date':'2026-11-30','sku':'G646GBB341.AKOR','previous_checkpoint':'d6766e42dfad685848a041508da9303626ff01ab',
 'support_listing':{'url':'https://www.lge.co.kr/support/product-manuals?title=driver&mktModelCd=G646GBB341.AKOR','list_endpoint':'https://www.lge.co.kr/support/manuals/searchManualDriverList.lgajax','method':'GET','parameters':params,'response_file':'references/manual/support-list-20261130.json','response_sha256':sha(cache/'support-list.json'),'manual_count':2,'PDF_listing_date':'2026.06.17','online_listing_date':'2026.07.02','result':'Current exact-model listing still links the same PDF and online manual; no separate installation/service-angle document in this list.'},
 'downloaded_sources':read(cache/'downloads.json'),'online_rechecked':online,
 'manual_findings':[{'locator':'PDF p12 / online topic15','result':'Zero Clearance callout points to upper hinge. Soft closing is described. This does not disclose numerical internal linkage or independently establish lower hinge kinematics.'},{'locator':'PDF p26','result':'G1069/H1189 are dimension drawing extents in mm, not angle values.'},{'locator':'PDF p28-29 / online topics46 and47','result':'Freezer height-adjustment pin and locknut are illustrated; maximum3mm is height adjustment, not a door-opening angle. Two variants are shown in a shared manual; neither proves the exact model lower linkage trajectory.'},{'locator':'44 PDF pages / 102 cached online HTML entries; live main and hinge/freezer topics match archive','result':'No independently specified freezer maximum angle or numeric compound-linkage law found.'}],
 'catalogue':{'url':'https://www.lge.co.kr/kr/ebook/2026/november/elec/elec/catImage/664/20261112_elec_catalogue.pdf','sha256':sha(cache/'catalogue.pdf'),'pages':172,'reviewed_model_pages':[50,51],'findings':['p51 names G646GBB341 and specifies auto closing for upper compartment only.','p50 explains inward/zero-protrusion technology and4mm side/9mm top Fit&Max guidance; no freezer maximum or numerical linkage law.','Other-model Q405/X326/Y326 pages are excluded from exact-model angle evidence.'],'full_catalogue_committed':False},
 'generic_stopper_document':{'url':'https://www.lge.co.kr/support/solutions-1435733043343','date_on_page':'2026.05.29','sha256':sha(cache/'stopper.html'),'finding':'Describes lower freezer stopper/closing resistance for generic4-door models. Page explicitly warns content/images may differ by purchased product; not accepted as G646 numeric angle or exact hinge proof.'},
 'installation_result':'G646 guide HTML and its110deg/135mm/442mm/66mm endpoint evidence unchanged. This is a top-plan illustrated pose, not independent proof of freezer stop angle.',
 'decision':{'upper_official_maximum_deg':110,'lower_official_maximum_deg':None,'lower_software_cap_deg':110,'numerical_factory_linkage_verified':False,'motion_path':'Existing G646-only guide-constrained virtual translation+rotation retained','binary_geometry_and_animation_changed':False,'reason':'No new authoritative model-specific numerical angle/path data was found; do not change a model by substituting another SKU or a generic stopper illustration.'},
 'retained_evidence':[{'path':dest,'sha256':sha(m/dest)} for _,dest in copies]+linked_figures,
 'next_required_evidence':['LG G646GBB341-specific freezer stop-angle specification','LG model-specific pivot/link geometry or calibrated motion specification, if manufacturing fidelity is required']}
dump(m/'references/installation/followup-20261130.json',facts)
spec=read(m/'metadata/parts-motion.json');spec['evidence_review']={'file':'references/installation/followup-20261130.json','date':'2026-11-30','exact_support_list_rechecked':True,'guide_pose_does_not_confirm_freezer_stop':True,'lower_official_maximum_deg':None,'numeric_factory_linkage_verified':False};dump(m/'metadata/parts-motion.json',spec)
p=read(r/'docs/modeling/progress.json');x=p['models']['G646GBB341.AKOR'];x['official_motion_followup']={'status':'sources_rechecked_r160_repeat_pending','evidence':'models/lg/refrigerators/G646GBB341.AKOR/references/installation/followup-20261130.json','manual_listing_count':2,'manual_revision_unchanged':True,'no_new_official_freezer_limit_found':True,'binary_changed':False};dump(r/'docs/modeling/progress.json',p)
next_path=r/'docs/modeling/NEXT.md';previous=next_path.read_text('utf-8').split('\n## Additional official-source review')[0]
next_path.write_text(previous+'\n## Additional official-source review\n\nExact support download list (2 entries), live online hinge/freezer topics,\n44-page PDF and November2026 catalogue G646 pages were rechecked. No new\nmodel-specific freezer maximum or internal linkage dimensions were found.\nEvidence: references/installation/followup-20261130.json. Geometry and animation\nremain unchanged. Next: repeat actual-file and r160 UI motion tests, archive\nthe new observation evidence, package and commit/push the QA stage.\n','utf-8')
print('Recorded exact support/manual/catalogue follow-up; physical limits unchanged')
