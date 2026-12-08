"""Model-scoped site checks. Supplied evidence is not a field installation approval."""
from pathlib import Path
import copy,hashlib,json,math
from functools import lru_cache

RESULT_TYPES={'pass':'space_satisfied','conditional':'additional_work_required','no_fit':'not_possible_current','unknown':'needs_confirmation'}
RESULT_LABELS={'pass':'공간 충족','conditional':'추가 작업 필요','no_fit':'현재 조건 불가','unknown':'확인 필요'}
GEOMETRIC={'measured','scan','field_confirmed','site_inspection','official_document'}
HIDDEN={'field_confirmed','site_inspection','official_document'}
def finite(x):return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def obj(x):return x if isinstance(x,dict) else {}
def observed(row,hidden=False):
    row=obj(row)
    points=row.get('point_ids')
    return bool(row.get('source') in (HIDDEN if hidden else GEOMETRIC) and row.get('verified') is True and isinstance(row.get('evidence_ref'),str) and row['evidence_ref'].strip() and isinstance(row.get('datum'),str) and row['datum'].strip() and isinstance(points,list) and points and all(isinstance(p,str) and p.strip() for p in points) and row.get('state')!='planned')
def vector(p):return isinstance(p,list) and len(p)==3 and all(finite(x) for x in p)
def canonical_numbers(value):
    if finite(value):return float(round(value,9)) if value else 0.0
    if isinstance(value,list):return [canonical_numbers(x) for x in value]
    if isinstance(value,dict):return {k:canonical_numbers(v) for k,v in value.items()}
    return value
@lru_cache(maxsize=1)
def load_rules():
    here=Path(__file__).resolve()
    paths=[here.parent.parent/'dist/catalog/lg/laundry/site-installation-rules.json',here.parents[2]/'models/lg/laundry/shared/site-installation-rules.json']
    for p in paths:
        if p.is_file():return json.loads(p.read_text('utf8'))
    return {'models':{},'product_types':{},'common_source':None,'work_actions':[]}
