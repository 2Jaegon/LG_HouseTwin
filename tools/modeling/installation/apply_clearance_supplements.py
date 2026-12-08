"""Apply only the source pages visually reviewed in supplement-sheet-0..2."""
from pathlib import Path
import json,hashlib,copy
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/clearance-audit-20261208';read=lambda p:json.loads(p.read_text('utf-8-sig'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):
 with p.open('w',encoding='utf8',newline='\n') as f:f.write(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
review=read(D/'supplement-review.json');reg=read(R/'docs/modeling/installation-20261204/registry.json');changed=[]
for x in review['models']:
 assert sha(R/x['source']['file'])==x['source']['sha256'] and (R/x['source']['render']).is_file()
 x['visually_reviewed']=True;x['visual_review_sheets']=['references/supplement-sheet-0.jpg','references/supplement-sheet-1.jpg','references/supplement-sheet-2.jpg']
 m=R/x['model_path'];write(m/'references/installation-20261204/clearance-supplement.json',x)
 con=read(R/x['contract']);p=next(p for p in con['profiles'] if p['id']=='manual_general')
 for a,n in x['values_mm'].items():
  assert p['clearances_mm'][a] in [None,n];p['clearances_mm'][a]=n;p['evidence'][a]=copy.deepcopy(x['source'])
 if not any(s.get('page')==x['source']['page'] and s.get('sha256')==x['source']['sha256'] for s in p['sources']):p['sources'].append(copy.deepcopy(x['source']))
 if not any(c['id']=='general_troubleshooting_scope' for c in p['conditions']):p['conditions'].append(dict(id='general_troubleshooting_scope',label='일반 냉각 문제 해결의 천장·좌우 100mm 지침을 적용한 배치 · 전용 밀착 설치가이드 조건과 혼합 금지'))
 p['label']='정확 모델 설명서 · 일반 배치 / 냉각 기본 간격 포함';con['revision']='2026-12-08-clearance-supplement'
 if len(con['profiles'])>1:
  g=con['profiles'][-1]['clearances_mm'];con['source_conflicts']=[dict(field=k,manual=v,guide=g[k],resolution='Separate applicable contexts. General troubleshooting and exact dedicated installation guide must not be silently merged or substituted.') for k,v in p['clearances_mm'].items() if v is not None and g[k] is not None and v!=g[k]]
 write(R/x['contract'],con);row=next(c for c in reg['models'] if c['sku']==x['sku']);row['contract_sha256']=sha(R/x['contract']);changed.append(x['sku'])
review['visually_reviewed']=True;review['applied_models']=changed;write(D/'supplement-review.json',review);write(R/'docs/modeling/installation-20261204/registry.json',reg)
print('REVIEWED_GENERAL_MANUAL_SUPPLEMENTS',len(changed),'dedicated_guide_profiles_unchanged',True)
