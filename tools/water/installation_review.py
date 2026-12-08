"""Four-state installation review; preserves legacy verdicts and GLB contracts."""
from rules import evaluate,route_length,finite,segment_box
from sink_mounting import sink_mounting_rows
from field_route import field_route_rows

LABELS={'space_fit':'공간 적합','work_required':'추가 작업 필요','blocked':'현재 조건 불가','unknown':'확인 필요'}
SCOPES={'none':set(),'furniture':{'furniture'},'utilities':{'furniture','electrical','plumbing'},'unknown':set()}

def evaluate_installation(model,site):
 result=evaluate(model,site)
 rows=result['rows']
 rows.extend(sink_mounting_rows(model,site))
 rows.extend(field_route_rows(model,site))
 def add(key,actual,expected,verdict,reason,point,source=None):
  rows.append(dict(id=key,group='설치 추가 검토',actual=actual,official=expected,verdict=verdict,remaining=reason,measurement_point=point,source=source))
 # Topology is field evidence, not inferred from sink proximity or straight distance.
 for key in ('supply', 'drain' if model.get('drainage')=='sink_connection' else None):
  if key is None:continue
  r=site.get('routes',{}).get(key,{})
  length=route_length(r.get('points_mm'))
  current=r.get('confirmed') is True and r.get('pose_revision')==site.get('pose_revision',0) and length is not None
  for prop,label in [('continuous','연속 연결 경로'),('protected_crossing','통로 횡단 보호')]:
   value=r.get(prop)
   if prop=='protected_crossing' and r.get('crosses_walkway') is False:value=True
   elif prop=='protected_crossing' and r.get('crosses_walkway') is not True:value=None
   verdict=('fit' if value is True else 'no_fit' if value is False else 'unknown') if current else 'unknown'
   add(key+':'+prop,dict(length_mm=length,value=value,crosses_walkway=r.get('crosses_walkway')),label,verdict,'실제 경로의 구간별 연속성과 통로 통과 방식을 확인','연결 시작점부터 종단까지 모든 통과 지점')
  # Segment intersections flag unprotected passage even if the user forgot its flag.
  for zone in site.get('walkway_volumes_mm',[]):
   if current and any(segment_box(a,b,zone['min'],zone['max']) for a,b in zip(r['points_mm'],r['points_mm'][1:])):
    v='fit' if r.get('protected_crossing') is True else 'no_fit' if zone.get('verified') is True and r.get('protected_crossing') is False else 'unknown'
    add(key+':walkway:'+zone['id'],length,'보호된 통과 경로',v,'아일랜드까지의 바닥·벽체·가구 통로를 현장 확인','호스와 통로 범위의 교차 지점')
 passage=site.get('hose_passage','unknown')
 add('hose_passage',passage,'연결 경로의 통과 구멍/통로 확보','fit' if passage in ('existing','not_needed') else 'no_fit' if passage=='new_required' else 'unknown','추가 타공은 실제 완료와 현장 검증 전까지 필요 작업으로 유지','상판 및 가구 칸막이의 호스 통과 지점')
 mounting=model.get('mounting_requirements',{})
 for key in ('countertop_material','countertop_thickness_mm','mount_hole_diameter_mm'):
  actual=site.get(key);fact=mounting.get(key,{})
  expected=fact.get('value');ok=None
  if fact.get('status')=='verified' and actual is not None:
   if key=='countertop_material' and isinstance(expected,list):ok=actual in expected
   elif finite(actual) and isinstance(expected,list) and len(expected)==2:ok=expected[0]<=actual<=expected[1]
   elif finite(actual) and finite(expected):ok=actual==expected
  if model['placement']=='under_sink' or passage not in ('not_needed','unknown'):
   add(key,actual,expected,'fit' if ok is True else 'no_fit' if ok is False else 'unknown','정확한 SKU의 재질·두께·타공 조건과 실측값 대조','출수부 고정 위치의 상판 단면 및 타공 지름',fact or None)
 for key in ('body_extraction_clear','filter_replacement_clear') if model['placement']=='under_sink' else ():
  actual=site.get(key)
  add(key,actual,True,'fit' if actual is True else 'no_fit' if actual is False else 'unknown','문을 연 상태의 본체 인출 또는 필터 교환 전체 경로 확인','개구부에서 제품 전면까지의 인출·교환 경로')
 evidence=site.get('evidence',{});plans=site.get('work_plans',{});scope=site.get('work_scope','unknown')
 for row in rows:
  key=row['id'];ev=evidence.get(key,{})
  status={'fit':'space_fit','no_fit':'blocked','unknown':'unknown'}[row['verdict']]
  # A scan or checkbox with no measurement provenance cannot certify installation.
  if status=='space_fit' and ev.get('kind') not in ('measured','site_verified'):status='unknown'
  plan=plans.get(key,{})
  prerequisites=[]
  if row['verdict']=='no_fit' and plan:
   prerequisites=[dict(action=plan.get('action'),category=plan.get('category'),feasibility=plan.get('feasibility'),completed=plan.get('completed') is True)]
   if plan.get('feasibility')=='verified' and plan.get('category') in SCOPES.get(scope,set()) and plan.get('action'):
    status='work_required' # Even "completed" needs new measured evaluation.
  row.update(status=status,status_label=LABELS[status],input_evidence=ev or {'kind':'unknown'},comparison={'actual':row['actual'],'criterion':row['official']},reason=row.get('remaining') or '입력값과 적용 기준의 비교 결과',measurement_point=row.get('measurement_point') or ev.get('measurement_point') or '해당 항목의 기준점 현장 확인',prerequisite_work=prerequisites,rule_basis='manufacturer' if row.get('source') else 'project_conservative_review',work_scope=scope)
 status=next((v for v in ('blocked','unknown','work_required') if any(r['status']==v for r in rows)),'space_fit')
 result.update(status=status,status_label=LABELS[status],work_scope=scope)
 result['verdict']={'blocked':'no_fit','unknown':'unknown','work_required':'unknown','space_fit':'fit'}[status]
 return result
