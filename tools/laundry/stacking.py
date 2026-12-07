"""Pair-specific stacking presentation. Physical support never implies site approval."""
import copy
try:
    from laundry_installation import compatibility
except ModuleNotFoundError:
    from installation import compatibility

LABELS={'confirmed':'조합상 가능','incompatible':'위아래 배치 불가','needs_confirmation':'호환 확인 필요'}

def stacking_pair(lower,upper,table,kit=None,configuration=None):
    ordered=lower.get('category')=='washer' and upper.get('category')=='dryer'
    fact=compatibility(lower['sku'],upper['sku'],kit,table,configuration) if ordered else {'status':'incompatible','recommended_kit':None,'kit_status':'not_applicable','bluetooth':'not_applicable','source':None,'reason':'세탁기는 아래, 건조기는 위에만 배치합니다. 워시타워는 별도 원바디 제품입니다.'}
    status=fact['status'];required=fact.get('recommended_kit');mount=fact.get('mounting',{});source=copy.deepcopy(fact.get('source'))
    pair=next((p for p in table.get('pairs',[]) if p['lower']==lower['sku'] and p['upper']==upper['sku']),{})
    if source:source.setdefault('locator',pair.get('locator','직렬 설치 조합 및 제외 조건'))
    return {'lower_sku':lower['sku'],'upper_sku':upper['sku'],'status':status,'label':LABELS.get(status,'호환 확인 필요'),'physical_compatibility':True if status=='confirmed' else False if status=='incompatible' else None,'reason':fact['reason'],'required_kit':required,'kit_status':fact.get('kit_status'),'bluetooth':fact.get('bluetooth','unverified'),'method':pair.get('method'),'source':source,'preview_available':status=='confirmed' and bool(required),'assembly_preview_only':not bool(mount.get('offset_m') and mount.get('installed_height_mm') is not None),'field_installation_approval':False,'kit_procurement_confirmed_by_compatibility':False}

def for_selection(selected,other,table,kit=None,configuration=None):
    lower,upper=(other,selected) if selected.get('category')=='dryer' else (selected,other)
    return stacking_pair(lower,upper,table,kit,configuration)

def stacking_profile(contract,contracts,table):
    category=contract.get('category');role='upper' if category=='dryer' else 'lower' if category=='washer' else 'one_body'
    documented=[]
    for p in table.get('pairs',[]):
        if p.get('mode')!='stacked' or p.get('compatibility')!='confirmed':continue
        if (role=='lower' and p['lower']==contract['sku']) or (role=='upper' and p['upper']==contract['sku']):
            partner=p['upper'] if role=='lower' else p['lower'];documented.append({'partner_sku':partner,'required_kit':p.get('recommended_kit'),'source':copy.deepcopy(p['source']),'model_available':partner in contracts})
    label=('세탁기 위 배치 · 짝 제품별 확인' if role=='upper' else '건조기를 위에 배치 · 짝 제품별 확인') if documented else '원바디 제품 · 단품 직렬과 별도' if role=='one_body' else '위아래 배치 호환 확인 필요'
    return {'sku':contract['sku'],'role':role,'label':label,'documented_pairs':documented,'field_installation_approval':False}

def stacking_choices(contract,placements,selected_id,contracts,table,group):
    profile=stacking_profile(contract,contracts,table);opposite='dryer' if contract.get('category')=='washer' else 'washer' if contract.get('category')=='dryer' else None;options=[]
    for x in placements:
        other=contracts.get(x['sku'])
        if x['placement_id']==selected_id or not other or other.get('category')!=opposite:continue
        option=for_selection(contract,other,table,group.get('kit'),group.get('configuration'));option.update(partner_id=x['placement_id'],partner_sku=x['sku'],current_group=x['placement_id'] in group.get('members',[]));options.append(option)
    return {**profile,'options':options}
