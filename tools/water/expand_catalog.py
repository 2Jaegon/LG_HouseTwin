"""Exact purchasable SKU checkpoint, 2026-12-07. Never manufacture missing SKUs."""
import json,copy
from pathlib import Path
R=Path(__file__).resolve().parents[2]; M=R/'models/lg/water-purifiers'
ROWS=[]
def group(family,skus,dims,colors,power,placement='countertop'):
 for sku,color in zip(skus.split(),colors.split('|')): ROWS.append(dict(sku=sku,family=family,dimensions=dims,color=color,power_w=power,placement=placement))
group('slim522','WD522MC WD522MH WD522MN',[132,363,451],'카밍 베이지|에센스 화이트|카밍 클레이 브라운',2900)
group('light520','WD520MH WD520MC',[132,363,425],'에센스 화이트|카밍 베이지',2900)
group('lite520','WD520AWB WD520ACB',[168,398,400],'카밍 크림 화이트|카밍 베이지',2820)
group('moving525','WD525ACB WD525AGB WD525AS WD525AHB',[170,419,550],'카밍 베이지|카밍 그린|실버|카밍 에센스 화이트',2820)
group('moving523','WD523VCT WD523VHT',[168,398,400],'카밍 베이지|카밍 에센스 화이트',2900)
group('fixed520','WD520VHT WD520VCT',[168,398,400],'카밍 에센스 화이트|카밍 베이지',2900)
group('cold323','WD323ACB WD323AWB',[168,398,400],'카밍 베이지|카밍 크림 화이트',None)
group('cold325','WD325AS WD325AHB',[170,419,550],'실버|에센스 화이트',None)
group('ice723','WD723RH',[240,465,497],'에센스 화이트',2900)
group('single','WU523ACB WU523AWB',[170,420,410],'솔리드 베이지|솔리드 크림 화이트',2820,'under_sink')
group('dual','WU923ACB WU923AWB WU923ABB WU923ANB WU923AS',[170,420,410],'솔리드 베이지|솔리드 크림 화이트|솔리드 블랙|솔리드 클레이 브라운|실버',2820,'under_sink')
group('dual_cold','WU823AS',[170,420,410],'실버',None,'under_sink')
group('floor511','WS511SH',[260,1158,467],'에센스 화이트',350,'floor_standing')
group('floor513','WS513SH',[360,1257,462],'에센스 화이트',350,'floor_standing')
def dump(p,obj):
 p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(obj,ensure_ascii=False,indent=2),'utf8')
