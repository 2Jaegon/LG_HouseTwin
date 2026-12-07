"""One authoritative, conservative installation evaluator shared by HouseTwin services.

No LLM verdicts. Product envelope, measured openings, preview motion and transport
are independent. Unknown hardware never acquires approval from a clear GLB sweep.
"""
import math
from dishwasher_toe import toe_checks, pose_matches
from dishwasher_site_rules import additional_checks, wall_obstacles, enrich, confirmed, contact
LABEL={'no_fit':'불가','conditional':'조건부','unknown':'확인 필요','fit':'검사한 항목 기준 적합'}

def finite(v):return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)
def aggregate(checks):
    statuses={c['status'] for c in checks}
    return 'no_fit' if 'no_fit' in statuses else 'unknown' if 'unknown' in statuses else 'conditional' if 'conditional' in statuses else 'fit'
def official_approval(obj,sku,trusted_records):
    # A field supplied by the room/user cannot certify a manufacturer rule merely
    # by containing an LG URL. Only reviewed records from the SKU contract apply.
    if not isinstance(obj,dict) or obj.get('sku')!=sku:return False
    record=next((r for r in trusted_records if r.get('id')==obj.get('approval_id') and r.get('sku')==sku and r.get('verified') is True),None)
    return bool(record and isinstance(record.get('source'),dict) and record['source'].get('url','').startswith(('https://www.lge.co.kr/','https://gscs-b2c.lge.com/','https://gscs-manual.lge.com/')) and len(record.get('document_sha256',''))==64)

def minimum(opening,axis):
    opening=opening if isinstance(opening,dict) else {}
    values=opening.get(axis,[])
    if not isinstance(values,list):return None,[], '측정값 목록 누락'
    valid=[v for v in values if isinstance(v,dict) and finite(v.get('value')) and v['value']>0 and v.get('unit')=='mm' and v.get('source') in ['measured','scan','drawing','design'] and v.get('from') and v.get('to') and v.get('confirmed') is True]
    if len(valid)<2 or len(valid)!=len(values) or opening.get('sampling_complete') is not True:return None,values,'앞/뒤·상/하의 유효 최소값 또는 측정 기준면 미확인'
    measured=[v for v in valid if v['source']=='measured'];scanned=[v for v in valid if v['source']=='scan']
    if measured and scanned and any(abs(a['value']-b['value'])>1e-6 and a['from']==b['from'] and a['to']==b['to'] for a in measured for b in scanned):return None,values,'동일 기준면의 실측과 스캔이 불일치: 현장 재확인 필요'
    return min(v['value'] for v in valid),values,None

def sweep(meta,obstacles,angles=None,vertical_offset_m=0):
    """Conservative per-interval boxes enclose rotation of door/handle/lower edge.

    The angular-step padding is r*delta, a bound on displacement of every point.
    Contacts are candidates until the exact SKU motion and obstacle measurement
    are confirmed. World obstacles must already be transformed to product axes.
    """
    p=meta['motion']['preview'];pivot=p['pivot_m'];max_deg=p['max_deg'];angles=angles if angles is not None else [i*.5 for i in range(int(max_deg*2)+1)]
    bottom=p.get('door_bottom_m',pivot[1])
    contacts=[];parts={'door':([-.298,bottom,.211],[.298,.808,.2835]),'handle':([-.295,.740,.258],[.295,.759,.2835]),'lower_edge':([-.298,bottom,.252],[.298,bottom+.012,.2835])}
    previous=None
    for deg in angles:
        a=math.radians(deg);co,si=math.cos(a),math.sin(a)
        for name,(lo,hi) in parts.items():
            pts=[]
            for x in [lo[0],hi[0]]:
                for y in [lo[1],hi[1]]:
                    for z in [lo[2],hi[2]]:
                        yy,zz=y-pivot[1],z-pivot[2];pts.append([x,pivot[1]+yy*co-zz*si+vertical_offset_m,pivot[2]+yy*si+zz*co])
            pad=0 if previous is None or len(angles)==2 else .75*math.radians(abs(deg-previous))
            mn=[min(p[i] for p in pts)-(pad if i else 0) for i in range(3)];mx=[max(p[i] for p in pts)+(pad if i else 0) for i in range(3)]
            for ob in obstacles:
                if not isinstance(ob,dict) or len(ob.get('min_m',[]))!=3 or len(ob.get('max_m',[]))!=3:continue
                if not all(finite(v) for v in [*ob['min_m'],*ob['max_m']]):continue
                if all(mn[i]<=ob['max_m'][i] and mx[i]>=ob['min_m'][i] for i in range(3)):
                    contacts.append({'part':name,'obstacle':ob.get('id'),'angle_deg':deg,'candidate_only':True})
        previous=deg
    return {'status':'potential_contact' if contacts else 'no_visible_contact','contacts':contacts,'angles':len(angles),'preview_vertical_offset_m':vertical_offset_m,'interval_padding':'radius * angle_step; conservative swept enclosure','official_motion_verified':False,'installation_pass':False,'label':'미리보기에서 접촉 가능' if contacts else '미리보기에서 충돌이 보이지 않음'}

