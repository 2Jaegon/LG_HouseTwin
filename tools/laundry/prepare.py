from research import *
import shutil
def fields(units,sku):return {i['name']:i['value'] for u in units if u['tabLabel']==sku for s in u.get('sections',[]) for i in s['items']}
def main():
    candidates=[]
    for p in sorted(OUT.glob('*/references/evidence.json')):
        e=json.loads(p.read_text('utf8'));sku=e['sku']
        if sku.startswith(('KX','KG','KFG')):continue
        f=fields(e.get('spec_units',[]),sku);identity=e.get('model_info');source=e.get('source');status=None;buttons={}
        if (p.parent/'product.html').exists():
            stream=P.rsc((p.parent/'product.html').read_text('utf8'));status=P.first(stream,'modelStatus',dict);buttons=P.first(stream,'buttonStatus',dict) or {}
        alt=p.parent/'alternate-akor2.json'
        if alt.exists():
            a=json.loads(alt.read_text('utf8'));identity=a['model_info'].get('modelInfo',a['model_info']);source=a['source'];status=a['status'];buttons=a['buttons'];f=fields(a['spec_units'],sku)
        eligible=bool(identity and status and status['code']=='ACTIVE' and buttons.get('obsBtnRule')=='enable' and buttons.get('directPurchaseYn')=='Y' and buttons.get('buttonDisplayType') in ['PURCHASE','PURCHASE_CONSULT'] and 'B2C' in identity.get('partnerGrps',[]))
        row={'sku':sku,'full_sales_code':sku+'.'+identity['salesSuffixCode'] if identity else None,'source':source,'release_month':f.get('동일모델의 출시년월'),'official_rank':None,'rank_scope':'미확인 · 실판매량 아님','sale_status':status,'button_evidence':buttons,'new_purchase_eligible':eligible,'model_ready':sku in ['FX25GAR','RD20ENER','FX25EAR']}
        candidates.append(row)
        if row['model_ready']:
            d=[int(v.replace(',','')) for v in re.findall(r'[\d,]+',f['크기 (WxHxD, mm)'])];op=[int(v.replace(',','')) for v in re.findall(r'[\d,]+',f['도어 열림 시 크기 (WxHxD, mm)'])]
            washer=sku.startswith('FX');gid='LW-FX25' if washer else 'LD-RD20ENER-824'
            m={'schema_version':1,'sku':sku,'full_sales_code':row['full_sales_code'],'name':identity['modelDisplayName'],'category':'washer' if washer else 'dryer','outer_dimensions_mm':dict(zip(['width','height','depth'],d)),'release_month':row['release_month'],'official_rank':None,'commerce':row,'finish':{'name':f.get('색상'),'hex_approx':'#3e514b' if sku=='FX25GAR' else '#e0dccd','measured_color':False},'geometry_group':gid,'asset':{'file':f'lg-laundry/{sku}-interactive.glb','unit':'m','up':'+Y','front':'+Z','origin':'floor_center'},'motion':{'door_node':'DoorHinge','direction':'left_hinge_front_view','direction_evidence':f'{sku}/references/gallery'+('-akor2' if washer else '')+'/04.jpg','official_pivot_mm':None,'official_max_angle_deg':None,'official_handle_projection_mm':None,'official_open_depth':{'value':op[2],'unit':'mm','datum':'公式製品図の製品後面から開いた扉先端まで; installation mounting datum not published','source':source,'locator':'스펙 / 크기 & 무게 / 도어 열림 시 크기','applies_to':'standalone'},'swept_envelope_official':None,'preview':{'pivot_m':[-.282,.520 if washer else .516,d[2]/2000-.03],'angle_deg':115 if washer else 120,'angle_source':'해당 모델 공식 열린 사진에 맞춘 시각화 추정; 최대각도 아님','physical_collision_eligible':False}},'installation':{'power':{'voltage':220,'frequency_hz':60,'source':source,'locator':'고지정보 / 정격전압'},'dryer_drain_modes_verified':None if not washer else 'not_applicable','required_unverified':['exact_manual_clearances','delivery_route','power_connection','water_and_drain' if washer else 'dryer_drain_mode','hose_plug_clearance','floor_level','service_access','door_actual_sweep']},'sources':{'product':source},'qa':{'appearance_closed_score':None,'appearance_open_score':None,'release_gate':'pending'},'geometry_reuse':{'approved':washer,'basis':'FX25GAR/FX25EAR AKOR2 공식 갤러리 정면·사선·좌힌지·조작부·세제함·규격도 비교. 설치 인터페이스의 비공개 치수는 미확인; 키트 규칙은 별도 SKU 조합.' if washer else '기존 RD20 자산 깊이820에서 현재 공식824로 보정. 다른 RD20 SKU와 공유하지 않음'}}
            dump(OUT/sku/'metadata/contract.json',m)
    candidates.sort(key=lambda x:(x['release_month'] or '',-(x['official_rank'] or 999999)),reverse=True)
    dump(ROOT/'docs/laundry/candidates.json',{'scope':'사용자 초기 조합의 확인된 단품 후보. 전체 공식몰 최신순 완전성 미확인; 1차 게이트 이전 형상 확장 보류','items':candidates})
    pairs=[]
    for lower,upper,kit,setsku in PAIRS:
        e=json.loads((OUT/setsku.upper()/'references/evidence.json').read_text('utf8'));page=OUT/setsku.upper()/'references/product.html';verified=page.exists() and all(s in P.rsc(page.read_text('utf8')) for s in [lower,upper,kit])
        pairs.append({'lower':lower,'upper':upper,'mode':'stacked','method':'dedicated_kit','recommended_kit':kit,'compatibility':'confirmed' if verified else 'needs_confirmation','source':e.get('source',{'url':'https://www.lge.co.kr/product/washing-machines/kfg21enr8en'}),'locator':'제품 구성품','independently_verified':verified,'user_supplied_official_combination':True,'bluetooth':'unverified','mounting':{'offset_m':None,'installed_height_mm':None,'front_alignment_mm':None,'source':None},'preview':{'upper_offset_m':[0,1.005,0],'kit_thickness_m':.015,'physical_dimensions_verified':False}})
    guide={'url':'https://www.lge.co.kr/story/setup-guide/washer-installation-guide','checked_at':DATE,'file':'models/lg/laundry/shared/references/installation-guide.html','locator':'전용 스태킹 키트 / 조합 2) / FX25ESC + RD22ESE 예시','unit':None,'datum':None}
    pairs.append({'lower':'FX25ESC','upper':'RD22ESE','mode':'stacked','method':'dedicated_kit','recommended_kit':None,'compatibility':'confirmed','source':guide,'bluetooth':'unsupported','mounting':{'offset_m':None,'installed_height_mm':None},'preview':{'upper_offset_m':[0,1.005,0],'physical_dimensions_verified':False}})
    dump(OUT/'shared/compatibility.json',{'schema_version':1,'pairs':pairs,'exclusions':[{'lower_pattern':'F22*','mode':'stacked','compatibility':'incompatible','source':{**guide,'locator':'직렬 설치 가능한 세탁기 생산 연도 / F22** 제외'}},{'configuration':'washcombo_or_signature_or_miniwash_attached','compatibility':'incompatible','source':{**guide,'locator':'직렬 설치 불가능 제품 안내'}}],'kit_methods':[{'id':k,'universal_approval':False,'conditions_verified':False} for k in ['dedicated_kit','general_kit','universal_angle','wall_bracket']],'rule':'washer below dryer only; no width/family inference; other kit selection needs confirmation, not proven impossible'})
    base=ROOT.parent/'LG-Official-Appliances-20261122/handoffs'
    lineage=[]
    for gid,rel in [('LW-FX25','LG-CONTINUATION-20261124-b27/freestanding/FX25'),('LD-RD20ENER-824','LG-CONTINUATION-20261124-b26-r1/freestanding/RD20')]:
        paths=list((base/rel/'cad').glob('*.f3d'))+list((base/rel/'blender').glob('*.blend'))
        lineage.append({'group':gid,'baseline':[{'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths],'reuse':'controls, feet and side press details retained from editable Fusion source; closed filled body and door replaced to create aperture, hollow drum and separate moving door','changes':['open interior','independent door hierarchy','RD20 depth correction to824 if dryer'],'baseline_untouched':True})
    dump(ROOT/'docs/laundry/lineage.json',lineage)
    dump(ROOT/'docs/laundry/progress.json',{'phase':'evidence_prepared','completed_skus':[],'modeling_scope':['FX25GAR','RD20ENER'],'variant_after_primary_gate':'FX25EAR','unique_geometry_groups':2,'unverified':['exact mounting offsets','official actual sweep','model-specific manuals'],'deployment':False})
if __name__=='__main__':main()
