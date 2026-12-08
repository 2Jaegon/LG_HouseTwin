"""Prepare SKU contracts and independent appearance groups from exact evidence."""
from research import *

def fact(value,source,kind='LG 공식',reason=None,next_check=None):
    return dict(value=value,evidence=kind,source=source,reason=reason,next_check=next_check)

def main():
    groups={};items=[]
    for i,sku in enumerate(ORDER):
        m=OUT/sku;e=json.loads((m/'references/evidence.json').read_text('utf8'));s=e.get('specs',{})
        assert e['exact_identity_verified'] and s.get('설치타입')=='빌트인전용',sku
        dims=[int(x) for x in re.findall(r'\d+',s['크기(WxHxD) (mm)'])];assert dims==[598,815,567]
        third=s.get('다용도 선반(3rd Rack)','').startswith('O');low=s['걸레받이 높이(mm)']=='100mm';front='전면' in s['조작버튼']
        keys=['조작버튼','바스켓(선반) Grade','높낮이 조절','다용도 선반(3rd Rack)','내부 조명','글라이드 레일(상단)','프라이팬 선반 (사이드랙)','세척 노즐 - 스테인리스 커버','에어 필터','스팀']
        signature=json.dumps([low,*[s.get(k) for k in keys]],ensure_ascii=False)
        if signature not in groups:groups[signature]={'id':f'DW-{len(groups)+1:02}','representative':sku,'skus':[],'features':{k:s.get(k) for k in keys},'toe_class_mm':100 if low else 150}
        g=groups[signature];g['skus'].append(sku)
        old=[]
        for base in [WORK/'housetwin-redesign/assets-source/lg'/sku,WORK/'housetwin-redesign/assets-source/lg/catalog-library'/sku,WORK/'tmp/team-lg-zip-review-r2-20261124/data/fusion'/sku]:
            for ext in ['.f3d','.step','.blend']:
                for p in base.glob('*'+ext):old.append({'path':str(p),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
        product={'url':e['source_url'],'section':'정확 판매 모델 스펙','checked_at':DATE}
        pdf=next(x for x in e['manuals'] if x.get('format')=='PDF')
        pages=pdf.get('installation_pages',[]);assert len(pages)==1,(sku,pages)
        manual={'url':pdf['url'],'page':pages[0],'version':pdf['version_candidates'],'checked_at':DATE,'support_url':e['support']['url'],'cover':pdf['cover_text'].splitlines()[2],'render_verified':True,'local_file':pdf['file'],'specification_page':pdf['specification_pages'][0],'electrical_page':pdf['electrical_pages'][0]}
        guide={'url':'https://www.lge.co.kr/story/user-guide/dishwashers-install-guide','section':'빌트인 전용 '+('낮은 걸레받이용(100mm)' if low else '일반 걸레받이용(150mm)'),'checked_at':DATE}
        unknown=lambda why,how:fact(None,None,'미확인',why,how)
        meta={'schema_version':2,'sku':sku,'full_model_code':e['full_model_code'],'name':e['identity']['modelDisplayName'],'category':'dishwasher','sequence':i+1,'rank':e['official_rank'],'rank_verified_live':False,'rank_date':DATE,'rank_is_sales_volume':False,
              'release_month':fact(s.get('동일모델의 출시년월'),product),'capacity':fact(s.get('용량'),product),'mass_kg':fact(float(s['무게(Kg)']),product),
              'finish':{'name':s['색상'],'material':None,'hex_approx':{re.sub(r'\s','',k):v for k,v in {'네이처 베이지':'#d8d1be','네이처 에센스 화이트':'#ecebe5','네이처 클레이 핑크':'#d3b8ad','네이처 맨해튼 미드나잇':'#343a3d','솔리드 그린':'#143a2c','네이처 프라임 실버':'#b0b1ae','샤이니퓨어':'#9b9e9e','스테인리스':'#9b9e9e'}.items()}[re.sub(r'\s','',s['색상'])],'evidence':'공식 색상명 / 공식 사진을 대조한 RGB 시각화 추정; 실물 색상 교정 아님','source':product,'material_evidence':'미확인'},
              'outer_dimensions_mm':dict(zip(['width','height','depth'],dims)),'dimension_evidence':fact(dims,product),'closed_datum':{'origin':'floor_center','front_axis':'+Z','up_axis':'+Y','front_plane_m':.2835,'floor_y_m':0,'depth_includes_handle':None,'foot_setting_definition':None,'measurement_status':'공식 외형값; 핸들 포함·다리 위치의 시작/끝 정의 미확인'},
              'toe_kick':fact(100 if low else 150,product),'control_location':fact(s['조작버튼'],product),'rack_configuration':fact({k:s.get(k) for k in keys[1:]},product),
              'geometry_group':g['id'],'closed_shell_group':'DW-common-598-815-567','hardware_equivalence_verified':False,'geometry_reuse_scope':'공식 사진을 대조한 시각화 재구성. 동일 힌지·랙 부품 인증 아님. 그룹 내부 실제 부품 치수·기구는 미확인.',
              'previous_assets':old,'asset_classification':'수정' if old else '신규','source_method':'기존 자산 대조 후 빈 내부·분리 문·래크가 있는 새 개정 형상 제작. 원본 파일 불변.',
              'sources':{'product':product,'manual':manual,'guide':guide},
              'installation':{'configuration':'built_in_only','standard_opening_mm':{'width':{'min':600,'max':605},'height':{'min':815,'max':880},'depth':{'min':600,'max':None}},'standard_source':manual,'alternative_source':guide,'alternative_exact_sku_approved':None,'alternative_approval_reason':'계열 가이드의 허용 조건을 보존. 해당 SKU·현장 대체 시공 승인과 고객 동의는 별도 입력 필요.','fixation':{'left':True,'right':True,'countertop_fixed':True,'source':guide},'utilities':{'pressure_mpa':{'min':.05,'max':1.0,'source':dict(manual,section='제품 규격 / 수압')},'voltage_v':{'value':220,'source':dict(manual,section='안전을 위해 주의하기 / 접지 전원')},'drain_height_mm':None,'inlet_hose_mm':None,'drain_hose_mm':None,'extension_policy_max_mm':5000,'extension_policy_scope':'FAQ 현장 시공 안내; 모델별 허용이나 기본호스 가산 아님'}},
              'motion':{'axis':unknown('공식 문서·사진은 실제 힌지 좌표와 이동 축을 정의하지 않음','동일 실물 힌지 중심·각도별 문 위치 실측'),'max_angle_deg':unknown('Full-Down은 최대각 수치가 아님','동일 SKU 실물 완전 개방 각도 실측'),'rack_travel_mm':unknown('랙 개수와 구성만 공식 확인, 인출 거리 미확인','동일 실물 랙 끝단 경로 실측'),'auto_open':fact(s.get('자동 문열림 건조')=='O',product),'auto_angle_deg':unknown('자동 문열림 건조의 개방각 수치 미확인','동일 SKU 건조 상태 간격·각도 실측'),'preview':{'pivot_m':[0,.100 if not low else .075,.2585],'axis':[1,0,0],'max_deg':90,'rack_unlock_deg':85,'auto_deg':10,'rack_travel_m':{'lower':.49,'upper':.43,**({'cutlery':.40} if third else {})},'evidence':'시각화 추정','use_for_installation_pass':False}},
              'asset':{'file':f'models/products/lg-dishwashers/{sku}-interactive.glb','closed':f'models/products/lg-dishwashers/{sku}-closed.glb','open_preview':f'models/products/lg-dishwashers/{sku}-open.glb','units':'m','up_axis':'+Y','front_axis':'+Z','origin':'floor_center','animated':True,'official_lg_asset':False}}
        dump(m/'metadata/contract.json',meta)
        meta['installation']['utilities']['pressure_mpa']={**pdf['pressure_mpa'],'source':dict(manual,page=manual['specification_page'],section='제품 규격 / 수압')}
        meta['installation']['utilities']['voltage_v']['source']=dict(manual,page=manual['electrical_page'],section='안전을 위해 주의하기 / 접지 전원')
        utilities=meta['installation']['utilities'];utilities.pop('extension_policy_max_mm',None);utilities['drain_extension_policy_max_mm']=5000;utilities['inlet_extension_policy_max_mm']=None
        meta['installation']['approved_alternatives']=[]
        meta['installation']['approved_above_induction_combinations']=[]
        meta['installation']['approval_policy']='사용자 입력의 approved 플래그나 LG URL만으로 제조사 허용을 인정하지 않음. 정확 SKU 계약에 문서 해시와 검토 범위가 등록된 승인 ID만 사용.'
        meta['source_units']={'fusion_display_and_parameters':'mm','fusion_internal_API':'cm','STEP_declared_length_unit':'cm','STEP_physical_size_verified_by_native_import':True,'OBJ_declared_unit':'mm','blender_mesh_unit':'m','GLB_unit':'m','conversion':'Fusion OBJ mm multiplied by 0.001 once. STEP units are read from its own declaration, never multiplied by 0.001 as plain numbers.'}
        meta['uncertainties']=[{'field':field,'value':None,'reason':why,'next_check':how} for field,why,how in [
            ('closed_datum.depth_includes_handle','공식 외형 깊이의 핸들 포함 기준면을 명시적으로 확인하지 못함','LG 정확 SKU 규격도·동일 실물의 최전면/후면 기준 측정'),
            ('closed_datum.foot_setting_definition','공식 높이의 다리 초기 조절 위치 정의 미확인','LG 설치 문서 또는 동일 실물 기본 다리 상태 확인'),
            ('finish.material','색상명만으로 실제 외장 재질을 확정하지 않음','LG 소재 명시 자료 또는 동일 실물 패널 소재 확인'),
            ('installation.alternative_exact_sku_approved','계열 가이드의 대체 시공을 이 SKU·현장에 적용할 승인 없음','정확 모델·시공 구성·담당자·LG 근거와 고객 사전 동의 확인'),
            ('installation.utilities.inlet_hose_mm','기본 급수 호스의 해당 SKU 허용 길이·연장 정책 미확인','정확 설치 문서·현장 호스 경로와 LG 지정 부품 확인'),
            ('installation.utilities.drain_hose_mm','기본 배수 호스 길이와 SKU별 연장 허용 미확인','정확 모델 설치 문서 및 설치 담당자 확인; 5m 자동 가산 금지'),
            ('installation.utilities.drain_height_mm','해당 모델 배수 연결 높이 범위 미확인','모델별 설치 문서와 실제 연결구 높이 확인'),
            ('installation.utilities.inlet_extension_policy_max_mm','배수 정책을 급수에 복사하지 않음','개별 SKU 급수 문서·현장 시공 정책 확인'),
            ('motion.axis','실제 축 좌표·축 이동 경로 미확인','동일 실물 힌지·문 하단·손잡이의 각도별 경로 실측'),
            ('motion.max_angle_deg','Full-Down 표기는 최대각 수치가 아님','동일 SKU 실제 수동 완전 개방 각도 실측'),
            ('motion.rack_travel_mm','래크 구성과 수납 치수는 실제 인출 거리와 다름','동일 실물 래크 전단의 실제 최대 인출 경로 실측'),
            ('motion.auto_angle_deg','자동 문열림 건조 각도 수치 미확인','해당 SKU 자동 건조 상태 문 간격·각도 확인'),
            ('manufacturer_unique_geometry_count','사진 대조로 시각화 형상만 공유; 제조사 기구 동일성 미확인','LG 부품표와 실물 힌지·문·랙 대조'),
            ('guide_door_front_clearance_mm','590mm는 계열 공통 도면의 문 공간이며 정확 SKU의 실제 기구·손잡이·래크·사람 공간 전체 한계가 아님','동일 SKU의 실제 힌지와 문 최전단 경로를 확인하고 랙·사람 공간은 따로 실측')]]
        meta['guide_door_front_space']={'value_mm':590,'evidence':'계열 가이드','source':dict(guide,image_url='https://www.lge.co.kr/kr/story/user-guide/images/dishwashers-install-guide/'+('recommend-list04-05.png' if low else 'recommend-list01-05.png')),'datum':'공통 측면 도면의 제품 전면 수직선 → 열린 문 최전단 수직 점선','scope':'도어 오픈 공간 도면 참고. 랙·손잡이·사람 공간에 복사하지 않음.','exact_sku_motion_verified':False,'used_for_installation_pass':False}
        dump(m/'metadata/contract.json',meta)
        items.append({'sku':sku,'sequence':i+1,'rank':e['official_rank'],'classification':meta['asset_classification'],'geometry_group':g['id'],'previous_assets':old,'official_evidence':'제품·정확 모델 고객지원·연결 설명서 확보','motion_evidence':'미확인 / 뷰어는 시각화 추정으로 작동'})
    dump(OUT/'shared/geometry-groups.json',list(groups.values()))
    dump(ROOT/'docs/dishwashers/inventory.json',{'date':DATE,'branch':'dishwasher/21-skus-20261202','items':items,'catalog_skus':len(items),'visualization_geometry_groups':len(groups),'manufacturer_unique_geometries':None,'unmodified':sum(x['classification']=='기존 자산 그대로' for x in items),'modified':sum(x['classification']=='수정' for x in items),'new':sum(x['classification']=='신규' for x in items),'held_for_product_evidence':0})
    print(json.dumps({'skus':len(items),'groups':len(groups),'representatives':[g['representative'] for g in groups.values()]},ensure_ascii=False))

if __name__=='__main__':main()