def main():
 originals={s:json.loads((M/s/'metadata/contract.json').read_text('utf8')) for s in ['WD522MC','WU523ACB','WU923ACB']}
 for row in ROWS:
  sku=row['sku'];kind=row['placement'];url='https://www.lge.co.kr/product/water-purifiers/'+sku.lower()
  def fact(value,unit,datum,section='제품 상세 스펙'):
   return dict(value=value,unit=unit,sku=sku,installation=kind,source_url=url,page=None,section=section,datum=datum,status='verified' if value is not None else 'unknown',checked_at='2026-12-07')
  if sku in originals:m=copy.deepcopy(originals[sku])
  else:
   m=dict(schema_version=1,sku=sku,name='LG 정수기 '+sku,placement=kind,dual=row['family'].startswith('dual'),geometry_group=row['family'],supply='mains',storage='direct_flow',drainage='unknown',manual_verified=False,faucet=fact([48,264,188],'mm','출수부 직경×높이×깊이') if kind=='under_sink' else None,rotation=fact(None,'degree','총 회전량; 축과 영점 미확인'),finish={},external_components=dict(inventory_complete=False,items=[],note='내장 필터는 외장 통으로 만들지 않음; 필수 외장품 목록 확인 필요'),connections=[],clearances={},support_footprint=None,service_envelope=None,motion=dict(node='WaterHeadPivot',axis_web=[0,1,0],official_pivot_mm=None,official_limits_deg=None,preview_only=True,preview_range_deg=None),asset=dict(file='water-purifiers/'+sku+'.glb',units='m',up='+Y',front='+Z',origin='faucet mounting center' if kind=='under_sink' else 'floor base center' if kind=='floor_standing' else 'countertop base center',lower_node='LowerAssembly' if kind=='under_sink' else None),unknowns=['정확 SKU 설치 설명서 대조 미완료','연결점·실제 호스 경로·허용 길이','배수 조건 및 전원 연결','정비·필터교환 공간','연결부와 부품 상세 치수'],appearance=dict(score=None,status='unverified',reason='공식 외관 대조 및 90점 초과 검수 미완료'))
  m['sales']=dict(channel='consumer_purchase',status='purchase_ui_and_delivery_dates_observed',checked_at='2026-12-07',source_url=url,order_submitted=False,subscription_separate=True,evidence_section='구매 / 배송일 지정 / 구매하기')
  m['dimensions']=fact(row['dimensions'],'mm','공식 제품 크기 W×H×D; 돌출부 포함 범위는 별도 확인')
  m['power']=fact(row['power_w'],'W','정격 입력; 전류에서 소비전력 추정하지 않음')
  color=row['color'];hexcode='#c8c0ad' if '베이지' in color else '#797b66' if '그린' in color else '#8b7768' if '브라운' in color else '#333333' if '블랙' in color else '#a5a7a9' if '실버' in color else '#efeee7'
  m['finish']=dict(name=color,hex_approx=hexcode,colorimetry_verified=False)
  m['family']=row['family'];m['default_elevation_mm']=0 if kind=='floor_standing' else 850
  m['asset']['source_pipeline']='Fusion -> Blender -> GLB' if sku in originals else 'Blender dimension-based preview -> GLB; native Fusion/STEP pending'
  if sku not in originals:m['asset']['native_cad_verified']=False
  if row['family'] in ['fixed520','light520']:
   m['motion']['vertical_movement']=dict(supported=False,enabled=False,travel_mm=None,source_url=url,section='제품 상세 스펙 / 상하 무빙')
  if sku=='WD525AHB':m['motion']['vertical_movement']=dict(supported=True,enabled=True,travel_mm=100,node='DesktopOutletPivot',source_url=url,section='국내 최초 상하좌우 무빙 출수탭 / 세부정보',datum='최대 상대 이동량; 모델 영점 추정',preview_only=True)
  if sku in ['WD525ACB','WD525AGB','WD525AHB','WD325AS','WD325AHB']:
   m['drainage']='sink_connection';m['drainage_evidence']=fact('sink_connection','enum','하부장 배수 호스 연결; 트레이는 폐수통 아님','설치 비용 안내 / 대상 WD525A*B, WD325A**')
  if sku=='WS511SH':
   m['storage']='cold_direct_hot_internal_tank';m['storage_volumes']=fact({'hot':2.7},'L','내장 온수 탱크; 수동 원수통 아님')
  if sku=='WS513SH':
   m['storage']='cold_hot_internal_tanks';m['storage_volumes']=fact({'cold':7.5,'hot':3.7},'L','내장 냉온수 탱크; 수동 원수통 아님')
  if sku in ['WD523VCT','WD523VHT']:m['geometry_envelope_whd_mm']=[168,418,485]
  if sku.startswith('WD525'):m['geometry_envelope_whd_mm']=[170,460,550]
  m['model_detail_status']='preview_only';dump(M/sku/'metadata/contract.json',m)
  row.update(source_url=url,sale_checked_at='2026-12-07',asset=m['asset']['file'],appearance_verified=False)
 dump(M/'shared/expansion-manifest.json',dict(requested={'countertop':20,'under_sink':20,'floor_standing':20},available={'countertop':20,'under_sink':8,'floor_standing':2},shortfall={'countertop':0,'under_sink':12,'floor_standing':18},checked_at='2026-12-07',products=ROWS,excluded_purchase_unconfirmed=['WD520MN','WD120MCB','WD220MCB','WD523ACB','WD523AWB'],completion_status='partial; full CAD, visual and editor acceptance pending'))
 dump(R/'integration/water/catalog-delta.json',dict(products=[json.loads(p.read_text('utf8')) for p in M.glob('*/metadata/contract.json')],merge_policy='only listed purifier keys'))
 js='export const WATER_SKUS=new Set('+json.dumps([r['sku'] for r in ROWS])+');\nexport const WATER_HEIGHTS='+json.dumps({r['sku']:0 if r['placement']=='floor_standing' else 850 for r in ROWS})+';\n'
 (R/'tools/water/water-catalog.js').write_text(js,'utf8')
 print('30 exact SKU contracts: 20 countertop, 8 built-in, 2 floor standing')
if __name__=='__main__':main()
