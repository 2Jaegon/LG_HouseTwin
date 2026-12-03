"""Targeted official manual/installation evidence; never infer a physical linkage from endpoints."""
from intake import *
import shutil,subprocess
PAGES={'aa4a11aa4aa1':35,'20d0047b8134':28,'594b38d6cedf':26,'6ddbd739d10e':29,'95e0cb8cc109':25,'4845aa3c3161':27,'26ccaf14872f':17,'e24e01f60c57':19}
GUIDE='https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide'
def main():
 cached={};manuals=[]
 for c in read(D/'selection.json')['models']:
  m=R/'models/lg/kimchi-refrigerators'/c['sku'];s=read(m/'references/sources.json');doc=s['documents'][0];digest=doc['sha256'];key=digest[:12];page=PAGES[key];p=m/doc['path'];out=m/'qa/manual-installation-page'
  if key not in cached:
   subprocess.run(['pdftoppm','-f',str(page),'-l',str(page),'-singlefile','-scale-to','1200','-png',str(p),str(out)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);cached[key]=out.with_suffix('.png')
  else:shutil.copyfile(cached[key],out.with_suffix('.png'))
  doc.update(review_status='Targeted installation page rendered and text excerpt checked; full manual not completely reviewed',reviewed_installation_page=page,local_render='qa/manual-installation-page.png')
  sources=dict(url=doc['url'],file=doc['path'],page=page,sha256=digest,linked_from_exact_support=True)
  profiles=[dict(id='manual_general',source=sources,official_wall_clearance_mm=100 if key not in ['aa4a11aa4aa1','20d0047b8134'] else None,official_rear_clearance_mm=25 if key in ['aa4a11aa4aa1','20d0047b8134'] else None,ceiling_wall_instruction='ceiling and wall minimum100mm' if not ('뚜껑' in c['product_type']) and key not in ['aa4a11aa4aa1','20d0047b8134'] else 'wall minimum100mm' if '뚜껑' in c['product_type'] else None,sensor_top_gap_mm=15 if key in ['aa4a11aa4aa1','20d0047b8134'] else 25 if '뚜껑' not in c['product_type'] else None,sensor_top_condition='only applicable sensor models; applicability not established; not an automatic substitute for general ceiling condition',datum_mapping_verified=False)]
  guide=[]
  if c['installation_type']=='fit_max':
   family=c['model'][:4]
   for i in range(1,5):
    u='https://static.lge.co.kr/kr/story/setup-guide/images/refrigerator-index/refrigerator/'+family+f'_0{i}.png';cache=T/(family+f'_0{i}.png')
    if not cache.exists():get(u,cache)
    target=m/'references/installation'/cache.name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(cache,target);guide.append(dict(url=u,page_url=GUIDE,path=target.relative_to(m).as_posix(),sha256=sha(target),review_status='downloaded_visual_review_pending'))
   opening=[705,1869,700] if family=='Z386' else [843,1875,700]
   profiles.append(dict(id='fitmax_single',source=dict(url=GUIDE,drawings=[x['path'] for x in guide]),opening_whd_mm=opening,recommended_depth_mm=720 if family=='Z386' else None,side_clearance_mm=4,top_clearance_mm=9 if family=='Z386' else 15,profile_family_year=2026 if family=='Z386' else 2025,kit='FM-KIT1' if family=='Z386' else 'OC-KIT6',conditions=['Exact illustrated installation profile, finish planes and SKU applicability confirmed','Applicable single installation kit and furniture conditions confirmed','Guide excludes some protrusions; manufacturer-to-reconstruction datum correspondence not yet verified','Pair/triple installation needs a separate corresponding kit/profile','Actual power plug, skirting and reinforcement locations measured'],reference_body_depth_mm=696 if family=='Z386' else 675,nominal_total_depth_mm=c['whd_mm'][2],datum_mapping_verified=False,do_not_add_general_rear_gap_to_guide_opening=True,angle_policy='Exact product angle retained even when family guide illustrates110; diagram endpoint distances do not define a complete path'))
  s.update(installation=guide,manual_review_status='targeted_installation_page_checked_full_manual_not_complete');write(m/'references/sources.json',s)
  policy=dict(sku=c['sku'],version='kimchi-installation-20261203-v1',installation_type=c['installation_type'],installation_situation=None,profiles=profiles,physical_installation='needs_verification',actual_measurements=[],physical_path_verified=False,physical_tolerance_mm=None,unknown=['hinge/lid full physical path','drawer runner and removal limits','source-to-mesh drawing datums','site dimensions, floor level, power, ventilation, access route and required kits'],do_not_approve_from_preview=True)
  if c['model']=='Z490MPSF11':policy['manual_datum_note']='Exact product nominal height1795 retained; shared manual variants/diagram references are not silently substituted.'
  write(m/'metadata/installation-policy.json',policy)
  manuals.append(dict(sku=c['sku'],source=sources,reviewed_page=page,render=out.with_suffix('.png').relative_to(m).as_posix(),not_full_manual_review=True))
 write(D/'manual-review.json',dict(models=manuals,unique_pdf_count=len(cached),targeted_review_only=True));print('TARGETED_MANUALS',len(manuals),len(cached))
if __name__=='__main__':main()