def pose_signatures(contracts,group,site):
    out={}
    for i,c in enumerate(contracts):
        pose=group.get('poses',[])[i] if i<len(group.get('poses',[])) else {'origin_mm':None,'yaw_rad':None}
        raise_row=obj(obj(obj(site.get('products')).get(c['sku'])).get('floor')).get('base_raise',{})
        adjustment=obj(raise_row).get('value_mm')
        data={'sku':c['sku'],'mode':group.get('mode'),'kit':group.get('kit'),'pose':pose,'applied_adjustment_input_mm':adjustment if finite(adjustment) else 0}
        out[c['sku']]=hashlib.sha256(json.dumps(canonical_numbers(data),sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    return out
def decorate_checks(checks):
    """Old geometric checks retain IDs while gaining the same evidence envelope."""
    for c in checks:
        row=obj(c.get('input') or c.get('actual'));source=c.get('source');actual=row.get('value_mm',c.get('actual') if not isinstance(c.get('actual'),dict) else None)
        c.setdefault('result_type',RESULT_TYPES[c['status']]);c.setdefault('label',RESULT_LABELS[c['status']])
        c.setdefault('comparison',{'actual':actual,'required':c.get('minimum_mm'),'operator':'>=' if c.get('minimum_mm') is not None else None,'unit':c.get('unit'),'scope':'checked item only'})
        c.setdefault('measurement',{'datum':row.get('datum') or c.get('datum'),'point_ids':row.get('point_ids',[]),'coordinate_frame':row.get('coordinate_frame'),'location_confirmed':bool(row.get('datum') and row.get('point_ids'))})
        c.setdefault('input_evidence',copy.deepcopy(row));c.setdefault('official_sources',source if isinstance(source,list) else [source] if isinstance(source,dict) else [])
        c.setdefault('prerequisites',[] if c['status']=='pass' else ['해당 항목의 모델별 근거·실측 지점·현장 확인을 보완하세요.'])
        c.setdefault('current_status',c['status']);c.setdefault('work',{'allowed':None,'completed':False});c.setdefault('field_installation_approval',False)
    return checks

def evaluate_site(contracts,group,site,rules=None):
    rules=rules or load_rules();checks=[];signatures=pose_signatures(contracts,group,site);products=obj(site.get('products'));mode=group.get('mode','standalone');profiles=rules.get('models',{});common=rules.get('common_source')
    def emit(id,status,reason,source=None,row=None,actual=None,required=None,unit=None,operator=None,sku=None,action=None,**extra):
        row=obj(row);plan=obj(obj(site.get('work_plans')).get(id));permission=obj(site.get('work_permissions')).get(action);permission=obj(permission).get('allowed') if isinstance(permission,dict) else permission
        current=status;work={'action':action,'allowed':permission if isinstance(permission,bool) else None,'completed':False,'plan':copy.deepcopy(plan)}
        scope=plan.get('model_scope');targets=[sku] if sku else [c['sku'] for c in contracts];scoped=bool(targets) and (isinstance(scope,list) and all(s in scope for s in targets) or len(targets)==1 and scope==targets[0])
        surveyed_plan={**plan,'state':None}
        if status=='no_fit' and action in rules.get('work_actions',[]) and plan.get('action')==action and permission is True and observed(surveyed_plan,True) and (plan.get('state_of_work') or plan.get('state'))=='planned' and plan.get('feasible') is True and scoped:
            status='conditional';reason+=' · 허용된 사전 조사 계획의 작업 완료·재실측이 선행되어야 합니다.'
        item={'id':id,'sku':sku,'status':status,'current_status':current,'reason':reason,'source':source,'comparison':{'actual':actual,'required':required,'unit':unit,'operator':operator,'scope':'checked item only'},'measurement':{'datum':row.get('datum'),'point_ids':copy.deepcopy(row.get('point_ids',[])),'coordinate_frame':row.get('coordinate_frame'),'location_confirmed':bool(row.get('datum') and row.get('point_ids'))},'input_evidence':copy.deepcopy(row),'official_sources':[source] if isinstance(source,dict) else [],'prerequisites':[] if status=='pass' else ['부족한 공식 조건과 현장 근거를 확인하세요.'],'work':work,**extra}
        if status=='conditional':item['prerequisites']=['사용자 허용 범위 안에서 승인된 계획 작업 완료','모델 적용·연결·간섭·공간 재실측 및 현장 확인']
        checks.append(item);return item
    tower=any(c.get('category')=='wash_tower' for c in contracts)
    valid_kind=(len(contracts)==1 and mode=='one_body' and not group.get('kit')) if tower else mode!='one_body'
    emit('layout.product_kind','pass' if valid_kind else 'no_fit','워시타워는 별도 원바디이며 단품 두 대와 전용 키트의 조합으로 환산하지 않습니다.',common,actual={'mode':mode,'skus':[c['sku'] for c in contracts]},required='one_body' if tower else 'standalone/parallel/stacked')
    powers=[]
    for c in contracts:
        sku=c['sku'];p=obj(products.get(sku));profile=profiles.get(sku,{});sources=profile.get('sources',{});location=sources.get('location',common);floor_source=sources.get('floor',location);hose_source=sources.get('hose',location);electrical=sources.get('electrical',location)
        emit(sku+'.model_rules','pass' if profile.get('manual_verified') else 'unknown','정확 모델 설명서 연결을 확인했습니다.' if profile else '정확 원바디/SKU 설명서와 설치 방식 규칙이 필요합니다.',location,sku=sku)
        tap_cases=obj(profile.get('conditional_tap_clearance_mm'));tap_case=None
        if tap_cases:
            layout=obj(p.get('tap_layout'));tap_case=layout.get('case');known_case=observed(layout) and tap_case in tap_cases
            emit(sku+'.tap_layout','pass' if known_case else 'unknown','정확 모델 도면의 수도 위치를 구분합니다. 미확인 위치에 더 작은 이격을 선택하거나 왼쪽 도면을 오른쪽으로 임의 반전하지 않습니다.',location,layout,actual=tap_case,required=list(tap_cases),sku=sku)
            profile=copy.deepcopy(profile);profile['wall_clearance_mm']['standalone']=tap_cases[tap_case] if known_case else {}
            if not known_case:
                for side in ['rear','left','right']:emit(sku+'.wall.'+side,'unknown','수도 위치별 공식 도면 적용을 먼저 확인해야 합니다.',location,obj(obj(p.get('wall_clearance')).get(side)),required=None,unit='mm',sku=sku,documented_cases=tap_cases)
            minimum=obj(profile.get('minimum_site_height_mm_by_tap_case')).get(tap_case) if known_case else None;height=obj(obj(site.get('space')).get('height'));actual=height.get('value_mm');gs=hashlib.sha256(json.dumps(signatures,sort_keys=True,separators=(',',':')).encode()).hexdigest();fresh=not group.get('poses') or height.get('pose_signature')==gs and p.get('observation_pose_signature')==signatures.get(sku)
            status='pass' if minimum is not None and observed(height) and fresh and finite(actual) and actual>=minimum else 'no_fit' if minimum is not None and observed(height) and fresh and finite(actual) else 'unknown'
            emit(sku+'.space.minimum_height',status,'해당 수도 위치 도면의 마감 바닥부터 설치 공간 H프라임 높이입니다. 단품 높이 합이나 고정 상부110mm로 바꾸지 않습니다. 높이 조정과 실제 접근은 별도 검사합니다.',location,height,actual=actual,required=minimum,operator='>=',unit='mm',sku=sku)
        clearance=obj(profile.get('wall_clearance_mm')).get('stacked' if mode=='stacked' else 'standalone')
        if isinstance(clearance,dict):
            for side,minimum in clearance.items():
                if minimum is None:continue
                row=obj(obj(p.get('wall_clearance')).get(side));value=row.get('value_mm');st='pass' if observed(row) and finite(value) and value>=minimum else 'no_fit' if observed(row) and finite(value) and value<minimum else 'unknown'
                emit(sku+'.wall.'+side,st,'해당 모델·배치 방식의 벽 이격입니다. 제품 사이의 중앙 간격이나 다른 방식에 복사하지 않습니다.',location,row,actual=value,required=minimum,unit='mm',operator='>=',sku=sku)
        if profile.get('kind') in ['washer','wash_tower']:
            pressure=obj(p.get('water_pressure'));limits=profile.get('inlet',{}).get('pressure_kpa');v=pressure.get('value_kpa');trusted=observed(pressure) and pressure.get('source')!='scan';st='pass' if trusted and limits and finite(v) and limits[0]<=v<=limits[1] else 'no_fit' if trusted and limits and finite(v) else 'unknown'
            emit(sku+'.water_pressure',st,'실제 공급 수압을 확인합니다. 스캔이나 수도꼭지 위치만으로 수압을 확정하지 않습니다.',sources.get('water_pressure',sources.get('water')),pressure,actual=v,required=limits,unit='kPa',operator='between',sku=sku)
        floor=obj(p.get('floor'));level=obj(floor.get('level'));support=obj(floor.get('support'));step=obj(floor.get('step'));leg=obj(floor.get('leveling_leg'));raise_row=obj(floor.get('base_raise'))
        level_state='pass' if observed(level,True) and level.get('level') is True else 'no_fit' if observed(level,True) and level.get('level') is False else 'unknown'
        emit(sku+'.floor.level',level_state,'최종 조정 후 네 다리 접촉과 수평을 현장에서 확인해야 합니다.',floor_source,level,actual=level.get('level'),required=True,sku=sku,action='floor_leveling')
        state='pass' if observed(support,True) and all(support.get(k) is True for k in ['sufficient','all_feet_supported','subfloor_confirmed']) else 'no_fit' if observed(support,True) and any(support.get(k) is False for k in ['sufficient','all_feet_supported','subfloor_confirmed']) else 'unknown'
        emit(sku+'.floor.support',state,'단단한 바닥·하부 구조·모든 다리의 지지를 확인합니다. 스캔은 지지력이나 숨은 하부 구조를 확정하지 않습니다.',floor_source,support,actual={k:support.get(k) for k in ['sufficient','all_feet_supported','subfloor_confirmed']},required='현장 지지 조건 확인; 제조사 수치 하중은 미공개',sku=sku,action='floor_leveling',official_sources=[s for s in [location,floor_source] if isinstance(s,dict)])
        step_value=step.get('value_mm');step_state='pass' if observed(step) and finite(step_value) and step_value==0 else 'unknown'
        emit(sku+'.floor.step',step_state,'바닥 단차와 보정 부자재·현장 수평을 별도로 확인합니다. 공사 허용만으로 단차가 해소되지 않습니다.',floor_source,step,actual=step_value,required=profile.get('floor',{}).get('step_correction_max_mm'),unit='mm',sku=sku,action='floor_leveling')
        limit=profile.get('floor',{}).get('maximum_leveling_leg_extension_mm');extension=leg.get('value_mm')
        if limit is not None:
            state='unknown'
            if observed(leg) and finite(extension):state='pass' if 0<=extension<limit else 'no_fit'
            emit(sku+'.floor.leveling_leg',state,'이 모델은 수평 조정 다리를 10mm 이상 풀어야 한다면 설명서의 높이 조정판 사용·조립 확인이 필요합니다.',floor_source,leg,actual=extension,required=limit,unit='mm',operator='<',sku=sku,action='floor_leveling')
        power=obj(p.get('power'));powers.append((sku,power,electrical));req=profile.get('electrical',{})
        alternative=obj(req.get('grounded_single_product_multi_outlet_option'));alternative_pending=bool(alternative) and power.get('dedicated_outlet') is False
        grounding_alternative=obj(req.get('professional_grounding_alternative_review'));grounding_pending=bool(grounding_alternative) and power.get('grounded') is False
        trusted=observed(power,True);wrong=bool(req) and trusted and (power.get('voltage_v') is not None and req.get('voltage_v') is not None and power['voltage_v']!=req['voltage_v'] or power.get('connection_verified') is False or power.get('grounded') is False and not grounding_pending or power.get('dedicated_outlet') is False and not alternative_pending)
        good=trusted and req and power.get('voltage_v')==req.get('voltage_v') and all(power.get(k) is True for k in ['grounded','dedicated_outlet','connection_verified','hidden_wiring_confirmed']) and power.get('outlet_id')
        power_reason='제품별 정격·전용 콘센트·접지 내부 배선·실제 연결을 확인합니다. 외관 스캔이나 콘센트 핀은 전기 확인 근거가 아닙니다.'+(' 해당 모델은 새 접지형16A 이상 멀티 콘센트에 이 제품만 연결하는 공식 예외가 있으나, 이 경로의 실제 조건은 별도 확인 필요이며 자동 통과하지 않습니다.' if alternative_pending else '')+(' 해당 모델의 전문 시공에 따른 보호·접지 대안은 적용 여부와 현장 전기 확인이 필요하며 자동 통과하지 않습니다.' if grounding_pending else '')
        emit(sku+'.power.connection','no_fit' if wrong else 'pass' if good else 'unknown',power_reason,electrical,power,actual={k:power.get(k) for k in ['voltage_v','grounded','dedicated_outlet','outlet_id','circuit_id']},required=req or None,sku=sku,action='new_outlet_or_circuit',official_sources=[s for s in [electrical,alternative.get('source'),grounding_alternative.get('source')] if isinstance(s,dict)])
        clearance=obj(p.get('hose_plug_clearance'));trusted_clearance=observed(clearance,True);clear_keys=['hoses_clear','plug_and_cord_clear','tap_clear']
        clearance_state='pass' if trusted_clearance and all(clearance.get(k) is True for k in clear_keys) else 'no_fit' if trusted_clearance and any(clearance.get(k) is False for k in clear_keys) else 'unknown'
        emit(sku+'.hose_plug_clearance',clearance_state,'수도꼭지 돌출과 호스·플러그·코드가 본체 또는 벽에 눌리지 않는 실제 공간을 확인합니다. 벽 이격 수치만으로 대신하지 않습니다.',hose_source,clearance,actual={k:clearance.get(k) for k in clear_keys},required={k:True for k in clear_keys},sku=sku,action='remove_obstacle',official_sources=[s for s in [hose_source,electrical,location] if isinstance(s,dict)])
        kind=profile.get('kind',c.get('category'));channels=list(profile.get('connection_channels') or (['water','drain'] if kind in ['washer','wash_tower'] else []))
        if profile.get('optional_hot_connection_channel'):
            usage=obj(p.get('hot_water_use'));value=usage.get('mode');state='pass' if observed(usage) and value in ['used','not_used'] else 'unknown';emit(sku+'.water.hot_usage',state,'온수 사용 시 별도 온수 연결을 검사하고, 냉수만 사용할 때는 해당 모델의 냉수 최소 연결 조건을 따릅니다.',sources.get('water'),usage,actual=value,required=['used','not_used'],sku=sku)
            if value=='used':
                channels.append(profile['optional_hot_connection_channel']);pressure=obj(p.get('hot_water_pressure'));limits=obj(profile.get('inlet')).get('pressure_kpa');v=pressure.get('value_kpa');trusted=observed(pressure) and pressure.get('source')!='scan';state='pass' if trusted and limits and finite(v) and limits[0]<=v<=limits[1] else 'no_fit' if trusted and limits and finite(v) else 'unknown';emit(sku+'.water_hot_pressure',state,'온수 사용 시 별도 온수 공급의 실제 수압도 확인합니다.',sources.get('water_pressure',sources.get('water')),pressure,actual=v,required=limits,unit='kPa',operator='between',sku=sku)
        if profile.get('cold_branch_assembly_required'):
            branch=obj(p.get('cold_branch_assembly'));state='pass' if observed(branch,True) and branch.get('verified_connection') is True else 'no_fit' if observed(branch,True) and branch.get('verified_connection') is False else 'unknown';emit(sku+'.water.branch_assembly',state,'세탁부 냉수·건조부 급수·수도 연결 호스의 분기와 패킹을 공식 순서에 따라 실제 확인해야 합니다.',sources.get('water'),branch,actual=branch.get('verified_connection'),required=True,sku=sku)
        if profile.get('water_connection_assembly_required'):
            connection=obj(p.get('water_connection_assembly'));state='pass' if observed(connection,True) and connection.get('verified_connection') is True else 'no_fit' if observed(connection,True) and connection.get('verified_connection') is False else 'unknown';emit(sku+'.water.connection_assembly',state,'세탁부 냉수·사용하는 온수의 실제 연결과 고무 패킹을 확인합니다.',sources.get('water'),connection,actual=connection.get('verified_connection'),required=True,sku=sku,action='replace_hose')
        if profile.get('drain_bundle_required') or profile.get('cold_branch_assembly_required'):
            bundle=obj(p.get('drain_bundle'));state='pass' if observed(bundle,True) and bundle.get('secured') is True else 'no_fit' if observed(bundle,True) and bundle.get('secured') is False else 'unknown';emit(sku+'.drain.bundle',state,'세탁부와 건조부 배수 호스를 묶어 고정한 실제 상태를 확인합니다.',hose_source,bundle,actual=bundle.get('secured'),required=True,sku=sku)
        if kind=='wash_tower':
            dryer_power=obj(p.get('power_dryer'));powers.append((sku+'.dryer',dryer_power,electrical));documented=req.get('official_connection_configuration_verified') is True
            wrong=documented and observed(dryer_power,True) and (dryer_power.get('voltage_v') is not None and dryer_power['voltage_v']!=req.get('voltage_v') or dryer_power.get('connection_verified') is False);good=documented and observed(dryer_power,True) and dryer_power.get('voltage_v')==req.get('voltage_v') and all(dryer_power.get(k) is True for k in ['grounded','dedicated_outlet','connection_verified','hidden_wiring_confirmed']) and dryer_power.get('outlet_id')
            emit(sku+'.power.dryer_connection','no_fit' if wrong else 'pass' if good else 'unknown','건조부 전원 관측을 별도 기록합니다. 실제 플러그 수·모델별 연결 구성과 회로가 미확인이면 두 입력만으로 제조 조건을 확정하지 않습니다.',electrical,dryer_power,actual=dryer_power,required=req.get('required_connection_count'),sku=sku)
            emit(sku+'.power.model_configuration','pass' if documented else 'unknown','원바디 모델의 공식 전원 연결 구성·접속점 수와 각 정격의 확인 여부입니다.',electrical,actual=req.get('required_connection_count'),required='exact model documented connection configuration',sku=sku)
        if kind in ['dryer','wash_tower']:
            selection=obj(p.get('dryer_drain_mode') or obj(site.get('connections')).get('dryer_drain_mode'));selected=selection.get('mode');allowed=obj(profile.get('dryer_modes')).get(mode)
            if selected in ['', 'unknown', 'needs_confirmation']:selected=None
            st='pass' if allowed and selected in allowed else 'no_fit' if allowed and selected else 'unknown'
            emit(sku+'.dryer_drain_mode',st,'배수 방식의 모델/설치 방식 허용 여부입니다. 물통/호스 실제 연결 상태는 별도 검사합니다.',hose_source,selection,actual=selected,required=allowed,sku=sku)
            if selected!='tank':channels.append('dryer_drain' if kind=='wash_tower' else 'drain')
            elif selected in (allowed or []):
                tank=obj(p.get('tank_connection'));emit(sku+'.tank_connection','pass' if observed(tank,True) and tank.get('connected') is True else 'unknown','물통 배수 시 외부 배수구를 요구하지 않지만 물통과 내부 연결 상태를 확인합니다.',hose_source,tank,actual=tank.get('connected'),required=True,sku=sku)
        steam=profile.get('steam_supply')
        if kind=='dryer' and steam:
            selection=obj(p.get('steam_water_mode'));selected=selection.get('mode');selected=None if selected in ['', 'unknown'] else selected;allowed=steam.get('modes',[]);water_source=sources.get('water',location)
            state='pass' if selected=='external_hose' and selected in allowed else 'no_fit' if selected and selected not in allowed else 'unknown'
            emit(sku+'.steam_water_mode',state,'스팀 급수 방식 선택입니다. 외부 급수는 별도 실제 연결점·경로·호스 조건을 확인합니다. 급수통은 모델별 전환 및 내부 연결 상태가 확인될 때까지 보류합니다.',water_source,selection,actual=selected,required=allowed,sku=sku)
            if selected=='external_hose':channels.append('water')
            elif selected=='tank':emit(sku+'.steam_tank_conversion','unknown','정확 모델의 급수통 전환 절차·내부 연결·실제 사용 가능 상태를 확인해야 합니다. 급수통 선택만으로 통과하지 않습니다.',steam.get('source',water_source),selection,sku=sku)
        for channel in dict.fromkeys(channels):
            water_channel=channel in ['water','dryer_water','water_hot'];channel_source=sources.get('water',location) if water_channel else hose_source
            connection=obj(obj(p.get('connections')).get(channel));facility=obj(obj(site.get('connection_points')).get(connection.get('facility_id')));port=obj(connection.get('product_point'));path=obj(connection.get('path'));points=path.get('points_mm');expected_kind='water' if water_channel else 'drain';stale=path.get('pose_signature')!=signatures[sku]
            trusted=observed(path) and observed(port) and observed(facility);good_points=isinstance(points,list) and len(points)>=2 and all(vector(x) for x in points);ports=vector(port.get('position_mm')) and vector(facility.get('position_mm'));frames=[r.get('coordinate_frame') for r in [path,port,facility]];endpoints=bool(all(isinstance(f,str) and f.strip() for f in frames) and len(set(frames))==1 and good_points and ports and points[0]==port['position_mm'] and points[-1]==facility['position_mm'])
            if trusted and facility.get('kind')!=expected_kind:state='no_fit'
            elif trusted and endpoints and not stale:state='pass'
            else:state='unknown'
            length=sum(math.dist(a,b) for a,b in zip(points,points[1:])) if good_points else None
            emit(sku+'.'+channel+'.route',state,'별도 설비 연결점과 제품 연결점, 굴곡을 포함한 실제 경로를 확인합니다. 제품 이동/회전/높이 변경 후 기존 경로 확인은 재사용하지 않습니다.',channel_source,path,actual={'facility_id':connection.get('facility_id'),'path_length_mm':length,'endpoint_match':endpoints},required={'kind':expected_kind,'pose_signature':signatures[sku]},unit='mm',sku=sku,action='relocate_water' if water_channel else 'relocate_drain',revalidation_required=stale,expected_pose_signature=signatures[sku])
            hose=obj(connection.get('hose'));usable=hose.get('usable_length_mm');reach='unknown'
            if state=='pass' and observed(hose,True) and finite(usable) and usable>0:reach='pass' if length<=usable else 'no_fit'
            emit(sku+'.'+channel+'.reach',reach,'경로의 직선 거리 대신 굴곡을 포함한 경로 길이와 현장 확인된 실제 사용 가능 호스 길이를 비교합니다. 이 비교는 제조사 최대 연장 길이 승인이 아닙니다.',channel_source,hose,actual=length,required=usable,operator='<=',unit='mm',sku=sku,action='replace_hose')
            published=profile.get('inlet' if water_channel else 'drain',{}).get('manufacturer_total_hose_limit_mm')
            emit(sku+'.'+channel+'.hose_spec','unknown','별매 호스 한 개의 명목 길이를 조립 후 총 길이로 합산하지 않습니다. 정품·모델 적용·연결기 손실·최대 연장 조건의 공식 확인이 필요합니다.',sources.get('water_parts',channel_source) if water_channel else sources.get('hose_parts',channel_source),hose,actual={'configuration_id':hose.get('configuration_id'),'genuine':hose.get('genuine'),'model_match':hose.get('model_match')},required={'manufacturer_total_hose_limit_mm':published},unit='mm',sku=sku)
            cond=obj(connection.get('condition'));req_keys=['not_kinked','not_crushed']+([] if water_channel else ['not_submerged']);st='pass' if observed(cond,True) and all(cond.get(k) is True for k in req_keys) else 'no_fit' if observed(cond,True) and any(cond.get(k) is False for k in req_keys) else 'unknown'
            emit(sku+'.'+channel+'.condition',st,'호스 꺾임·눌림·배수 끝 잠김을 현장에서 확인합니다.',channel_source,cond,actual={k:cond.get(k) for k in req_keys},required={k:True for k in req_keys},sku=sku,action='relocate_water' if water_channel else 'relocate_drain')
            if channel=='drain' and obj(profile.get('drain')).get('rear_retainer_must_stay') is True:
                intact=cond.get('rear_retainer_intact');trusted_retainer=observed(cond,True)
                status='pass' if trusted_retainer and intact is True else 'no_fit' if trusted_retainer and intact is False else 'unknown'
                emit(sku+'.drain.rear_retainer',status,'제품 후면 배수호스 고정부를 제거하거나 자르지 않아야 합니다. 고정부의 실제 상태를 확인하고 훼손 시 LG 서비스 확인이 필요합니다.',channel_source,cond,actual=intact,required=True,sku=sku)
            if not water_channel and obj(profile.get('drain')).get('end_on_floor_required') is True:
                contact=cond.get('end_on_floor');trusted_contact=observed(cond,True);status='pass' if trusted_contact and contact is True else 'no_fit' if trusted_contact and contact is False else 'unknown'
                emit(sku+'.'+channel+'.end_on_floor',status,'배수 끝의 실제 바닥 접촉 조건입니다.500mm 이하라는 높이 비교만으로 접촉을 확정하지 않습니다.',channel_source,cond,actual=contact,required=True,sku=sku,action='relocate_drain')
            h=facility.get('height_mm');drain_rule=profile.get('drain',{}) if not water_channel else {};limit=drain_rule.get('max_end_height_mm');height_trusted=observed(facility) and not stale and facility.get('height_datum')==drain_rule.get('height_datum')=='finished_floor';st='pass' if height_trusted and finite(h) and limit is not None and 0<=h<=limit else 'no_fit' if height_trusted and finite(h) and limit is not None and (h<0 or h>limit) else 'unknown'
            emit(sku+'.'+channel+'.height',st,'마감 바닥 기준 설비 접속 끝의 높이입니다. 건조기의 ‘제품 높이보다 낮게’ 문구는 직렬 장착 기준면이 확인되기 전 임의 mm 값으로 바꾸지 않습니다.',channel_source,facility,actual=h,required=limit,operator='<=' if limit is not None else None,unit='mm',sku=sku,action='relocate_water' if water_channel else 'relocate_drain')
        if channels:
            hidden=obj(p.get('hidden_pipes'));st='pass' if observed(hidden,True) and hidden.get('clear') is True else 'no_fit' if observed(hidden,True) and hidden.get('clear') is False else 'unknown';emit(sku+'.hidden_pipes',st,'스캔으로 숨은 급배수관의 상태·연결 가능성을 확정하지 않습니다.',hose_source,hidden,actual=hidden.get('clear'),required=True,sku=sku)
        for name in profile.get('access_required',['door_full_sweep','drawer','filter','service_pullout']):
            access_source=sources.get('access',location);access_sources=[access_source]
            if location not in access_sources:access_sources.append(location)
            if name=='steam_fill_tank' and obj(profile.get('steam_supply')).get('source') not in access_sources:access_sources.append(obj(profile.get('steam_supply')).get('source'))
            row=obj(obj(p.get('access')).get(name));fresh=row.get('pose_signature')==signatures[sku];trusted=observed(row,True) and fresh and row.get('method')=='physical_function_test';full=all(row.get(k) is True for k in ['closed_checked','middle_checked','mechanical_stop_checked']) if name.endswith('door_full_sweep') else row.get('operation_checked') is True
            st='pass' if trusted and full and row.get('clear') is True else 'no_fit' if trusted and row.get('clear') is False else 'unknown'
            emit(sku+'.access.'+name,st,'현재 배치에서 '+name+'의 실제 동작·접근 경로를 확인합니다. 추정 GLB 각도·공식 단품 열린 깊이는 전체 경로 확인을 대신하지 않습니다.',access_source,row,actual=row.get('clear'),required='기계적 끝점/중간 구간 및 실제 작업 경로' if name=='door_full_sweep' else '실제 개방·분리 또는 정비 인출 경로',sku=sku,action='remove_obstacle',revalidation_required=not fresh,official_sources=[s for s in access_sources if isinstance(s,dict)])
    # Same outlet is an explicit conflict; same/unknown circuit needs a separate electrical assessment.
    trusted=all(observed(p,True) and (not group.get('poses') or obj(products.get(sku.split('.')[0])).get('observation_pose_signature')==signatures.get(sku.split('.')[0])) for sku,p,_ in powers);outlets=[p.get('outlet_id') for _,p,_ in powers];circuits=[p.get('circuit_id') for _,p,_ in powers]
    same_outlet=trusted and all(outlets) and len(set(outlets))<len(outlets) and not tower;circuit_good=trusted and all(circuits) and len(set(circuits))==len(circuits) and all(p.get('hidden_wiring_confirmed') is True for _,p,_ in powers)
    power_rows=[p for _,p,_ in powers];circuit_evidence={'source':'combined_observations','verified':trusted,'evidence_ref':' / '.join(str(p.get('evidence_ref','')) for p in power_rows),'datum':' / '.join(str(p.get('datum','')) for p in power_rows),'point_ids':list(dict.fromkeys(q for p in power_rows for q in p.get('point_ids',[]))),'products':{s:copy.deepcopy(p) for s,p,_ in powers}}
    emit('electrical.circuit_sharing','no_fit' if same_outlet else 'pass' if circuit_good else 'unknown','같은 콘센트 동시 연결은 전용 콘센트 조건과 충돌합니다. 같은 회로라는 이유만으로 불가를 단정하지 않으며, 회로·허용 부하·전용 전원 조건은 현장 전기 확인이 필요합니다.',powers[0][2] if powers else common,circuit_evidence,actual={'outlet_ids':outlets,'circuit_ids':circuits},required='회로 및 내부 배선 확인; 공유 회로의 모델별 허용 부하는 미확인',official_sources=[s for _,_,s in powers if isinstance(s,dict)])
    # For an unverified stack, only the lower washer's own envelope is a necessary condition.
    lower=contracts[0] if contracts else {};floor=obj(obj(products.get(lower.get('sku'))).get('floor'));lift=obj(floor.get('base_raise'));lift_value=lift.get('value_mm');known_lift=observed(lift) and finite(lift_value) and lift_value>=0;dimensions=[c.get('outer_dimensions_mm',{}) for c in contracts];base_height=lower.get('outer_dimensions_mm',{}).get('height',0) if mode=='stacked' else max((d.get('height',0) for d in dimensions),default=0);ceiling=obj(obj(site.get('space')).get('height'));top=obj(obj(profiles.get(lower.get('sku'),{}).get('wall_clearance_mm')).get('standalone')).get('top') if mode!='stacked' else None
    needed=base_height+lift_value+(top or 0) if known_lift else None;actual=ceiling.get('value_mm');group_signature=hashlib.sha256(json.dumps(signatures,sort_keys=True,separators=(',',':')).encode()).hexdigest();height_fresh=not group.get('poses') or ceiling.get('pose_signature')==group_signature and obj(products.get(lower.get('sku'))).get('observation_pose_signature')==signatures.get(lower.get('sku'));st='no_fit' if height_fresh and known_lift and observed(ceiling) and finite(actual) and actual<needed else 'pass' if height_fresh and known_lift and observed(ceiling) and finite(actual) and mode!='stacked' and top is not None else 'unknown'
    if mode=='parallel':
        requirements=[];adjustments={};all_fresh=not group.get('poses') or ceiling.get('pose_signature')==group_signature
        for unit in contracts:
            s=unit['sku'];p=obj(products.get(s));row=obj(obj(p.get('floor')).get('base_raise'));value=row.get('value_mm');unit_top=obj(obj(profiles.get(s,{}).get('wall_clearance_mm')).get('standalone')).get('top');adjustments[s]=row
            if observed(row) and finite(value) and value>=0 and unit_top is not None:requirements.append(unit['outer_dimensions_mm']['height']+value+unit_top)
            all_fresh=all_fresh and (not group.get('poses') or p.get('observation_pose_signature')==signatures[s])
        needed=max(requirements) if requirements else None;lift=adjustments
        st='no_fit' if all_fresh and observed(ceiling) and finite(actual) and needed is not None and actual<needed else 'pass' if all_fresh and observed(ceiling) and finite(actual) and len(requirements)==len(contracts) else 'unknown'
    height_reason='원바디 본체 높이와 현장에서 확인한 높이 조정값으로 상부 경계를 검사합니다. 공식 설치 공간 높이와 실제 문·정비 접근은 별도이며, 상부 여유가 미확인이면 확인이 필요합니다.' if mode=='one_body' else '높이 조정 후 상부 경계를 다시 비교합니다. 직렬 조립 치수가 없으면 아래 세탁기 자체의 필요 공간만 검사하고 전체 설치 높이는 보류합니다. 두 단품 높이의 합은 판정 기준으로 사용하지 않습니다.'
    emit('height.after_adjustment',st,height_reason,profiles.get(lower.get('sku'),{}).get('sources',{}).get('location',common),ceiling,actual=actual,required=needed,operator='>=',unit='mm',lower_bound_only=mode=='stacked',base_raise_input=lift)
    checks[-1]['comparison']['lower_bound_only']=mode=='stacked'
    delivery=obj(site.get('delivery_route'));segments=delivery.get('segments',[]);delivery_state='unknown';details=[]
    if observed(delivery) and delivery.get('complete') is True and delivery.get('transport_state')=='bare' and isinstance(segments,list) and segments:
        statuses=[]
        for seg in segments:
            seg=obj(seg);orientation=seg.get('orientation');dims=[c['outer_dimensions_mm'] for c in contracts];w=max(d['width'] if orientation=='front_first' else d['depth'] for d in dims);h=max(d['height'] for d in dims);valid=observed(seg) and orientation in ['front_first','side_first'] and finite(seg.get('width_mm')) and finite(seg.get('height_mm'));st='no_fit' if valid and (seg['width_mm']<w or seg['height_mm']<h) else 'pass' if valid and seg.get('turns') is False else 'unknown';statuses.append(st);details.append({'segment_id':seg.get('id'),'actual_width_mm':seg.get('width_mm'),'required_width_mm':w,'actual_height_mm':seg.get('height_mm'),'required_height_mm':h,'status':st,'measurement':seg})
        delivery_state='no_fit' if 'no_fit' in statuses else 'pass' if statuses and all(x=='pass' for x in statuses) else 'unknown'
    emit('delivery.path',delivery_state,'설치 자리와 별도로 엘리베이터·문틀·복도·회전 구간의 전체 반입 경로를 확인합니다. 포장 치수·분해·기울임·회전 경로가 미확인이면 통과시키지 않습니다.',common,delivery,actual=details,required='전 구간·반입 상태·방향·회전 간섭 확인',unit='mm',action='door_or_frame_work')
    if mode in ['stacked','one_body']:
        workspace=obj(site.get('assembly_workspace'));emit('assembly.workspace','unknown','직렬 조립/원바디 결합 작업 공간과 작업자 이동·탈출 통로를 반입 경로와 별도로 확인해야 합니다. 정확한 조합별 작업 최소 치수는 미확인입니다.',common,workspace,actual={k:workspace.get(k) for k in ['width_mm','height_mm','depth_mm','crew_count']},required=None,unit='mm')
        if tower:
            escape=obj(workspace.get('technician_escape'));value=escape.get('value_mm');main=contracts[0] if contracts else {};model_profile=obj(profiles.get(main.get('sku')));layout=obj(obj(products.get(main.get('sku'))).get('tap_layout'));cases=obj(model_profile.get('conditional_tap_clearance_mm'));minimum=obj(cases.get('rear')).get('left') if observed(layout) and layout.get('case')=='rear' else None;fresh=not group.get('poses') or workspace.get('pose_signature')==group_signature;trusted=observed(escape) and fresh
            st='pass' if minimum is not None and trusted and finite(value) and value>=minimum and escape.get('clear') is True else 'no_fit' if minimum is not None and trusted and (finite(value) and value<minimum or escape.get('clear') is False) else 'unknown'
            emit('assembly.technician_escape',st,'후면 수도 도면의 왼쪽 공간과 실제 작업자 퇴출 통로를 함께 확인합니다. 정확 모델 도면/수도 위치가 없으면 일반 예시300mm를 통과 근거로 쓰지 않습니다.',obj(model_profile.get('sources')).get('location',common),escape,actual={'width_mm':value,'clear':escape.get('clear')},required=minimum,unit='mm',operator='>=')
    # Local surveys cannot follow a product to a different floor/outlet/obstacle location.
    local_parts=['.floor.level','.floor.support','.floor.step','.floor.leveling_leg','.power.connection','.power.dryer_connection','.hose_plug_clearance','.hidden_pipes','.wall.','.tap_layout','.water_pressure','.water_hot_pressure','.condition','.end_on_floor','.branch_assembly','.water.connection_assembly','.drain.bundle','.drain.rear_retainer']
    if group.get('poses'):
        for check in checks:
            sku=check.get('sku');p=obj(products.get(sku));marked=p.get('observation_pose_signature');local=any(part in check['id'] for part in local_parts)
            if local and check['status'] in ['pass','no_fit','conditional'] and marked!=signatures.get(sku):
                check.update(status='unknown',current_status='unknown',reason=check['reason']+' · 현장 관측 위치가 현재 배치와 일치하는지 재확인하세요.',revalidation_required=True)
    group_signature=hashlib.sha256(json.dumps(signatures,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return {'checks':decorate_checks(checks),'context':{'pose_signatures':signatures,'group_pose_signature':group_signature,'evaluated_poses':copy.deepcopy(group.get('poses',[])),'product_type':'wash_tower_one_body' if tower else 'separate_units','field_inspection_performed_by_code':False,'installation_approval':False,'numeric_tolerance_is_manufacturer_tolerance':False}}
