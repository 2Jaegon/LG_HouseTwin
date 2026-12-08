"""One evidence-aware result for layout, Hownee and purchase adapters. Units mm."""
import fnmatch,math,copy
try:
    from laundry_field_installation import evaluate_site,decorate_checks,observed
except ModuleNotFoundError:
    from field_installation import evaluate_site,decorate_checks,observed
GUIDE='https://www.lge.co.kr/story/setup-guide/washer-installation-guide'
LABELS={'fit':'검사한 항목 기준 적합','unknown':'확인 필요','no_fit':'현재 조건에서 불가','conditional':'조건부'}
def finite(v):return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)
def measured(row):return isinstance(row,dict) and row.get('source') in ['measured','scan','official_document']
def compatibility(lower,upper,kit,table,configuration=None):
    excluded=next((r for r in table['exclusions'] if (r.get('lower_pattern') and fnmatch.fnmatchcase(lower,r['lower_pattern'])) or (configuration and r.get('configuration')==configuration)),None)
    pair=next((r for r in table['pairs'] if r['lower']==lower and r['upper']==upper),None)
    if excluded:return {'status':'incompatible','kit_status':'not_applicable','bluetooth':'unverified','recommended_kit':None,'source':excluded['source'],'reason':'공식 제외 조건에 해당'}
    if not pair:return {'status':'needs_confirmation','kit_status':'needs_confirmation','bluetooth':'unverified','recommended_kit':None,'source':None,'reason':'해당 세탁기 × 건조기 × 설치 방식의 공식 근거 없음'}
    recommended=pair.get('recommended_kit');ks='missing' if not kit else 'selected_documented' if recommended==kit else 'needs_confirmation'
    return {'status':pair['compatibility'],'kit_status':ks,'bluetooth':pair.get('bluetooth','unverified'),'recommended_kit':recommended,'source':pair['source'],'reason':'공식 세트의 문서상 키트. 다른 키트의 물리적 불가를 의미하지 않음','mounting':pair.get('mounting',{})}
def reduce_status(checks):
    s=[c['status'] for c in checks]
    return 'no_fit' if 'no_fit' in s else 'unknown' if 'unknown' in s else 'conditional' if 'conditional' in s else 'fit'
