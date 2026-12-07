"""Evidence-aware site checks; manufacturer limits come only from bundled reviewed data.

Site measurements can establish distance or observed obstruction, never certify a
model combination, hose extension or undocumented hinge trajectory.
"""
import json, math
from dishwasher_toe import pose_matches
from pathlib import Path

RULES=json.loads(Path(__file__).with_name('dishwasher_rules.json').read_text('utf8'))
OUTCOMES={'pass':'공간 적합','conditional':'추가 작업 필요','no_fit':'현재 조건 불가','unknown':'확인 필요'}
def finite(x):return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def vec(x,n=3):return isinstance(x,list) and len(x)==n and all(finite(v) for v in x)
def confirmed(x):return isinstance(x,dict) and x.get('confirmed') is True and x.get('source') in ['measured','onsite'] and bool(x.get('evidence'))
def contact(x):return confirmed(x) and x.get('contact') is True and bool(x.get('measurement_point'))
def row(id,label,status,ref,actual,datum,ev,source,action,work=None):
    return dict(id=id,label=label,status=status,reference=ref,actual=actual,unit='mm',datum=datum,evidence=ev,source=source,action=action,required_work=work or [])

def wall_obstacles(site,placement):
    """Fixed world profiles, separate from the cabinet toe; AABBs are preview only."""
    p=placement or {};out=[]
    if not vec(p.get('center_xz'),2) or not finite(p.get('yaw_rad')):return out
    a=p['yaw_rad'];front=(math.cos(a),math.sin(a));right=(math.sin(a),-math.cos(a))
    profiles=site.get('wall_mouldings',[])
    for i,w in enumerate(profiles if isinstance(profiles,list) else []):
        if not confirmed(w) or not vec(w.get('front_center_xz'),2) or not finite(w.get('yaw_rad')):continue
        keys=['height_mm','projection_mm','setback_mm','installation_height_mm','length_mm']
        if not all(finite(w.get(k)) and w[k]>=0 for k in keys) or w['height_mm']<=0 or w['length_mm']<=0:continue
        f=(math.cos(w['yaw_rad']),math.sin(w['yaw_rad']));r=(math.sin(w['yaw_rad']),-math.cos(w['yaw_rad']));pts=[]
        for u in [-w['length_mm']/2000,w['length_mm']/2000]:
            for v in [-w['setback_mm']/1000,(w['projection_mm']-w['setback_mm'])/1000]:
                x=w['front_center_xz'][0]+u*r[0]+v*f[0]-p['center_xz'][0];z=w['front_center_xz'][1]+u*r[1]+v*f[1]-p['center_xz'][1]
                pts.append((x*right[0]+z*right[1],x*front[0]+z*front[1]))
        out.append({'id':'wall-moulding-'+str(i),'kind':'wall_moulding','min_m':[min(q[0] for q in pts),w['installation_height_mm']/1000,min(q[1] for q in pts)],'max_m':[max(q[0] for q in pts),(w['installation_height_mm']+w['height_mm'])/1000,max(q[1] for q in pts)],'source':w['source'],'evidence':w['evidence'],'candidate_only':True})
    return out

