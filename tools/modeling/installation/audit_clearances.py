"""Audit every selected installation profile; discover unregistered official gaps."""
from pathlib import Path
import hashlib,json,csv,re,sys,collections
sys.path.append(r'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt\dependencies\python\Lib\site-packages')
from pypdf import PdfReader
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/clearance-audit-20261208';D.mkdir(parents=True,exist_ok=True)
read=lambda p:json.loads(p.read_text('utf-8-sig'));reg=read(R/'docs/modeling/installation-20261204/registry.json');rows=[];profiles=[];hashes={};pdfs={};issues=[]
cache=R/'tmp/clearance-pdf-text';cache.mkdir(exist_ok=True)
if (D/'audit.json').exists() and not (D/'baseline-summary.json').exists():
 old=read(D/'audit.json');(D/'baseline-summary.json').write_text(json.dumps({k:v for k,v in old.items() if k not in ['models','profiles']},ensure_ascii=False,indent=2)+'\n','utf8')
def digest(p):
 if p not in hashes:hashes[p]=hashlib.sha256(p.read_bytes()).hexdigest()
 return hashes[p]
for c in reg['models']:
 v=read(R/c['contract']);assert digest(R/c['contract'])==c['contract_sha256']
 for p in v['profiles']:
  for axis,value in p['clearances_mm'].items():
   e=p.get('evidence',{}).get(axis);state='needs_verification' if value is None else 'registered_with_official_source'
   if value is not None:
    if not e or not e.get('url') or not e.get('file'):issues.append(dict(sku=c['sku'],profile=p['id'],axis=axis,issue='numeric gap has no usable evidence'))
    else:
     f=R/e['file']
     if not f.is_file() or (e.get('sha256') and digest(f)!=e['sha256']):issues.append(dict(sku=c['sku'],profile=p['id'],axis=axis,issue='evidence file missing or hash mismatch'))
     elif f.suffix.lower()=='.pdf':
      h=digest(f)
      if h not in pdfs:
       cached=cache/(h+'.json')
       if cached.exists():text_pages=read(cached)
       else:
        text_pages=[x.extract_text() or '' for x in PdfReader(f).pages];cached.write_text(json.dumps(text_pages,ensure_ascii=False),'utf8')
       pdfs[h]=dict(file=e['file'],sha256=h,skus=[],pages=text_pages)
      if c['sku'] not in pdfs[h]['skus']:pdfs[h]['skus'].append(c['sku'])
      if not 1<=e.get('page',0)<=len(pdfs[h]['pages']):issues.append(dict(sku=c['sku'],profile=p['id'],axis=axis,issue='invalid evidence page'))
   profiles.append(dict(sku=c['sku'],category=c['category'],profile=p['id'],axis=axis,value_mm=value,state=state,source_url=e.get('url') if e else None,source_file=e.get('file') if e else None,page=e.get('page') if e else None,context=p['context']))
 default=next(p for p in v['profiles'] if p['id']==v['default_profile']);g=default['clearances_mm'];site=read(R/c['model_path']/'metadata/site-requirements.json')
 row=dict(sku=c['sku'],asset_sha256=c['asset_sha256'],contract_sha256=c['contract_sha256'],category=c['category'],type=v['type']['category'],default_profile=default['id'],rear_mm=g['rear'],left_mm=g['left'],right_mm=g['right'],top_mm=g['top'],minimum_cabinet_whd_mm=default.get('official_opening_whd_mm'),cabinet_datum_verified=False,ventilation_route='needs_verification',front_door_drawer_lid_sweep='needs_verification',pair_installation='needs_verification_exact_combination',maintenance_withdrawal='needs_verification',physical_installation='needs_verification',all_installation_clearances_verified=False,profiles=[p['id'] for p in v['profiles']])
 assert site['ventilation']['continuous_inlet_outlet_path_required'] is True
 rows.append(row)
 target=R/c['model_path']/'metadata/clearance-coverage.json';target.write_text(json.dumps(row,ensure_ascii=False,indent=2)+'\n','utf8')
 target_manifest=R/c['model_path']/'metadata/delivery-manifest.json';mf=read(target_manifest);mf['clearance_coverage']=dict(path='metadata/clearance-coverage.json',sha256=digest(target),scope='Closed clearance rules by selected profile; front sweep, ventilation, pairing and site approval remain separate and unverified');target_manifest.write_text(json.dumps(mf,ensure_ascii=False,indent=2)+'\n','utf8')
discoveries=[]
for doc in pdfs.values():
 for page,text in enumerate(doc['pages'],1):
  flat=' '.join(text.split())
  for match in re.finditer(r'(?:천장|상단|좌우|후면|벽면|옆면)[^。.!?]{0,110}?\d+(?:\.\d+)?\s*(?:cm|mm|㎝|㎜)',flat):
   start=max(0,match.start()-50);end=min(len(flat),match.end()+100)
   discoveries.append(dict(file=doc['file'],sha256=doc['sha256'],skus=doc['skus'],page=page,context=flat[start:end],automatic_rule_registration=False))
summary=dict(model_count=len(rows),profile_count=len({(p['sku'],p['profile']) for p in profiles}),registered_default_gap_counts={a:sum(r[a+'_mm'] is not None for r in rows) for a in ['rear','left','right','top']},default_all_four_numeric_models=sum(all(r[a+'_mm'] is not None for a in ['rear','left','right','top']) for r in rows),physical_installation_verified_models=0,pair_profiles_registered=sum('pair' in p['context'] for p in profiles)//4,missing_or_invalid_evidence=issues,scope='Audit of stored official-source linkage and rule coverage, plus full-text numeric clearance discovery. Candidate contexts are not automatically registered and are not a visual or field approval.',models=rows,profiles=profiles)
summary['registered_any_profile_gap_counts']={a:len({p['sku'] for p in profiles if p['axis']==a and p['value_mm'] is not None}) for a in ['rear','left','right','top']}
summary['remaining_default_top_unknown_skus']=[r['sku'] for r in rows if r['top_mm'] is None]
(D/'audit.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n','utf8');(D/'candidate-additional-gaps.json').write_text(json.dumps(discoveries,ensure_ascii=False,indent=2)+'\n','utf8')
with (D/'model-clearances.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['SKU','구분','설치 유형','선택 프로필','후면 mm','좌 mm','우 mm','상부 mm','앞쪽 개폐','단독/조합','흡배기 경로','실물 승인'])
 for r in rows:w.writerow([r['sku'],'냉장고' if r['category']=='refrigerators' else '김치냉장고',{'freestanding':'일반형','kitchen_fit':'가구 밀착형','fully_integrated':'완전 빌트인','unknown':'확인 필요'}[r['type']],r['default_profile'],*[r[a+'_mm'] if r[a+'_mm'] is not None else '확인 필요' for a in ['rear','left','right','top']],'확인 필요','단독 프로필 / 조합 확인 필요','확인 필요','확인 필요'])
print('CLEARANCE_COVERAGE',json.dumps({k:v for k,v in summary.items() if k not in ['models','profiles']},ensure_ascii=True),flush=True)
print('ADDITIONAL_TEXT_CANDIDATES',len(discoveries),'PDFS',len(pdfs),flush=True)
