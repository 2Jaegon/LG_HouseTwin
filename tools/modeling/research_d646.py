"""D646-specific reference review and frozen criteria before revision."""
from pathlib import Path
import json,hashlib,re,shutil
R=Path(__file__).resolve().parents[2];M=R/'models/lg/refrigerators/D646GBB041.CKOR'
PRODUCT='https://www.lge.co.kr/product/refrigerators/d646gbb041'
GUIDE='https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide'
MANUAL='https://gscs-b2c.lge.com/open/downloadFile?fileId=NtQkkNBZjwkXSoAkcmC0w'
def dump(p,q):p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
src=R/'tmp/priority-20261202/D646GBB041/online/ko-kr'
selected=[]
for n in [14,15,25,27,28,30,32,33,42,43]:
 p=src/'topics'/f'topic_{n}.html'
 if not p.exists():continue
 rel=p.relative_to(src);dest=M/'references/manual/online'/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest)
 assets=[]
 for url in re.findall(r'(?:src|href)="([^"]+\.(?:svg|png|jpg))"',p.read_text('utf8')):
  a=(src/url[2:] if url.startswith('./res/') else p.parent/url).resolve()
  if a.is_relative_to(src.resolve()) and a.exists():
   out=M/'references/manual/online'/a.relative_to(src.resolve());out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(a,out);assets.append(dict(path=out.relative_to(M).as_posix(),sha256=sha(out)))
 dest.write_text(dest.read_text('utf8').replace('src="./res/','src="../res/'),'utf8')
 selected.append(dict(path=dest.relative_to(M).as_posix(),original_sha256=sha(p),sha256=sha(dest),assets=assets))
sources=json.loads((M/'references/sources.json').read_text('utf8'))
for x in sources['gallery']:x['review_status']='visually_reviewed_exact_gallery; layout/food separated'
sources.update(review_complete=True,manual_revision='MFL05869105 Rev00_082526',
 reviewed_pdf_pages=[12,13,14,24,25,26,27,28,33,34],online_selected=selected,
 installation_guide=[dict(url='https://static.lge.co.kr/kr/story/setup-guide/images/refrigerator-index/refrigerator/'+p.name,path=p.relative_to(M).as_posix(),sha256=sha(p),review_status='visually_reviewed') for p in sorted((M/'references/installation').glob('*.png'))],
 optional_features_excluded=['KnockOn','MagicSpace','water connection','automatic ice maker'],
 support_page_live_browse_status='web parser unavailable; exact support linkage retained in intake-reference-index and baseline metadata',
 engineering_motion_proof_found=False)
dump(M/'references/sources.json',sources)
official=lambda value,file,locator,url=PRODUCT:dict(value=value,category='official_spec',source=dict(url=url,file=file,locator=locator))
ledger=dict(sku='D646GBB041.CKOR',reviewed='2026-12-02',categories=['official_spec','measured','related_model_reference','visualization_estimate'],measured=[],
 official_spec=dict(
  nominal_whd_mm=official([914,1860,709],'references/official-product.json','크기'),
  excluding_rear_handle_whd_mm=official([914,1860,698],'references/official-product.json','후면핸들 미포함'),
  door_face_width_mm=official(911,'references/gallery/12_d646gbb041.akor_2p.jpg','도어부 너비'),
  installation_type=official('Fit & Max','references/official-product.json','설치타입; not built-in-only, not T876 freestanding path'),
  front_configuration=official('2 upper hinged doors + middle and lower sliding drawers','references/gallery/06_medium06.jpg','exact gallery03/04/05/06; PDF13/27'),
  upper_max_deg=official(110,'references/official-product.json','문열림 각도: 냉장칸 기준'),
  glass_beige=official(True,'references/official-product.json','글라스 / 오브제컬렉션 베이지'),
  features=official(dict(MagicSpace=False,KnockOn=False,automatic_icemaker=False,water_connection=False,one_stage_fold_shelf=True),'references/official-product.json','해당 모델 스펙'),
  upper_to_middle_gap_mm=official(47,'references/installation/D646_01.png','도어 사이47; fresh guide differs from legacy42',GUIDE),
  middle_to_lower_gap_mm=official(42,'references/installation/D646_01.png','도어 사이42',GUIDE),
  middle_front_top_mm=official(863,'references/installation/D646_01.png','바닥 기준863',GUIDE),
  guide_door_thickness_mm=official(66,'references/installation/D646_03.png','도어 두께66; diagram reference, not measured hardware',GUIDE)),
 official_guide_annotations=dict(source='references/installation/D646_03.png',url=GUIDE,
  angle_deg=110,side_distance_mm=135,front_extent_mm=442,
  use='Interpret only with illustrated datum and cabinet geometry; not a general side-gap rule or complete swept volume'),
 drawer_annotation=dict(source='references/installation/D646_04.png',url=GUIDE,value_mm=400,
  category='official_spec',scope='Illustrated drawer extension between guide lines; not proven runner travel or required person space',
  used_as_animation_travel=False),
 installation_profiles=dict(
  manual_general=dict(source='references/manual/NtQkkNBZjwkXSoAkcmC0w.pdf',url=MANUAL,page=33,rear_gap_mm=25,top_mm=15,top_condition='illuminance sensor applicable models; applicability unconfirmed here'),
  fit_max_single=dict(source='references/installation/D646_01.png',url=GUIDE,required_niche_whd_mm=[919,1869,700],door_face_width_mm=911,side_from_door_face_mm=4,top_mm=9,rear_from_698_reference_mm=2,
   conditions=['Exact single-installation guide profile and datums confirmed','Rear carry handles removed for700mm niche per exact dimension image footnote','FM-KIT1 required for minimum-gap single installation','Floor level/cabinet tolerance verified'],
   do_not_add_general_25mm_to_guide_depth=True)),
 visualization_estimate=dict(hinge_axis='inherited proxy pin position, not manufacturer axis',
  hinge_translation_law='Inward/forward curve authored for visible motion, not reverse fitted to135/442 or manual G/H',
  hidden_linkage='not numerically verified',drawer_travel='set separately in parts-motion; never promote400mm annotation to actual runner travel',
  RGB_roughness_transparency='photo reconstruction, not colorimeter values',all_internal_dimensions='photo estimates unless individually listed official'),
 engineering_gaps=['D646GBB041.CKOR actual upper hinge plan and full trajectory','Door/handle maximum projection and full swept volume','Actual middle/lower runner travel and nested tray limits'],
 installation_sweep=dict(status='needs_verification',label='확인 필요',use_animation_for_verdict=False,
  model_specific_continuous_sweep_verified=False),related_model_reference=[],
 no_other_model_rule_transfer=True)
