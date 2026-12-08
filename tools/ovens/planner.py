"""Wall/whole-kitchen position proposals and rule-based Hownee, using one evaluator."""
import copy,hashlib,json,math,uuid
from core.service import Invalid
from recommender.pose import Pose
from service import CONTRACTS
from space import select_site,reservation,bind_site

def fingerprint(result):return hashlib.sha256(json.dumps(result,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def virtual_project(p):
 # Candidates mutate only scene placements. Do not clone a growing transcript
 # and the previous candidate results for every sampled position.
 out=dict(p);out['scene_state']=copy.deepcopy(p['scene_state']);return out

def options(s,pid):
 p=s.get_project(pid);room=s.get_room(pid)
 return {'products':[{'sku':sku,'name':m['name'],'finish':m['finish']['name'],'sequence':m['sequence'],'installation_profiles':m['installation'].get('space_profiles',[])} for sku,m in sorted(CONTRACTS.items(),key=lambda v:v[1]['sequence'])], 'walls':[{'wall_id':w.wall_id,'length_m':round(math.dist(w.start,w.end),3)}for w in room.walls], 'history':p.get('oven_hownee',[])[-20:], 'engine':'installation-rules', 'scopes':['whole_kitchen','wall']}

def recommendations(s,pid,sku,scope,wall_id=None,elevation_mm=850,profile_id=None):
 if sku not in CONTRACTS:raise Invalid('광파오븐 목록에서 정확한 SKU를 선택하세요.')
 if scope not in ['whole_kitchen','wall']:raise Invalid('전체 주방 또는 벽 한 면을 선택하세요.')
 if isinstance(elevation_mm,bool) or not isinstance(elevation_mm,(int,float)) or not math.isfinite(elevation_mm) or not 0<=elevation_mm<=2500:raise Invalid('화면 배치 높이 0~2500mm')
 with s._dishwasher_write_lock:
  p=s.get_project(pid);room=s.get_room(pid);walls=room.walls
  if scope=='wall':
   walls=[w for w in walls if w.wall_id==wall_id]
   if not walls:raise Invalid('도면에 있는 벽을 선택하세요.')
  elif not walls:raise Invalid('추천할 벽이 없습니다.')
  m=CONTRACTS[sku]
  try:site=select_site(m,profile_id)
  except ValueError as e:raise Invalid(str(e))
  reserved=reservation(m,site);lo,hi=reserved['box_mm'];gp=reserved['profile'];required_width=(hi[0]-lo[0])/1000
  prod=s.catalog.get(sku);width=prod.product_dims_mm.w/1000;depth=prod.product_dims_mm.d/1000;origin=[sum(v[i] for w in room.walls for v in [w.start,w.end])/(2*len(room.walls)) for i in range(2)]
  candidates=[];blocked=0
  for wall in walls:
   a,b=wall.start,wall.end;length=math.dist(a,b)
   if length<required_width:continue
   t=((b[0]-a[0])/length,(b[1]-a[1])/length);n=(-t[1],t[0]);mid=((a[0]+b[0])/2,(a[1]+b[1])/2)
   if (origin[0]-mid[0])*n[0]+(origin[1]-mid[1])*n[1]<0:n=(-n[0],-n[1])
   offset=-lo[2]/1000+(wall.thickness_m or .1)/2+1e-7;lower=-lo[0]/1000;upper=length-hi[0]/1000
   # Guide reservation controls the offset. 1e-7 m is only solver rounding guard.
   samples=sorted({round(length*f,4) for f in [.5,.25,.75]}|{round(lower+j*.25,4) for j in range(int((upper-lower)/.25)+1)},key=lambda v:abs(v-length/2))
   accepted=[]
   for along in samples:
    if not lower<=along<=upper:continue
    center=[round(a[i]+t[i]*along+n[i]*offset,9)for i in range(2)];yaw=math.atan2(n[1],n[0]);id='ov-proposal-'+uuid.uuid4().hex[:16]
    x={'placement_id':id,'sku':sku,'center_xz':center,'yaw_rad':yaw,'wall_id':wall.wall_id,'size_m':[prod.product_dims_mm.w/1000,prod.product_dims_mm.h/1000,depth],'oven_state':{'door_deg':0,'mode':'closed','tray_preview':False,'elevation_mm':elevation_mm},'oven_site':{}}
    x['oven_site']=bind_site(site,x)
    virtual=virtual_project(p);virtual['scene_state']['placements'].append(x);judge=s._judge(room,virtual,prod,Pose(tuple(center),yaw,wall.wall_id),id)
    if any(v['verdict']=='no_fit' for v in judge.reasons):blocked+=1;continue
    if any(math.dist(center,old['center_xz'])<width+.15 for old in accepted):continue
    data=s._oven_data(virtual,room,x);result=data['result']
    if result['verdict']=='no_fit':blocked+=1;continue
    item={'proposal_id':id,'sku':sku,'scope':scope,'wall_id':wall.wall_id,'center_xz':center,'yaw_rad':yaw,'elevation_mm':elevation_mm,'state':x['oven_state'],'site':x['oven_site'],'profile_id':gp['id'],'result':result,'result_fingerprint':fingerprint(result),'closed_geometry_clear':True,'installation_space_clear':result['placement_space']['status']=='fit','assumptions':['화면 배치 높이이며 실측 설치 높이가 아님','설치 환경: '+gp['label'],reserved['basis'],'빌트인 좌우는 개구·삽입 본체 기준이며 개별 최소값을0/100 mm로 가정하지 않음' if gp['kind']=='builtin' else '좌우100 / 후면100 / 상부200 mm 공간을 현재 도면에서 검사','가구 실제 개구·전원·연결된 통풍 경로·실물 개폐는 현장 확인 필요'],'rank_distance_from_wall_center_m':abs(along-length/2)}
    accepted.append(item)
    if len(accepted)>=2:break
   candidates.extend(accepted)
  candidates.sort(key=lambda v:(v['rank_distance_from_wall_center_m'],v['wall_id']));candidates=candidates[:8]
  p['oven_planner']={'sku':sku,'scope':scope,'wall_id':wall_id if scope=='wall' else None,'items':candidates};s._save_project(p)
  return {'sku':sku,'scope':scope,'wall_id':wall_id if scope=='wall' else None,'profile_id':gp['id'],'items':candidates,'blocked_samples':blocked,'note':'선택한 설치가이드의 예약 공간 침범을 피한 도면 후보입니다. 실제 장 개구·통풍 연결·전원·개폐가 확인되기 전에는 설치 확정이 아닙니다.','engine':'guide-reservation + common installation evaluator'}

def apply(s,pid,proposal_id):
 with s._dishwasher_write_lock:
  p=s.get_project(pid);item=next((x for x in p.get('oven_planner',{}).get('items',[])if x['proposal_id']==proposal_id),None)
  if not item:raise Invalid('추천 후보를 다시 생성하세요.')
  if not item.get('site',{}).get('installation_profile'):raise Invalid('설치가이드 기준으로 후보를 다시 생성하세요.')
  # Reject stale geometry rather than silently move or change the selected SKU.
  room=s.get_room(pid);v=virtual_project(p);prod=s.catalog.get(item['sku']);candidate={'placement_id':proposal_id,'sku':item['sku'],'center_xz':item['center_xz'],'yaw_rad':item['yaw_rad'],'wall_id':item['wall_id'],'oven_state':item['state'],'oven_site':item['site'],'size_m':[prod.product_dims_mm.w/1000,prod.product_dims_mm.h/1000,prod.product_dims_mm.d/1000]};v['scene_state']['placements'].append(candidate)
  judged=s._judge(room,v,prod,Pose(tuple(item['center_xz']),item['yaw_rad'],item['wall_id']),proposal_id)
  if any(x['verdict']=='no_fit' for x in judged.reasons):raise Invalid('도면이 변경되어 본체 또는 설치 여유가 침범됩니다. 추천을 다시 생성하세요.')
  placed=s.place_at(pid,item['sku'],item['center_xz'],item['yaw_rad'],False)['placement'];data=s.set_oven(pid,placed['placement_id'],item['state'],item['site']);saved=s._find_placement(s.get_project(pid),placed['placement_id'])
  return {'placement':saved,'data':data,'result_fingerprint':fingerprint(data['result']),'selected_sku_preserved':saved['sku']==item['sku']}

def hownee(s,pid,plid,question):
 if not isinstance(question,str) or not question.strip() or len(question)>1500:raise Invalid('질문을 1~1500자로 입력하세요.')
 with s._dishwasher_write_lock:
  data=s.oven_data(pid,plid);result=data['result'];q=question.strip();focus=[]
  tokens=[(['문','각도','개폐','자동'],['door.']),(['서랍','드로어'],['warmer.']),(['트레이','접시'],['use.tray','tray.']),(['전원','플러그','접지','전압','회로','동시','전기'],['power.']),(['통풍','상부','간격','뒤','후면','좌우','측면','양옆'],['clearance.','cabinet.rear_gap','vent.']),(['장','벽','추천','개구'],['opening.','drawing.','location','scene.'])]
  for words,prefixes in tokens:
   if any(w in q for w in words):focus.extend(c for c in result['checks'] if any(c['id'].startswith(p) for p in prefixes))
  for words,prefixes in [(['몰딩','걸레받이'],['features.','door.measured_path']),(['선반','하중','내열'],['support.']),(['인덕션','쿡탑','조합'],['pair.']),(['정비','꺼낼'],['service.']),(['반입','복도'],['delivery.'])]:
   if any(w in q for w in words):focus.extend(c for c in result['checks'] if any(c['id'].startswith(p) for p in prefixes))
  if any(w in q for w in ['공사','수정 계획','선행 작업']):focus=[c for c in result['checks'] if c.get('prerequisite_work')] or focus
  if not focus:focus=[c for c in result['checks'] if c['status']=='no_fit']+[c for c in result['checks']if c['status']=='unknown'][:5]
  focus=list({c['id']:c for c in focus}.values())
  if any(w in q for w in ['좌우','양옆','측면']):focus.sort(key=lambda c:0 if c['id'] in ['clearance.left','clearance.right'] else 1 if c['id'] in ['clearance.rear','cabinet.rear_gap'] else 2)
  elif any(w in q for w in ['뒤','후면']):focus.sort(key=lambda c:0 if c['id'] in ['clearance.rear','cabinet.rear_gap'] else 1)
  text=f"{result['sku']}의 현재 설치 판정은 ‘{result['label']}’입니다. "
  assessment=result.get('assessment')
  if assessment:text+=' / '.join(assessment['labels'][k]+' '+str(len(v))+'개' for k,v in assessment['groups'].items())+'. '
  if result['verdict']=='no_fit':text+='불충족 항목을 먼저 해결해야 합니다. '
  blocked=result.get('placement_space',{})
  if blocked.get('status')=='no_fit':text+='설치 여유 공간이 '+', '.join(dict.fromkeys(c['label'] for c in blocked.get('conflicts',[])))+'과 간섭합니다. '
  details=[]
  for c in focus[:3]:
   part=c['name']+' '+c['label'];value=c.get('actual');req=c.get('required')
   if isinstance(value,(int,float)) and not isinstance(value,bool):
    part+=f" (현재 {value:g}{c.get('unit') or ''}"
    if isinstance(req,dict) and isinstance(req.get('min'),(int,float)):part+=f", 기준 {req['min']:g}{c.get('unit') or ''} 이상"
    part+=')'
   elif isinstance(req,dict) and isinstance(req.get('min'),(int,float)):part+=f" (가이드 최소 {req['min']:g}{c.get('unit') or ''}, 현장값 확인 필요)"
   elif c['id'] in ['clearance.left','clearance.right'] and isinstance(req,dict) and req.get('individual_manufacturer_minimum_mm') is None:part+=' (개별 공식 최소값 미확인; 유효 개구와 삽입 본체를 확인)'
   details.append(part)
  if details:text+=' · '.join(details)+'. '
  text+='공식 축·최대 개방각·축 이동량·열린 문 돌출은 확인 필요입니다. 화면에서 문이 움직여도 실물 설치를 보장하지 않습니다. 현장값은 선택 패널에 출처와 기준면을 기록해 주세요.'
  row={'placement_id':plid,'sku':result['sku'],'question':q,'answer':text,'focus_checks':focus,'result':result,'result_fingerprint':fingerprint(result),'engine':'installation-rules','engine_label':'설치 규칙 기반 상담','sources':sorted({c['source']for c in focus if c.get('source')})}
  p=s.get_project(pid);p['oven_hownee']=[*p.get('oven_hownee',[]),row][-20:];s._save_project(p);return row
