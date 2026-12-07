"""Build a conservative, exact-SKU research checkpoint. No guessed installation facts."""
from pathlib import Path
import json
R=Path(__file__).resolve().parents[2]
M=R/'models/lg/water-purifiers'
GUIDE='https://www.lge.co.kr/story/user-guide/lg-water-purifiers-install-guide'
def dump(p,x):
 p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2),'utf8')
def fact(sku,key,value,unit,section,datum,status='verified'):
 return dict(value=value,unit=unit,sku=sku,installation='countertop' if sku.startswith('WD') else 'under_sink',source_url='https://www.lge.co.kr/product/water-purifiers/'+sku.lower(),page=None,section=section,datum=datum,status=status,checked_at='2026-12-04')
def main():
 for sku in ['WD522MC','WU523ACB','WU923ACB']:
  desk=sku.startswith('WD');dims=[132,363,451] if desk else [170,420,410]
  m=dict(schema_version=1,sku=sku,name='LG 정수기 '+sku,placement='countertop' if desk else 'under_sink',dual=sku=='WU923ACB',geometry_group=sku,
   sales=dict(channel='consumer_purchase',status='purchase_ui_and_delivery_dates_observed',checked_at='2026-12-04',source_url='https://www.lge.co.kr/product/water-purifiers/'+sku.lower(),order_submitted=False,subscription_separate=True),
   supply='mains',storage='direct_flow',drainage='unknown',manual_verified=False,
   dimensions=fact(sku,'dimensions',dims,'mm','스펙 / 제품 크기 WxHxD','제품 외형; WD 돌출 포함 범위 미확인'),
   faucet=None if desk else fact(sku,'faucet',[48,264,188],'mm','스펙 / 파우셋 Ø×H×D','상판 위 출수부 외형'),
   rotation=fact(sku,'rotation',180 if sku=='WU523ACB' else None,'degree','180˚ 스윙 출수구','전체 회전 범위; 좌우 끝각과 기준 방향 미확인','verified' if sku=='WU523ACB' else 'unknown'),
   power=fact(sku,'power',2900 if desk else 2820,'W','스펙 / 정격입력','정격입력'),
   finish=dict(name='카밍 베이지' if desk else '솔리드 베이지',hex_approx='#c8c0ad',colorimetry_verified=False),
   external_components=dict(inventory_complete=False,items=[],note='외장 통을 추정 생성하지 않음; 브라켓/펌프의 정확 SKU 적용·외형 미확인'),
   connections=[],clearances={},support_footprint=None,service_envelope=None,
   motion=dict(node='WaterHeadPivot',axis_web=[0,1,0],official_pivot_mm=None,official_limits_deg=None,preview_only=True,preview_range_deg=[0,180] if sku=='WU523ACB' else None,preview_zero='illustrative front; not manufacturer datum'),
   asset=dict(file='water-purifiers/'+sku+'.glb',units='m',up='+Y',front='+Z',origin='countertop base center' if desk else 'faucet mounting center',lower_node='LowerAssembly'),
   unknowns=['정확 SKU 설명서 본문','배수 요구와 연결점','급수 경로 길이/수압','전원선 길이/플러그 공간','정비 여유','측후상부 이격','외장품 구성/치수','출수구 피벗/끝각/궤적','상판 재질별 타공 충돌'],
   appearance=dict(score=None,status='unverified',reason='사진 다각도 대조 미완료. 90점 초과 미주장'))
  dump(M/sku/'metadata/contract.json',m)
 # Guide facts are reference-only, NEVER inherited by ACB SKUs.
 values={'body_whd':[170,420,410],'mount_hole_diameter':28,'decor_ring_diameter':52,'under_mount_xy':[102,70],'source_to_product':5000,'head_to_bracket':130,'bracket_to_body':600,'power_pass_hole':55}
 dump(M/'shared/guide-WU923AS.json',dict(sku='WU923AS',catalog_eligible=False,technical_reference_only=True,source_url=GUIDE,page=None,section='빌트인 정수기 순서 1~4',checked_at='2026-12-04',unit='mm',facts=values,measurement_method='호스 경로/직선 구분 추가 확인',conflicts=[dict(topic='ceramic',video='설치 불가',table='타공 비용 제시',resolution='확인 필요')]))
 dump(R/'integration/water/catalog-delta.json',dict(products=[json.loads(p.read_text('utf8')) for p in M.glob('*/metadata/contract.json')],merge_policy='only three target keys; do not overwrite other appliances'))
 print('3 exact-SKU contracts; reference facts isolated')
if __name__=='__main__':main()