dump(M/'metadata/evidence-ledger.json',ledger)
groups={
 'closed':[(25,['914mm width','1860mm height','709mm total versus698mm excluding rear handles','Correct slim Fit & Max silhouette']),
 (30,['Two upper faces and two full-width drawer faces','47/42mm gap and863mm middle top per own guide','Pocket recesses and shaped black grips','Feet/bottom edge and rear carry handles']),
 (20,['Thin underpainted glass face and frame','Dark top cover/side housing','No MagicSpace/KnockOn/dispenser additions','Side/rear depth datum consistency']),
 (25,['Beige glass photo tone','Glass smooth coat versus rough dark case','Dark grip/gasket contrast','Metal rail/hinge finish separation'])],
 'open':[(40,['Three glass shelf levels including one-stage folding section','Two produce and two fresh-custom drawers','Middle drawer open basket with left divider','Lower main basket plus sliding upper tray/containers']),
 (25,['White molded door liners','Three transparent baskets on each upper door','Continuous black gaskets/trim','Folding cold-air mullion on left door']),
 (20,['Upper door official0..110 degrees','Exactly2 rotation doors plus2 translation main drawers','Attached liners/baskets/handles move with correct parent','Independent controls and stow/reset behavior']),
 (15,['Glass shelf and smoky transparent bin distinction','White open baskets and visible slides','Top light/display and UV filter/back rack','Fine molded shapes/graphics compared with exact photos'])]}
criteria=[]
for state,gs in groups.items():
 for gi,(weight,names) in enumerate(gs):
  for i,name in enumerate(names):criteria.append(dict(id=f'{state}_{gi+1}_{i+1}',state=state,criterion=name,weight=weight/4,
   source=['references/gallery/'+p for p in (['01_medium01.jpg','02_medium02.jpg','11_medium11.jpg','12_d646gbb041.akor_2p.jpg'] if state=='closed' else ['03_medium03.jpg','04_medium04.jpg','05_medium05.jpg','06_medium06.jpg'])],
   additional_source='references/installation/D646_01.png' if '47/42' in name else 'references/manual/NtQkkNBZjwkXSoAkcmC0w.pdf',score=None))
dump(M/'qa/frozen-criteria.json',dict(sku=ledger['sku'],frozen_before_revision=True,criteria=criteria,physical_accuracy_percent=None,
 scoring='manual reference review: fulfilled1, partial0.5, missing/unreviewed0; each state denominator100'))
dump(M/'qa/source-review.json',dict(sku=ledger['sku'],baseline=dict(CAD_bodies=28,CAD_history=130,Blender_meshes=28,Blender_actions=0),
 defects=['Closed draft has solid case and no working doors/drawers','Legacy lower hinge-looking solids must become drawer rail detail','Upper/middle split uses legacy42mm rather than current guide47mm','No shelf/basket/liner/open tray reconstruction'],
 reviewed_gallery=13,manufacturer_axis_or_measured_motion_found=False,
 sources='references/sources.json',exact_SKU_drawing_status='Official installation endpoint diagrams found; numerical compound-hinge law/full measured path unavailable'))
print('D646_RESEARCH_SAVED',len(criteria),len(selected))
