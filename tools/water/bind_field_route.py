from pathlib import Path
import json
R=Path(__file__).resolve().parents[2]
url='https://www.lge.co.kr/model/qna/qna-detail?modelId=MD10801834&questionNo=490574'
policy=dict(sku='WD523VCT',installation='countertop',mode='installer_field_assessment',status='verified',source_url=url,page=None,section='LG 공식 답변 2026-12-04',checked_at='2026-12-08',unit='mm',max_mm=None,datum='제품 연결점에서 원수 및 배수 연결점까지의 실제 호스 경로',summary='연결 거리는 수압과 배수 구조에 따라 달라지므로 설치환경을 보지 않고 정확한 길이를 안내할 수 없으며 설치기사가 현장 확인',segments={k:dict(from_id='appliance_'+k,to_id=k+'_site',datum=point) for k,point in [('supply','본체 급수 연결점 → 원수 연결점 실제 경로'),('drain','본체 배수 연결점 → 배수 연결점 실제 경로')]})
p=R/'models/lg/water-purifiers/WD523VCT/metadata/contract.json';c=json.loads(p.read_text('utf8'));c['route_policy']=policy
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),'utf8')
write(p,c);write(R/'integration/water/catalog/water-purifiers/WD523VCT.json',c)
p=R/'integration/water/catalog-delta.json';cat=json.loads(p.read_text('utf8'));cat['products']=[c if x['sku']=='WD523VCT' else x for x in cat['products']];write(p,cat)
d=R/'docs/water/field-route-review';d.mkdir(exist_ok=True);write(d/'official-evidence.json',policy)