def preview_sweep(contracts,group,site):
    if any(c.get('category')=='wash_tower' for c in contracts):
        expanded=[];expanded_poses=[];poses=group.get('poses',[])
        for i,c in enumerate(contracts):
            pose=poses[i] if i<len(poses) else {'origin_mm':[0,0,0],'yaw_rad':0}
            channels=c.get('motion',{}).get('preview',{}).get('doors',[]) if c.get('category')=='wash_tower' else []
            if not channels:expanded.append(c);expanded_poses.append(pose);continue
            for channel in channels:
                part=copy.deepcopy(c);part['category']='washer' if channel['key']=='washer' else 'dryer';part['_motion_channel']=channel['key'];part['motion']['preview']=channel;expanded.append(part);expanded_poses.append(pose)
        if any(c.get('category')=='wash_tower' for c in expanded):
            return {'status':'unknown','preview_only':True,'reason':'정확 원바디의 두 문 미리보기 정의도 확인 필요합니다.','sampled_angles':0,'hits':[],'swept_envelopes':[],'simultaneous_swept_enclosures_overlap_preview':None,'official_open_depths':[]}
        result=preview_sweep(expanded,{**group,'poses':expanded_poses},site);result['official_open_depths']=[c['motion']['official_open_depth'] for c in contracts];result['reason']='원바디 두 문을 별도 표본으로 표시합니다. 실제 축·각도·손잡이 경로 미확인으로 실제 간섭 통과 근거가 아닙니다.';return result
    obstacles=site.get('obstacles',[]);hits=[];sweeps=[];samples=0;poses=group.get('poses',[])
    for i,c in enumerate(contracts):
        p=c['motion']['preview'];pivot=p['pivot_m'];maxangle=p['angle_deg'];pose=poses[i] if i<len(poses) else {'origin_mm':[0,1005 if i==1 and group.get('mode')=='stacked' else 0,0],'yaw_rad':0}
        origin=pose.get('origin_mm',[0,0,0]);yaw=pose.get('yaw_rad',0);allpts=[]
        for deg in sorted(set([0,maxangle,*range(0,int(maxangle)+1,5)])):
            samples+=1;a=-math.radians(deg);pts=[]
            # Door circle including the rim thickness/handle enclosure, transformed at every sample.
            for k in range(64):
                t=k*math.tau/64
                for front in [c['outer_dimensions_mm']['depth']/2-110,c['outer_dimensions_mm']['depth']/2]:
                    radius=p.get('rim_radius_m',.292)*1000
                    x=radius*math.cos(t);y=pivot[1]*1000+radius*math.sin(t);xx=x-pivot[0]*1000;zz=front-pivot[2]*1000
                    qx=pivot[0]*1000+xx*math.cos(a)+zz*math.sin(a);qz=pivot[2]*1000-xx*math.sin(a)+zz*math.cos(a)
                    pts.append([origin[0]+qx*math.cos(yaw)+qz*math.sin(yaw),origin[1]+y,origin[2]-qx*math.sin(yaw)+qz*math.cos(yaw)])
            lo=[min(p[j] for p in pts) for j in range(3)];hi=[max(p[j] for p in pts) for j in range(3)];allpts+=pts
            for ob in obstacles:
                if all(lo[j]<ob['max_mm'][j] and hi[j]>ob['min_mm'][j] for j in range(3)):hits.append({'sku':c['sku'],'angle_deg':deg,'obstacle':ob.get('id'),'representation':'conservative sampled door enclosure','physical_verdict':False,**({'door_channel':c['_motion_channel']} if '_motion_channel' in c else {})})
        sweeps.append({'sku':c['sku'],'min_mm':[min(p[j] for p in allpts) for j in range(3)],'max_mm':[max(p[j] for p in allpts) for j in range(3)],'datum':'current placement coordinates','official':False,**({'door_channel':c['_motion_channel']} if '_motion_channel' in c else {})})
    simultaneous=None
    if len(sweeps)==2:simultaneous=all(sweeps[0]['min_mm'][j]<sweeps[1]['max_mm'][j] and sweeps[0]['max_mm'][j]>sweeps[1]['min_mm'][j] for j in range(3))
    return {'status':'unknown','preview_only':True,'reason':'실제 축·각도·손잡이 경로 미확인. 미리보기 간섭 미발견도 실제 통과 근거가 아님','sampled_angles':samples,'hits':hits,'swept_envelopes':sweeps,'simultaneous_swept_enclosures_overlap_preview':simultaneous,'official_open_depths':[c['motion']['official_open_depth'] for c in contracts]}