def rack_sweep(meta,obstacles,key,vertical_offset_m=0):
    p=meta['motion']['preview'];e=p.get('rack_envelopes_m',{}).get(key)
    if not e:return {'status':'unknown','contacts':[],'reason':'랙 외곽 기록 누락'}
    lo=e['min'].copy();hi=e['max'].copy();lo[1]+=vertical_offset_m;hi[1]+=vertical_offset_m;hi[2]+=p['rack_travel_m'][key];contacts=[]
    for ob in obstacles:
        if len(ob.get('min_m',[]))!=3 or len(ob.get('max_m',[]))!=3:continue
        if all(lo[i]<=ob['max_m'][i] and hi[i]>=ob['min_m'][i] for i in range(3)):contacts.append({'part':'rack_'+key,'obstacle':ob.get('id'),'candidate_only':True})
    return {'status':'potential_contact' if contacts else 'no_visible_contact','swept_min_m':lo,'swept_max_m':hi,'contacts':contacts,'method':'linear translation swept envelope','installation_pass':False}

def evaluate(meta,site=None,placement=None,cabinet_opening=None):
    site=dict(site) if isinstance(site,dict) else {}
    for key in ['opening','fixation','toe','utilities','site','nearby','delivery','maintenance','rack_paths','alternative','placement']:
        if not isinstance(site.get(key),dict):site[key]={}
    site['nearby']=dict(site['nearby'])
    if not isinstance(site['nearby'].get('induction'),dict):site['nearby']['induction']={}
    domains={k:{'checks':[]} for k in ['placement','motion','installation','delivery']};sources=meta['sources'];guide=sources['guide'];manual=sources['manual'];sku=meta['sku']
    def add(domain,id,label,status,reference=None,actual=None,unit=None,datum=None,evidence=None,source=None,action=None):
        card={'id':id,'label':label,'status':status,'reference':reference,'actual':actual,'unit':unit,'datum':datum,'input_evidence':evidence,'document':source,'next_action':action or ('확인된 검사 항목을 유지하세요.' if status=='pass' else 'LG 설치 담당자와 동일 SKU·현장 구성을 확인하세요.')}
        domains[domain]['checks'].append(card);return card
    geom=site.get('placement',{})
    add('placement','placement.envelope','화면 배치','no_fit' if geom.get('collision') is True else 'pass' if geom.get('checked') is True else 'unknown','닫힌 본체 외곽과 도면 가구/벽',geom,datum='제품 바닥 중앙 / +Z 전면',evidence=geom.get('source'),source=sources['product'],action='도면 배치 검사는 실제 설치·반입과 별도로 확인합니다.')
    opening=site.get('opening',{});alt=site.get('alternative',{});approved=official_approval(alt,sku,meta['installation'].get('approved_alternatives',[]))
    for axis in ['width','height','depth']:
        value,records,reason=minimum(opening,axis);rule=meta['installation']['standard_opening_mm'][axis];status='unknown';action=reason;ref={'standard':rule,'alternative':None}
        if value is not None:
            if axis=='width':
                ref['alternative']={'min':598,'max_exclusive':600,'scope':'계열 가이드 / 정확 SKU 승인 필요'}
                if value<598 or value>605:status='no_fit'
                elif value>=600:status='pass'
                elif approved:status='conditional';action='폭 598 이상 600 미만은 여유 부족·외관 손상 주의. 승인된 시공 조건 확인.'
                else:action='표준 폭 600~605mm 밖. 계열 가이드의 좁은 폭 시공을 이 SKU에 적용할 LG 근거 확인.'
            elif axis=='height':status='pass' if 815<=value<=880 else 'no_fit'
            else:
                ref['alternative']={'hose_caution':{'min_inclusive':567,'max_exclusive':600},'protrusion_and_consent':{'min_inclusive':532,'max_exclusive':567},'priority':'600 표준 우선, 567 호스주의 우선. 532 미만은 허용 근거 미확인.'}
                if value>=600:status='pass'
                elif value<532:status='unknown';action='532mm 미만에 대한 허용 시공 근거 미확인. 장 변경 또는 LG 답사 필요.'
                elif approved and alt.get('hose_path_checked') is True and (value>=567 or alt.get('customer_consent') is True):status='conditional';action='호스 눌림 없는 실제 경로 확인.' if value>=567 else '전면 돌출 시공·고객 사전 동의를 기록하고 지정 시공 조건을 이행하세요.'
                else:action='표준 깊이 600mm 밖. 정확 SKU 대체 시공 근거·호스 경로'+('·전면 돌출 사전 동의' if value<567 else '')+' 확인.'
        add('installation','opening.'+axis,{'width':'가장 좁은 유효 폭','height':'바닥 마감부터 상판 아랫면 높이','depth':'가장 얕은 유효 깊이'}[axis],status,ref,value,'mm',records,records,manual if status in ['pass','no_fit'] else {'standard':manual,'alternative':guide},action)
    for key,label in [('level','바닥 수평'),('plumb','장 수직'),('obstructions_recorded','턱·뒤 배관·몰딩·콘센트·브래킷·상판 보강바 기록')]:
        v=opening.get(key);add('installation','opening.'+key,label,'pass' if v is True else 'unknown',True,v,evidence='현장 체크',source=manual,action='전/후·상/하 측정과 장애물의 위치·점유 깊이를 기록하세요.')
    fixation=site.get('fixation',{})
    for key,label in [('left','좌측 나사 고정 가능'),('right','우측 나사 고정 가능'),('left_panel_sound','좌측 가구 측판 상태'),('right_panel_sound','우측 가구 측판 상태'),('countertop_fixed','상판 고정 여부')]:
        v=fixation.get(key);add('installation','fixation.'+key,label,'pass' if v is True else 'no_fit' if v is False else 'unknown',True,v,evidence='현장 확인',source=guide,action='현재 고정면이 없으면 설치 불가. 승인 가능한 보강/장 교체는 별도 계획과 LG 확인을 기록하세요.')
    toe=site.get('toe',{});toe=toe if isinstance(toe,dict) else {};example=meta['toe_kick']['value']==100 and toe.get('configuration_id')=='lg-low-toe-120-leg-20' and toe.get('height_mm')==120 and toe.get('leg_raise_mm')==20
    h=minimum(opening,'height')[0]
    raised_height=815+toe['leg_raise_mm'] if finite(toe.get('leg_raise_mm')) else None
    add('installation','toe.height_configuration','걸레받이·다리 조절 높이 구성','pass' if example and h is not None and h>=835 else 'no_fit' if example and h is not None and h<835 else 'unknown',{'configuration':'낮은 타입 / 걸레받이 120mm / 다리 20mm 높임 예시','height_min_mm':835,'applies':example},{'height_mm':h,'toe':toe,'computed_product_height_mm':raised_height,'computed_top_remaining_mm':h-raised_height if h is not None and raised_height is not None else None},'mm','바닥 마감 → 상판 아랫면 / 문 전면선 → 걸레받이',toe,guide,'일반형과 낮은형을 구분하고 후퇴 깊이·두께·재질·조절 후 상판 여유와 실제 문 궤적을 함께 확인하세요. 계산 높이는 다리의 모델별 허용 범위를 승인하지 않습니다.')
    toe_rows,toe_info=toe_checks(meta,site,placement,h,cabinet_opening)
    for row in toe_rows:add('installation',**row)
    legacy=next(c for c in domains['installation']['checks'] if c['id']=='toe.height_configuration')
    legacy['status']=next(c['status'] for c in toe_rows if c['id']=='toe.raise_clearance') if example else 'unknown'
    legacy['superseded_by']='toe.raise_clearance'
    obstacles=list(site.get('obstacles',[]))
    if toe_info['obstacle']:obstacles.append(toe_info['obstacle'])
    obstacles.extend(wall_obstacles(site,placement))
    preview=sweep(meta,obstacles,vertical_offset_m=toe_info['preview_raise_m']);domains['motion']['preview']=preview
    preview['toe']={k:v for k,v in toe_info.items() if k!='obstacle'}
    add('motion','motion.toe','걸레받이와 실제 문 하단 궤적','unknown',{'실제 힌지 축':meta['motion']['axis']['value'],'각도별 실제 경로':None},{'걸레받이 외곽 생성':toe_info['obstacle'] is not None,'입력 높임':toe_info['input_raise_mm'],'추정 경로의 접촉 후보':[c for c in preview['contacts'] if c['obstacle']=='cabinet-toe-preview']},'mm','저장된 장 전면선·바닥 / 현재 제품 배치',source=manual,action='LG 계열 도표 결과와 실제 궤적 검증은 별개입니다. 입력 높임은 추정 경로에만 반영하며 실제 축·문 하단 경로를 확인하기 전 설치 적합으로 확정하지 않습니다.')
    add('motion','motion.door','문·손잡이·하단 모서리 전 각도 경로','unknown',{'official_axis':None,'official_max_deg':None,'preview_max_deg':90},preview,datum='제품 바닥 중앙 / +Y 위 / +Z 앞',evidence='시각화 추정 + 입력 장애물',source=manual,action='동일 실물의 힌지·최대각·각도별 경로와 걸레받이·코너 손잡이·아일랜드·맞은편 문·바닥턱의 실측을 확인하세요.')
    for key in meta['motion']['preview']['rack_travel_m']:
        rs=rack_sweep(meta,obstacles,key,vertical_offset_m=toe_info['preview_raise_m']);preview.setdefault('racks',{})[key]=rs
        if rs['contacts']:preview['status']='potential_contact';preview['label']='문·래크 미리보기에서 접촉 가능';preview['contacts'].extend(rs['contacts'])
        add('motion','motion.rack.'+key,'래크 인출 / '+key,'unknown',{'official_travel_mm':None,'preview_travel_mm':meta['motion']['preview']['rack_travel_m'][key]*1000},{'measured_path':site.get('rack_paths',{}).get(key),'preview':rs},'mm','래크 닫힘 전단 → 실제 최대 인출 전단',source=manual,action='문이 충분히 열린 상태에서 실제 랙 경로·맞은편 서랍 간섭을 확인하세요.')
    add('motion','motion.person','사람이 서는 공간','unknown',None,site.get('person_space_mm'),'mm','완전히 인출된 랙 전단 → 맞은편 장애물',source=guide,action='문 공간·래크 공간과 별도로 현장 작업 공간을 측정하세요. 가이드의 590mm를 모든 파트에 복사하지 않습니다.')
    utilities=site.get('utilities',{})
    for key,label in [('inlet_valve','급수 밸브 위치·접근'),('drain_branch','배수 분기 위치·접근'),('outlet','접지 콘센트 위치·접근')]:
        v=utilities.get(key);status='unknown'
        if isinstance(v,dict):
            if v.get('present') is False or v.get('accessible') is False or key=='outlet' and v.get('grounded') is False:status='no_fit'
            elif v.get('present') is True and v.get('accessible') is True and isinstance(v.get('location_m'),list) and len(v['location_m'])==3 and all(finite(x) for x in v['location_m']) and confirmed(v) and (key!='outlet' or v.get('grounded') is True):status='pass'
        add('installation','utilities.'+key,label,status,{'present':True,'accessible':True,'grounded':True if key=='outlet' else None},v,datum='하부장 바닥 / 전면 기준선',source=manual,action='스캔에 없는 밸브·분기·콘센트는 있다고 가정하지 말고 위치와 접근성을 실측하세요.')
    pressure=utilities.get('pressure_mpa');voltage=utilities.get('voltage_v')
    pr=meta['installation']['utilities']['pressure_mpa'];vr=meta['installation']['utilities']['voltage_v']
    for key,label,value,rule,unit,doc in [('pressure','수압',pressure,{'min':pr['min'],'max':pr['max']},'MPa',pr['source']),('voltage','전원 정격',voltage,{'min':vr['value'],'max':vr['value']},'V',vr['source'])]:
        add('installation','utilities.'+key,label,'unknown' if not finite(value) or not confirmed(utilities.get('measurements')) else 'pass' if rule['min']<=value<=rule['max'] else 'no_fit',rule,value,unit,'급수 밸브 / 접지 전용 콘센트',source=doc,action='개별 설명서 정격과 현장 계측값을 대조하세요.')
    special=site.get('site',{})
    freeze=special.get('freezing_risk');use=special.get('use');occupied=special.get('sink_or_pipe_occupied')
    add('installation','site.freezing','비확장 베란다·동파 위험','no_fit' if freeze is True else 'pass' if freeze is False else 'unknown',False,freeze,source=guide,action='확장 여부·겨울 동결 환경을 LG 설치 담당자가 확인해야 합니다.')
    add('installation','site.use','가정용 사용 환경','no_fit' if use in ['commercial','research','industrial'] else 'pass' if use=='household' else 'unknown','household',use,source=manual,action='영업·산업·연구/실험용은 가정용 제품 설치 대상에서 제외합니다.')
    add('installation','site.occupied','싱크볼·배관 점유 공간','no_fit' if occupied is True else 'pass' if occupied is False else 'unknown',False,occupied,source=guide)
    work=special.get('special_work');pending=[x for x in work if x.get('completed') is not True] if isinstance(work,list) else None
    add('installation','site.special_work','특수 시공·외부 선시공','unknown' if pending is None else 'conditional' if pending else 'pass',{'external_first':['ceramic_drill','aluminium_toe','steel_drawer','corner_cabinet','structural_reinforcement']},work,source={'url':'https://www.lge.co.kr/story/useful-tip/dishwashers-faq','section':'특수 시공'},action='세라믹 타공·알루미늄 등 특수 걸레받이 가공·구조 보강은 외부 업체 선시공과 담당자를 지정하세요. LG 방문만으로 완료된다고 안내하지 않습니다.')
    nearby=site.get('nearby',{});ind=nearby.get('induction',{});pos=ind.get('position');status='unknown'
    if pos in ['adjacent','none']:status='pass'
    elif pos=='above' and official_approval(ind.get('approval'),sku,meta['installation'].get('approved_above_induction_combinations',[])):
        record=next(r for r in meta['installation']['approved_above_induction_combinations'] if r['id']==ind['approval']['approval_id'])
        if all(ind.get(k) is not None and ind.get(k)==record.get(k) for k in ['induction_sku','case_sku','countertop','clearance_mm','ventilation','accessories']):status='conditional'
    add('installation','nearby.induction','인덕션 상부/옆 칸 조합',status,{'exact_two_skus_required':pos=='above','specified_case_countertop_clearance_ventilation':pos=='above','model_required_accessories':None,'model_lower_clearance_mm':None,'model_ventilation':None},ind,'mm','식기세척기 상단 → 케이스 하단 / 상판·통풍구',source=sources['product'],action='바로 위 배치는 정확한 두 SKU와 지정 케이스·상판·이격·통풍의 LG 근거를 확인하세요. 옆 칸은 상부 조합 규칙을 적용하지 않고 개별 간섭을 확인합니다.')
    oven=nearby.get('oven_or_gas');add('installation','nearby.oven_gas','오븐·가스배관 인접','pass' if oven is False else 'unknown',None,oven,source=manual,action='오븐·가스배관이 위/옆에 있으면 해당 두 제품의 적합 조건을 별도로 확인하세요.')
    delivery=site.get('delivery',{});segments=delivery.get('segments');status='unknown'
    transport_checks=[]
    if isinstance(segments,list):
        for segment in segments:
            actual=segment.get('actual');reference=segment.get('reference');valid=isinstance(actual,list) and isinstance(reference,list) and len(actual)==len(reference) and len(actual)>0 and all(finite(v) and v>0 for v in actual+reference)
            verified=segment.get('verified') is True and segment.get('source')=='measured' and segment.get('unit')=='mm' and bool(segment.get('datum')) and segment.get('reference_source') in ['LG official','same_unit_measured'] and bool(segment.get('reference_evidence'))
            continuous=segment.get('kind') not in ['corridor_turn','threshold'] or segment.get('whole_path_measured') is True
            compared='unknown' if not valid or not verified or not continuous else 'pass' if all(a>=r for a,r in zip(actual,reference)) else 'no_fit'
            transport_checks.append({'kind':segment.get('kind'),'status':compared,'available_mm':actual,'required_swept_envelope_mm':reference,'datum':segment.get('datum'),'evidence':segment.get('reference_evidence')})
        required={'elevator','entrance','corridor_turn','threshold'};names={s.get('kind') for s in segments}
        if any(c['status']=='no_fit' for c in transport_checks):status='no_fit'
        elif required<=names and transport_checks and all(c['status']=='pass' for c in transport_checks):status='pass'
    add('delivery','delivery.route','엘리베이터·현관·복도 회전·문턱 반입',status,{'packaged_dimensions_mm':None,'separate_checks':['elevator','entrance','corridor_turn','threshold']},{'segments':segments,'computed_comparisons':transport_checks},'mm',datum='포장 외곽·반입 회전 경로·출입구 유효 내측',source=sources['product'],action='설치장 개구와 별도로 실제 포장/해체 구성·반입 경로를 배송 담당자와 측정하세요. 회전·문턱은 전체 경로의 실측 외곽과 기준면이 필요하며 수동 fits 표시는 판정에 쓰지 않습니다.')
    for kind,label in [('elevator','엘리베이터'),('entrance','현관'),('corridor_turn','복도 회전'),('threshold','문턱')]:
        found=[x for x in transport_checks if x['kind']==kind]
        status='no_fit' if any(x['status']=='no_fit' for x in found) else 'pass' if found and all(x['status']=='pass' for x in found) else 'unknown'
        add('delivery','delivery.'+kind,label+' 반입',status,{'required_sweep_mm':[x['required_swept_envelope_mm'] for x in found]},found,'mm','구간 내 유효 공간·동일 실물 포장 회전 외곽',found,sources['product'],'배송 담당자와 구간 전체 실측·포장/해체 조건을 확인하세요.')
    for row in additional_checks(meta,site,placement,preview):
        work=row.pop('required_work',[]);domain='motion' if row['id'].startswith('motion.') else 'installation'
        add(domain,**row)['required_work']=work
    for c in domains['motion']['checks']:
        if c['id'].startswith('motion.rack.'):
            path=site.get('rack_paths',{}).get(c['id'].split('.')[-1],{});av=path.get('available_mm');req=path.get('same_unit_travel_mm')
            current=pose_matches(path.get('measurement_pose'),placement,sku) and path.get('leg_raise_mm')==toe_info['input_raise_mm']
            if current and contact(path):c['status']='no_fit'
            elif current and confirmed(path) and path.get('whole_path_measured') is True and finite(av) and av>=0 and finite(req) and req>0:c['status']='pass' if av>=req else 'no_fit'
            c['input_evidence']=path;c['actual']['current_measurement_pose']=current
    enrich(domains,site)
    for value in domains.values():value['verdict']=aggregate(value['checks']);value['label']=LABEL[value['verdict']]
    verdict=aggregate([c for k,v in domains.items() if k in ['motion','installation'] for c in v['checks']])
    readiness=aggregate([c for k,v in domains.items() if k in ['motion','installation','delivery'] for c in v['checks']])
    return {'site_readiness':{'verdict':readiness,'label':LABEL[readiness],'includes':['motion','installation','delivery'],'excludes':['placement_preview']},'schema_version':1,'sku':sku,'placement_id':(placement or {}).get('placement_id'),'verdict':verdict,'label':LABEL[verdict],'domains':domains,'priority':['confirmed_required_violation','missing_evidence','officially_supported_action','checked_items_pass'],'not_installation_guarantee':True}
