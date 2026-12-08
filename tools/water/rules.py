"""Conservative installation evaluator. Unknown is never absence or approval."""
import math
def finite(x):return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def route_length(points):
 if not isinstance(points,list) or len(points)<2 or any(not isinstance(p,list) or len(p)!=3 or not all(finite(v) for v in p) for p in points):return None
 return sum(math.dist(a,b) for a,b in zip(points,points[1:]))

def route_anchored(connection,route,site):
 """Each official segment must terminate at its current confirmed connection points."""
 points=site.get('connection_points_mm',{})
 anchors=[points.get(connection.get(key,''),{}) for key in ('from_id','to_id')]
 if any(a.get('status')!='confirmed' or not isinstance(a.get('position'),list) or len(a['position'])!=3 or not all(finite(v) for v in a['position']) for a in anchors):return False
 path=route.get('points_mm',[])
 if route_length(path) is None:return False
 return math.dist(path[0],anchors[0]['position'])<1e-6 and math.dist(path[-1],anchors[1]['position'])<1e-6
def segment_box(a,b,lo,hi):
 t0,t1=0.,1.
 for i in range(3):
  d=b[i]-a[i]
  if abs(d)<1e-12:
   if not lo[i]<=a[i]<=hi[i]:return False
  else:
   u,v=sorted(((lo[i]-a[i])/d,(hi[i]-a[i])/d));t0=max(t0,u);t1=min(t1,v)
   if t0>t1:return False
 return True
def sweep(start,end,pivot,length,radius,obstacles):
 # Capsule + conservative angular-step inflation; approximation remains preview-only
 steps=max(1,math.ceil(abs(end-start)));pad=radius+length*math.sin(math.radians(abs(end-start)/steps)/2)
 for i in range(steps+1):
  angle=start+(end-start)*i/steps;a=math.radians(angle);tip=[pivot[0]+length*math.sin(a),pivot[1],pivot[2]+length*math.cos(a)]
  for ob in obstacles:
   if segment_box(pivot,tip,[v-pad for v in ob['min']],[v+pad for v in ob['max']]):return dict(hit=True,angle_deg=angle,obstacle=ob.get('id'),method='capsule/AABB, angular padding',physical_certified=False)
 return dict(hit=False,method='capsule/AABB, angular padding',physical_certified=False)
def overlap(a,b):return all(a['min'][i]<b['max'][i] and b['min'][i]<a['max'][i] for i in range(3))
def evaluate(m,s):
 rows=[]
 def add(group,key,actual,expected,verdict,remaining='',source=None):
  fact=source if isinstance(source,dict) else {}
  rows.append(dict(group=group,id=key,actual=actual,official=expected,verdict=verdict,remaining=remaining,source=source,measurement_point=fact.get('datum'),unit=fact.get('unit')))
 for rule in m.get('installation_checks',[]):
  actual=s.get(rule['key']);expected=rule['expected']
  valid=isinstance(actual,bool) if isinstance(expected,bool) else finite(actual)
  add('급수·배수·전원',rule['key'],actual,expected,'fit' if valid and actual==expected else 'no_fit' if valid else 'unknown','연결 위치에서 실측 또는 현장 확인' if not valid else '',rule)
 if m.get('maintenance',{}).get('required') and m.get('placement')!='under_sink':
  actual=s.get('service_access_confirmed');confirmed=s.get('service_access_source') in ['measured','site_confirmed'] and isinstance(actual,bool)
  add('정비 공간','filter_access',actual,m['maintenance'],'fit' if confirmed and actual else 'no_fit' if confirmed else 'unknown','전면 덮개 인출·필터 상승/인출 동선 현장 확인; 숫자 여유 미공개',m['maintenance'])
 def check(group,key):
  v=s.get(key);add(group,key,v,'확인된 현장 조건', 'fit' if v is True else 'no_fit' if v is False else 'unknown','실측·현장 확인' if v is None else '')
 check('상판 고정·지지' if m['placement']!='floor_standing' else '바닥 지지','support')
 if m['placement']=='under_sink' or m.get('mounting_required') is True:
  check('상판 고정·지지','mount')
 for key,f in m.get('installation_facts',{}).items():
  if key not in ['water_pressure_kpa','ambient_c','wall_gap_mm']:continue
  actual=s.get(key);official=f.get('value');valid=finite(actual) and f.get('status')=='verified'
  within=(official[0]<=actual<=official[1] if isinstance(official,list) else actual>=official) if valid else None
  add('급수·배수·전원' if key=='water_pressure_kpa' else '상판 고정·지지',key,actual,official,'fit' if within is True else 'no_fit' if within is False else 'unknown','실측값과 측정 기준점 확인' if not valid else '',f)
 if m['placement']=='under_sink':
  for k in ['cabinet','service','external']:check('하부장 수납·정비',k)
 check('상판 고정·지지','clearances');check('급수·배수·전원','power')
 for key in ['water_pin','power_pin']:
  pin=s.get(key,{});state=pin.get('status','unknown');add('급수·배수·전원',key,state,'confirmed','fit' if state=='confirmed' else 'no_fit' if state=='absent' else 'unknown','기존 설비 핀 확인')
 if m.get('drainage','unknown')=='unknown':add('급수·배수·전원','drainage',None,None,'unknown','해당 SKU 배수 방식 확인')
 elif m['drainage']=='sink_connection':
  pin=s.get('drain_pin',{}).get('status','unknown');add('급수·배수·전원','drain_pin',pin,'confirmed','fit' if pin=='confirmed' else 'no_fit' if pin=='absent' else 'unknown')
 connections=m.get('connections',[])
 if not connections:add('급수·배수·전원','routes',None,None,'unknown','정확 SKU 구간별 허용 길이·측정 기준 확인')
 for c in connections:
  r=s.get('routes',{}).get(c['id'],{});value=route_length(r.get('points_mm'));bound=c.get('max_mm')
  valid=c.get('verified') and finite(bound) and r.get('confirmed') is True and r.get('pose_revision')==s.get('pose_revision',0) and value is not None
  if valid and not route_anchored(c,r,s):valid=False
  add('급수·배수·전원',c['id'],value,bound,('fit' if value<=bound else 'no_fit') if valid else 'unknown','실제 경로 및 현재 배치에서 재확인' if not valid else '',c.get('source'))
 if not m.get('external_components',{}).get('inventory_complete'):add('하부장 수납·정비','component_inventory',None,None,'unknown','필수 외장품 구성과 크기 확인')
 for hit in s.get('collisions',[]):add('하부장 수납·정비',hit['id'],'간섭','간섭 없음','no_fit' if hit.get('verified') else 'unknown','추정 형상은 미리보기 간섭')
 rotation=s.get('rotation_checked') is True and not m.get('motion',{}).get('preview_only',True)
 add('출수구 회전','rotation',s.get('sweep'),m.get('rotation'),'fit' if rotation else 'unknown','공식 피벗·각도 기준·전체 경로 확인' if not rotation else '')
 if not m.get('manual_verified'):add('근거','manual',None,None,'unknown','정확 SKU 설명서 대조 필요')
 for u in m.get('unknowns',[]):add('근거',u,None,None,'unknown',u)
 verdict='no_fit' if any(r['verdict']=='no_fit' for r in rows) else 'unknown' if any(r['verdict']=='unknown' for r in rows) else 'fit'
 return dict(verdict=verdict,rows=rows,physical_installation_verified=False,preview_collision=any(not x.get('verified') for x in s.get('collisions',[])))