def _evaluate_base(contracts,group,site,table):
    mode=group.get('mode','standalone');dims=[c['outer_dimensions_mm'] for c in contracts];checks=[];combo={'status':'not_applicable','bluetooth':'not_applicable','recommended_kit':None};installed=None
    def add(id,status,reason,source=None,**data):checks.append({'id':id,'status':status,'reason':reason,'source':source,**data})
    if mode=='stacked':
        combo=compatibility(contracts[0]['sku'],contracts[1]['sku'],group.get('kit'),table,group.get('configuration'))
        if contracts[0]['category']!='washer' or contracts[1]['category']!='dryer':combo={**combo,'status':'incompatible','reason':'세탁기 아래·건조기 위만 허용'}
        if combo['status']=='incompatible':add('compatibility','no_fit',combo['reason'],combo.get('source'))
        elif combo['status']!='confirmed':add('compatibility','unknown',combo['reason'])
        if combo.get('kit_status')=='missing':add('kit','conditional','문서상 키트 '+str(combo['recommended_kit'])+' 확보·전문기사 설치 필요',combo.get('source'))
        elif combo.get('kit_status')=='needs_confirmation':add('kit','unknown','선택 키트 적용 확인 필요. 반대 키트가 물리적으로 불가하다는 근거 없음',combo.get('source'))
        mount=combo.get('mounting',{});installed=mount.get('installed_height_mm')
        if not mount.get('offset_m') or installed is None:add('assembly_transform','unknown','정확한 키트 조립 치수·기준점·설치 완료 높이 미확인. 직렬 배치는 미리보기',combo.get('source'))
    width=sum(d['width'] for d in dims) if mode=='parallel' else max(d['width'] for d in dims)
    # Unknown kit interfaces may change feet/mounting datums. The sum is display information only.
    height=installed if installed is not None else dims[0]['height'] if mode=='stacked' else max(d['height'] for d in dims)
    depth=max(d['depth'] for d in dims);lowerbound=mode=='stacked' and installed is None
    for axis,limit in [('width',width),('height',height),('depth',depth)]:
        row=site.get('space',{}).get(axis,{});value=row.get('value_mm');status='unknown'
        assembly_unknown=axis=='height' and lowerbound
        if finite(value) and measured(row):status='no_fit' if value<limit else 'unknown' if assembly_unknown else 'pass'
        add('closed_'+axis,status,'공식 닫힌 외형을 이용한 '+('아래 세탁기 자체의 필요 공간 검사. 직렬 설치 완료 높이는 미확인이며 두 단품 높이의 합으로 판정하지 않음' if assembly_unknown else '최소 외형 검사; 설치 여유 별도'),[c['sources']['product'] for c in contracts],actual=row,minimum_mm=limit,unit='mm',datum='유효 공간의 가장 좁은 지점',assembly_height_unverified=assembly_unknown,body_nominal_height_sum_mm_display_only=sum(d['height'] for d in dims) if assembly_unknown else None)
    if mode=='stacked':
        add('installed_height','unknown' if installed is None else 'pass','조합별 설치 완료 높이와 상부 여유를 별도 확인',combo.get('source'),installed_height_mm=installed)
    if mode=='parallel':add('parallel_gaps','unknown','중앙·양옆 간격, 수도 위치와 양쪽 문 동시 개방을 해당 모델 설명서로 확인')
    for c in contracts:
        installation=c.get('installation',{});profile=installation.get('profiles',{}).get('stacked' if mode=='stacked' else 'standalone');product_site=site.get('products',{}).get(c['sku'],{})
        if profile and installation.get('manual',{}).get('exact_support_current_link_verified') and isinstance(profile.get('wall_clearance_mm'),dict):
            for side,limit in profile['wall_clearance_mm'].items():
                if limit is None:continue
                row=product_site.get('wall_clearance',{}).get(side,{});value=row.get('value_mm');status='unknown'
                if measured(row) and finite(value):status='no_fit' if value<limit else 'pass'
                add(c['sku']+'.wall.'+side,status,'공식 설명서의 벽 이격. 제품 간 중앙 간격에 복사하지 않음',profile['source'],actual=row,minimum_mm=limit,unit='mm',datum=profile['source']['datum'])
        elif profile and profile.get('wall_clearance_mm') is None:
            add(c['sku']+'.wall_clearance_requirements','unknown','해당 설치 방식의 공식 이격 조건을 확인해야 합니다. 단독 또는 타 모델의 값을 복사하지 않습니다.',profile.get('source'),minimum_mm=None,unit='mm',datum='해당 배치 방식의 제품 각 면과 장애물 사이')
        power=product_site.get('power',{});electrical=installation.get('electrical',{})
        if measured(power) and electrical:
            required={'voltage_v':electrical['voltage_v'],'grounded':True,'dedicated_outlet':True}
            alternative_pending=bool(electrical.get('grounded_single_product_multi_outlet_option')) and power.get('dedicated_outlet') is False
            grounding_pending=bool(electrical.get('professional_grounding_alternative_review')) and power.get('grounded') is False
            wrong=[k for k,v in required.items() if power.get(k) is not None and power[k]!=v and not (k=='dedicated_outlet' and alternative_pending or k=='grounded' and grounding_pending)]
            status='no_fit' if wrong else 'pass' if not alternative_pending and not grounding_pending and all(k in power for k in required) and power.get('connection_verified') is True else 'unknown'
            reason='제품별 정격·접지·전용 콘센트와 실제 연결 확인'+(' · 이 모델 설명서의 단독 멀티 콘센트 예외 조건은 별도 확인이 필요하며 자동 통과하지 않습니다.' if alternative_pending else '')+(' · 이 모델의 전문 시공에 따른 보호·접지 대안은 적용 여부와 현장 전기 확인이 필요하며 자동 통과하지 않습니다.' if grounding_pending else '')
            add(c['sku']+'.electrical',status,reason,electrical['source'],actual=power)
        if c['category']=='washer' and installation.get('water_pressure_kpa'):
            pressure=product_site.get('water_pressure',{});value=pressure.get('value_kpa');rule=installation['water_pressure_kpa'];status='unknown'
            if measured(pressure) and finite(value):status='pass' if rule['min']<=value<=rule['max'] else 'no_fit'
            add(c['sku']+'.water_pressure',status,'공급 급수 수압; 핀 위치·호스 연결 확인은 별도',rule['source'],actual=pressure,unit='kPa')
    for id in ['delivery_route','service_access','floor_level','hose_plug_clearance','tap_projection']:
        row=site.get('conditions',{}).get(id,{})
        add(id,'no_fit' if measured(row) and row.get('violation') is True else 'unknown','모델별 공식 조건·현장 실측·기준점 확인 필요',row.get('evidence'))
    needed=['power']+(['water','drain'] if any(c['category']=='washer' for c in contracts) else [])
    if any(c['category']=='dryer' for c in contracts):needed.append('dryer_drain_mode')
    for id in needed:
        row=site.get('connections',{}).get(id,{})
        # A pin/boolean cannot establish the electrical rating, hose route or actual connection.
        status='no_fit' if measured(row) and row.get('official_violation') is True and row.get('evidence') else 'conditional' if row.get('source')=='planned' else 'unknown'
        reason='신설 예정 설비: 공사·연결 확인 필요' if status=='conditional' else '위치 핀만으로 연결 조건을 통과할 수 없음; 정격·접지·급배수 경로/연결·모델 적용 근거 필요';source=row.get('evidence')
        if id=='dryer_drain_mode':
            dryer=next(c for c in contracts if c['category']=='dryer');rule=dryer.get('installation',{}).get('dryer_drain_modes_verified')
            if rule and measured(row) and row.get('mode'):
                status='no_fit' if row['mode'] not in rule[mode] else 'pass' if row['mode']=='tank' else 'unknown';source=rule['source'];reason='직렬은 동봉 배수 호스 연결이 필요. 단독/병렬의 물통 선택에는 외부 배수구 연결을 요구하지 않음; 외부 호스는 실제 경로·높이·눌림을 추가 확인'
        add(id,status,reason,source,input=row)
    add('model_manual_clearances','unknown','문서의 필수 조건 중 현장 접근·바닥·연결·해당 방식 벽 고정의 남은 항목 확인 필요')
    if mode=='stacked':add('kit_level_wall_fix','unknown','선택한 설치 방식의 수평 조정·벽 고정 적용 여부와 가능 조건 확인 필요',combo.get('source'))
    motion=preview_sweep(contracts,group,site);add('door_actual_sweep','unknown',motion['reason'])
    status=reduce_status(checks)
    return {'schema_version':1,'mode':mode,'skus':[c['sku'] for c in contracts],'compatibility':combo,'site':{'status':status,'label':LABELS[status],'checks':checks},'motion':motion,'installed_height_mm':installed,'preview_only':mode=='stacked' and installed is None,'purchase_eligible':[c['commerce']['new_purchase_eligible'] for c in contracts],'statement':'검사한 항목 기준 결과. 최종 설치를 보장하지 않습니다.'}
