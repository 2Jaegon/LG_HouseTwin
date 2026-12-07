"""Measured fixed-axis continuous sweep; preview dimensions never enter this path."""
import math
def numeric(x):return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def vector(v):return isinstance(v,list) and len(v)==3 and all(numeric(x) for x in v)
def box(v):return isinstance(v,dict) and vector(v.get('min')) and vector(v.get('max')) and all(h>l for l,h in zip(v['min'],v['max']))
def observation(v):return isinstance(v,dict) and v.get('source') in ['measured','field_confirmed','synthetic_fixture'] and bool(v.get('datum'))
def overlaps(a,b):return all(min(a['max'][i],b['max'][i])-max(a['min'][i],b['min'][i])>1e-6 for i in range(3))
def swept_door(record,obstacles,coverage=False):
 from installation import obb_overlap
 if not observation(record) or not record.get('coverage_complete') or record.get('axis_model')!='fixed_x' or record.get('axis_stationary_confirmed') is not True or not vector(record.get('pivot_mm')) or not numeric(record.get('max_deg')) or not 0<record['max_deg']<=180 or not record.get('parts') or not all(box(b) for b in record['parts']):return {'status':'unknown','reason':'동일 실물의 고정 축·전체 문/손잡이 외곽·최대각 확인 필요. 이동축은 검증된 궤적 제공 전 판정 보류.','continuous':False}
 if not coverage or not all(box(o) and observation(o) for o in obstacles):return {'status':'unknown','reason':'문 경로의 장애물 전체 조사·기준면 확인 필요','continuous':False}
 pivot=record['pivot_mm'];uncertain=[];hits=[]
 def bound(b,a,z):
  ys=[];zs=[]
  for y in [b['min'][1]-pivot[1],b['max'][1]-pivot[1]]:
   for t in [b['min'][2]-pivot[2],b['max'][2]-pivot[2]]:
    for A,B,values,off in [(y,-t,ys,pivot[1]),(t,y,zs,pivot[2])]:
     angles=[a,z];root=math.atan2(B,A)
     for k in range(-2,4):
      q=root+k*math.pi
      if a<=q<=z:angles.append(q)
     values.extend(off+A*math.cos(q)+B*math.sin(q) for q in angles)
  return {'min':[b['min'][0],min(ys),min(zs)],'max':[b['max'][0],max(ys),max(zs)]}
 def sample(b,angle,o):
  co,si=math.cos(angle),math.sin(angle);c=[(l+h)/2 for l,h in zip(b['min'],b['max'])];dy,dz=c[1]-pivot[1],c[2]-pivot[2];c=[c[0],pivot[1]+co*dy-si*dz,pivot[2]+si*dy+co*dz]
  return obb_overlap((c,[(h-l)/2 for l,h in zip(b['min'],b['max'])],[[1,0,0],[0,co,si],[0,-si,co]]),([(l+h)/2 for l,h in zip(o['min'],o['max'])],[(h-l)/2 for l,h in zip(o['min'],o['max'])],[[1,0,0],[0,1,0],[0,0,1]]))
 def interval(b,o,a,z,depth=0):
  if not overlaps(bound(b,a,z),o):return
  mid=(a+z)/2
  for q in [a,mid,z]:
   if sample(b,q,o):hits.append({'obstacle':o.get('id'),'angle_deg':math.degrees(q)});return
  if depth>=13:uncertain.append(o.get('id'));return
  interval(b,o,a,mid,depth+1);interval(b,o,mid,z,depth+1)
 for b in record['parts']:
  for o in obstacles:interval(b,o,0,math.radians(record['max_deg']))
 return {'status':'no_fit' if hits else ('unknown' if uncertain else 'fit'),'reason':'측정된 고정축 문 전체 구간의 보수적 회전 경계 검사. 경계가 해소되지 않으면 보류.','continuous':not hits and not uncertain,'hits':hits,'unresolved':uncertain,'basis':'same_unit_measurement; not manufacturer mechanism certification'}
def tray_path(record,obstacles,coverage=False):
 if not observation(record) or not record.get('coverage_complete') or not box(record.get('closed_box',{})) or not numeric(record.get('travel_mm')) or record['travel_mm']<0 or not coverage or not all(box(o) and observation(o) for o in obstacles):return {'status':'unknown','reason':'트레이 전체 외곽·직선 인출량·장애물 조사 확인 필요'}
 b=record['closed_box'];envelope={'min':b['min'][:],'max':b['max'][:]};envelope['max'][2]+=record['travel_mm'];hits=[o.get('id')for o in obstacles if overlaps(envelope,o)]
 return {'status':'no_fit' if hits else 'fit','reason':'동일 실물 트레이의 전방 직선 인출 전체 영역 비교. 문 궤적·사람 공간과 별도.','hits':hits,'envelope_mm':envelope}