def additional_checks(meta,site,placement,preview):
    rules=RULES['models'].get(meta['sku'],{});manual=meta['sources']['manual'];guide=meta['sources']['guide'];rows=[]
    add=lambda *args,**kwargs:rows.append(row(*args,**kwargs))
    profiles=site.get('wall_mouldings');present=site.get('wall_mouldings_present');objects=wall_obstacles(site,placement)
    profile_ok=isinstance(profiles,list) and bool(profiles) and len(objects)==len(profiles)
    current=lambda x:pose_matches(x.get('measurement_pose'),placement,meta['sku']) and x.get('leg_raise_mm')==(site.get('toe') or {}).get('leg_raise_mm')
    observed=[w for w in profiles if isinstance(w,dict) and contact(w.get('observation')) and current(w['observation'])] if isinstance(profiles,list) else []
    status='no_fit' if observed else 'pass' if present is False and not profiles and confirmed(site.get('wall_survey')) else 'unknown'
    add('wall.profile','벽 몰딩 위치·높이·돌출·후퇴',status,{'separate_from_cabinet_toe':True,'actual_hinge_curve':None},{'present':present,'profiles':profiles,'complete_profiles':profile_ok,'observed_contacts':observed},'벽 기준선·바닥 마감 → 몰딩 상하단·전후면 / 세계 좌표',site.get('wall_survey') or profiles,guide,'벽 몰딩은 주방 걸레받이와 별도로 실측하세요. 실제 접촉은 현장 확인 근거를 기록하고, 근사 외곽만으로 막힘을 확정하지 않습니다.')
    add('motion.wall','벽 몰딩과 문 전체 개폐 경로','no_fit' if observed else 'unknown',{'official_hinge_curve':None},{'profiles_ready':profile_ok,'preview_candidates':[c for c in preview['contacts'] if str(c.get('obstacle','')).startswith('wall-moulding-')]},'높임 적용 후 문·손잡이·하단의 전 개폐 경로',profiles,manual,'다리 높임·이동·회전 후 다시 검사합니다. 공식 힌지 미확인 상태에서는 추정 경로가 비어도 통과하지 않습니다.')
    toe_ob=site.get('toe',{}).get('observation',{}) if isinstance(site.get('toe'),dict) else {}
    add('motion.toe_observed','걸레받이 실제 접촉 현장 확인','no_fit' if contact(toe_ob) and current(toe_ob) else 'unknown',{'actual_hinge_curve':None},toe_ob,'현재 높임·배치에서 문 하단과 걸레받이 접촉 지점',toe_ob,manual,'LG 담당자 또는 동일 실물의 실제 전 개폐 확인을 기록하세요. 접촉 없음 체크만으로 실제 궤적 치수를 채우지 않습니다.')
    u=site.get('utilities',{})
    for kind,connection in [('inlet','inlet_valve'),('drain','drain_branch')]:
        key=kind+'_route';r=u.get(key);r=r if isinstance(r,dict) else {};points=r.get('points_m');valid=isinstance(points,list) and len(points)>=2 and all(vec(p) for p in points)
        length=sum(math.dist(a,b) for a,b in zip(points,points[1:]))*1000 if valid else None
        ev=confirmed(r);conn=u.get(connection,{});end_ok=vec(conn.get('location_m')) and valid and math.dist(points[-1],conn['location_m'])<=1e-6
        seen=ev and confirmed(conn) and conn.get('present') is True and conn.get('accessible') is True and valid and r.get('whole_path_visible') is True and end_ok and r.get('cabinet_interior_verified') is True
        problem=ev and (r.get('kinked') is True or r.get('pinched') is True)
        work=[]
        if r.get('crosses_walkway') is True or r.get('crosses_island_gap') is True:work=['electrical_plumbing']
        flags=all(r.get(k) is False for k in ['kinked','pinched','crosses_walkway','crosses_island_gap'])
        state='no_fit' if problem else 'conditional' if ev and work else 'pass' if seen and flags else 'unknown'
        add('utilities.'+key,('급수' if kind=='inlet' else '배수')+' 연결점까지 실제 경로',state,{'endpoint_matches_connection':True,'full_path_required':True},{'polyline_length_mm':length,'connection_endpoint_matches':end_ok,'route':r},'제품 호스 출구 → 모든 굴곡·타공 → 연결점 (Y=바닥 높이)',r,manual,'통로 횡단·아일랜드 단절은 배관 작업을 검토하세요. 가구 내부가 안 보이거나 끝점·눌림·꺾임 미확인이면 재확인하세요.',work)
        limit=rules.get(kind+'_hose_mm');extension=rules.get(kind+'_extension');height_rule=rules.get(kind+'_connection_height_mm')
        reach='unknown' if not (seen and flags and finite(limit) and finite(length)) else 'pass' if length<=limit and r.get('needs_extension') is False else 'conditional'
        add('utilities.'+kind+'_reach',('급수' if kind=='inlet' else '배수')+' 모델별 길이·연장',reach,{'model_hose_length_mm':limit,'model_extension':extension,'faq_drain_policy_mm':5000 if kind=='drain' else None},{'required_path_length_mm':length,'needs_extension':r.get('needs_extension')},'제품 출구부터 실제 연결구까지, 서비스 여유 별도',r,{'model':manual,'policy':{'url':'https://www.lge.co.kr/story/useful-tip/dishwashers-faq','section':'호스 연장 시공 안내'}},'기본 길이·정확 SKU 연장 허용이 확인되기 전 적합으로 확정하지 않습니다. FAQ 5m를 기본 길이에 더하지 않습니다.')
        height=conn['location_m'][1]*1000 if vec(conn.get('location_m')) else None
        hs='unknown'
        if confirmed(conn) and finite(height) and (r.get('connection_height_mm') is None or r.get('connection_height_mm')==height) and isinstance(height_rule,dict) and all(finite(height_rule.get(k)) for k in ['min','max']):hs='pass' if height_rule['min']<=height<=height_rule['max'] else 'no_fit'
        add('utilities.'+kind+'_height',('급수' if kind=='inlet' else '배수')+' 연결 높이',hs,height_rule,{'connection_height_mm':height,'route_reported_height_mm':r.get('connection_height_mm')},'바닥 마감 → 연결구 중심 (경로 고점과 구분)',conn,manual,'정확 SKU의 연결 높이 범위와 경로 고점 조건을 확인하세요. 근거 없는 높이는 null입니다.')
    c=u.get('circuit',{});c=c if isinstance(c,dict) else {};socket=u.get('socket_usage',{});socket=socket if isinstance(socket,dict) else {};electrical=rules.get('electrical',{});esource=electrical.get('source') or manual
    ss='unknown'
    if confirmed(socket) and electrical.get('reviewed') is True:
        if socket.get('dishwasher_only') is False or socket.get('kind')=='power_strip' and any(socket.get(k) is False for k in ['new_strip','wired','grounded']):ss='no_fit'
        elif socket.get('kind')=='wall' and socket.get('dishwasher_only') is True:ss='pass'
        elif socket.get('kind')=='power_strip' and socket.get('dishwasher_only') is True and socket.get('new_strip') is True and socket.get('wired') is True and socket.get('grounded') is True and finite(socket.get('rating_a')):ss='pass' if socket['rating_a']>=electrical['power_strip_min_a'] else 'no_fit'
    add('utilities.socket_usage','전용 콘센트·멀티 콘센트 사용',ss,electrical,socket,'실제 연결 콘센트와 동시 연결 기기',socket,esource,'분기 회로와 콘센트 점유를 구분하세요. 설명서의 전용 콘센트 조건을 회로 전용이라는 뜻으로 확대하지 않습니다.')
    limit=c.get('verified_allowable_load_a');load=c.get('verified_simultaneous_load_a');professional=confirmed(c) and c.get('verified_by_electrician') is True
    both=professional and finite(limit) and limit>0 and finite(load) and load>=0
    topology=isinstance(c.get('shared_with'),list) and (c.get('dedicated_for_dishwasher') is True and not c['shared_with'] or c.get('dedicated_for_dishwasher') is False and bool(c['shared_with']))
    cs='no_fit' if both and load>limit else 'pass' if both and c.get('simultaneous_devices_confirmed') is True and topology else 'unknown'
    add('utilities.circuit','회로 공유·인덕션·오븐 동시 사용',cs,{'model_dedicated_circuit_requirement':electrical.get('dedicated_circuit_required'),'professional_verified_limit_a':limit},{'verified_simultaneous_load_a':load,'circuit':c},'분전반 분기 회로 → 실제 동시 사용 기기',c,esource,'연식·콘센트 개수·같은 브랜드로 판단하지 않습니다. 전기 담당자가 회로 구성·허용 부하와 실제 동시 부하를 확인해야 합니다.')
    maint=site.get('maintenance',{});maint=maint if isinstance(maint,dict) else {}
    av=maint.get('available_mm');required=maint.get('required_swept_mm');reliable=current(maint) and isinstance(maint.get('requires_furniture_removal'),bool) and confirmed(maint) and maint.get('reference_source')=='same_unit_measured' and maint.get('whole_path_measured') is True and maint.get('connections_release_verified') is True and finite(av) and av>=0 and finite(required) and required>0
    ms='no_fit' if contact(maint.get('observation')) and current(maint['observation']) else 'pass' if reliable and av>=required else 'no_fit' if reliable else 'unknown'
    mw=['furniture'] if maint.get('requires_furniture_removal') is True else []
    if mw and ms=='pass':ms='conditional'
    add('maintenance.extraction','정비용 제품 인출 공간',ms,{'official_required_sweep_mm':None,'same_unit_measured_sweep_mm':required},{'available_mm':av,'maintenance':maint},'현재 제품 전체 → 인출·회전 완료점 / 호스·전원 분리 접근',maint,manual,'문 공간 590mm나 본체 깊이를 정비 인출 거리로 대체하지 않습니다. 동일 실물 인출 전체 경로와 연결 분리 접근을 확인하세요.',mw)
    return rows