def hownee_context(result):return result
def purchase_context(result):return result

def evaluate(contracts,group,site,table):
    """R4 adds field evidence without changing pair compatibility or preview mechanics."""
    tower=any(c.get('category')=='wash_tower' for c in contracts)
    if tower or group.get('mode')=='one_body':
        base={'schema_version':2,'mode':group.get('mode'),'skus':[c['sku'] for c in contracts],'compatibility':{'status':'not_applicable','bluetooth':'unverified','recommended_kit':None},'site':{'status':'unknown','label':'확인 필요','checks':[]},'motion':{'status':'unknown','preview_only':True,'reason':'정확한 원바디 SKU의 두 문 전체 기구 경로와 모델별 설치 조건 확인 필요','sampled_angles':0,'hits':[],'swept_envelopes':[],'simultaneous_swept_enclosures_overlap_preview':None,'official_open_depths':[]},'installed_height_mm':None,'preview_only':True,'purchase_eligible':[False for c in contracts],'statement':'검사한 항목 기준 결과. 최종 설치를 보장하지 않습니다.'}
        if len(contracts)==1 and contracts[0].get('category')=='wash_tower' and group.get('mode')=='one_body':
            c=contracts[0]
            for axis in ['width','height','depth']:base['site']['checks'].append({'id':'closed_'+axis,'status':'unknown','reason':'원바디 공식 닫힌 외형의 필요 공간 검사. 모델별 설치 여유·조정·작업 공간은 별도입니다.','source':c.get('sources',{}).get('product'),'actual':site.get('space',{}).get(axis,{}),'minimum_mm':c['outer_dimensions_mm'][axis],'unit':'mm','datum':'유효 공간의 가장 좁은 지점'})
            base['motion']=preview_sweep(contracts,group,site)
    elif not contracts or group.get('mode')=='stacked' and len(contracts)!=2:
        raise ValueError('단품 또는 세탁기/건조기 두 대의 올바른 배치 구성이 필요합니다.')
    else:base=_evaluate_base(contracts,group,site,table)
    field=evaluate_site(contracts,group,site)
    superseded={'delivery_route','service_access','floor_level','hose_plug_clearance','tap_projection','power','water','drain','dryer_drain_mode','model_manual_clearances'}
    checks={c['id']:c for c in base['site']['checks'] if c['id'] not in superseded and not c['id'].endswith('.electrical')}
    for c in field['checks']:checks[c['id']]=c
    group_signature=field['context']['group_pose_signature']
    for id in ['closed_width','closed_height','closed_depth']:
        c=checks.get(id)
        if not c:continue
        row=c.get('actual',{});fresh=not group.get('poses') or row.get('pose_signature')==group_signature
        if observed(row) and fresh and finite(row.get('value_mm')):
            c['status']='no_fit' if row['value_mm']<c['minimum_mm'] else 'unknown' if c.get('assembly_height_unverified') else 'pass'
        elif group.get('poses'):
            c.update(status='unknown',reason=c['reason']+' · 현재 배치에 대응한 실측 위치·입력 근거를 다시 확인하세요.',revalidation_required=True)
    all_checks=decorate_checks(list(checks.values()));status=reduce_status(all_checks)
    base.update(schema_version=2,assessment_revision='installation-r4',field_context=field['context'],field_installation_approval=False)
    base['site']={'status':status,'label':LABELS[status],'checks':all_checks,'groups':{RESULT_LABEL:[c['id'] for c in all_checks if c['status']==s] for s,RESULT_LABEL in [('pass','공간 충족'),('conditional','추가 작업 필요'),('no_fit','현재 조건 불가'),('unknown','확인 필요')]},'check_aliases':{'dryer_drain_mode':[c['id'] for c in all_checks if c['id'].endswith('.dryer_drain_mode')]}}
    return base
