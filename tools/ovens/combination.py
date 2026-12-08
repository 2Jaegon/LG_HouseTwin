"""Read-only integration contract. No other appliance's files are written here."""
from pathlib import Path
from urllib.parse import urlsplit
import json,os,math
REGISTRY=Path(__file__).resolve().parents[2]/'models/lg/ovens/shared/combination-registry-v1.json'
def load_registry():
 p=Path(os.environ.get('HOUSETWIN_OVEN_PAIR_REGISTRY',str(REGISTRY)))
 try:data=json.loads(p.read_text('utf8')) if p.is_file() else {'pairs':[]}
 except (OSError,ValueError):return {'pairs':[],'load_error':'상대 규칙 파일 확인 필요'}
 if not isinstance(data,dict):return {'pairs':[],'load_error':'상대 규칙 형식 확인 필요'}
 data.pop('synthetic_fixture',None)
 return data
def pair_checks(oven,site,rule,registry=None):
 req=site.get('combination',{});req=req if isinstance(req,dict) else {};kind=req.get('kind');other=req.get('other',{});other=other if isinstance(other,dict) else {};sku=other.get('sku');sku=sku if isinstance(sku,str) else None;source=rule['source'];out=[]
 def add(id,status,actual,required,reason,refs=None):out.append({'id':id,'name':{'pair.scope':'두 모델 조합 적용','pair.lower_gap':'인덕션 하부 여유','pair.heat':'두 모델 발열·격벽','pair.vent':'두 모델 흡배기 경로','pair.accessories':'필수 부속·격벽'}[id],'status':status,'actual':actual,'required':required,'reason':reason,'references':refs or [{**source,'page':rule.get('cooktop_page')}],'measurement_points':['인덕션 최하단과 오븐 최상단 사이','두 제품의 흡·배기구와 격벽·부속 설치 위치'],'measurement':req})
 if kind=='none' and req.get('confirmed') is True:
  confirmed=req.get('source') in ['measured','field_confirmed','synthetic_fixture'] and req.get('datum') and not site.get('_pose_context_stale')
  add('pair.scope','fit' if confirmed else 'unknown','조합 없음','현장 배치에서 조합 없음 확인','현장 배치의 조합 없음 확인이 필요합니다. 같은 회로 동시 사용은 전원 항목에서 별도 검사.');return out
 forbidden=kind=='under_cooktop' and (rule['under_cooktop']=='prohibited' or sku in rule.get('cooktop_exclusions',[]))
 if forbidden:
  add('pair.scope','no_fit',other,'해당 오븐 위 쿡탑 설치 금지','정확 오븐 설명서의 금지 조건. 동일 브랜드·공사 허용으로 해제할 수 없음.');return out
 if site.get('_pose_context_stale'):
  add('pair.scope','unknown',req,'현재 배치 기준의 두 모델 조합 재확인','제품 위치·높이가 달라져 이전 조합 관측을 다시 확인해야 합니다.');return out
 registry=registry if isinstance(registry,dict) else load_registry();entries=registry.get('pairs',[]);entries=entries if isinstance(entries,list) else [];entry=next((p for p in entries if isinstance(p,dict) and p.get('oven_sku')==oven['sku'] and p.get('other_sku')==sku and p.get('kind')==kind and p.get('oven_profile_id')==site.get('installation_profile') and p.get('oven_profile_id') and p.get('reviewed') is True),None)
 components=(entry or {}).get('components',[]);components=components if isinstance(components,list) else [];valid=len(components)==2 and all(isinstance(c,dict) and isinstance(c.get('sku'),str) for c in components) and {c.get('sku') for c in components}=={oven['sku'],sku}
 if valid:
  hosts=registry.get('official_hosts',['lge.co.kr','lge.com']);hosts=[h for h in hosts if isinstance(h,str)] if isinstance(hosts,list) else []
  official=lambda u:any((urlsplit(u).hostname or '')==h or (urlsplit(u).hostname or '').endswith('.'+h) for h in hosts)
  def valid_reference(c):
   r=c.get('reference');p=r.get('page') if isinstance(r,dict) else None
   return isinstance(r,dict) and isinstance(c.get('requirements'),dict) and isinstance(r.get('url'),str) and r['url'].startswith('https://') and (official(r['url']) or registry.get('synthetic_fixture') is True) and (isinstance(p,str) and bool(p.strip()) or isinstance(p,int) and not isinstance(p,bool) and p>0) and isinstance(r.get('version'),str) and bool(r['version']) and isinstance(r.get('sha256'),str) and len(r['sha256'])==64 and all(x in '0123456789abcdef'for x in r['sha256']) and r.get('evidence')=='exact_sku_official'
  valid=all(valid_reference(c) for c in components)
 if not valid:
  add('pair.scope','unknown',{'kind':kind,'other':other},'정확한 두 SKU와 설치 구성의 검토된 공식 규칙','브랜드나 모델 접두어만으로 자동 호환하지 않음. 상대 모델 규칙과 양쪽 공식 근거가 필요함.');return out
 refs=[{**c['reference'],'sku':c['sku']}for c in components];add('pair.scope','fit',{'oven':oven['sku'],'other':sku,'kind':kind},'양쪽 공식 규칙 등록','등록된 정확 조합과 구성만 적용.',refs)
 limits=[c.get('requirements',{}).get('lower_gap_min_mm') for c in components];rec=req.get('lower_gap_mm',{});rec=rec if isinstance(rec,dict) else {};v=rec.get('value');observed=rec.get('source') in ['measured','field_confirmed','synthetic_fixture'] and rec.get('datum') and isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)
 known=all(isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) and x>=0 for x in limits);minimum=max(limits) if known else None
 add('pair.lower_gap','unknown' if not known or not observed else ('fit' if v>=minimum else 'no_fit'),v,{'min_mm':minimum,'per_model_minima':limits},'양쪽 요구의 큰 값을 비교. 미확인 최소값을0으로 바꾸지 않음.',refs)
 for id,key in [('pair.heat','heat_and_partition'),('pair.vent','ventilation'),('pair.accessories','accessories')]:
  requirements=[c.get('requirements',{}).get(key) for c in components];observations=req.get(key,{})
  known=all(isinstance(r,list) and all(isinstance(n,str) for n in r) for r in requirements);needs=set(n for r in requirements if isinstance(r,list) for n in r if isinstance(n,str));observations=observations if isinstance(observations,dict) else {};states=[observations.get(n,{})for n in needs]
  valid=lambda x:isinstance(x,dict) and x.get('source') in ['measured','field_confirmed','synthetic_fixture'] and x.get('datum') and isinstance(x.get('value'),bool)
  status='unknown' if not known or any(not valid(v) for v in states) else ('no_fit' if any(v['value'] is False for v in states) else 'fit')
  add(id,status,observations,sorted(needs) if known else None,'두 모델의 요구와 실제 부속·격벽·통로를 함께 확인. 허용 의사만으로 충족하지 않음.',refs)
 return out
