"""Register only reviewed numbers, keeping guide and general-manual contexts separate."""
from prepare import *
import copy,collections

GUIDES={
 'Q405':dict(opening=[705,1869,700],reference=[697,1860,696],rear=4,side=4,top=9,recommended=720,kit='FM-KIT1'),
 'G646':dict(opening=[919,1869,700],reference=[911,1860,698],rear=2,side=4,top=9,recommended=720,kit='FM-KIT1'),
 'D646':dict(opening=[919,1869,700],reference=[911,1860,698],rear=2,side=4,top=9,recommended=720,kit='FM-KIT1'),
 'Z386':dict(opening=[705,1869,700],reference=[697,1860,696],rear=4,side=4,top=9,recommended=720,kit='FM-KIT1'),
 'Z484':dict(opening=[843,1875,700],reference=[835,1860,675],rear=25,side=4,top=15,recommended=None,kit='OC-KIT6'),
 'M876':dict(opening=[None,None,None],reference=[914,1860,918],rear=50,side=50,top=20,recommended=None,kit=None),
 'S836':dict(opening=[None,None,None],reference=[913,1790,913],rear=50,side=50,top=20,recommended=None,kit=None),
 'Z330':dict(opening=[None,None,None],reference=[666,1787,737],rear=50,side=50,top=20,recommended=None,kit=None),
 'Z225':dict(opening=[None,None,None],reference=[920,949,691],rear=50,side=None,top=None,recommended=None,kit=None),
 'Z135':dict(opening=[None,None,None],reference=[666,900,612],rear=50,side=None,top=None,recommended=None,kit=None),
}
def main():
 intake=read(D/'intake.json');manuals=read(D/'manual-candidates.json');rendered=read(D/'rendered-evidence.json');sections=read(D/'guide-sections.json')['sections'];rows=[]
 for c in intake['models']:
  m=R/c['model_path'];product=read(m/'references/installation-20261204/product.json');label=product.get('official_installation_label');category='kitchen_fit' if label and ('Fit' in label or '빌트인 타입' in label) else 'freestanding' if label and '프리스탠딩' in label else 'unknown';profiles=[];sources=read(m/'references/sources.json');evidence=[]
  # A shared document's installation paragraph is applicable when saved from this
  # exact model's support references. Related-model-only files are excluded.
  own_hashes={sha(f) for f in (m/'references').rglob('*.pdf') if 'related' not in f.name.lower()}
  candidates=[p for p in manuals['pdfs'] if c['sku'] in p['skus'] and p['sha256'] in own_hashes]
  selected=None
  for p in candidates:
   pages=[x for x in p['candidate_pages'] if '설치할 때 알아두기' in x['text']]
   if pages:selected=(p,pages[0]);break
  text='';source=None
  if selected:
   p,page=selected;local=next(f for f in (m/'references').rglob('*.pdf') if sha(f)==p['sha256'])
   text=' '.join(page['text'].split());doc=next((x for x in sources.get('documents',[]) if x.get('sha256')==p['sha256']),{});url=doc.get('url') or 'https://gscs-b2c.lge.com/open/downloadFile?fileId='+local.stem
   image=next(x for x in rendered['manual_pages'] if x['sha256']==p['sha256']);source=dict(category='official_exact_support_linked_manual',url=url,file=local.relative_to(R).as_posix(),page=page['page'],sha256=p['sha256'],render=image['render'],retrieval_scope='Existing exact-SKU support-linked copy; relevant page visually reviewed on 2026-12-04; not a whole-manual review claim.')
  else:
   candidates=[p for p in manuals['online'] if p['sku']==c['sku'] and re.search(r'벽면\s*사이는\s*최소\s*10\s*cm',p['text'])]
   if candidates:
    p=candidates[0];text=p['text'];source=dict(category='official_exact_support_linked_online_manual',url=(p['document_links'] or [p['support_url']])[0],support_url=p['support_url'],file=p['file'],sha256=p['sha256'],locator='설치하기 > 제품을 설치할 때 > 설치할 때 알아두기',reviewed='2026-12-04')
  g=dict(rear=None,left=None,right=None,top=None)
  if text:
   match=re.search(r'(?:제품과|냉장고를)\s*(후면 벽|벽면|천장,?\s*벽면|벽 또는 천장).*?최소\s*([\d.]+)\s*cm',text)
   if match:
    value=float(match[2])*10;g['rear']=value
    if match[1]!='후면 벽':g.update(left=value,right=value)
    if '천장' in match[1]:g['top']=value
   # Some copies have punctuation/newlines differing from the printed page.
   if g['rear'] is None and '후면 벽' in text:
    mm=re.search(r'후면 벽[^.]{0,30}?최소\s*(\d+(?:\.\d+)?)\s*cm',text)
    if mm:g['rear']=float(mm[1])*10
  assert g['rear'] is not None,(c['sku'],text[:300])
  evidence={k:source for k,v in g.items() if v is not None}
  profiles.append(dict(id='manual_general',label='정확 모델 설명서 · 일반 배치',context='manual_general_standalone_conditions',evidence_status='official_document_reviewed',clearances_mm=g,evidence=evidence,sources=[source],official_opening_whd_mm=[None,None,None],recommended_depth_mm=None,conditions=[dict(id='manual_cabinet_application',label='가구장 안 설치 시 해당 모델 설치가이드·통풍 경로 추가 확인')],unknown=['top gap unless ceiling explicitly stated','vent inlet/outlet area and flow','model-specific physical door/lid sweep']))
  family=c['model'][:4]
  if family=='S834':family='S836'  # Current guide explicitly lists S834 as same application.
  if family in GUIDES:
   v=GUIDES[family];section=next(s for s in sections if family in s['title'] and '+' not in s['title']);imgs=[x for x in rendered['drawings'] if x['family']==family];src=dict(category='official_family_installation_guide',url=GUIDE,file='docs/modeling/installation-20261204/references/installation-guide.html',sha256=sha(D/'references/installation-guide.html'),section=section['title'],drawings=imgs,reviewed='2026-12-04',same_application_alias='S834 explicitly named in S836 section' if c['model'].startswith('S834') else None)
   gaps=dict(rear=v['rear'],left=v['side'],right=v['side'],top=v['top']);conditions=[dict(id='exact_guide_application',label='제품 연식·정확 모델과 선택한 설치 도면의 적용 조건 확인'),dict(id='source_to_mesh_datum',label='공식 도면의 본체 기준과 보존된 전체 외형의 기준면 확인')]
   if v['kit']:conditions.append(dict(id='required_kit',label='단독/조합 설치용 '+v['kit']+' 적용 및 구성 확인'))
   if family in ['G646','D646']:conditions.append(dict(id='rear_handles',label='700mm 최소 도면의 후면 운반핸들 제외 조건 확인 · 현재 전체 외형은 축소하지 않음'))
   guide_profile=dict(id='guide_single',label='LG 설치가이드 · '+family+' 단독 배치',context='official_family_single_installation',evidence_status='official_document_reviewed',clearances_mm=gaps,evidence={k:src for k,vv in gaps.items() if vv is not None},sources=[src],official_opening_whd_mm=v['opening'],recommended_depth_mm=v['recommended'],guide_product_whd_mm=v['reference'],nominal_datum_differs=v['reference']!=c['nominal_whd_mm'],opening_includes_clearances=True,conditions=conditions,kit=v['kit'],unknown=['source-to-mesh datum requires confirmation','physical full door/lid path','actual site airflow and obstacles'])
   profiles.append(guide_profile)
  supplement=m/'references/installation-20261204/clearance-supplement.json'
  if supplement.exists():
   extra=read(supplement);assert extra['visually_reviewed'] and extra['sku']==c['sku'] and sha(R/extra['source']['file'])==extra['source']['sha256']
   for axis,value in extra['values_mm'].items():
    assert g[axis] in [None,value];g[axis]=value;profiles[0]['clearances_mm'][axis]=value;profiles[0]['evidence'][axis]=extra['source']
   profiles[0]['sources'].append(extra['source']);profiles[0]['label']='정확 모델 설명서 · 일반 배치 / 냉각 기본 간격 포함';profiles[0]['conditions'].append(dict(id='general_troubleshooting_scope',label='일반 냉각 문제 해결의 천장·좌우 100mm 지침을 적용한 배치 · 전용 밀착 설치가이드 조건과 혼합 금지'))
  contract=dict(schema='housetwin.installation-layout/1',revision='2026-12-04-v1',sku=c['sku'],model=c['model'],category=c['category'],type=dict(category=category,official_label=label,source=(m/'references/installation-20261204/product.json').relative_to(R).as_posix(),source_url=product['url'],exact_identity_verified=product['fresh_exact_SKU_verified'],fully_integrated_panel_evidence=None),nominal_whd_mm=c['nominal_whd_mm'],asset_sha256=c['asset_sha256'],profiles=profiles,default_profile='guide_single' if category=='kitchen_fit' and len(profiles)>1 else 'manual_general',source_conflicts=[dict(field=k,manual=g[k],guide=profiles[-1]['clearances_mm'][k],resolution='Separate selectable contexts. No summing, silent substitution or automatic physical approval.') for k in g if len(profiles)>1 and g[k] is not None and profiles[-1]['clearances_mm'][k] is not None and g[k]!=profiles[-1]['clearances_mm'][k]],physical_installation='needs_verification',physical_door_path_verified=False,no_unknown_value_defaults=True,model_geometry_preserved=True)
  review_file=m/'references/installation-20261204/type-review.json'
  if review_file.exists():
   review=read(review_file)
   if review['status']=='confirmed_official_listing' and review['sku']==c['sku'] and review['listing']['exact_result_skus']==[c['sku']] and review['listing']['active_filter_browser_review']['exact_product_remained']:
    contract['type'].update(category=review['normalized_type'],official_label=review['official_label'],source=review_file.relative_to(R).as_posix(),source_url=review['listing']['url'],classification_basis='official filtered exact-SKU listing; detailed product spec field absent',product_spec_label=label)
  rules_file=m/'metadata/site-requirements.json'
  if rules_file.exists():contract['site_requirements']=read(rules_file);contract['revision']='2026-12-04-v2'
  file=m/'metadata/installation-layout.json';write(file,contract);row={k:v for k,v in c.items() if k!='previous_policy'};row.update(contract=file.relative_to(R).as_posix(),contract_sha256=sha(file),type=contract['type'],default_profile=contract['default_profile']);rows.append(row)
 write(D/'registry.json',dict(schema='housetwin.installation-registry/1',date='2026-12-04',model_count=47,models=rows,type_counts=dict(collections.Counter(x['type']['category'] for x in rows)),fully_integrated_inventory_count=0,fully_integrated_not_inferred_from_builtin_style=True,unknown_type_reason='Missing exact product spec requires independent official exact-SKU classification evidence; otherwise keep unknown.'))
 rendered['visual_review_pending']=False;rendered['reviewed']='2026-12-04';write(D/'rendered-evidence.json',rendered)
 print('CONTRACTS',len(rows),dict(collections.Counter(x['type']['category'] for x in rows)),flush=True)
if __name__=='__main__':main()