def enrich(domains,site):
    """Add requested four outcomes and work constraints, retaining legacy status/API IDs."""
    scope=site.get('work_scope');valid_scopes=['none','furniture','electrical_plumbing','unknown']
    if scope not in valid_scopes:scope='unknown'
    for domain in domains.values():
        for c in domain['checks']:
            work=c.setdefault('required_work',[])
            if c['status']=='conditional' and c['id'] in ['toe.guide_clearance','toe.fabrication','toe.upright']:work[:]=['furniture']
            if c['id']=='site.special_work' and c['status']=='conditional':work[:]=list(set('electrical_plumbing' if x.get('kind') in ['plumbing','electrical'] else 'furniture' for x in site.get('site',{}).get('special_work',[]) if x.get('completed') is not True))
            initial=c['status']
            if work and initial=='conditional':
                if scope=='none':c['status']='no_fit'
                elif scope=='unknown' or any(w!=scope for w in work):c['status']='unknown'
            c['work_scope']={'selected':scope,'required':work,'status_before_scope':initial,'permission_is_not_approval':True}
            c['outcome']=c['status'];c['outcome_label']=OUTCOMES[c['status']]
            c['reason']={'pass':'해당 항목에서 확인된 비교 조건을 충족했습니다. ','no_fit':'현재 확인된 필수 조건 또는 허용 범위에 맞지 않습니다. ','conditional':'완료되지 않은 선행 작업이 있습니다. ','unknown':'필요한 실측 또는 적용 근거가 미확인입니다. '}[c['status']]+str(c.get('next_action') or '')
            if c['id'] in ['utilities.circuit','utilities.socket_usage']:c['unit']='A'
            if c.get('input_evidence') is None:
                actual=c.get('actual');c['input_evidence']={k:actual.get(k) if isinstance(actual,dict) else None for k in ['source','confirmed','evidence']}
            elif isinstance(c['input_evidence'],str):c['input_evidence']={'source':None,'confirmed':None,'description':c['input_evidence']}
            if work:c['reason']+=' 공사 허용 범위: '+{'none':'무수정','furniture':'가구 일부 수정','electrical_plumbing':'전기·배관 검토','unknown':'모름'}[scope]+'. 선행 작업·완료 검증이 필요합니다.'
            c['measurement_points']=c.get('datum') or '해당 연결점·장애물 및 정확 SKU의 설치 기준면 현장 확인'
            c['comparison']={'required':c.get('reference'),'observed':c.get('actual'),'unit':c.get('unit')}
            c['prerequisites']=[] if c['status']=='pass' else ([{'trade':w,'action':c['reason'],'completed':False} for w in work] or [{'trade':'onsite_confirmation','action':c['reason'],'completed':False}])
